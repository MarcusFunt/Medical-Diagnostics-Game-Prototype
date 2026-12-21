"""Numerical comparison semantics for the recorded Pulse consistency report."""
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[2] / "tools/pulse/compare-physiology.py"
spec = importlib.util.spec_from_file_location("compare_physiology", path)
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)


class ComparisonTests(unittest.TestCase):
    def result(self, name, values):
        return {"condition": name, "samples": [
            {"time_ms": t, "measurements": {"hr": {"unit": "beats/min", "value": v},
                                           "gas": {"unit": "mmHg", "value": None}}}
            for t, v in zip((0, 5000, 15000), values)]}

    def test_separation_overlap_and_missing_are_distinct(self):
        a = self.result("a", [70, 70, 70])
        b = self.result("b", [70.01, 70.05, 71])
        result = comparison.compare([a, b])[0]
        self.assertEqual(result["distinguishing"], [{"measurement": "hr", "first_separating_ms": 15000}])
        self.assertEqual(result["incomplete"], ["gas"])
        self.assertEqual(comparison.compare([a, self.result("c", [70.01, 70.01, 70.01])])[0]["overlap"], ["hr"])

    def test_mismatched_clocks_or_units_fail(self):
        a, b = self.result("a", [70, 70, 70]), self.result("b", [70, 70, 70])
        b["samples"][1]["time_ms"] = 5100
        with self.assertRaises(ValueError):
            comparison.compare([a, b])
        b["samples"][1]["time_ms"] = 5000
        b["samples"][1]["measurements"]["hr"]["unit"] = "1"
        with self.assertRaises(ValueError):
            comparison.compare([a, b])

    def test_native_sample_peak_timing_is_quantized_and_paired(self):
        rows = [[75., 0., 75., 0.] for _ in range(100)]
        for i in (5, 45, 85):
            rows[i][1] = .7
            rows[i + 5][0] = 120.
        result = comparison.cardio_timing(rows)
        self.assertEqual(result["ecg_peak_offsets_ms"], [100, 900, 1700])
        self.assertEqual(result["pressure_peak_offsets_ms"], [200, 1000, 1800])
        self.assertEqual(result["estimated_ecg_rate_per_min"], 75)
        self.assertTrue(all(p["pressure_peak_delay_ms"] == 100 for p in result["matched_peaks"]))
        with self.assertRaises(ValueError):
            comparison.cardio_timing([[float("nan"), 0, 70, 0]] * 3)

    def test_recorded_report_matches_comparison_and_pins(self):
        import hashlib
        import json
        import math
        from pulse_conditions import canonical, catalog, ROOT
        path = Path(__file__).resolve().parents[2] / "research/platform-components/2026-12-21-pulse-consistency-v1.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(report["engine_pin"], comparison.PIN)
        lock = json.loads((ROOT / "states/state-lock-v1.json").read_text(encoding="utf-8"))
        self.assertEqual(report["condition_lock_sha256"], hashlib.sha256(canonical(lock)).hexdigest())
        self.assertEqual([r["condition"] for r in report["results"]], ["baseline"] + [x["id"] for x in catalog()])
        self.assertEqual(report["times_ms"], list(comparison.TIMES))
        self.assertEqual(report["pairs"], comparison.compare(report["results"]))
        for result in report["results"]:
            self.assertEqual([s["time_ms"] for s in result["samples"]], list(comparison.TIMES))
            for sample in result["samples"]:
                m = sample["measurements"]
                self.assertGreaterEqual(m["sbp"]["value"], m["dbp"]["value"])
                self.assertTrue(all(v["value"] is None or math.isfinite(v["value"]) for v in m.values()))
            timing = result["cardio_timing_30s_to_34s"]
            self.assertIsNotNone(timing)
            self.assertTrue(timing["matched_peaks"])
            self.assertLess(abs(timing["estimated_ecg_rate_per_min"] - timing["median_native_rate_per_min"]), 7)
