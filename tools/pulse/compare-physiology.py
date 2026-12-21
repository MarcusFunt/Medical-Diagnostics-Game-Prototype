"""Compare the eight pinned Pulse conditions on a common native time grid.

Runs each native state in a separate process. The output is an engineering
comparison, with explicit missing values and numerical separation thresholds.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/gate-a")]
from pulse_adapter import NativePulseRuntime, FIELDS, PIN, BINDING_SHA, STEP_MS
from pulse_conditions import catalog, canonical, ROOT as CONDITIONS_ROOT
from pulse_laboratory import PANELS, read_native
from pulse_cardio import read_trace, CHANNELS

TIMES = (0, 5000, 15000, 30000, 60000)
PANELS_TO_READ = tuple(PANELS)
# Numerical engineering thresholds only. These are not clinical cutoffs.
ABS_TOL = {"beats/min": .1, "breaths/min": .1, "mmHg": .1, "%": .1, "L/min": .01,
           "g/dL": .001, "mg/dL": .01, "mmol/L": .01, "1/uL": 1, "1": .001}
REL_TOL = .0001
UNSUPPORTED = [
    "Atrial fibrillation and other rhythms absent from the pinned Pulse rhythm enumeration",
    "Diagnostic 12-lead ECG, electrode placement and clinical ECG interpretation",
    "Ultrasound images and Doppler spectra from the native physiology model",
    "Unrequested laboratory measurements, disease combinations and clinical validation",
]


def cardio_timing(rows):
    """Describe native sampled peaks for timing checks, without clinical interpretation."""
    if len(rows) < 3 or any(len(row) != 4 or not all(math.isfinite(x) for x in row) for row in rows):
        raise ValueError("invalid synchronized samples")

    def peaks(column):
        values = [row[column] for row in rows]
        low, high = min(values), max(values)
        if high <= low:
            return []
        threshold = low + (high - low) * .55
        candidates = [i for i in range(1, len(values) - 1)
                      if values[i] >= threshold and values[i] > values[i - 1] and values[i] >= values[i + 1]]
        selected = []
        for i in candidates:
            if selected and (i - selected[-1]) * STEP_MS < 200:
                if values[i] > values[selected[-1]]:
                    selected[-1] = i
            else:
                selected.append(i)
        return [i * STEP_MS for i in selected]

    ecg, pressure = peaks(1), peaks(0)
    intervals = [b - a for a, b in zip(ecg, ecg[1:])]
    delays = []
    for i, t in enumerate(ecg):
        limit = min(t + 450, ecg[i + 1] if i + 1 < len(ecg) else len(rows) * STEP_MS)
        following = [p for p in pressure if t <= p < limit]
        if following:
            delays.append({"ecg_offset_ms": t, "pressure_peak_delay_ms": following[0] - t})
    return {"ecg_peak_offsets_ms": ecg, "pressure_peak_offsets_ms": pressure, "matched_peaks": delays,
            "estimated_ecg_rate_per_min": round(60000 / median(intervals), 2) if intervals else None,
            "median_native_rate_per_min": round(median(row[2] for row in rows), 3)}


def worker(install, condition):
    runtime = NativePulseRuntime(install)
    if not runtime.verify_available():
        raise RuntimeError("pinned Pulse runtime unavailable")
    session = runtime.open_condition(condition) if condition != "baseline" else runtime.open()
    samples = []
    for t in TIMES:
        session.advance(t)
        blob = session.snapshot()
        measurements = {name: {"unit": unit, "value": round(value, 6), "status": "available"}
                        for (name, _, _, unit), value in zip(FIELDS, session.values)}
        for panel in PANELS_TO_READ:
            for obs in read_native(runtime, blob, session.source_ms, session.values, panel):
                value = obs["value"]
                item = {"unit": obs["unit"], "value": round(value, 6) if value is not None else None,
                        "status": obs["status"]}
                previous = measurements.get(obs["code"])
                if previous is not None and previous != item:
                    raise RuntimeError("inconsistent duplicate measurement " + obs["code"])
                measurements[obs["code"]] = item
        samples.append({"time_ms": t, "measurements": measurements})
        if t == 30000:
            try:
                trace = read_trace(runtime, blob, t, session.values, t + 4000, None)
                cardio = {c["code"]: {"unit": c["unit"], "min": round(min(r[i] for r in trace), 6),
                                     "max": round(max(r[i] for r in trace), 6)}
                          for i, c in enumerate(CHANNELS)}
                timing = cardio_timing(trace)
            except Exception as exc:
                cardio = {"status": "unavailable", "reason": type(exc).__name__}
                timing = None
    return {"condition": condition, "samples": samples, "cardio_30s_to_34s": cardio, "cardio_timing_30s_to_34s": timing}


def compare(results):
    """Report separation at matching times, including missing and overlapping data."""
    pairs = []
    for i, left in enumerate(results):
        for right in results[i + 1:]:
            if (len(left["samples"]) != len(right["samples"]) or
                    any(set(a["measurements"]) != set(b["measurements"])
                        for a, b in zip(left["samples"], right["samples"]))):
                raise ValueError("unmatched measurement grids")
            separate, overlap, missing = [], [], []
            for name in sorted(left["samples"][0]["measurements"]):
                common = []
                for a, b in zip(left["samples"], right["samples"]):
                    if a["time_ms"] != b["time_ms"]:
                        raise ValueError("unmatched time grids")
                    x, y = a["measurements"][name], b["measurements"][name]
                    if x["unit"] != y["unit"]:
                        raise ValueError("unmatched measurement units")
                    if x["value"] is not None and y["value"] is not None:
                        common.append((a["time_ms"], x["value"], y["value"], x["unit"]))
                if len(common) != len(left["samples"]):
                    missing.append(name)
                crossings = [t for t, x, y, unit in common
                             if abs(x - y) > max(ABS_TOL[unit], REL_TOL * max(abs(x), abs(y)))]
                if crossings:
                    separate.append({"measurement": name, "first_separating_ms": crossings[0]})
                elif common:
                    overlap.append(name)
            pairs.append({"left": left["condition"], "right": right["condition"],
                          "distinguishing": separate, "overlap": overlap, "incomplete": missing})
    return pairs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.install, args.worker), allow_nan=False, separators=(",", ":")))
        return
    if not args.output or args.output.exists():
        parser.error("--output must name a new file")
    conditions = ["baseline"] + [item["id"] for item in catalog()]
    if len(conditions) != 9:
        raise SystemExit("Expected eight pinned condition states")
    results = []
    for condition in conditions:
        p = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--install",
                            str(args.install.resolve()), "--worker", condition],
                           cwd=ROOT, capture_output=True, text=True, timeout=240, check=True)
        results.append(json.loads(p.stdout.splitlines()[-1]))
    report = {"schema": "pulse-consistency/1", "engine_pin": PIN, "binding_sha256": BINDING_SHA,
              "condition_lock_sha256": hashlib.sha256(canonical(json.loads((CONDITIONS_ROOT / "states/state-lock-v1.json").read_text(encoding="utf-8")))).hexdigest(),
              "native_step_ms": STEP_MS, "times_ms": list(TIMES), "absolute_tolerance_by_unit": ABS_TOL,
              "relative_tolerance": REL_TOL, "unsupported": UNSUPPORTED,
              "results": results, "pairs": compare(results)}
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
