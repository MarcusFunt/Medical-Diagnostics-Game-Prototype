"""Reproduce bounded cohort-level comparisons. Requires scipy for fitting only.

Published aggregate values are not patient records. No fitted donor parameter
is transferred to disease or to the game. Scales are objective weights, not
measurement errors. The independent cohort is held out from fitting.
"""
import argparse
import json
import math
from pathlib import Path

from renal_adaptation_v21 import FiltrationAdaptation
import timed_body_v21 as body

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/platform/ADULT-CLINICAL-CALIBRATION-2026-12-27.json"
SOURCES = {
    "donor_fit": {
        "url": "https://doi.org/10.1186/s12882-026-05509-5",
        "pmcid": "PMC13769189", "license": "CC BY 4.0",
        "n": 13, "note": "Table 1, 2, 3, 4 cohort means. Twelve completed all visits.",
    },
    "donor_holdout": {
        "url": "https://doi.org/10.4111/kju.2010.51.4.245",
        "pmcid": "PMC2858855", "license": "CC BY-NC 3.0",
        "note": "Published donor group means at month 3. Numeric facts only.",
    },
    "iron_reference": {
        "url": "https://doi.org/10.1155/anem/8866390",
        "pmcid": "PMC12634183", "license": "CC BY 4.0",
        "note": "Cacoub et al. baseline means, N=95, Table 1.",
    },
}

# Cohort means. GFR is absolute mL/min after donation; pre-donation indexed
# mean is converted using the cohort mean BSA, an approximation.
GFR0 = 91 * 1.86 / 1.73
F0 = 51 / GFR0
C0 = 77.0
VOLUME = 74 * (0.50 + 0.06 * (5 / 13) - 0.0012 * (58 - 40))
CL0 = GFR0 * 0.06
CREAT = [(24, 118), (48, 122), (72, 117), (96, 116),
         (90 * 24, 113), (365 * 24, 111)]
GFR = [(90 * 24, 64), (365 * 24, 68)]
HOLDOUT = [(0.81, 1.13), (0.86, 1.18)]


def fraction(hours, params):
    final, fast_share, fast_tau, slow_tau = map(float, params)
    return FiltrationAdaptation(F0, final, fast_share, fast_tau, slow_tau).fraction(hours)


def donor_predictions(params, step_h=3):
    """Integrate creatinine amount with constant volume and production."""
    final, fast_share, fast_tau, slow_tau = map(float, params)
    model = FiltrationAdaptation(F0, final, fast_share, fast_tau, slow_tau)
    result = model.concentrations([t for t, _ in CREAT], C0, C0 * CL0, CL0, VOLUME, step_h)
    return result, [GFR0 * model.fraction(t) for t, _ in GFR]


def fit_donor():
    from scipy.optimize import least_squares
    def residual(p):
        cr, gf = donor_predictions(p)
        return ([(x - y) / 10 for x, (_, y) in zip(cr, CREAT)]
                + [(x - y) / 5 for x, (_, y) in zip(gf, GFR)])
    result = least_squares(residual, [.72, .6, 8, 1500],
                           bounds=([F0 + .001, 0, .25, 120],
                                   [1, 1, 120, 87600]), max_nfev=1000)
    p = result.x.tolist()
    cr, gf = donor_predictions(p)
    # Independent group means, compare ratios to reduce baseline mismatch.
    # At 90 days the concentration has nearly equilibrated, but integrate
    # the ratio using the same fitted trajectory rather than assuming it.
    ratio = cr[4] / C0
    return {
        "parameters": dict(zip(("final_fraction", "fast_share", "fast_tau_h", "slow_tau_h"), p)),
        "optimizer_success": bool(result.success), "weighted_sse": float(2 * result.cost),
        "creatinine": [{"hours": t, "observed": y, "predicted": x, "error": x-y}
                       for (t, y), x in zip(CREAT, cr)],
        "gfr": [{"hours": t, "observed": y, "predicted": x, "error": x-y}
                for (t, y), x in zip(GFR, gf)],
        "holdout_month3_ratios": [{"baseline": b, "observed_ratio": y/b,
                                  "predicted_ratio": ratio, "error": ratio-y/b}
                                 for b, y in HOLDOUT],
        "identifiability": "Four parameters, eight correlated aggregate targets; bounds and assumed volume influence estimates.",
    }


def fit_iron():
    from scipy.optimize import least_squares
    targets = {"haemoglobin": (91.3, 15), "ferritin": (17.85, 10),
               "serum_iron": (29.88 / 5.5845, 3), "mcv": (70.65, 8),
               "transferrin_saturation": (8.17, 5)}
    def prediction(p, exponent=None):
        severity, reserve = p[:2]
        v = dict(body.evaluate({"iron_deficiency": float(severity)},
                             {"baseline_haemoglobin": 135, "baseline_ferritin": 75,
                              "iron_absorption_reserve": float(reserve)},
                             {"iron_deficiency": 8760}).values)
        if exponent is not None:
            v["ferritin"] = max(2, 75 * (0.02 + 0.98 * v["iron_stores"] ** float(exponent)))
        return v
    def residual(p):
        v = prediction(p, p[2])
        return [(v[k]-y)/scale for k, (y, scale) in targets.items()]
    result = least_squares(residual, [.85, 1, 1], bounds=([.001, .3, .1], [.999, 1.6, 4]))
    v = prediction(result.x)
    return {"severity": float(result.x[0]), "iron_absorption_reserve": float(result.x[1]),
            "fitted_ferritin_exponent": float(result.x[2]),
            "deployed_ferritin_exponent": body.FERRITIN_STORE_EXPONENT,
            "optimizer_success": bool(result.success), "weighted_sse": float(2 * result.cost),
            "targets": {k: {"observed": y, "predicted": v[k], "error": v[k]-y}
                        for k, (y, _) in targets.items()},
            "note": "Cross-sectional fit to group means with assumed healthy baseline. The fitted exponent is rounded in v21. No treatment response modeled."}


def equivalent(a, b):
    if type(a) is float and type(b) in (float, int):
        return math.isclose(a, b, rel_tol=1e-3, abs_tol=1e-4)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(equivalent(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(equivalent(x, y) for x, y in zip(a, b))
    return a == b


def report():
    return {"schema": "adult-clinical-calibration/1", "sources": SOURCES,
            "assumptions": {"gfr0_ml_min": GFR0, "initial_fraction": F0,
                            "volume_l": VOLUME, "clearance_l_h": CL0,
                            "baseline_creatinine_umol_l": C0,
                            "times": "Postoperative day treated as 24-hour increments; month as 30 days.",
                            "limitations": "Donor adaptation is not AKI. Creatinine clearance approximated by measured GFR. Aggregate data and no individual matching."},
            "donor": fit_donor(), "iron": fit_iron()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = json.dumps(report(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.write:
        OUT.write_text(data, encoding="utf-8")
    elif args.check:
        # Numerical optimizers can differ slightly across SciPy versions.
        if not OUT.exists() or not equivalent(json.loads(OUT.read_text(encoding="utf-8")), json.loads(data)):
            raise SystemExit("Calibration output differs. Check SciPy version before regenerating.")
    else:
        print(data, end="")


if __name__ == "__main__":
    main()
