"""Retrieve openly licensed case reports and verify local evidence references."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
import tempfile
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

API = "https://www.ebi.ac.uk/europepmc/webservices/rest"
SCHEMA = "europe-pmc-evidence/1"
MAX_BYTES = 32 * 1024 * 1024
FILES = ("metadata.json", "article.xml", "article.txt")
META_FIELDS = ("pmcid", "pmid", "doi", "title", "authorString", "journalTitle",
               "journalInfo", "pageInfo", "pubYear", "license", "isOpenAccess")


def pmcid(value):
    match = re.fullmatch(r"(?:PMC)?([1-9][0-9]*)", str(value).strip(), re.I)
    if not match:
        raise ValueError("Expected a numeric PMCID or PMC followed by digits")
    return "PMC" + match[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


class Client:
    """Bounded, sequential requests to the fixed Europe PMC endpoint."""
    def __init__(self):
        self.last_request = 0.0

    def get(self, url):
        for attempt in range(5):
            time.sleep(max(0.0, self.last_request + 0.5 - time.monotonic()))
            self.last_request = time.monotonic()
            request = Request(url, headers={"User-Agent": "MedicalDiagnosticsEvidence/1.0",
                                            "Accept": "application/json, application/xml, text/xml"})
            try:
                with urlopen(request, timeout=30) as response:
                    data = response.read(MAX_BYTES + 1)
                    if len(data) > MAX_BYTES:
                        raise ValueError("Europe PMC response exceeds the size limit")
                    return data
            except HTTPError as exc:
                if exc.code != 429 and not 500 <= exc.code < 600:
                    raise
                retry = exc.headers.get("Retry-After", "") if exc.headers else ""
                delay = min(30, int(retry)) if retry.isdigit() else min(16, 2 ** attempt)
            except (URLError, TimeoutError):
                delay = min(16, 2 ** attempt)
            if attempt < 4:
                time.sleep(delay)
        raise RuntimeError("Europe PMC request failed after retries")

    def search_page(self, query, size, cursor="*"):
        params = urlencode({"query": query, "format": "json", "resultType": "core",
                            "pageSize": size, "cursorMark": cursor})
        return json.loads(self.get(API + "/search?" + params))


def metadata_license(value):
    """Return a permitted metadata family, or None for unknown/restricted terms."""
    s = str(value or "").strip().lower().replace("-", " ")
    if re.fullmatch(r"cc\s+by(?:\s+[1-4]\.\d)?", s):
        return "CC BY"
    if re.fullmatch(r"cc\s*0(?:\s+1\.0)?", s):
        return "CC0"
    return None


def search(topic, limit=20, client=None):
    if not isinstance(topic, str) or not topic.strip() or len(topic) > 500:
        raise ValueError("Topic must contain 1–500 characters")
    if not 1 <= limit <= 100:
        raise ValueError("Search limit must be between 1 and 100")
    client = client or Client()
    query = ('(' + topic.strip() + ') AND (PUB_TYPE:"Case Reports" OR TITLE:"case report")'
             ' AND OPEN_ACCESS:Y AND HAS_FT:Y')
    cursor, found, seen, hits = "*", [], set(), None
    for _ in range(20):
        page = client.search_page(query, min(100, max(25, limit * 2)), cursor)
        if hits is None:
            hits = page.get("hitCount")
        for row in page.get("resultList", {}).get("result", []):
            try:
                ident = pmcid(row.get("pmcid", ""))
            except ValueError:
                continue
            if ident in seen or not metadata_license(row.get("license")):
                continue
            seen.add(ident)
            found.append({k: row[k] for k in META_FIELDS if k in row})
            if len(found) == limit:
                return {"query": query, "hit_count": hits, "results": found}
        next_cursor = page.get("nextCursorMark")
        if not next_cursor or next_cursor == cursor:
            break
        cursor = next_cursor
    return {"query": query, "hit_count": hits, "results": found}


def local_name(tag):
    return tag.rsplit("}", 1)[-1]


def xml_root(data):
    if len(data) > MAX_BYTES or b"<!ENTITY" in data.upper():
        raise ValueError("Oversized XML or unsupported entity declaration")
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError("Invalid JATS XML") from exc


def xml_license(root, meta):
    """Require an explicit Creative Commons URL in the article's license section."""
    urls = []
    for node in root.iter():
        if local_name(node.tag) not in ("license", "license_ref"):
            continue
        for part in node.iter():
            urls.extend(part.attrib.values())
            if part.text:
                urls.append(part.text)
    families = set()
    licenses = set()
    for value in urls:
        for match in re.finditer(r"https?://(?:www\.)?creativecommons\.org/"
                                 r"(licenses|publicdomain)/([a-z-]+)/(\d\.\d)(?=/|\s|$)",
                                 value, re.I):
            section, kind, version = (x.lower() for x in match.groups())
            if section == "licenses" and kind == "by" and version in {"1.0", "2.0", "2.5", "3.0", "4.0"}:
                families.add("CC BY")
                licenses.add("CC BY " + version)
            elif section == "publicdomain" and kind == "zero" and version == "1.0":
                families.add("CC0")
                licenses.add("CC0 1.0")
            else:
                raise ValueError("Unsupported Creative Commons license in article")
    if len(licenses) != 1:
        raise ValueError("Article must declare one supported CC BY or CC0 license URL")
    advertised = str(meta.get("license", "")).strip()
    if advertised and metadata_license(advertised) not in families:
        raise ValueError("Europe PMC and article license metadata disagree or are unsupported")
    advertised_version = re.search(r"\b([1-4]\.\d)\b", advertised)
    if advertised_version and not next(iter(licenses)).endswith(" " + advertised_version[1]):
        raise ValueError("Europe PMC and article license versions disagree")
    return next(iter(licenses))


