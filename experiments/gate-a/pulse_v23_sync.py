"""Opt-in, isolated clock-aligned Pulse comparison for v23 fictional cases.

Pulse and the game remain independent authorities. Checkpoints bind a native
state to one immutable case and encounter clock. No native value alters truth.
"""
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pulse_v22_bridge as bridge
from pulse_adapter import NativePulseRuntime, PIN, STEP_MS, MAX_BYTES
import timed_body_v21

SCHEMA = "pulse-whole-body-continuation/1"
MAX_ADVANCE_MS = 60_000
MAX_TIME_MS = 2**31 - 1
FIELDS = {"schema", "engine_pin", "case_sha256", "initial_plan_sha256", "allow_partial",
          "gate_time_ms", "source_time_ms", "remainder_ms", "row", "state_b64",
          "state_sha256", "sha256"}
# Pulse's pinned substance definitions give molar masses in g/mol.
# Convert native mg/dL to mmol/L with 10 / molar mass.
EXTRA_SIGNALS = (("lactate", "Lactate", 89.07, 100),
                 ("bicarbonate", "Bicarbonate", 61.02, 100))


def plan_for_case(model, allow_partial=False):
    import whole_body_cases as whole
    import body_spec_v18 as spec
    if (not isinstance(model, dict) or model.get("version") != whole.VERSION_V6
            or model != whole.profile(model["seed"], whole.VERSION_V6)):
        raise ValueError("invalid v23 case")
    patient = whole.patient_spec(model)
    mechanisms = spec.mechanisms_for(patient)
    if type(allow_partial) is not bool:
        raise ValueError("invalid mapping mode")
    unmapped = sorted(set(mechanisms) - bridge.SUPPORTED)
    partial = [bridge.SYSTOLIC] if bridge.SYSTOLIC in mechanisms else []
    if unmapped and not allow_partial:
        raise ValueError("unmapped mechanisms: " + ", ".join(unmapped))
    if partial and not allow_partial:
        raise ValueError("partially mapped mechanisms: " + ", ".join(partial))
    mapped = {k: v for k, v in mechanisms.items() if k in bridge.SUPPORTED}
    durations = {k: patient.disease.duration_of(k) for k in mapped}
    baselines = spec.baselines_for(patient)
    adjustments = {}

    def reduction(m):
        values = timed_body_v21.evaluate(m, baselines, durations).values
        return max(0, 1 - values["haemoglobin"] / values["baseline_haemoglobin"])

    # The pinned bridge accepts a maximum 40% haemoglobin reduction.
    # Scale the supported causes together only when partial mapping is explicit.
    if reduction(mapped) > .4:
        causes = set(mapped) & bridge.ANEMIA_CAUSES
        if not allow_partial or not causes:
            raise ValueError("anaemia reduction outside provisional bridge bounds")
        original = dict(mapped)
        lo, hi = 0.0, 1.0
        for _ in range(32):
            mid = (lo + hi) / 2
            trial = {k: v * mid if k in causes else v for k, v in original.items()}
            if reduction(trial) <= .399999999:
                lo = mid
            else:
                hi = mid
        for k in sorted(causes):
            mapped[k] = original[k] * lo
            adjustments[k] = {"from": original[k], "to": mapped[k], "reason": "Pulse bridge reduction limit"}
        partial = sorted(set(partial) | causes)
    native = bridge.make_plan(mapped, baselines, durations, patient.constitution.sex, allow_partial=allow_partial)
    payload = {"case_sha256": bridge.fingerprint(model), "native_plan": native,
               "unmapped_mechanisms": unmapped, "partial_mechanisms": partial,
               "mapping_adjustments": adjustments}
    return {**payload, "sha256": bridge.fingerprint(payload)}


def decode_at(row, time_ms):
    if (not isinstance(row, list) or len(row) != len(bridge.SIGNALS) + len(EXTRA_SIGNALS) + 1
            or any(type(x) not in (int, float) or not math.isfinite(x) for x in row)
            or abs(row[0] - time_ms / 1000) > 1e-6):
        raise ValueError("invalid native row or clock")
    boundary = len(bridge.SIGNALS) + 1
    decoded = bridge.decode_signals([0.0, *row[1:boundary]])
    for raw, (key, _, molar_mass, upper) in zip(row[boundary:], EXTRA_SIGNALS):
        value = raw * 10 / molar_mass
        decoded[key] = ({"status": "available", "value": value, "unit": "mmol/L"}
                        if 0 <= value <= upper else
                        {"status": "unavailable", "value": None, "unit": "mmol/L"})
    return decoded


def seal(case_hash, plan_hash, allow_partial, gate_ms, row, blob):
    source_ms = gate_ms // STEP_MS * STEP_MS
    decode_at(row, source_ms)
    if not isinstance(blob, bytes) or not 0 < len(blob) <= MAX_BYTES:
        raise ValueError("invalid native state size")
    payload = {"schema": SCHEMA, "engine_pin": PIN, "case_sha256": case_hash,
               "initial_plan_sha256": plan_hash, "allow_partial": allow_partial,
               "gate_time_ms": gate_ms, "source_time_ms": source_ms,
               "remainder_ms": gate_ms % STEP_MS, "row": row,
               "state_b64": base64.b64encode(blob).decode("ascii"),
               "state_sha256": hashlib.sha256(blob).hexdigest()}
    return {**payload, "sha256": bridge.fingerprint(payload)}


