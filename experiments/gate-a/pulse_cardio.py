"""Synchronized, read-only native cardiovascular samples from one Pulse fork.

Pulse's native ECG is a model-generated lead III signal at the engine's 50 Hz
step. It is not a measured ECG or a substitute for a diagnostic 12-lead.
"""
import math
from pathlib import Path
import tempfile

from pulse_adapter import FIELDS, STEP_MS, PhysiologyError, finite_values

TRACE_ID = "pulse-cardio-synchronized-v1"
CHANNELS = [
    {"code": "arterial-pressure", "label": "Arterial pressure · Pulse", "unit": "mm[Hg]", "scale": 1, "offset": 0},
    {"code": "lead-iii", "label": "Lead III · Pulse model", "unit": "mV", "scale": 1, "offset": 0},
    {"code": "heart-rate", "label": "Heart rate · Pulse", "unit": "1/min", "scale": 1, "offset": 0},
    {"code": "heart-rhythm", "label": "Heart rhythm · Pulse code", "unit": "1", "scale": 1, "offset": 0},
]
RHYTHMS = ("Normal sinus", "Sinus bradycardia", "Sinus tachycardia", "Sinus PEA", "Asystole",
           "Coarse VF", "Fine VF", "Pulseless VT", "Stable VT", "Unstable VT")


def checked_sample(row):
    from pulse_investigations import PulseSignalUnavailable
    if (len(row) != 4 or any(not math.isfinite(x) for x in row) or not 0 <= row[0] <= 800
            or not -10 <= row[1] <= 10 or not 0 <= row[2] <= 1000
            or not row[3].is_integer() or not 0 <= row[3] < len(RHYTHMS)):
        raise PulseSignalUnavailable()
    return row


def read_trace(runtime, blob, source_ms, expected_values, end_ms, end_values):
    """Read pressure, modeled ECG, rate and rhythm at the same native ticks."""
    from pulse_investigations import DURATION_MS, PulseSignalUnavailable
    runtime._setup()
    try:
        from pulse.cdm.engine import SEDataRequest as R, SEDataRequestManager as M
        from pulse.cdm.scalars import FrequencyUnit as F, PressureUnit as P, ElectricPotentialUnit as E
        requests = [R.create_physiology_request(name, unit=F.Per_min if unit == "1/min" else P.mmHg)
                    for _, name, unit, _ in FIELDS]
        requests.extend([R.create_physiology_request("ArterialPressure", P.mmHg),
                         R.create_ecg_request("Lead3ElectricPotential", E.mV),
                         R.create_physiology_request("HeartRhythm")])
        with tempfile.TemporaryDirectory(prefix="pulse-cardio-", ignore_cleanup_errors=True) as td:
            path = Path(td) / "state.bin"
            path.write_bytes(blob)
            engine = runtime.engine_cls()
            engine.log_to_console(False)
            engine.set_log_filename(str(Path(td) / "native.log"))
            if not engine.serialize_from_file(str(path), M(requests)) or abs(engine._dt_s - STEP_MS / 1000) > 1e-12:
                raise PhysiologyError("restore_blocked")

            def read(t):
                row = list(map(float, engine.pull_data()))
                if (len(row) != 8 or not math.isfinite(row[0]) or abs(row[0] - t / 1000) > 1e-6
                        or not finite_values(row[1:5])):
                    raise PhysiologyError("restore_blocked")
                return row

            def bound(row, values):
                return all(math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-6) for a, b in zip(row[1:5], values))

            row = read(source_ms)
            if not bound(row, expected_values):
                raise PhysiologyError("restore_blocked")
            samples = []
            for t in range(source_ms, end_ms, STEP_MS):
                # Native HeartRate is already in the four bound vital columns.
                samples.append(checked_sample([row[5], row[6], row[1], row[7]]))
                if not engine.advance_time():
                    raise PhysiologyError()
                row = read(t + STEP_MS)
            if len(samples) * STEP_MS != DURATION_MS or (end_values is not None and not bound(row, end_values)):
                raise PhysiologyError("restore_blocked")
            del engine
            return samples
    except (PhysiologyError, PulseSignalUnavailable):
        raise
    except Exception as exc:
        raise PhysiologyError() from exc