def validate_identity(root, meta, ident):
    if pmcid(meta.get("pmcid", "")) != ident or str(meta.get("isOpenAccess", "")).upper() != "Y":
        raise ValueError("Expected matching open-access Europe PMC metadata")
    ids = set()
    for node in root.iter():
        if local_name(node.tag) == "article-id" and node.attrib.get("pub-id-type", "").lower() in {"pmc", "pmcid"}:
            ids.add(pmcid("".join(node.itertext()).strip()))
    if ids != {ident}:
        raise ValueError("JATS article identity does not match the requested PMCID")


def jats_text(root):
    """Readable source text for matching. Preserve blocks without duplicating nested text."""
    blocks = {"article-title", "title", "p", "td", "th", "label", "disp-quote"}
    lines = []

    def visit(node):
        tag = local_name(node.tag)
        if tag in {"ref-list", "back", "supplementary-material"}:
            return
        if tag in blocks:
            value = " ".join("".join(node.itertext()).split())
            if value:
                lines.append(value)
            return
        for child in node:
            visit(child)

    for section in root:
        if local_name(section.tag) in {"front", "body", "floats-group"}:
            visit(section)
    return ("\n".join(lines) + "\n").encode("utf-8")


def citation(meta):
    title = html.unescape(re.sub(r"<[^>]*>", "", str(meta.get("title", "")))).strip()
    if not title:
        raise ValueError("Article metadata has no title")
    if "journalInfo" not in meta and "pageInfo" not in meta:
        # Preserve citations in caches written before journal metadata was retained.
        return ". ".join(str(x).strip().rstrip(".") for x in (
            meta.get("authorString"), title, meta.get("journalTitle"), meta.get("pubYear")
        ) if x) + "."
    info = meta.get("journalInfo") or {}
    journal = info.get("journal") or {}
    name = meta.get("journalTitle") or journal.get("title") or journal.get("medlineAbbreviation")
    volume = str(info.get("volume") or "")
    issue = str(info.get("issue") or "")
    pages = str(meta.get("pageInfo") or "")
    location = volume + (f"({issue})" if issue else "") + (f":{pages}" if pages else "")
    year = meta.get("pubYear") or info.get("yearOfPublication")
    publication = " ".join(str(x) for x in (name, year) if x)
    if location:
        publication += (";" if publication else "") + location
    parts = (meta.get("authorString"), title, publication, "doi:" + meta["doi"] if meta.get("doi") else None)
    return ". ".join(str(x).strip().rstrip(".") for x in parts if x) + "."


