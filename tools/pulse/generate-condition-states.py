"""Generate bounded synthetic Pulse starting states with the verified Windows build.

Run separately from the interactive application. Initialization can take minutes.
The produced state files contain simulated StandardMale data only.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROFILES = ROOT / "fixtures/pulse/condition-profiles-v1.json"
MAX_STATE_BYTES = 8_000_000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def load_profiles(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    if value["schema"] != "pulse-condition-profiles/1":
        raise ValueError("unsupported profile schema")
    return value


def configure_condition(config, spec):
    from pulse.cdm.physiology import eLungCompartment
    conditions = config.get_conditions()
    kind = spec["condition"]
    if kind == "copd":
        condition = conditions.get_chronic_obstructive_pulmonary_disease()
        condition.get_bronchitis_severity().set_value(spec["bronchitis"])
        for side in (eLungCompartment.LeftLung, eLungCompartment.RightLung):
            condition.get_emphysema_severity(side).set_value(spec["emphysema"])
    elif kind in ("pneumonia", "ards"):
        condition = (conditions.get_pneumonia() if kind == "pneumonia"
                     else conditions.get_acute_respiratory_distress_syndrome())
        for side in (eLungCompartment.LeftLung, eLungCompartment.RightLung):
            condition.get_severity(side).set_value(spec["severity"])
    elif kind == "anemia":
        conditions.get_chronic_anemia().get_reduction_factor().set_value(spec["reduction"])
    elif kind == "cvsd":
        conditions.get_chronic_ventricular_systolic_dysfunction()
    elif kind == "fibrosis":
        conditions.get_pulmonary_fibrosis().get_severity().set_value(spec["severity"])
    elif kind == "renal-stenosis":
        condition = conditions.get_chronic_renal_stenosis()
        condition.get_left_kidney_severity().set_value(spec["severity"])
        condition.get_right_kidney_severity().set_value(spec["severity"])
    elif kind == "dehydration":
        conditions.get_dehydration().get_severity().set_value(spec["severity"])
    else:
        raise ValueError("unsupported condition")


def generate_one(install, output, profiles, profile_id):
    spec = profiles["profiles"][profile_id]
    bin_dir = install / "bin"
    binding = bin_dir / "PyPulse.cp311-win_amd64.pyd"
    patient = bin_dir / "patients/StandardMale.json"
    if sha(binding.read_bytes()) != profiles["binding_sha256"] or sha(patient.read_bytes()) != profiles["patient_sha256"]:
        raise RuntimeError("Pulse binding or synthetic patient hash mismatch")
    os.chdir(bin_dir)
    sys.path[:0] = [str(bin_dir), str(install / "python")]
    dll = os.add_dll_directory(str(bin_dir))
    from pulse.engine.PulseEngine import PulseEngine, git_hash
    from pulse.cdm.patient import SEPatientConfiguration
    from pulse.cdm.engine import SEDataRequest as R, SEDataRequestManager as M
    from pulse.cdm.scalars import FrequencyUnit as F, PressureUnit as P
    if str(git_hash()) != profiles["engine_pin"][:7]:
        raise RuntimeError("Pulse revision mismatch")
    config = SEPatientConfiguration()
    config.set_patient_file(str(patient))
    configure_condition(config, spec)
    requests = [R.create_physiology_request("HeartRate", F.Per_min),
                R.create_physiology_request("SystolicArterialPressure", P.mmHg),
                R.create_physiology_request("DiastolicArterialPressure", P.mmHg),
                R.create_physiology_request("RespirationRate", F.Per_min)]
    engine = PulseEngine()
    engine.log_to_console(False)
    engine.set_log_filename(str(output / (profile_id + ".log")))
    if not engine.initialize_engine(config, M(requests)):
        raise RuntimeError("Pulse failed to stabilize " + profile_id)
    row = list(map(float, engine.pull_data()))
    if len(row) != 5 or abs(row[0]) > 1e-8:
        raise RuntimeError("invalid initial clock")
    target = output / (profile_id + ".bin")
    if not engine.serialize_to_file(str(target)):
        raise RuntimeError("Pulse state serialization failed")
    if not 0 < target.stat().st_size <= MAX_STATE_BYTES:
        raise RuntimeError("Pulse state exceeds size limit")
    print(profile_id, "initial", row, flush=True)
    del engine, dll


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profiles", type=Path, default=DEFAULT_PROFILES)
    parser.add_argument("--one", help=argparse.SUPPRESS)
    args = parser.parse_args()
    install, output, profile_path = args.install.resolve(), args.output.resolve(), args.profiles.resolve()
    profiles = load_profiles(profile_path)
    output.mkdir(parents=True, exist_ok=True)
    if args.one:
        generate_one(install, output, profiles, args.one)
        return
    if any((output / (key + ".bin")).exists() for key in profiles["profiles"]) or (output / "state-lock-v1.json").exists():
        raise SystemExit("Use an empty output directory to avoid replacing pinned states.")
    for key in profiles["profiles"]:
        print("Generating", key, flush=True)
        started = time.monotonic()
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "--install", str(install),
                        "--output", str(output), "--profiles", str(profile_path), "--one", key],
                       check=True, timeout=360)
        print("Finished", key, round(time.monotonic() - started, 1), "seconds", flush=True)
    lock = {"schema": "pulse-condition-states/1", "engine_pin": profiles["engine_pin"],
            "binding_sha256": profiles["binding_sha256"], "patient_sha256": profiles["patient_sha256"],
            "profiles_sha256": sha(canonical(profiles)), "states": {}}
    for key in profiles["profiles"]:
        data = (output / (key + ".bin")).read_bytes()
        lock["states"][key] = {"sha256": sha(data), "byte_length": len(data)}
    (output / "state-lock-v1.json").write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("Wrote state-lock-v1.json", flush=True)


if __name__ == "__main__":
    main()