def validate(checkpoint, model, plan, allow_partial):
    if not isinstance(checkpoint, dict) or set(checkpoint) != FIELDS:
        raise ValueError("invalid continuation fields")
    c = checkpoint
    if (c["schema"] != SCHEMA or c["engine_pin"] != PIN
            or c["case_sha256"] != bridge.fingerprint(model)
            or c["initial_plan_sha256"] != plan["sha256"]
            or type(c["allow_partial"]) is not bool or c["allow_partial"] != allow_partial
            or any(type(c[k]) is not int or c[k] < 0 for k in
                   ("gate_time_ms", "source_time_ms", "remainder_ms"))
            or c["gate_time_ms"] > MAX_TIME_MS
            or c["source_time_ms"] != c["gate_time_ms"] // STEP_MS * STEP_MS
            or c["remainder_ms"] != c["gate_time_ms"] % STEP_MS
            or not isinstance(c["state_b64"], str) or len(c["state_b64"]) > (MAX_BYTES + 2) // 3 * 4
            or bridge.fingerprint({k: v for k, v in c.items() if k != "sha256"}) != c["sha256"]):
        raise ValueError("invalid continuation identity or clock")
    try:
        blob = base64.b64decode(c["state_b64"], validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("invalid native state encoding") from exc
    if not 0 < len(blob) <= MAX_BYTES or hashlib.sha256(blob).hexdigest() != c["state_sha256"]:
        raise ValueError("invalid native state checksum")
    decode_at(c["row"], c["source_time_ms"])
    return blob


def _requests():
    from pulse.cdm.engine import SEDataRequest as R, SEDataRequestManager as M
    from pulse.cdm.scalars import FrequencyUnit, PressureUnit, VolumePerTimeUnit, MassPerVolumeUnit
    units = {"frequency": FrequencyUnit.Per_min, "pressure": PressureUnit.mmHg,
             "flow": VolumePerTimeUnit.L_Per_min, "mass": MassPerVolumeUnit.mg_Per_dL, None: None}
    requests = [R.create_physiology_request(name, unit=units[unit]) if kind == "physiology"
              else R.create_substance_request(substance, name, unit=units[unit])
              for _, kind, name, substance, unit, *_ in bridge.SIGNALS]
    requests.extend(R.create_substance_request(name, "BloodConcentration", unit=MassPerVolumeUnit.mg_Per_dL)
                    for _, name, _, _ in EXTRA_SIGNALS)
    return M(requests)


def _initialize(runtime, plan, directory, requests):
    from pulse.cdm.patient import SEPatientConfiguration
    from pulse.cdm.physiology import eLungCompartment
    p = plan["patient"]
    patient = {"Name": "V23Fictional", "Sex": p["sex"].capitalize(),
        "Age": {"ScalarTime": {"Value": p["age_years"], "Unit": "yr"}},
        "Weight": {"ScalarMass": {"Value": p["weight_kg"], "Unit": "kg"}},
        "Height": {"ScalarLength": {"Value": p["height_cm"], "Unit": "cm"}},
        "HeartRateBaseline": {"ScalarFrequency": {"Value": p["baseline_heart_rate"], "Unit": "1/min"}},
        "RespirationRateBaseline": {"ScalarFrequency": {"Value": p["baseline_respiratory_rate"], "Unit": "1/min"}},
        "SystolicArterialPressureBaseline": {"ScalarPressure": {"Value": min(120, p["baseline_systolic"]), "Unit": "mmHg"}},
        "DiastolicArterialPressureBaseline": {"ScalarPressure": {"Value": p["baseline_diastolic"], "Unit": "mmHg"}}}
    path = directory / "patient.json"
    path.write_text(bridge.canonical(patient), encoding="utf-8")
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
    engine.set_log_filename(str(directory / "native.log"))
    if not engine.initialize_engine(config, requests):
        log = directory / "native.log"
        detail = log.read_text(encoding="utf-8", errors="replace")[-3000:] if log.exists() else ""
        raise RuntimeError("Pulse stabilization failed: " + detail)
    return engine


def native_advance(model, target_ms, install, checkpoint=None, allow_partial=False):
    """Worker only. The caller must isolate Pulse's process-wide working directory."""
    if type(target_ms) is not int or not 0 <= target_ms <= MAX_TIME_MS or type(allow_partial) is not bool:
        raise ValueError("invalid target time or mapping mode")
    plan = plan_for_case(model, allow_partial)
    bridge.validate_plan(plan["native_plan"])
    blob = validate(checkpoint, model, plan, allow_partial) if checkpoint is not None else None
    start = checkpoint["source_time_ms"] if checkpoint else 0
    end = target_ms // STEP_MS * STEP_MS
    if (checkpoint and target_ms < checkpoint["gate_time_ms"]) or not 0 <= end - start <= MAX_ADVANCE_MS:
        raise ValueError("unsupported continuation interval")
    runtime = NativePulseRuntime(install)
    if not runtime.verify_available():
        raise ValueError("pinned Pulse installation unavailable")
    runtime._setup()
    requests = _requests()
    with tempfile.TemporaryDirectory(prefix="pulse-v23-", ignore_cleanup_errors=True) as td:
        directory = Path(td).resolve()
        if blob is None:
            engine = _initialize(runtime, plan["native_plan"], directory, requests)
        else:
            path = directory / "restore.bin"
            path.write_bytes(blob)
            engine = runtime.engine_cls()
            engine.log_to_console(False)
            engine.set_log_filename(str(directory / "native.log"))
            if not engine.serialize_from_file(str(path), requests):
                raise ValueError("native restore failed")
        if abs(engine._dt_s - STEP_MS / 1000) > 1e-12:
            raise ValueError("unsupported native step")
        row = list(map(float, engine.pull_data()))
        decode_at(row, start)
        if checkpoint and not all(math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-6)
                                  for a, b in zip(row, checkpoint["row"])):
            raise ValueError("restored native signals disagree")
        samples = []
        for t in range(start + STEP_MS, end + 1, STEP_MS):
            if not engine.advance_time():
                raise RuntimeError("native advance failed")
            row = list(map(float, engine.pull_data()))
            decode_at(row, t)
            if t % 1000 == 0:
                samples.append({"source_time_ms": t, "native": decode_at(row, t)})
        path = directory / "save.bin"
        if not engine.serialize_to_file(str(path)):
            raise RuntimeError("native serialization failed")
        saved = path.read_bytes()
        del engine
    c = seal(bridge.fingerprint(model), plan["sha256"], allow_partial, target_ms, row, saved)
    return {"checkpoint": c, "samples": samples, "native": decode_at(row, end),
            "unmapped_mechanisms": plan["unmapped_mechanisms"],
            "partial_mechanisms": plan["partial_mechanisms"],
            "mapping_adjustments": plan["mapping_adjustments"]}


