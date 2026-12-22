"""Download and verify public sources without including patient records in Git."""
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.request import urlopen

HERE = Path(__file__).parent
EICU_HASHES = json.loads((HERE / "eicu-demo-sha256.json").read_text(encoding="utf-8"))
EICU_BASE = "https://physionet.org/files/eicu-crd-demo/2.0.1/"
VITAL_BASE = "https://api.vitaldb.net/"
VITAL_FILES = {"cases.csv.gz": "cases", "labs.csv.gz": "labs"}
VITAL_NATIVE_VERSION = "1.0.1"
MANIFEST = "source-manifest.json"
SOURCE_INFO = {
    "eicu": {
        "version": "2.0.1", "license": "ODbL-1.0",
        "terms_url": "https://physionet.org/content/eicu-crd-demo/2.0.1/LICENSE.txt",
        "citation": "Johnson et al. eICU Collaborative Research Database Demo 2.0.1. DOI 10.13026/4mxk-na84.",
    },
    "vitaldb": {
        "version": "api-snapshot; native-1.0.1", "license": "CC-BY-4.0",
        "terms_url": "https://vitaldb.net/docs/?documentId=General/Terms_and_Conditions.md",
        "citation": "Lee et al. VitalDB. Scientific Data 9, 279 (2022). DOI 10.1038/s41597-022-01411-5.",
    },
}
CASE_ID = re.compile(r"[1-9][0-9]*\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def open_csv(path):
    """Accept upstream gzip or plain CSV, regardless of filename."""
    path = Path(path)
    with path.open("rb") as stream:
        compressed = stream.read(2) == b"\x1f\x8b"
    if compressed:
        return gzip.open(path, "rt", encoding="utf-8-sig", newline="")
    return path.open("r", encoding="utf-8-sig", newline="")


def source_url(dataset, name):
    if dataset == "eicu" and name in EICU_HASHES:
        return EICU_BASE + name
    if dataset == "vitaldb":
        if name in VITAL_FILES:
            return VITAL_BASE + VITAL_FILES[name]
        match = re.fullmatch(r"monitor/([1-9][0-9]*)\.vital", name)
        if match:
            return VITAL_BASE + VITAL_NATIVE_VERSION + "/" + match[1] + ".vital"
    raise ValueError(f"Unsupported source file: {dataset}/{name}")


def allowed_files(dataset, files):
    if dataset not in SOURCE_INFO or not isinstance(files, dict):
        raise ValueError("Invalid source manifest")
    required = set(EICU_HASHES if dataset == "eicu" else VITAL_FILES)
    if not required.issubset(files) or (dataset == "eicu" and set(files) != required):
        raise ValueError("Incomplete or unexpected source files")
    for name in files:
        source_url(dataset, name)


def save_manifest(root, data):
    root = Path(root)
    fd, temp = tempfile.mkstemp(prefix=".manifest-", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, sort_keys=True)
            stream.write("\n")
        os.replace(temp, root / MANIFEST)
    finally:
        Path(temp).unlink(missing_ok=True)


def write_manifest(root, dataset, acquisition, names):
    root = Path(root)
    files = {}
    stamp = datetime.now(timezone.utc).isoformat()
    for name in sorted(names):
        digest = file_hash(root / name)
        if dataset == "eicu" and digest != EICU_HASHES[name]:
            raise ValueError(f"Upstream SHA-256 mismatch: {name}")
        files[name] = {"sha256": digest, "url": source_url(dataset, name),
                       "acquisition": acquisition, "recorded_utc": stamp}
    allowed_files(dataset, files)
    data = {"dataset": dataset, "source": SOURCE_INFO[dataset],
            "acquisition": acquisition, "snapshot_utc": stamp,
            "files": files}
    save_manifest(root, data)
    return data


def verify_snapshot(root, expected_dataset=None):
    root = Path(root)
    data = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    dataset = data.get("dataset")
    if expected_dataset is not None and dataset != expected_dataset:
        raise ValueError("Source dataset does not match the requested adapter")
    files = data.get("files")
    allowed_files(dataset, files)
    if data.get("source") != SOURCE_INFO[dataset] or data.get("acquisition") not in {
        "downloaded", "local_snapshot_unverified"
    } or not data.get("snapshot_utc"):
        raise ValueError("Invalid source metadata")
    for name, info in files.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or not isinstance(info, dict):
            raise ValueError("Invalid source path")
        if not SHA.fullmatch(str(info.get("sha256", ""))) or info.get("url") != source_url(dataset, name):
            raise ValueError(f"Invalid source metadata: {name}")
        if info.get("acquisition") not in {"downloaded", "local_snapshot_unverified"} or not info.get("recorded_utc"):
            raise ValueError(f"Invalid source acquisition metadata: {name}")
        digest = file_hash(path)
        if digest != info["sha256"] or (dataset == "eicu" and digest != EICU_HASHES[name]):
            raise ValueError(f"SHA-256 mismatch: {name}")
    return data


def download(url, target, expected=None, progress=None):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if expected and file_hash(target) == expected:
            return
        raise FileExistsError(f"Unverified file already exists: {target}")
    if progress:
        progress(f"Downloading {target.name}")
    fd, temp = tempfile.mkstemp(prefix=".download-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as out, urlopen(url, timeout=300) as response:
            for chunk in iter(lambda: response.read(1024 * 1024), b""):
                out.write(chunk)
        if expected and file_hash(temp) != expected:
            raise ValueError(f"Upstream SHA-256 mismatch: {target.name}")
        os.replace(temp, target)
    finally:
        Path(temp).unlink(missing_ok=True)


def vital_case_ids(root):
    ids = set()
    with open_csv(Path(root) / "cases.csv.gz") as stream:
        reader = csv.DictReader(stream)
        require_fields(reader, {"caseid"})
        for row in reader:
            case = row["caseid"]
            if not CASE_ID.fullmatch(case) or case in ids:
                raise ValueError("Invalid or duplicate VitalDB case ID")
            ids.add(case)
    return ids


def require_fields(reader, fields):
    names = reader.fieldnames or []
    if len(names) != len(set(names)) or not fields.issubset(names):
        raise ValueError(f"Missing or duplicate CSV columns, expected {sorted(fields)}")


def fetch(root, dataset, monitor_case_ids=(), all_monitors=False, progress=None):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if dataset not in SOURCE_INFO:
        raise ValueError("Unknown dataset")
    ids = set(map(str, monitor_case_ids))
    if any(not CASE_ID.fullmatch(case) for case in ids):
        raise ValueError("Invalid VitalDB case ID")
    if dataset != "vitaldb" and (ids or all_monitors):
        raise ValueError("Monitor selection only applies to VitalDB")
    if ids and all_monitors:
        raise ValueError("Choose case IDs or all monitors")
    if (root / MANIFEST).exists():
        manifest = verify_snapshot(root, dataset)
    else:
        names = set(EICU_HASHES if dataset == "eicu" else VITAL_FILES)
        for name in sorted(names):
            download(source_url(dataset, name), root / name,
                     EICU_HASHES.get(name) if dataset == "eicu" else None, progress)
        manifest = write_manifest(root, dataset, "downloaded", names)
    if dataset == "vitaldb" and (ids or all_monitors):
        available = vital_case_ids(root)
        if all_monitors:
            ids = available
        if not ids.issubset(available):
            raise ValueError("Requested case ID is absent from the clinical table")
        # Checkpoint every completed case so an interrupted download can resume.
        for case in sorted(ids, key=int):
            name = f"monitor/{case}.vital"
            if name in manifest["files"]:
                continue
            url = source_url(dataset, name)
            download(url, root / name, progress=progress)
            manifest["files"][name] = {
                "sha256": file_hash(root / name), "url": url, "acquisition": "downloaded",
                "recorded_utc": datetime.now(timezone.utc).isoformat(),
            }
            save_manifest(root, manifest)
    return manifest


def snapshot(root, dataset):
    """Record an existing local cache. VitalDB hashes have no upstream attestation."""
    root = Path(root)
    if (root / MANIFEST).exists():
        raise FileExistsError("Snapshot manifest already exists")
    names = set(EICU_HASHES if dataset == "eicu" else VITAL_FILES)
    if dataset == "vitaldb":
        ids = vital_case_ids(root)
        for path in (root / "monitor").glob("*.vital"):
            if path.stem not in ids or not CASE_ID.fullmatch(path.stem):
                raise ValueError("Monitor file has no matching VitalDB case")
            names.add("monitor/" + path.name)
    return write_manifest(root, dataset, "local_snapshot_unverified", names)
