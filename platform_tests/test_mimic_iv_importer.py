"""Synthetic, offline regression tests for the public-demo importer."""
import csv
from contextlib import closing
import gzip
import hashlib
import io
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from tools.mimic_iv.importer import (
    SPECS, build_database, cohort_summary, fetch_demo, fields_for,
    load_manifest, report_database,
)


def fixture(root):
    rows = {
        "patients": [
            {"subject_id": 1, "gender": "F"}, {"subject_id": 2, "gender": "M"},
            {"subject_id": 3, "gender": "F"}, {"subject_id": 4, "gender": "M"},
        ],
        "admissions": [
            {"subject_id": i, "hadm_id": 100 + i, "admittime": "2150-01-01 06:00:00"}
            for i in range(1, 5)
        ],
        "diagnosis_dictionary": [{"icd_code": "J189", "icd_version": 10, "long_title": "Fixture"}],
        "diagnoses": [
            {"subject_id": i, "hadm_id": 100 + i, "seq_num": 1,
             "icd_code": "J189" if i < 4 else "0042", "icd_version": 10}
            for i in range(1, 5)
        ],
        "lab_items": [{"itemid": 1, "label": "Fixture lab"}],
        "lab_events": [
            {"labevent_id": n, "subject_id": subject, "hadm_id": hadm,
             "itemid": 1, "charttime": time, "valuenum": value, "valueuom": unit}
            for n, subject, hadm, time, value, unit in [
                (1, 1, 101, "2150-01-01 05:00:00", 99, "g/dL"),
                (2, 1, 101, "2150-01-01 06:30:00", 10, "g/dL"),
                (3, 1, 101, "2150-01-01 07:00:00", 12, "g/dL"),
                (4, 2, 102, "2150-01-01 08:00:00", 9, "mmol/L"),
                (5, 3, 103, "2150-01-02 07:00:00", 15, "g/dL"),
                (6, 3, "", "2150-01-01 08:00:00", 17, "g/dL"),
            ]
        ],
        "microbiology_events": [{"microevent_id": 1, "subject_id": 1, "hadm_id": 101}],
        "icu_stays": [{"stay_id": 1, "subject_id": 1, "hadm_id": 101}],
        "chart_items": [{"itemid": 1, "label": "Fixture vital"}],
        "chart_events": [{"subject_id": 1, "hadm_id": 101, "stay_id": 1, "itemid": 1,
                          "charttime": "2150-01-01 06:00:00", "valuenum": 80}],
    }
    manifest = {"dataset": "Synthetic test", "version": "test", "doi": "test",
                "license": "test", "base_url": "https://example.invalid/", "files": {}}
    for relative, (table, spec, _) in SPECS.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=[n for n, _ in fields_for(spec)])
            writer.writeheader()
            writer.writerows(rows[table])
        manifest["files"][relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return manifest


class MimicImporterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.manifest = fixture(self.source)
        self.output = self.root / "demo.sqlite3"

    def build(self, **kwargs):
        return build_database(self.source, self.output, manifest=self.manifest, **kwargs)

    def test_import_preserves_links_units_codes_and_missing_values(self):
        self.build()
        report = report_database(self.output)
        self.assertEqual(report["patients"], 4)
        self.assertEqual(report["admissions"], 4)
        self.assertEqual(report["lab_events"], 6)
        self.assertEqual(report["lab_events_without_hadm_id"], 1)
        self.assertEqual(report["lab_events_without_item_definition"], 0)
        self.assertEqual(report["diagnosis_rows_with_unmatched_admission"], 0)
        self.assertEqual(report["chart_events_with_unmatched_icu_stay"], 0)
        self.assertEqual(report["chart_events"], 1)
        self.assertEqual(len(report["source_files"]), len(SPECS))
        with closing(sqlite3.connect(self.output)) as db:
            self.assertEqual(db.execute("SELECT icd_code FROM diagnoses WHERE hadm_id=104")
                             .fetchone()[0], "0042")
            self.assertEqual(db.execute("SELECT item_label, valueuom FROM linked_lab_results "
                                        "WHERE labevent_id=2").fetchone(),
                             ("Fixture lab", "g/dL"))
            self.assertEqual(db.execute("SELECT source_row FROM chart_events").fetchone()[0], 1)

    def test_cohort_uses_first_numeric_result_in_window_and_separates_units(self):
        self.build()
        result = cohort_summary(self.output, "J18.9", 10, 1, 24)
        self.assertEqual(result["coded_admissions"], 3)
        self.assertEqual(result["admissions_with_numeric_result"], 2)
        self.assertEqual(result["admissions_without_numeric_result"], 1)
        self.assertEqual(result["by_unit"], [
            {"unit": "g/dL", "n": 1, "median": 10, "p25": 10, "p75": 10},
            {"unit": "mmol/L", "n": 1, "median": 9, "p25": 9, "p75": 9},
        ])
        self.assertEqual(cohort_summary(self.output, "ZZZ", 10, 1)["coded_admissions"], 0)
        with self.assertRaisesRegex(ValueError, "Unknown laboratory"):
            cohort_summary(self.output, "J189", 10, 999)
        with self.assertRaisesRegex(ValueError, "Invalid cohort"):
            cohort_summary(self.output, ".", 10, 1)

    def test_corruption_and_bad_rows_never_replace_existing_output(self):
        self.build()
        original = self.output.read_bytes()
        path = self.source / "hosp/labevents.csv.gz"
        path.write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.build(replace=True)
        self.assertEqual(self.output.read_bytes(), original)
        self.manifest = fixture(self.source)
        with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
            stream.write("wrong,header\\n1,2\\n")
        self.manifest["files"]["hosp/labevents.csv.gz"] = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "Missing required columns"):
            self.build(replace=True)
        self.assertEqual(self.output.read_bytes(), original)
        self.assertEqual(list(self.root.glob(".mimic-build-*")), [])

    def test_existing_destination_requires_explicit_replace(self):
        self.build()
        original = self.output.read_bytes()
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertEqual(self.output.read_bytes(), original)
        self.build(replace=True)
        self.assertEqual(report_database(self.output)["patients"], 4)

    def test_fetch_verifies_download_and_cache(self):
        relative = "hosp/patients.csv.gz"
        data = (self.source / relative).read_bytes()
        manifest = {**self.manifest, "files": {relative: self.manifest["files"][relative]}}
        cache = self.root / "cache"
        with patch("tools.mimic_iv.importer.urlopen", return_value=io.BytesIO(data)) as request:
            fetch_demo(cache, manifest)
            fetch_demo(cache, manifest)
            self.assertEqual(request.call_count, 1)
        (cache / relative).write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            fetch_demo(cache, manifest)
        (cache / relative).unlink()
        with patch("tools.mimic_iv.importer.urlopen", return_value=io.BytesIO(b"bad")):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                fetch_demo(cache, manifest)
        self.assertFalse((cache / relative).exists())
        self.assertEqual(list(cache.rglob(".download-*")), [])

    def test_manifest_matches_supported_schema(self):
        manifest = load_manifest()
        self.assertEqual(set(manifest["files"]), set(SPECS))
        for digest in manifest["files"].values():
            self.assertRegex(digest, r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