def advance_isolated(model, target_ms, install, checkpoint=None, allow_partial=False, timeout=360):
    """Return a resumable comparison. Samples are native, comparison uses source time."""
    import whole_body_cases as whole
    plan = plan_for_case(model, allow_partial)
    if type(target_ms) is not int or not 0 <= target_ms <= MAX_TIME_MS:
        raise ValueError("invalid target time")
    if checkpoint is not None:
        validate(checkpoint, model, plan, allow_partial)
    request = {"model": model, "target_ms": target_ms, "checkpoint": checkpoint,
               "allow_partial": allow_partial}
    proc = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--worker",
                           "--install", str(Path(install).resolve())], input=bridge.canonical(request),
                          capture_output=True, text=True, timeout=timeout, check=False,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith("__PULSE_V23__"):
            result = json.loads(line[len("__PULSE_V23__"):])
            validate(result["checkpoint"], model, plan, allow_partial)
            c = result["checkpoint"]
            if c["gate_time_ms"] != target_ms or result["native"] != decode_at(c["row"], c["source_time_ms"]):
                raise ValueError("native result binding mismatch")
            values = whole.evaluate(model, c["source_time_ms"])
            result["comparison"] = {k: {"model": values[k], "unit": v["unit"],
                "native_minus_model": v["value"] - values[k] if v["status"] == "available" else None}
                for k, v in result["native"].items()}
            result["source_time_ms"] = c["source_time_ms"]
            result["gate_time_ms"] = target_ms
            result["remainder_ms"] = c["remainder_ms"]
            return result
    raise RuntimeError("native Pulse worker failed, exit " + str(proc.returncode) + "\n" + proc.stderr[-3000:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--case-seed", type=int, default=0)
    parser.add_argument("--time-ms", type=int, default=0)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    if args.worker:
        data = json.load(sys.stdin)
        print("__PULSE_V23__" + bridge.canonical(native_advance(
            data["model"], data["target_ms"], args.install, data["checkpoint"], data["allow_partial"])), flush=True)
        return
    import whole_body_cases as whole
    model = whole.profile(args.case_seed, whole.VERSION_V6)
    checkpoint = None
    if args.checkpoint and args.checkpoint.exists():
        if args.checkpoint.stat().st_size > 12_000_000:
            raise ValueError("checkpoint file too large")
        checkpoint = json.loads(args.checkpoint.read_text(encoding="utf-8"))
    result = advance_isolated(model, args.time_ms, args.install, checkpoint, args.allow_partial)
    c = result.pop("checkpoint")
    if args.checkpoint:
        args.checkpoint.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.checkpoint.parent,
                                         delete=False) as f:
            temp = Path(f.name)
            f.write(bridge.canonical(c))
        try:
            os.replace(temp, args.checkpoint)
        finally:
            temp.unlink(missing_ok=True)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
