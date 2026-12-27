"""Opt-in, isolated Pulse comparison for the v22 whole-body model.

The bridge maps selected effects, never diagnoses, to native conditions. Pulse
outputs are a separate stabilized snapshot and do not overwrite game truth.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from pulse_adapter import NativePulseRuntime, PIN
import quantitative_body_v22 as body

VERSION = "pulse-whole-body-bridge/1"
MODEL = "adult-whole-body-v22"
ANEMIA_CAUSES = frozenset(("iron_deficiency", "chronic_inflammation", "cobalamin_deficiency",
                           "folate_deficiency", "marrow_suppression"))
PNEUMONIA = "pneumonic_consolidation"
SYSTOLIC = "systolic_dysfunction"
SUPPORTED = ANEMIA_CAUSES | {PNEUMONIA, SYSTOLIC}

# Native units, conversion to the v22 unit, and guard bounds.
SIGNALS = (
    ("heart_rate", "physiology", "HeartRate", None, "frequency", 1, "1/min", 0, 1000),
    ("systolic_pressure", "physiology", "SystolicArterialPressure", None, "pressure", 1, "mmHg", 0, 800),
    ("diastolic_pressure", "physiology", "DiastolicArterialPressure", None, "pressure", 1, "mmHg", 0, 800),
    ("respiratory_rate", "physiology", "RespirationRate", None, "frequency", 1, "1/min", 0, 200),
    ("cardiac_output", "physiology", "CardiacOutput", None, "flow", 1, "L/min", 0, 30),
    ("arterial_po2", "physiology", "ArterialOxygenPressure", None, "pressure", 1, "mmHg", 0, 800),
    ("arterial_saturation", "physiology", "OxygenSaturation", None, None, 100, "%", 0, 100),
    ("arterial_ph", "physiology", "BloodPH", None, None, 1, "1", 0, 14),
    ("haemoglobin", "substance", "BloodConcentration", "Hemoglobin", "mass", .01, "g/L", 0, 250),
    ("creatinine", "substance", "BloodConcentration", "Creatinine", "mass", 88.4, "umol/L", 0, 10000),
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def baseline_adjustments(patient):
    # Pulse accepts at most 120 mmHg as a healthy systolic baseline.
    # This is recorded explicitly; the original game baseline is retained.
    value = patient["baseline_systolic"]
    return ({"systolic_pressure": {"from": value, "to": 120, "reason": "Pulse baseline limit"}}
            if value > 120 else {})


def make_plan(mechanisms, baselines, durations, sex, *, allow_partial=False, source=None):
    if sex not in ("female", "male") or type(allow_partial) is not bool:
        raise ValueError("invalid bridge constitution")
    values = body.evaluate(mechanisms, baselines, durations).values
    if values["male"] != (1 if sex == "male" else 0):
        raise ValueError("sex and model baseline disagree")
    unmapped = sorted(set(mechanisms) - SUPPORTED)
    partial = [SYSTOLIC] if SYSTOLIC in mechanisms else []
    if unmapped and not allow_partial:
        raise ValueError("unmapped mechanisms: " + ", ".join(unmapped))
    if partial and not allow_partial:
        raise ValueError("partially mapped mechanisms: " + ", ".join(partial))
    if not (18 <= values["age_years"] <= 80 and 120 <= values["height_cm"] <= 220
            and 35 <= values["weight_kg"] <= 180):
        raise ValueError("constitution outside bridge bounds")
    reduction = max(0, 1 - values["haemoglobin"] / values["baseline_haemoglobin"])
    if reduction > .4:
        raise ValueError("anemia reduction outside provisional bridge bounds")
    # Native anemia represents the aggregate Hb deficit, not its cause.
    conditions = {}
    if set(mechanisms) & ANEMIA_CAUSES and reduction > 0:
        conditions["anemia_reduction"] = reduction
    if PNEUMONIA in mechanisms:
        conditions["pneumonia_severity"] = mechanisms[PNEUMONIA]
    if SYSTOLIC in mechanisms:
        conditions["chronic_ventricular_systolic_dysfunction"] = True
    target = {key: values[key] for key, *_ in SIGNALS}
    patient = {"sex": sex, **{key: values[key] for key in
        ("age_years", "height_cm", "weight_kg", "baseline_heart_rate", "baseline_systolic",
         "baseline_diastolic", "baseline_respiratory_rate", "baseline_haemoglobin")}}
    payload = {"schema": VERSION, "model": MODEL, "engine_pin": PIN, "patient": patient,
               "conditions": conditions, "unmapped_mechanisms": unmapped,
               "mechanisms": dict(mechanisms), "durations_h": dict(durations), "target": target,
               "allow_partial": allow_partial, "partial_mechanisms": partial,
               "source": source or {"kind": "mechanism-input"},
               "baseline_adjustments": baseline_adjustments(patient)}
    return {**payload, "sha256": fingerprint(payload)}


def plan_for_case(model, time_ms=0, *, allow_partial=False):
    """Translate a pinned game case at its observation time to a native snapshot."""
    import whole_body_cases as whole
    import body_spec_v18 as spec
    if (model.get("version") != whole.VERSION_V5 or type(time_ms) is not int
            or not 0 <= time_ms <= 2**31 - 1
            or model != whole.profile(model["seed"], whole.VERSION_V5)):
        raise ValueError("invalid v22 case or time")
    patient = whole.patient_spec(model)
    mechanisms = spec.mechanisms_for(patient)
    durations = {k: min(spec.MAX_HOURS, patient.disease.duration_of(k) + time_ms / 3600000)
                 for k in mechanisms}
    return make_plan(mechanisms, spec.baselines_for(patient), durations, patient.constitution.sex,
                     allow_partial=allow_partial,
                     source={"kind": "whole-body-case", "case_sha256": fingerprint(model), "time_ms": time_ms})


def validate_plan(plan):
    if not isinstance(plan, dict) or set(plan) != {"schema", "model", "engine_pin", "patient", "conditions",
            "unmapped_mechanisms", "mechanisms", "durations_h", "target", "allow_partial", "source",
            "baseline_adjustments", "partial_mechanisms", "sha256"}:
        raise ValueError("invalid bridge plan")
    payload = {k: v for k, v in plan.items() if k != "sha256"}
    if (plan["schema"] != VERSION or plan["model"] != MODEL or plan["engine_pin"] != PIN
            or fingerprint(payload) != plan["sha256"] or set(plan["target"]) != {s[0] for s in SIGNALS}):
        raise ValueError("invalid bridge identity")
    p = plan["patient"]
    expected = {"sex", "age_years", "height_cm", "weight_kg", "baseline_heart_rate",
                "baseline_systolic", "baseline_diastolic", "baseline_respiratory_rate", "baseline_haemoglobin"}
    if (set(p) != expected or p["sex"] not in ("female", "male")
            or any(type(p[k]) not in (int, float) or not math.isfinite(p[k]) for k in expected - {"sex"})
            or not 18 <= p["age_years"] <= 80 or not 120 <= p["height_cm"] <= 220
            or not 35 <= p["weight_kg"] <= 180 or not 35 <= p["baseline_heart_rate"] <= 150
            or not 65 <= p["baseline_systolic"] <= 200 or not 35 <= p["baseline_diastolic"] <= 120
            or not 6 <= p["baseline_respiratory_rate"] <= 40 or not 105 <= p["baseline_haemoglobin"] <= 178):
        raise ValueError("invalid native patient")
    if plan["baseline_adjustments"] != baseline_adjustments(p):
        raise ValueError("invalid native baseline adjustments")
    source = plan["source"]
    if (not isinstance(source, dict) or not (
            source == {"kind": "mechanism-input"} or
            (set(source) == {"kind", "case_sha256", "time_ms"} and source["kind"] == "whole-body-case"
             and isinstance(source["case_sha256"], str) and len(source["case_sha256"]) == 64
             and all(c in "0123456789abcdef" for c in source["case_sha256"])
             and type(source["time_ms"]) is int and 0 <= source["time_ms"] <= 2**31 - 1))):
        raise ValueError("invalid bridge source")
    m, d = plan["mechanisms"], plan["durations_h"]
    if (not isinstance(m, dict) or not isinstance(d, dict) or set(m) != set(d)
            or any(type(v) not in (int, float) or not math.isfinite(v) or not 0 < v <= 1 for v in m.values())
            or any(type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 87600 for v in d.values())
            or type(plan["allow_partial"]) is not bool
            or plan["unmapped_mechanisms"] != sorted(set(m) - SUPPORTED)
            or plan["partial_mechanisms"] != ([SYSTOLIC] if SYSTOLIC in m else [])
            or ((plan["unmapped_mechanisms"] or plan["partial_mechanisms"]) and not plan["allow_partial"])):
        raise ValueError("invalid bridge mechanisms")
    c = plan["conditions"]
    if (not isinstance(c, dict) or set(c) - {"anemia_reduction", "pneumonia_severity",
            "chronic_ventricular_systolic_dysfunction"}
            or ("chronic_ventricular_systolic_dysfunction" in c
                and c["chronic_ventricular_systolic_dysfunction"] is not True)
            or any(type(v) not in (int, float) or not math.isfinite(v) or not 0 < v <=
                   (.4 if k == "anemia_reduction" else 1) for k, v in c.items()
                   if k != "chronic_ventricular_systolic_dysfunction")):
        raise ValueError("invalid native conditions")
    for key, _, _, _, _, _, _, low, high in SIGNALS:
        x = plan["target"][key]
        if type(x) not in (int, float) or not math.isfinite(x) or not low <= x <= high:
            raise ValueError("invalid target: " + key)
    reduction = max(0, 1 - plan["target"]["haemoglobin"] / p["baseline_haemoglobin"])
    expected_conditions = {}
    if set(m) & ANEMIA_CAUSES and reduction > 0:
        expected_conditions["anemia_reduction"] = reduction
    if PNEUMONIA in m:
        expected_conditions["pneumonia_severity"] = m[PNEUMONIA]
    if SYSTOLIC in m:
        expected_conditions["chronic_ventricular_systolic_dysfunction"] = True
    if c != expected_conditions:
        raise ValueError("native conditions disagree with source")


def decode_signals(row):
    if len(row) != len(SIGNALS) + 1 or not math.isfinite(row[0]) or abs(row[0]) > 1e-6:
        raise ValueError("invalid native clock")
    out = {}
    for raw, (key, _, _, _, _, factor, unit, low, high) in zip(row[1:], SIGNALS):
        value = raw * factor
        out[key] = ({"status": "available", "value": value, "unit": unit}
                    if math.isfinite(value) and low <= value <= high else
                    {"status": "unavailable", "value": None, "unit": unit})
    return out


def native_snapshot(plan, install):
    """Run only in a dedicated process because Pulse changes cwd and native state."""
    validate_plan(plan)
    runtime = NativePulseRuntime(install)
    if not runtime.verify_available():
        raise ValueError("pinned Pulse installation unavailable")
    runtime._setup()
    from pulse.cdm.patient import SEPatientConfiguration
    from pulse.cdm.engine import SEDataRequest as R, SEDataRequestManager as M
    from pulse.cdm.scalars import FrequencyUnit, PressureUnit, VolumePerTimeUnit, MassPerVolumeUnit
    from pulse.cdm.physiology import eLungCompartment
    units = {"frequency": FrequencyUnit.Per_min, "pressure": PressureUnit.mmHg,
             "flow": VolumePerTimeUnit.L_Per_min, "mass": MassPerVolumeUnit.mg_Per_dL, None: None}
    requests = [R.create_physiology_request(name, unit=units[unit]) if kind == "physiology"
                else R.create_substance_request(substance, name, unit=units[unit])
                for _, kind, name, substance, unit, *_ in SIGNALS]
    p = plan["patient"]
    patient = {"Name": "V22Fictional", "Sex": p["sex"].capitalize(),
        "Age": {"ScalarTime": {"Value": p["age_years"], "Unit": "yr"}},
        "Weight": {"ScalarMass": {"Value": p["weight_kg"], "Unit": "kg"}},
        "Height": {"ScalarLength": {"Value": p["height_cm"], "Unit": "cm"}},
        "HeartRateBaseline": {"ScalarFrequency": {"Value": p["baseline_heart_rate"], "Unit": "1/min"}},
        "RespirationRateBaseline": {"ScalarFrequency": {"Value": p["baseline_respiratory_rate"], "Unit": "1/min"}},
        "SystolicArterialPressureBaseline": {"ScalarPressure": {"Value": min(120, p["baseline_systolic"]), "Unit": "mmHg"}},
        "DiastolicArterialPressureBaseline": {"ScalarPressure": {"Value": p["baseline_diastolic"], "Unit": "mmHg"}}}
    with tempfile.TemporaryDirectory(prefix="pulse-v22-", ignore_cleanup_errors=True) as td:
        path = Path(td) / "patient.json"
        path.write_text(canonical(patient), encoding="utf-8")
        config = SEPatientConfiguration()
        config.set_patient_file(str(path))
        conditions = config.get_conditions()
        c = plan["conditions"]
        if "anemia_reduction" in c:
            conditions.get_chronic_anemia().get_reduction_factor().set_value(c["anemia_reduction"])
        if "pneumonia_severity" in c:
            pneumonia = conditions.get_pneumonia()
            for side in (eLungCompartment.LeftLung, eLungCompartment.RightLung):
                pneumonia.get_severity(side).set_value(c["pneumonia_severity"])
        if c.get("chronic_ventricular_systolic_dysfunction"):
            conditions.get_chronic_ventricular_systolic_dysfunction()
        engine = runtime.engine_cls()
        engine.log_to_console(False)
        engine.set_log_filename(str(Path(td) / "native.log"))
        if not engine.initialize_engine(config, M(requests)):
            log = Path(td) / "native.log"
            detail = log.read_text(encoding="utf-8", errors="replace")[-3500:] if log.exists() else ""
            raise ValueError("Pulse stabilization failed: " + detail)
        native = decode_signals(list(map(float, engine.pull_data())))
        del engine
    return {"schema": VERSION, "plan_sha256": plan["sha256"], "engine_pin": PIN,
            "source": "native-stabilized-snapshot", "unmapped_mechanisms": plan["unmapped_mechanisms"],
            "partial_mechanisms": plan["partial_mechanisms"],
            "native": native, "comparison": {k: {"model": plan["target"][k],
                "native_minus_model": (v["value"] - plan["target"][k]) if v["status"] == "available" else None,
                "unit": v["unit"]} for k, v in native.items()}}


def run_isolated(plan, install, timeout=360):
    validate_plan(plan)
    result = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--worker",
                             "--install", str(Path(install).resolve())], input=canonical(plan),
                            capture_output=True, text=True, timeout=timeout, check=False,
                            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    for line in reversed(result.stdout.splitlines()):
        if line.startswith("__PULSE_V22__"):
            result = json.loads(line[len("__PULSE_V22__"):])
            if result.get("plan_sha256") != plan["sha256"] or result.get("engine_pin") != PIN:
                raise ValueError("native result identity mismatch")
            return result
    raise RuntimeError("native Pulse worker failed, exit " + str(result.returncode)
                       + "\n" + result.stderr[-3000:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--case-seed", type=int, default=0)
    parser.add_argument("--time-ms", type=int, default=0)
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    if args.worker:
        print("__PULSE_V22__" + canonical(native_snapshot(json.load(sys.stdin), args.install)), flush=True)
        return
    import whole_body_cases as whole
    plan = plan_for_case(whole.profile(args.case_seed, whole.VERSION_V5), args.time_ms,
                         allow_partial=args.allow_partial)
    print(json.dumps({"plan": plan, "result": run_isolated(plan, args.install)}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