def fetch(ident, cache, client=None):
    ident = pmcid(ident)
    cache = Path(cache)
    target = cache / ident
    if target.exists():
        return verify_cache(ident, cache)
    client = client or Client()
    page = client.search_page("PMCID:" + ident, 10)
    rows = page.get("resultList", {}).get("result", [])
    matches = [r for r in rows if str(r.get("pmcid", "")).upper() == ident]
    if len(matches) != 1:
        raise ValueError("Europe PMC did not return one matching article")
    meta = {k: matches[0][k] for k in META_FIELDS if k in matches[0]}
    xml = client.get(API + "/" + ident + "/fullTextXML")
    root = xml_root(xml)
    validate_identity(root, meta, ident)
    license_name = xml_license(root, meta)
    citation_text = citation(meta)
    data = {"metadata.json": json_bytes(meta), "article.xml": xml, "article.txt": jats_text(root)}
    manifest = {"schema": SCHEMA, "pmcid": ident, "license": license_name,
                "citation": citation_text, "url": "https://pmc.ncbi.nlm.nih.gov/articles/" + ident + "/",
                "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                "source_url": API + "/" + ident + "/fullTextXML",
                "sha256": {name: digest(value) for name, value in data.items()}}
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".pmc-", dir=cache) as temp:
        stage = Path(temp) / ident
        stage.mkdir()
        for name, value in data.items():
            (stage / name).write_bytes(value)
        (stage / "manifest.json").write_bytes(json_bytes(manifest))
        try:
            stage.rename(target)
        except OSError:
            if not target.is_dir():
                raise
            # Another process published first. Never overwrite its cache.
    return verify_cache(ident, cache)


def verify_cache(ident, cache):
    ident = pmcid(ident)
    target = Path(cache) / ident
    manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema") != SCHEMA or manifest.get("pmcid") != ident:
        raise ValueError("Invalid cache manifest identity or schema")
    data = {name: (target / name).read_bytes() for name in FILES}
    if manifest.get("sha256") != {name: digest(value) for name, value in data.items()}:
        raise ValueError("Cache checksum mismatch")
    meta = json.loads(data["metadata.json"])
    root = xml_root(data["article.xml"])
    validate_identity(root, meta, ident)
    if (manifest.get("license") != xml_license(root, meta)
            or manifest.get("citation") != citation(meta)
            or manifest.get("url") != "https://pmc.ncbi.nlm.nih.gov/articles/" + ident + "/"
            or manifest.get("source_url") != API + "/" + ident + "/fullTextXML"
            or not manifest.get("retrieved_utc")
            or data["article.txt"] != jats_text(root)):
        raise ValueError("Cache provenance or derived text mismatch")
    return manifest


def normalize_quote(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    value = re.sub(r"[‐-―−﹘﹣－]", "-", value)
    value = value.translate(str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'}))
    return " ".join(value.split())


def quote_found(text, quote):
    hay = normalize_quote(text)
    fragments = [s for s in re.split(r"\s*(?:…|\.\.\.)\s*", normalize_quote(quote)) if s]
    start = 0
    for fragment in fragments:
        at = hay.find(fragment, start)
        if at < 0:
            return False
        start = at + len(fragment)
    return bool(fragments)


def verify_record(record, cache):
    if not isinstance(record, dict) or not isinstance(record.get("evidence"), list) or not record["evidence"]:
        raise ValueError("Record requires a nonempty evidence list")
    ident = pmcid(record.get("pmcid", ""))
    manifest = verify_cache(ident, cache)
    if record.get("source_xml_sha256") != manifest["sha256"]["article.xml"]:
        raise ValueError("Record must bind the cached article XML SHA-256")
    text = (Path(cache) / ident / "article.txt").read_text(encoding="utf-8")
    failures = []
    for index, entry in enumerate(record["evidence"]):
        if (not isinstance(entry, dict) or not isinstance(entry.get("field"), str)
                or not entry["field"].strip() or not isinstance(entry.get("quote"), str)):
            failures.append({"index": index, "reason": "invalid evidence entry"})
            continue
        words = [w for w in entry["quote"].split() if w not in {"…", "..."}]
        if not 1 <= len(words) <= 29:
            failures.append({"index": index, "reason": "quote must contain 1–29 words"})
        elif not quote_found(text, entry["quote"]):
            failures.append({"index": index, "reason": "quote not found in source text"})
    return {"pmcid": ident, "checked": len(record["evidence"]), "failures": failures}
