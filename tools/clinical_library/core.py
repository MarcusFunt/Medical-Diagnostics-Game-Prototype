"""Read immutable literature releases and check their source bindings."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import unicodedata

from tools.clinical_observations import catalog
from tools.europe_pmc_evidence import core as pmc

DATA = Path(__file__).parent / "data"
SCHEMA = "clinical-literature/1"
# A published release is immutable. New or corrected records belong in a new release.
RELEASES = {"1": "16be37a97d67ae89c82e39a9beda4a9c225946f8dff67d32d320267c090828a1"}
GT_REVISION = "6f38822d7bd03d6467b404740923f4a56aa7cbe6"
GT_PROJECT = "eth-medical-ai-lab/GTAgentClinic"
KINDS = {"lab", "vital", "history", "exam", "diagnosis", "exposure"}
PHASES = {"baseline", "presentation", "initial_tests", "follow_up", "unspecified"}
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
NUMBER = re.compile(r"(?<![\w.])[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_record(record):
    require(isinstance(record, dict) and record.get("schema") == SCHEMA, "Invalid record schema")
    require(isinstance(record.get("id"), str) and ID.fullmatch(record["id"]), "Invalid record ID")
    require(isinstance(record.get("title"), str) and record["title"].strip(), "Missing title")
    require(isinstance(record.get("tags"), list) and record["tags"] and
            all(isinstance(t, str) and ID.fullmatch(t) for t in record["tags"]) and
            len(set(record["tags"])) == len(record["tags"]), "Invalid tags")
    review = record.get("review", {})
    require(isinstance(review, dict) and review.get("source_check") == "upstream_quote_matched"
            and review.get("clinical") == "not_reviewed",
            "Source checking and clinical review status must be explicit")
    source = record.get("source", {})
    ident = pmc.pmcid(source.get("pmcid", ""))
    require(source.get("pmcid") == ident and source.get("url") ==
            f"https://pmc.ncbi.nlm.nih.gov/articles/{ident}/", "Invalid source identity")
    require(source.get("license") in {"CC0 1.0", "CC BY 1.0", "CC BY 2.0", "CC BY 2.5",
                                      "CC BY 3.0", "CC BY 4.0"}, "Unsupported source license")
    require(isinstance(source.get("citation"), str) and source["citation"].strip(), "Missing citation")
    upstream = record.get("upstream", {})
    require(isinstance(upstream, dict) and upstream.get("project") == GT_PROJECT and
            upstream.get("revision") == GT_REVISION, "Invalid upstream provenance")
    filename = upstream.get("file", "")
    require(isinstance(filename, str) and re.fullmatch(r"pmc-PMC[1-9][0-9]*-[a-z0-9-]+\.json", filename)
            and upstream.get("path") == "content/library/" + filename, "Invalid upstream path")
    require(isinstance(upstream.get("sha256"), str) and SHA.fullmatch(upstream["sha256"]) and
            isinstance(upstream.get("git_blob_sha1"), str) and
            re.fullmatch(r"[0-9a-f]{40}", upstream["git_blob_sha1"]), "Invalid upstream hashes")
    facts = record.get("facts")
    require(isinstance(facts, list) and facts, "Record needs observations")
    seen = set()
    for fact in facts:
        require(isinstance(fact, dict), "Invalid fact")
        key = fact.get("id")
        require(isinstance(key, str) and ID.fullmatch(key) and key not in seen, "Invalid or duplicate fact ID")
        seen.add(key)
        kind = fact.get("kind")
        require(kind in KINDS and fact.get("origin") == "reported", "Only reported facts are allowed")
        require(isinstance(fact.get("label"), str) and fact["label"].strip(), "Missing fact label")
        context = fact.get("context", {})
        require(isinstance(context, dict) and context.get("phase") in PHASES and
                (context.get("specimen") is None or isinstance(context["specimen"], str)),
                "Invalid observation context")
        evidence = fact.get("evidence", {})
        require(isinstance(evidence.get("locator"), str) and evidence["locator"].strip() and
                isinstance(evidence.get("quote"), str) and
                1 <= len(evidence["quote"].split()) <= 29, "Invalid evidence reference")
        value = fact.get("value")
        code = fact.get("code")
        if kind in {"lab", "vital"}:
            require(type(value) in (int, float) and math.isfinite(value), "Expected finite numeric observation")
            require(fact.get("comparator") in {"=", "<", ">", "<=", ">="}, "Invalid comparator")
            require(isinstance(fact.get("unit"), str) and fact["unit"].strip(), "Missing source unit")
            numbers = [float(n) for n in NUMBER.findall(evidence["quote"].replace(",", ""))]
            require(any(math.isclose(value, n, rel_tol=1e-9, abs_tol=1e-9) for n in numbers),
                    "Numeric value is absent from its evidence quotation")
            if code is not None:
                require(isinstance(code, str) and code in catalog.TESTS and
                        code.startswith(kind + ".") and catalog.unit_rule(code, fact["unit"]) is not None,
                        "Unsupported observation code or unit")
        else:
            require(isinstance(value, str) and value.strip() and code is None and
                    "unit" not in fact and "comparator" not in fact, "Invalid narrative observation")
    return record


def verify_upstream(record, release_root):
    """Verify the pinned GTAgentClinic blob and each field's cited excerpt."""
    upstream = record["upstream"]
    data = (Path(release_root) / "sources" / upstream["file"]).read_bytes()
    git_blob = b"blob " + str(len(data)).encode("ascii") + b"\0" + data
    require(hashlib.sha256(data).hexdigest() == upstream["sha256"] and
            hashlib.sha1(git_blob).hexdigest() == upstream["git_blob_sha1"], "Upstream snapshot hash mismatch")
    original = json.loads(data)
    require(original.get("source") == record["source"], "Original article provenance mismatch")
    refs = original.get("evidence", [])
    for fact in record["facts"]:
        evidence = fact["evidence"]
        locator = evidence["locator"]
        matches = [ref for ref in refs if locator in [part.strip() for part in ref["field"].split(",")]]
        require(any(pmc.quote_found(ref["quote"], evidence["quote"]) for ref in matches),
                "Upstream quotation mismatch: " + fact["id"])
        require(not any(str(item).split(":", 1)[0].strip() == locator for item in original.get("augmented", [])),
                "Upstream fact was marked augmented: " + fact["id"])
        name = re.fullmatch(r"investigations\[(.+)\]", locator)
        if name:
            tests = [x for x in original.get("investigations", []) if x.get("name") == name[1]]
            require(len(tests) == 1, "Missing or ambiguous upstream investigation: " + fact["id"])
            test = tests[0]
            require(not test.get("augmented"),
                    "Upstream investigation was marked augmented: " + fact["id"])
            if fact["kind"] in {"lab", "vital"}:
                match = re.fullmatch(r"([<>]=?)?\s*([+-]?\d+(?:\.\d+)?)", str(test.get("value", "")))
                require(match is not None and (match[1] or "=") == fact["comparator"] and
                        math.isclose(float(match[2]), fact["value"]), "Upstream numeric mismatch: " + fact["id"])
                if test.get("unit"):
                    require(_source_unit(test["unit"]) == _source_unit(fact["unit"]),
                            "Upstream unit mismatch: " + fact["id"])
        elif locator.startswith("vitals.") and fact["kind"] == "vital":
            value = original.get("vitals", {}).get(locator.removeprefix("vitals."))
            require(type(value) in (int, float) and math.isclose(value, fact["value"]),
                    "Upstream vital mismatch: " + fact["id"])
    return len(record["facts"])


