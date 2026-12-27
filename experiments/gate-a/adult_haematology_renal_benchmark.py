"""Reproducible fictional haematology/renal probes. No clinical calibration."""
from pathlib import Path
import argparse
import json
import math
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/gate-a")]
import timed_iron_v20 as graph

OUTPUT = ROOT / "docs/platform/ADULT-HAEMATOLOGY-RENAL-BENCHMARK-2026-12-27.json"
SCENARIOS = {
    "healthy": (),
    "iron_deficiency": ("iron_deficiency",),
    "inflammation": ("chronic_inflammation",),
    "iron_and_inflammation": ("iron_deficiency", "chronic_inflammation"),
    "chronic_kidney": ("chronic_nephropathy",),
    "haemolysis": ("haemolysis",),
    "acute_hypoperfusion": ("renal_hypoperfusion",),
    "kidney_and_iron": ("chronic_nephropathy", "iron_deficiency"),
}
OUTPUTS = {
    "haemoglobin": "g/L", "red_cells": "10^12/L", "haematocrit": "%",
    "mcv": "fL", "mch": "pg", "mchc": "g/L", "reticulocyte_fraction": "%",
    "ferritin": "ug/L", "serum_iron": "umol/L", "transferrin": "g/L",
    "transferrin_saturation": "%", "creatinine": "umol/L",
    "effective_clearance": "L/h", "erythropoietin_drive": "1",
    "marrow_output": "1", "red_cell_mass_ratio": "1", "dilution_factor": "1",
}
BASELINES = {
    "standard": {"age_years": 45, "male": 0, "weight_kg": 68, "height_cm": 165,
                 "baseline_haemoglobin": 135, "baseline_ferritin": 75},
    "alternate": {"age_years": 72, "male": 1, "weight_kg": 82, "height_cm": 178,
                  "baseline_haemoglobin": 151, "baseline_ferritin": 110,
                  "baseline_clearance": 5.2, "baseline_creatinine": 90},
}


def evaluate(scenario, severity, duration, offset, baseline):
    mechanisms = {name: severity for name in SCENARIOS[scenario]}
    hours = duration + offset
    clocks = {"marrow_hours": hours, "haemolysis_hours": hours, "acute_hours": hours}
    points = {**BASELINES[baseline], **clocks}
    if set(mechanisms).issubset(graph.ALLOWED):
        return graph.evaluate(mechanisms, points, {name: hours for name in mechanisms}).values
    return graph.evaluate_general(mechanisms, points).values


def _check(values, hours):
    v = values
    # Compare against an independently written solution of the same assumed
    # constant-volume equation. This checks implementation, not clinical fit.
    c0 = v["steady_creatinine"]
    clearance = v["effective_clearance"]
    volume = v["total_body_water"]
    production = c0 * v["chronic_clearance"] * (1 - .25 * v["undernutrition_drive"])
    expected = production / clearance + (c0 - production / clearance) * math.exp(
        -clearance * hours / volume)
    expected = min(1600, max(30, expected))
    return {
        "creatinine_mass_balance": math.isclose(v["creatinine"], expected, rel_tol=1e-10, abs_tol=1e-9),
        "cbc_hct": math.isclose(v["haematocrit"], v["red_cells"] * v["mcv"] / 10, abs_tol=1e-8),
        "cbc_mch": math.isclose(v["mch"], v["haemoglobin"] / v["red_cells"], abs_tol=1e-8),
        "cbc_mchc": math.isclose(v["haemoglobin"], v["haematocrit"] * v["mchc"] / 100, abs_tol=1e-8),
        "finite": all(math.isfinite(v[key]) for key in OUTPUTS),
    }


