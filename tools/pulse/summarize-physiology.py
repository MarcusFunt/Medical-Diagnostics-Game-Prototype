"""Summarize a pulse-consistency/1 report without interpreting clinical data."""
import argparse
import json
from pathlib import Path


def summarize(report):
    if report["schema"] != "pulse-consistency/1":
        raise ValueError("unsupported report")
    results = report["results"]
    conditions = [r["condition"] for r in results if r["condition"] != "baseline"]
    if len(conditions) != 8:
        raise ValueError("expected eight conditions")
    pairs = [p for p in report["pairs"] if p["left"] in conditions and p["right"] in conditions]
    if len(pairs) != 28:
        raise ValueError("expected 28 condition pairs")
    names = sorted(results[0]["samples"][0]["measurements"])
    lines = ["# Pulse physiological consistency comparison", "",
             "This is an engineering comparison of the eight pinned condition states and the StandardMale baseline.",
             "It does not establish clinical accuracy or diagnostic separability.", "",
             "## Method", "",
             "All states were advanced on the same 20 ms native step grid. Measurements were sampled at " +
             ", ".join(str(t / 1000).rstrip("0").rstrip(".") + " s" for t in report["times_ms"]) + ".",
             "A pair separates for a measurement if any matching time exceeds the greater of its absolute tolerance and " +
             str(report["relative_tolerance"]) + " times the larger magnitude. These are engineering tolerances.",
             "Missing values are reported separately and may coexist with a separation or overlap on other times.",
             "The full values, units, thresholds and first separating times are in " +
             "[the machine-readable report](2026-12-21-pulse-consistency-v1.json).", "",
             "## Measurement coverage", "",
             "| Measurement | Unit | Separating pairs | Overlapping pairs | Pairs with missing data |",
             "|---|---|---:|---:|---:|"]
    for name in names:
        unit = results[0]["samples"][0]["measurements"][name]["unit"]
        sep = sum(any(x["measurement"] == name for x in p["distinguishing"]) for p in pairs)
        overlap = sum(name in p["overlap"] for p in pairs)
        missing = sum(name in p["incomplete"] for p in pairs)
        lines.append(f"| {name} | {unit} | {sep} | {overlap} | {missing} |")
    lines += ["", "## Condition pairs", "",
              "Each row lists measurements that separated at one or more sampled times. Remaining measured " +
              "values overlap within tolerance, subject to the missing-data counts above.", "",
              "| Pair | Distinguishing measurements | Overlap count | Missing count |",
              "|---|---|---:|---:|"]
    for p in pairs:
        names = ", ".join(x["measurement"] for x in p["distinguishing"]) or "None"
        lines.append(f"| {p['left']} / {p['right']} | {names} | {len(p['overlap'])} | {len(p['incomplete'])} |")
    lines += ["", "## Synchronized timing checks", "",
              "The table summarizes peaks from the 30–34 s native recording. Peak detection uses " +
              "55% of each signal range and a 200 ms minimum separation. Timing has 20 ms resolution.",
              "The counts and delays describe model output and have no clinical validation.", "",
              "| State | Native rate per min | Estimated ECG rate per min | ECG peaks | Pressure peaks | Matched delays (ms) |",
              "|---|---:|---:|---:|---:|---|"]
    for result in results:
        timing = result.get("cardio_timing_30s_to_34s")
        if timing is None:
            lines.append(f"| {result['condition']} | unavailable | unavailable | 0 | 0 | unavailable |")
            continue
        delays = ", ".join(str(p["pressure_peak_delay_ms"]) for p in timing["matched_peaks"]) or "None"
        lines.append(f"| {result['condition']} | {timing['median_native_rate_per_min']} | " +
                     f"{timing['estimated_ecg_rate_per_min']} | {len(timing['ecg_peak_offsets_ms'])} | " +
                     f"{len(timing['pressure_peak_offsets_ms'])} | {delays} |")
    lines += ["", "## Signal limits", "",
              "The synchronized 30–34 s summaries record native arterial pressure, model-generated lead III, " +
              "heart rate and the discrete Pulse rhythm code. The native sample interval is 20 ms. " +
              "No other ECG leads are inferred from this signal.",
              "The pinned Pulse ECG model starts its waveform from the cardiovascular cycle event and uses the native heart rate. " +
              "The PME monitor illustration remains synthetic and uses independent sinus timing. " +
              "The PTB-XL recordings are independent references with no validated simulated-patient mapping.", ""]
    lines += ["- " + item for item in report["unsupported"]]
    lines += ["", "## Reproduction", "",
              "```powershell",
              "& 'D:\\pulse-stage1-20261124\\venv-isolated\\Scripts\\python.exe' -B tools/pulse/compare-physiology.py `",
              "  --install 'D:\\pulse-stage1-20261124\\build-cv-fix\\install' --output 'pulse-consistency-rerun.json'",
              "```", "",
              "Use a new output path. Engine pin and condition-lock hashes are recorded in the JSON report."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    content = summarize(json.loads(args.report.read_text(encoding="utf-8")))
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        f.write(content)


if __name__ == "__main__":
    main()
