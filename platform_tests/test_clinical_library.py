"""Regression tests for the frozen literature release and its source boundary."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.clinical_library import core
from tools.clinical_library.__main__ import main
from tools.europe_pmc_evidence import core as pmc


def fixture():
    return {
        "schema": core.SCHEMA, "id": "test-case", "title": "Fictional fixture",
        "tags": ["test"], "review": {"source_check": "upstream_quote_matched", "clinical": "not_reviewed"},
        "source": {"pmcid": "PMC1234567", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC1234567/",
                   "license": "CC BY 4.0", "citation": "Example A. Fictional fixture.",
                   "pmid": "1234567"},
        "upstream": {"project": core.GT_PROJECT, "revision": core.GT_REVISION,
                     "file": "pmc-PMC1234567-fixture.json", "path": "content/library/pmc-PMC1234567-fixture.json",
                     "sha256": "a" * 64, "git_blob_sha1": "b" * 40},
        "facts": [{"id": "haemoglobin", "kind": "lab", "origin": "reported", "label": "Haemoglobin",
                   "value": 102, "unit": "g/L", "comparator": "=", "code": "lab.hemoglobin",
                   "context": {"phase": "initial_tests", "specimen": None},
                   "evidence": {"locator": "investigations[Haemoglobin]", "quote": "Haemoglobin was 102 g/L."}}],
    }


def bind_upstream(record, root, augmented=False):
    data = pmc.json_bytes({"source": record["source"],
                           "evidence": [{"field": "investigations[Haemoglobin]", "quote": "Haemoglobin was 102 g/L."}],
                           "investigations": [{"name": "Haemoglobin", "value": "102", "unit": "g/L",
                                               "augmented": augmented}], "augmented": []})
    upstream = record["upstream"]
    upstream["sha256"] = hashlib.sha256(data).hexdigest()
    upstream["git_blob_sha1"] = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    (root / "sources").mkdir(exist_ok=True)
    (root / "sources" / upstream["file"]).write_bytes(data)


class ClinicalLibraryTests(unittest.TestCase):
    def test_release_loads_and_has_independent_records(self):
        first = core.load_library()
        self.assertGreaterEqual(len(first), 3)
        self.assertEqual(len({r["id"] for r in first}), len(first))
        first[0]["title"] = "changed"
        self.assertNotEqual(core.load_library()[0]["title"], "changed")
        for r in core.load_library():
            self.assertEqual(r["review"]["clinical"], "not_reviewed")
            self.assertTrue(all(f["origin"] == "reported" for f in r["facts"]))
            self.assertEqual(core.get_record(r["id"])["id"], r["id"])
        with self.assertRaises(ValueError):
            core.load_library("../1")
        with self.assertRaises(KeyError):
            core.get_record("not-present")

    def test_record_rejects_unbound_or_simulated_values(self):
        for mutate in (
            lambda r: r["facts"][0].update(origin="simulated"),
            lambda r: r["facts"][0].update(value=103),
            lambda r: r["facts"][0].update(unit="mmol/L"),
            lambda r: r["facts"][0].update(code="lab.unknown"),
            lambda r: r["facts"][0].update(value=float("nan")),
            lambda r: r["facts"].append(deepcopy(r["facts"][0])),
            lambda r: r["source"].update(license="CC BY-NC 4.0"),
            lambda r: r["review"].update(clinical="approved"),
        ):
            record = fixture()
            mutate(record)
            with self.subTest(record=record), self.assertRaises(ValueError):
                core.validate_record(record)

    def test_normalization_preserves_reported_value(self):
        fact = fixture()["facts"][0]
        normalized = core.normalize_observation(fact)
        self.assertAlmostEqual(normalized["value"], 10.2)
        self.assertEqual(normalized["unit"], "g/dL")
        self.assertEqual(fact["value"], 102)
        self.assertIsNone(core.normalize_observation({**fact, "code": None}))

    def test_manifest_and_record_tampering_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            release = root / "v1"
            (release / "records").mkdir(parents=True)
            record = fixture()
            bind_upstream(record, release)
            data = pmc.json_bytes(record)
            (release / "records" / "test-case.json").write_bytes(data)
            manifest = pmc.json_bytes({"schema": core.SCHEMA, "version": "1",
                                       "records": {"test-case": pmc.digest(data)}})
            (release / "manifest.json").write_bytes(manifest)
            with patch.object(core, "DATA", root), patch.object(core, "RELEASES", {"1": pmc.digest(manifest)}):
                self.assertEqual(len(core.load_library()), 1)
                source = release / "sources" / record["upstream"]["file"]
                original = source.read_bytes()
                source.write_bytes(b"{}")
                with self.assertRaisesRegex(ValueError, "snapshot hash"):
                    core.load_library()
                source.write_bytes(original)
                (release / "records" / "test-case.json").write_bytes(b"{}")
                with self.assertRaisesRegex(ValueError, "Record hash"):
                    core.load_library()
                (release / "manifest.json").write_bytes(b"{}")
                with self.assertRaisesRegex(ValueError, "manifest hash"):
                    core.load_library()

    def test_source_verification_checks_quotes_and_manifest(self):
        from tools.europe_pmc_evidence import core as importer

        class FakeClient:
            def search_page(self, query, size, cursor="*"):
                return {"resultList": {"result": [{"pmcid": "PMC1234567", "title": "Fictional fixture",
                        "authorString": "Example A", "license": "cc by", "isOpenAccess": "Y"}]}}

            def get(self, url):
                return b'<article xmlns:xlink="http://www.w3.org/1999/xlink"><front><article-meta>' \
                    b'<article-id pub-id-type="pmc">1234567</article-id><permissions>' \
                    b'<license xlink:href="https://creativecommons.org/licenses/by/4.0/"/>' \
                    b'</permissions></article-meta></front><body><p>Haemoglobin was 102 g/L.</p></body></article>'

        with tempfile.TemporaryDirectory() as tmp:
            manifest = importer.fetch("1234567", tmp, FakeClient())
            record = fixture()

            with patch.object(core, "load_library", return_value=(record,)):
                self.assertEqual(core.verify_sources("1", tmp), [{"id": "test-case", "checked": 1}])
                record["facts"][0]["evidence"]["quote"] = "Haemoglobin was 103 g/L."
                with self.assertRaisesRegex(ValueError, "quotation"):
                    core.verify_sources("1", tmp)
                record["source"]["license"] = "CC0 1.0"
                with self.assertRaisesRegex(ValueError, "manifest"):
                    core.verify_sources("1", tmp)

    def test_cli_list_show_and_unknown(self):
        record = core.load_library()[0]
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(main(["show", record["id"], "--canonical"]), 0)
        self.assertIn("canonical_observations", json.loads(output.getvalue()))
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(main(["list", "--tag", "no-such-tag"]), 0)
        self.assertEqual(json.loads(output.getvalue()), [])
        with redirect_stderr(StringIO()):
            self.assertEqual(main(["--version", "999", "validate"]), 1)

    def test_upstream_rejects_unbound_values_units_and_augmented_facts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = fixture()
            bind_upstream(record, root)
            self.assertEqual(core.verify_upstream(record, root), 1)
            bad = deepcopy(record)
            bad["facts"][0]["evidence"]["quote"] = "Haemoglobin was 103 g/L."
            with self.assertRaisesRegex(ValueError, "quotation"):
                core.verify_upstream(bad, root)
            bad = deepcopy(record)
            bad["facts"][0]["unit"] = "g/dL"
            with self.assertRaisesRegex(ValueError, "unit"):
                core.verify_upstream(bad, root)
            bad = deepcopy(record)
            bad["facts"][0]["value"] = 103
            with self.assertRaisesRegex(ValueError, "numeric"):
                core.verify_upstream(bad, root)
            bind_upstream(record, root, augmented=True)
            with self.assertRaisesRegex(ValueError, "augmented"):
                core.verify_upstream(record, root)

    @unittest.skipUnless(os.environ.get("CLINICAL_LIBRARY_PRIMARY_CACHE"), "local article cache not supplied")
    def test_real_cached_source_bindings(self):
        results = core.verify_sources("1", os.environ["CLINICAL_LIBRARY_PRIMARY_CACHE"])
        self.assertEqual(len(results), len(core.load_library()))


if __name__ == "__main__":
    unittest.main()