def _source_unit(unit):
    # Normalize typography only. Do not equate different measurement units here.
    unit = unit.replace("10⁹", "10^9").replace("10¹²", "10^12")
    unit = unicodedata.normalize("NFKC", unit).casefold().replace("µ", "u").replace("μ", "u")
    return "".join(unit.split()).replace("x10^", "10^")


def normalize_observation(fact):
    """Return a separate canonical numeric view when the mapping is supported."""
    code = fact.get("code")
    if fact.get("kind") not in {"lab", "vital"} or code is None:
        return None
    require(code in catalog.TESTS, "Unknown observation code")
    rule = catalog.unit_rule(code, fact["unit"])
    require(rule is not None, "Unsupported observation unit")
    factor, offset = rule
    return {"code": code, "value": fact["value"] * factor + offset,
            "unit": catalog.TESTS[code].unit, "comparator": fact["comparator"]}


def load_library(version="1"):
    """Load a verified release. Each call returns fresh records."""
    require(version in RELEASES, "Unknown clinical literature release")
    root = DATA / ("v" + version)
    manifest_bytes = (root / "manifest.json").read_bytes()
    require(hashlib.sha256(manifest_bytes).hexdigest() == RELEASES[version], "Release manifest hash mismatch")
    manifest = json.loads(manifest_bytes)
    require(manifest.get("schema") == SCHEMA and manifest.get("version") == version, "Invalid release manifest")
    entries = manifest.get("records")
    require(isinstance(entries, dict) and entries, "Empty release")
    records = []
    for ident, expected in sorted(entries.items()):
        require(isinstance(ident, str) and ID.fullmatch(ident) and isinstance(expected, str)
                and SHA.fullmatch(expected), "Invalid release entry")
        data = (root / "records" / (ident + ".json")).read_bytes()
        require(hashlib.sha256(data).hexdigest() == expected, "Record hash mismatch: " + ident)
        record = validate_record(json.loads(data))
        require(record["id"] == ident, "Record identity mismatch")
        verify_upstream(record, root)
        records.append(record)
    return tuple(records)


def get_record(ident, version="1"):
    for record in load_library(version):
        if record["id"] == ident:
            return record
    raise KeyError(ident)


def verify_sources(version, cache):
    """Optionally check excerpts against independently cached primary articles."""
    results = []
    for record in load_library(version):
        source = record["source"]
        manifest = pmc.verify_cache(source["pmcid"], cache)
        require(manifest["license"] == source["license"]
                and manifest["url"] == source["url"], "Source manifest mismatch: " + record["id"])
        refs = [{"field": fact["id"], "quote": fact["evidence"]["quote"]} for fact in record["facts"]]
        result = pmc.verify_record({"pmcid": source["pmcid"], "source_xml_sha256": manifest["sha256"]["article.xml"],
                                    "evidence": refs}, cache)
        require(not result["failures"], "Source quotation mismatch: " + record["id"])
        results.append({"id": record["id"], "checked": result["checked"]})
    return results