def _directions():
    control = evaluate("healthy", .85, 2160, 0, "standard")
    iron = evaluate("iron_deficiency", .85, 2160, 0, "standard")
    infl = evaluate("inflammation", .85, 2160, 0, "standard")
    kidney = evaluate("chronic_kidney", .85, 2160, 0, "standard")
    # The paper reports reticulocyte numbers. Compare an absolute count proxy
    # rather than treating a percentage as an absolute count.
    control = {**control, "absolute_reticulocytes": control["red_cells"] * control["reticulocyte_fraction"] * 10}
    iron = {**iron, "absolute_reticulocytes": iron["red_cells"] * iron["reticulocyte_fraction"] * 10}
    infl = {**infl, "absolute_reticulocytes": infl["red_cells"] * infl["reticulocyte_fraction"] * 10}
    comparisons = []
    def add(source, scenario, state, field, direction, note=""):
        delta = state[field] - control[field]
        matched = delta < 0 if direction == "lower" else delta > 0
        comparisons.append({"source": source, "scenario": scenario, "field": field,
                            "source_direction": direction, "model_delta": round(delta, 6),
                            "direction_matches": matched, "note": note})
    for field in ("haemoglobin", "ferritin", "serum_iron", "transferrin_saturation"):
        add("Schirm–Scholz 2020", "iron_deficiency", iron, field, "lower")
    add("Schirm–Scholz 2020", "iron_deficiency", iron, "transferrin", "higher")
    for field in ("haemoglobin", "serum_iron", "transferrin_saturation", "ferritin"):
        add("Schirm–Scholz 2020", "inflammation", infl, field, "lower",
            "The paper's reported simulated ferritin direction differs from this graph's acute-phase proxy."
            if field == "ferritin" else "")
    for scenario, state in (("iron_deficiency", iron), ("inflammation", infl)):
        add("Schirm–Scholz 2020", scenario, state, "absolute_reticulocytes", "higher",
            "Count proxy in 10^9/L from red-cell count and reticulocyte fraction.")
    add("Roy et al. 2023", "chronic_kidney", kidney, "erythropoietin_drive", "lower",
        "Drive is a dimensionless proxy, not measured EPO.")
    add("Roy et al. 2023", "chronic_kidney", kidney, "haemoglobin", "lower",
        "Roy assumes iron sufficiency and also models shortened red-cell lifespan.")
    return comparisons


def build():
    records = []
    totals = {}
    for scenario in SCENARIOS:
        for severity in (.25, .55, .85):
            for duration in (24, 2160):
                for baseline in BASELINES:
                    for offset in (0, 6, 24):
                        values = evaluate(scenario, severity, duration, offset, baseline)
                        checks = _check(values, duration + offset)
                        for name, passed in checks.items():
                            counter = totals.setdefault(name, {"passed": 0, "failed": 0})
                            counter["passed" if passed else "failed"] += 1
                        records.append({"scenario": scenario, "severity": severity, "duration_h": duration,
                            "offset_h": offset, "baseline": baseline, "checks": checks,
                            "values": {key: round(values[key], 6) for key in OUTPUTS}})
    return {"schema": "adult-haematology-renal-benchmark/1",
            "scope": "Synthetic directional and structural checks. No independent clinical calibration.",
            "units": OUTPUTS, "sources": {
                "Schirm–Scholz 2020": "https://pmc.ncbi.nlm.nih.gov/articles/PMC7248076/",
                "Roy et al. 2023": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10731587/",
                "Chen et al. 2022": "https://pmc.ncbi.nlm.nih.gov/articles/PMC9649480/",
                "Chen 2013": "https://pubmed.ncbi.nlm.nih.gov/23704286/"},
            "checks": totals, "source_directions": _directions(), "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = build()
    text = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if args.write:
        OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    elif OUTPUT.read_text(encoding="utf-8") != text:
        parser.exit(1, "Benchmark differs. Regenerate after reviewing changes.\n")
    print(json.dumps(result["checks"], sort_keys=True))
    if any(v["failed"] for v in result["checks"].values()):
        parser.exit(1, "Structural checks failed.\n")


if __name__ == "__main__":
    main()
