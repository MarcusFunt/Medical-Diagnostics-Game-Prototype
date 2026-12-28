"""Opt-in Pulse comparison for v28 cases.

The pinned native engine cannot represent the new marker mechanisms. Strict
mode rejects them. Partial mode maps only supported pre-existing mechanisms
and reports omissions. Native readings never modify game truth.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import body_spec_v18 as spec
import body_model_v28 as body
import body_model_v27 as respiratory_body
import body_model_v26 as pulmonary_body
import body_model_v24 as previous_body
import body_model_v25 as lineage_body
import quantitative_body_v28 as quantities
import pulse_v23_sync as native
import whole_body_cases as whole

bridge = native.bridge


def plan_for_case(model, allow_partial=False):
    if (not isinstance(model, dict) or model.get("version") != whole.VERSION_V11
            or type(model.get("seed")) is not int
            or model != whole.profile(model["seed"], whole.VERSION_V11)
            or type(allow_partial) is not bool):
        raise ValueError("invalid v28 case or mapping mode")
    patient = whole.patient_spec(model)
    if patient.constitution.age_years > 65:
        raise ValueError("pinned Pulse engine supports patients up to 65 years")
    mechanisms = spec.mechanisms_for(patient)
    unmapped = sorted(set(mechanisms) - bridge.SUPPORTED)
    partial = [bridge.SYSTOLIC] if bridge.SYSTOLIC in mechanisms else []
    if not allow_partial and (unmapped or partial):
        raise ValueError("unsupported or partial Pulse mechanisms: " + ", ".join(sorted(set(unmapped+partial))))
    old = {k:v for k,v in mechanisms.items() if k not in body.TAU_H and k not in respiratory_body.TAU_H and k not in pulmonary_body.TAU_H and k not in previous_body.COMPONENTS and k not in lineage_body.TAU_H}
    durations = {k: (patient.disease.duration_of(k) if k in patient.disease.mechanisms
                     else patient.disease.elapsed_hours) for k in old}
    baselines = quantities.baselines_for(patient, spec)
    plan = bridge.make_plan(old, baselines, durations, patient.constitution.sex, allow_partial=allow_partial)
    payload = {"case_sha256": bridge.fingerprint(model), "native_plan": plan,
               "unmapped_mechanisms": unmapped, "partial_mechanisms": partial,
               "mapping_adjustments": {}}
    return {**payload, "sha256": bridge.fingerprint(payload)}


def advance_isolated(model, target_ms, install, checkpoint=None, allow_partial=False, timeout=360):
    plan = plan_for_case(model, allow_partial)
    if type(target_ms) is not int or not 0 <= target_ms <= native.MAX_TIME_MS:
        raise ValueError("invalid target time")
    if checkpoint is not None:
        native.validate(checkpoint, model, plan, allow_partial)
    request = {"model": model, "target_ms": target_ms, "checkpoint": checkpoint,
               "allow_partial": allow_partial}
    proc = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--worker",
                           "--install", str(Path(install).resolve())], input=bridge.canonical(request),
                          capture_output=True, text=True, timeout=timeout, check=False,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith("__PULSE_V28__"):
            result = json.loads(line[len("__PULSE_V28__"):])
            c = result["checkpoint"]
            native.validate(c, model, plan, allow_partial)
            if (c["gate_time_ms"] != target_ms
                    or result["native"] != native.decode_at(c["row"], c["source_time_ms"])):
                raise ValueError("native result binding mismatch")
            values = whole.evaluate(model, c["source_time_ms"])
            result["comparison"] = {k: {"model": values[k], "unit": v["unit"],
                "native_minus_model": v["value"] - values[k] if v["status"] == "available" else None}
                for k,v in result["native"].items()}
            result.update(source_time_ms=c["source_time_ms"], gate_time_ms=target_ms,
                          remainder_ms=c["remainder_ms"])
            return result
    raise RuntimeError("native Pulse worker failed, exit " + str(proc.returncode) + "\n" + proc.stderr[-3000:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--case-seed", type=int, default=0)
    parser.add_argument("--time-ms", type=int, default=0)
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    if args.worker:
        data = json.load(sys.stdin)
        # Reuse the native worker with this version's case-bound plan.
        native.plan_for_case = plan_for_case
        print("__PULSE_V28__" + bridge.canonical(native.native_advance(
            data["model"], data["target_ms"], args.install, data["checkpoint"], data["allow_partial"])), flush=True)
        return
    model = whole.profile(args.case_seed, whole.VERSION_V11)
    result = advance_isolated(model, args.time_ms, args.install, allow_partial=args.allow_partial)
    result.pop("checkpoint")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
