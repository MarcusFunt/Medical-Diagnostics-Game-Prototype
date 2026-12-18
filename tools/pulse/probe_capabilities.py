"""Read-only, isolated probes of the pinned Windows Pulse installation.

Each native request runs in a child process. Results are engineering evidence,
not clinical validation. No installed state or binary is modified.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "experiments" / "gate-a"))

# kind, name, optional substance, Python unit class, Python unit member.
SIGNALS = [
    ("physiology", "HeartRate", None, "FrequencyUnit", "Per_min"),
    ("physiology", "SystolicArterialPressure", None, "PressureUnit", "mmHg"),
    ("physiology", "DiastolicArterialPressure", None, "PressureUnit", "mmHg"),
    ("physiology", "RespirationRate", None, "FrequencyUnit", "Per_min"),
    ("physiology", "MeanArterialPressure", None, "PressureUnit", "mmHg"),
    ("physiology", "OxygenSaturation", None, None, None),
    ("physiology", "PulseOximetry", None, None, None),
    ("physiology", "SkinTemperature", None, "TemperatureUnit", "C"),
    ("physiology", "EndTidalCarbonDioxidePressure", None, "PressureUnit", "mmHg"),
    ("physiology", "CardiacOutput", None, "VolumePerTimeUnit", "L_Per_min"),
    ("physiology", "BloodVolume", None, "VolumeUnit", "mL"),
    ("physiology", "BloodPH", None, None, None),
    ("physiology", "ArterialOxygenPressure", None, "PressureUnit", "mmHg"),
    ("physiology", "ArterialCarbonDioxidePressure", None, "PressureUnit", "mmHg"),
    ("physiology", "Hematocrit", None, None, None),
    ("physiology", "HemoglobinContent", None, "MassUnit", "g"),
    ("physiology", "RedBloodCellCount", None, "AmountPerVolumeUnit", "ct_Per_uL"),
    ("physiology", "WhiteBloodCellCount", None, "AmountPerVolumeUnit", "ct_Per_uL"),
    ("physiology", "BloodUreaNitrogenConcentration", None, "MassPerVolumeUnit", "mg_Per_dL"),
    ("physiology", "TotalProteinConcentration", None, "MassPerVolumeUnit", "g_Per_dL"),
    ("physiology", "UrineSpecificGravity", None, None, None),
    ("physiology", "UrineOsmolality", None, "OsmolalityUnit", "mOsm_Per_kg"),
    ("physiology", "UrineProductionRate", None, "VolumePerTimeUnit", "mL_Per_min"),
    *[("substance", "BloodConcentration", s, "MassPerVolumeUnit", "mg_Per_dL") for s in
      ("Albumin", "Calcium", "Creatinine", "Glucose", "Sodium", "Potassium", "Chloride", "Bicarbonate", "Hemoglobin")],
    ("physiology", "NoSuchEngineeringSignal", None, None, None),
]
PROFILES = ("StandardMale", "StandardFemale", "Bradycardic")


def setup(install):
    from pulse_adapter import NativePulseRuntime, PIN
    runtime = NativePulseRuntime(install)
    if not runtime.verify_available():
        raise RuntimeError("pinned_artifacts_unavailable")
    runtime._setup()
    return runtime, PIN


def signal_probe(install, index):
    kind, name, substance, cls, member = SIGNALS[index]
    with tempfile.TemporaryDirectory(prefix="pulse-probe-", ignore_cleanup_errors=True) as td:
        runtime, _ = setup(install)
        from pulse.cdm import scalars
        from pulse.cdm.engine import SEDataRequest, SEDataRequestManager
        unit = None if cls is None else getattr(getattr(scalars, cls), member)
        request = (SEDataRequest.create_physiology_request(name, unit=unit) if kind == "physiology" else
                   SEDataRequest.create_substance_request(substance, name, unit=unit))
        engine = runtime.engine_cls()
        engine.log_to_console(False)
        engine.set_log_filename(str(Path(td) / "native.log"))
        if not engine.serialize_from_file(str(runtime.initial), SEDataRequestManager([request])):
            return {"status": "restore_failed"}
        samples = []
        for step in (0, 50):
            if step:
                for _ in range(step):
                    if not engine.advance_time():
                        return {"status": "advance_failed"}
            row = list(map(float, engine.pull_data()))
            if len(row) != 2 or not all(math.isfinite(x) for x in row):
                samples.append({"time_s": None if not row or not math.isfinite(row[0]) else row[0],
                                "value": None, "status": "nonfinite_or_missing"})
            else:
                samples.append({"time_s": row[0], "value": row[1], "status": "finite_candidate"})
        return {"status": "sampled", "samples": samples}


def profile_probe(install, name):
    if name not in PROFILES:
        raise ValueError("unapproved_profile")
    with tempfile.TemporaryDirectory(prefix="pulse-profile-", ignore_cleanup_errors=True) as td:
        runtime, _ = setup(install)
        initial = runtime.bin / "states" / (name + "@0s.json")
        if not initial.is_file():
            return {"status": "state_missing"}
        initial_sha = hashlib.sha256(initial.read_bytes()).hexdigest()

        def open_engine(path):
            e = runtime.engine_cls()
            e.log_to_console(False)
            e.set_log_filename(str(Path(td) / "native.log"))
            if not e.serialize_from_file(str(path), runtime.manager()):
                raise RuntimeError("restore_failed")
            return e

        def advance(e, count):
            for _ in range(count):
                if not e.advance_time():
                    raise RuntimeError("advance_failed")
            return list(map(float, e.pull_data()))

        e = open_engine(initial)
        initial_values = list(map(float, e.pull_data()))
        whole = advance(e, 50)
        del e
        e = open_engine(initial)
        advance(e, 10)
        checkpoint = Path(td) / "checkpoint.bin"
        if not e.serialize_to_file(str(checkpoint)):
            return {"status": "checkpoint_failed", "initial_sha256": initial_sha}
        del e
        e = open_engine(checkpoint)
        restored = advance(e, 40)
        del e
        finite = all(math.isfinite(v) for row in (initial_values, whole, restored) for v in row)
        equal = finite and len(whole) == len(restored) and all(
            math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-6) for a, b in zip(whole, restored))
        return {"status": "sampled", "initial_sha256": initial_sha, "initial": initial_values if finite else None,
                "one_second": whole if finite else None, "restored": restored if finite else None,
                "partition_restore_match": equal, "signals": ["time_s", "hr", "sbp", "dbp", "rr"]}


def scout(install):
    runtime, _ = setup(install)
    import PyPulse
    from pulse.engine.PulseEngine import PulseEngine
    from pulse.cdm.engine import SEConditionManager
    methods = lambda cls: [n for n in dir(cls) if not n.startswith("_")]
    return {
        "status": "inspected",
        "native_assessment_methods": [n for n in methods(PyPulse.Engine) if "assessment" in n.lower()],
        "wrapper_assessment_methods": [n for n in methods(PulseEngine) if "assessment" in n.lower()],
        "condition_constructors": [n for n in methods(SEConditionManager) if n.startswith("get_")],
        "native_methods": methods(PyPulse.Engine),
        "runtime_hash": __import__("pulse.engine.PulseEngine", fromlist=["git_hash"]).git_hash(),
        "initial_sha256": hashlib.sha256(runtime.initial.read_bytes()).hexdigest(),
    }


def child_result(args):
    try:
        if args.child_signal is not None:
            result = signal_probe(args.install, args.child_signal)
        elif args.child_profile:
            result = profile_probe(args.install, args.child_profile)
        else:
            result = scout(args.install)
    except Exception as exc:
        result = {"status": "probe_error", "error_type": type(exc).__name__}
    print("__PULSE_PROBE__" + json.dumps(result, allow_nan=False, separators=(",", ":")), flush=True)


def run_child(install, *options):
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "--install", str(install), *options]
    try:
        process = subprocess.run(command, capture_output=True, text=True, timeout=40, check=False,
                                 env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    for line in reversed(process.stdout.splitlines()):
        if line.startswith("__PULSE_PROBE__"):
            return json.loads(line[len("__PULSE_PROBE__"):])
    return {"status": "process_failed", "exit_code": process.returncode}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--child-signal", type=int)
    parser.add_argument("--child-profile", choices=PROFILES)
    parser.add_argument("--child-scout", action="store_true")
    args = parser.parse_args()
    args.install = args.install.resolve()
    if args.child_signal is not None or args.child_profile or args.child_scout:
        return child_result(args)
    if args.output is None:
        parser.error("--output is required")
    output = args.output.resolve()
    if output.exists():
        parser.error("output already exists")
    report = {"schema_version": 1, "scope": "engineering_only", "scout": run_child(args.install, "--child-scout"),
              "signals": [], "profiles": []}
    for i, (kind, name, substance, cls, member) in enumerate(SIGNALS):
        report["signals"].append({"kind": kind, "name": name, "substance": substance,
            "unit": None if cls is None else cls + "." + member,
            **run_child(args.install, "--child-signal", str(i))})
    for name in PROFILES:
        report["profiles"].append({"name": name, **run_child(args.install, "--child-profile", name)})
    with output.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, allow_nan=False)
        file.write("\n")
    print("Probe report:", output)


if __name__ == "__main__":
    main()
