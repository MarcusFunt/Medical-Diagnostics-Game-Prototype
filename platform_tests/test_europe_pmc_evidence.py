"""Offline tests using invented article fixtures, never real patient records."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from tools.europe_pmc_evidence import core
from tools.europe_pmc_evidence.__main__ import main


def article(ident="1234567", license_url="https://creativecommons.org/licenses/by/4.0/"):
    return f"""<?xml version="1.0"?>
<article xmlns:xlink="http://www.w3.org/1999/xlink">
 <front><article-meta>
  <article-id pub-id-type="pmc">{ident}</article-id>
  <title-group><article-title>Fictional example</article-title></title-group>
  <permissions><license xlink:href="{license_url}"><license-p>Open access</license-p></license></permissions>
  <abstract><p>Fictional observation.</p></abstract>
 </article-meta></front>
 <body><sec><title>Results</title><p>Haemoglobin was <italic>102</italic> g/L.</p>
 <table><tr><td>Potassium</td><td>4.1 mmol/L</td></tr></table></sec></body>
 <back><ref-list><p>Excluded reference</p></ref-list></back>
</article>""".encode()


def metadata(**changes):
    return {"pmcid": "PMC1234567", "pmid": "123", "title": "Fictional example",
            "authorString": "Example A", "journalTitle": "Test Journal", "pubYear": "2025",
            "license": "cc by", "isOpenAccess": "Y", **changes}


class FakeClient:
    def __init__(self, xml=None, meta=None):
        self.xml = article() if xml is None else xml
        self.meta = metadata() if meta is None else meta
        self.requests = []

    def search_page(self, query, size, cursor="*"):
        self.requests.append(("search", query, cursor))
        return {"resultList": {"result": [self.meta]}}

    def get(self, url):
        self.requests.append(("get", url))
        return self.xml


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cache = Path(self.temp.name) / "cache"

    def test_fetch_and_cache_replay(self):
        client = FakeClient()
        manifest = core.fetch("1234567", self.cache, client)
        self.assertEqual(manifest["license"], "CC BY 4.0")
        self.assertEqual(manifest["pmcid"], "PMC1234567")
        self.assertEqual(len(client.requests), 2)
        self.assertEqual(core.fetch("pmc1234567", self.cache, client), manifest)
        self.assertEqual(len(client.requests), 2)
        text = (self.cache / "PMC1234567" / "article.txt").read_text(encoding="utf-8")
        self.assertIn("Haemoglobin was 102 g/L.", text)
        self.assertIn("4.1 mmol/L", text)
        self.assertNotIn("Excluded reference", text)

    def test_reject_restricted_and_unconfirmed_licenses(self):
        for url in ("https://creativecommons.org/licenses/by-nc/4.0/",
                    "https://creativecommons.org/licenses/by-nd/4.0/",
                    "https://creativecommons.org/licenses/by-sa/4.0/",
                    "https://example.org/license"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                core.fetch("1234567", self.cache, FakeClient(xml=article(license_url=url)))
            self.assertFalse((self.cache / "PMC1234567").exists())

    def test_cc0_and_conflicting_metadata(self):
        xml = article(license_url="https://creativecommons.org/publicdomain/zero/1.0/")
        result = core.fetch("1234567", self.cache, FakeClient(xml, metadata(license="cc0")))
        self.assertEqual(result["license"], "CC0 1.0")
        with self.assertRaises(ValueError):
            core.fetch("1234568", self.cache, FakeClient(article("1234568", "https://creativecommons.org/publicdomain/zero/1.0/"),
                       metadata(pmcid="PMC1234568", license="cc by-nc")))

    def test_citation_uses_journal_metadata_and_doi(self):
        citation = core.citation(metadata(journalInfo={"journal": {"title": "Test Journal"},
                                                       "volume": "7", "issue": "2"},
                                          pageInfo="10-12", doi="10.0000/example"))
        self.assertIn("Test Journal 2025;7(2):10-12", citation)
        self.assertIn("doi:10.0000/example", citation)

    def test_identity_and_access_are_required(self):
        for client in (FakeClient(xml=article("9999999")), FakeClient(meta=metadata(isOpenAccess="N")),
                       FakeClient(meta=metadata(pmcid="PMC9999999"))):
            with self.subTest(client=client), self.assertRaises(ValueError):
                core.fetch("1234567", self.cache, client)
        self.assertFalse(self.cache.exists())
        for ident in ("../PMC123", "PMC0", "PMC12/34", ""):
            with self.subTest(ident=ident), self.assertRaises(ValueError):
                core.pmcid(ident)

    def test_corruption_and_provenance_mismatch(self):
        core.fetch("1234567", self.cache, FakeClient())
        target = self.cache / "PMC1234567"
        (target / "article.txt").write_text("modified", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "checksum"):
            core.verify_cache("1234567", self.cache)
        manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
        manifest["sha256"]["article.txt"] = core.digest(b"modified")
        (target / "manifest.json").write_bytes(core.json_bytes(manifest))
        with self.assertRaisesRegex(ValueError, "derived text"):
            core.verify_cache("1234567", self.cache)

    def test_evidence_is_bound_and_checked(self):
        manifest = core.fetch("1234567", self.cache, FakeClient())
        record = {"pmcid": "PMC1234567", "source_xml_sha256": manifest["sha256"]["article.xml"],
                  "evidence": [{"field": "labs.hgb", "quote": "Haemoglobin was 102 g/L."},
                               {"field": "labs.k", "quote": "Potassium … 4.1 mmol/L"}]}
        self.assertEqual(core.verify_record(record, self.cache)["failures"], [])
        record["evidence"].extend([{"field": "x", "quote": "not in the source"},
                                   {"field": "x", "quote": "word " * 30}, {"quote": "missing field"}])
        self.assertEqual(len(core.verify_record(record, self.cache)["failures"]), 3)
        record["source_xml_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            core.verify_record(record, self.cache)

    def test_search_filters_and_paginates(self):
        class Pages:
            def search_page(self, query, size, cursor):
                self.query = query
                if cursor == "*":
                    return {"hitCount": 4, "nextCursorMark": "next",
                            "resultList": {"result": [metadata(license="cc by-nc"), metadata()]}}
                return {"nextCursorMark": "next", "resultList": {"result": [
                    metadata(), metadata(pmcid="PMC7654321", license="cc0")]}}
        client = Pages()
        result = core.search("anaemia", 2, client)
        self.assertEqual([r["pmcid"] for r in result["results"]], ["PMC1234567", "PMC7654321"])
        self.assertIn("OPEN_ACCESS:Y", client.query)
        with self.assertRaises(ValueError):
            core.search("", 2, client)
        with self.assertRaises(ValueError):
            core.search("anaemia", 101, client)

    def test_xml_and_license_fail_closed(self):
        with self.assertRaises(ValueError):
            core.xml_root(b'<!DOCTYPE x [<!ENTITY x "test">]><x>&x;</x>')
        with self.assertRaises(ValueError):
            core.xml_root(b"<broken>")
        root = core.xml_root(article(license_url="https://creativecommons.org/licenses/by/4.0/"))
        with self.assertRaises(ValueError):
            core.xml_license(root, metadata(license="cc by-nc"))
        with self.assertRaisesRegex(ValueError, "versions disagree"):
            core.xml_license(root, metadata(license="cc by 3.0"))
        self.assertIsNone(core.metadata_license("CC BY-NC 4.0"))
        self.assertFalse(core.quote_found("A B C", "C ... A"))

    def test_cli_inspect_and_failed_verification(self):
        core.fetch("1234567", self.cache, FakeClient())
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["--cache", str(self.cache), "inspect", "1234567"]), 0)
        with redirect_stderr(StringIO()):
            self.assertEqual(main(["--cache", str(self.cache), "inspect", "bad"]), 1)

    def test_http_retry_is_bounded(self):
        error = HTTPError("https://example.test", 429, "rate limited", {"Retry-After": "0"}, None)
        with patch.object(core, "urlopen", side_effect=error) as request, patch.object(core.time, "sleep"):
            with self.assertRaises(RuntimeError):
                core.Client().get("https://example.test")
        self.assertEqual(request.call_count, 5)


if __name__ == "__main__":
    unittest.main()
