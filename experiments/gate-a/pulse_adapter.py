"""Pinned native Pulse continuation for the opt-in engineering fixture."""
from __future__ import annotations
import hashlib
import math
import os
from pathlib import Path
import sys
import tempfile
import pulse_conditions

PIN = "a1b46e061e400209cc5782068709153c7d487fbf"
BINDING_SHA = "98d508df18094801477c9cd49bd18cefda2cd791089f62abb4882d6ce92dcc86"
INITIAL_SHA = "796bf4253381c249ea8d0a1e15f106024a7a321c76495ecbeda0a6b93949ab91"
PROFILE = "pulse-standardmale-engineering/1"
VERSION = "pulse-adapter/1"
STEP_MS = 20
MAX_WAIT_MS = 900_000
MAX_BYTES = 8_000_000
FIELDS = (("hr","HeartRate","1/min","beats/min"),("sbp","SystolicArterialPressure","mmHg","mmHg"),
          ("dbp","DiastolicArterialPressure","mmHg","mmHg"),("rr","RespirationRate","1/min","breaths/min"))

class PhysiologyError(RuntimeError):
    def __init__(self, status="physiology_failed"):
        super().__init__(status)
        self.status = status

def digest(data):
    return hashlib.sha256(data).hexdigest()

def finite_values(values):
    return isinstance(values, list) and len(values)==4 and all(
        type(v) in (int,float) and 0 <= v <= 1000 and math.isfinite(v) for v in values)

def valid_checkpoint(meta, blob, play):
    try:
        fields = {"schema","profile","engine_pin","adapter_version","format","playthrough_id","case_version_id",
                  "revision","gate_time_ms","source_time_ms","step_ms","origin_ms","remainder_ms","values","state_sha256"}
        conditioned = meta.get("profile") == pulse_conditions.PROFILE
        if conditioned:
            fields |= {"condition_id", "initial_state_sha256"}
            _, state = pulse_conditions.descriptor(meta["condition_id"])
            if meta["initial_state_sha256"] != state["sha256"]:
                return False
        integers = ("revision","gate_time_ms","source_time_ms","step_ms","origin_ms","remainder_ms")
        return (isinstance(meta,dict) and set(meta)==fields and meta["schema"]=="pulse-continuation/1" and
                all(type(meta[k]) is int and meta[k]>=0 for k in integers) and
                type(play["revision"]) is int and type(play["elapsed_ms"]) is int and
                meta["profile"] in (PROFILE, pulse_conditions.PROFILE) and meta["engine_pin"] == PIN and
                meta["adapter_version"] == VERSION and meta["format"] == "protobuf-binary" and
                meta["playthrough_id"] == play["playthrough_id"] and
                meta["case_version_id"] == play["case_version_id"] and
                meta["revision"] == play["revision"] and meta["gate_time_ms"] == play["elapsed_ms"] and
                meta["step_ms"] == STEP_MS and meta["origin_ms"] == 0 and
                meta["source_time_ms"] == play["elapsed_ms"] // STEP_MS * STEP_MS and
                meta["remainder_ms"] == play["elapsed_ms"] % STEP_MS and
                finite_values(meta["values"]) and isinstance(blob,bytes) and 0 < len(blob) <= MAX_BYTES and
                digest(blob)==meta["state_sha256"])
    except (KeyError,TypeError,ValueError,OSError,AttributeError):
        return False

class NativePulseRuntime:
    """One native process, one install root. Backend is a subprocess per request."""
    def __init__(self, install):
        self.install = Path(install).resolve()
        self.bin = self.install / "bin"
        self.initial = self.bin / "states" / "StandardMale@0s.json"
        self._ready = False
        self._verified = None

    def verify_available(self):
        """Check required pinned artifacts, not a guarantee of future native restoration."""
        if self._verified is None:
            try:
                binding = self.bin / "PyPulse.cp311-win_amd64.pyd"
                self._verified = (digest(binding.read_bytes()) == BINDING_SHA
                                  and digest(self.initial.read_bytes()) == INITIAL_SHA
                                  and (self.bin / "PulseC.dll").is_file()
                                  and (self.install / "python").is_dir())
            except OSError:
                self._verified = False
        return self._verified

    def _setup(self):
        if self._ready: return
        try:
            binding = self.bin / "PyPulse.cp311-win_amd64.pyd"
            if digest(binding.read_bytes()) != BINDING_SHA or digest(self.initial.read_bytes()) != INITIAL_SHA:
                raise PhysiologyError("restore_blocked")
            sys.path[:0] = [str(self.bin), str(self.install / "python")]
            self._dll = os.add_dll_directory(str(self.bin))
            import PyPulse
            from pulse.engine.PulseEngine import PulseEngine, git_hash
            from pulse.cdm.engine import SEDataRequest, SEDataRequestManager
            from pulse.cdm.scalars import FrequencyUnit, PressureUnit
            if str(git_hash()) != PIN[:7] or Path(PyPulse.__file__).resolve() != binding.resolve():
                raise PhysiologyError("restore_blocked")
            self.engine_cls = PulseEngine
            self.manager = lambda: SEDataRequestManager([SEDataRequest.create_physiology_request(
                name,unit=FrequencyUnit.Per_min if unit=="1/min" else PressureUnit.mmHg)
                for _,name,unit,_ in FIELDS])
            # Native deserialization resolves patient resources relative to cwd.
            os.chdir(self.bin)
            self._ready = True
        except PhysiologyError: raise
        except Exception as exc: raise PhysiologyError("restore_blocked") from exc

    def open(self, blob=None, source_ms=0, condition_id=None):
        self._setup()
        return NativeSession(self,blob,source_ms,condition_id)

    def open_condition(self, condition_id):
        try:
            blob = pulse_conditions.load_state(condition_id)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            raise PhysiologyError("restore_blocked") from exc
        return self.open(blob, 0, condition_id)

    def read_trace(self, blob, source_ms, expected_values, end_ms, end_values, trace_id):
        """Replay a bounded read-only fork and check it against the live continuation."""
        from pulse_investigations import DOPPLER_TRACE, DURATION_MS, PulseSignalUnavailable, SPECS, trace_value
        if (trace_id not in SPECS or not isinstance(blob, bytes) or not 0 < len(blob) <= MAX_BYTES
                or type(source_ms) is not int or source_ms < 0 or source_ms % STEP_MS
                or end_ms != source_ms + DURATION_MS or not finite_values(expected_values)
                or not finite_values(end_values)):
            raise PhysiologyError("restore_blocked")
        from pulse_cardio import TRACE_ID, read_trace as read_cardio
        if trace_id == TRACE_ID:
            return read_cardio(self, blob, source_ms, expected_values, end_ms, end_values)
        self._setup()
        try:
            from pulse.cdm.engine import SEDataRequest as R, SEDataRequestManager as M
            from pulse.cdm.scalars import FrequencyUnit as F, PressureUnit as P, VolumePerTimeUnit as V
            requests = [R.create_physiology_request(name, unit=F.Per_min if unit == "1/min" else P.mmHg)
                        for _, name, unit, _ in FIELDS]
            if trace_id == DOPPLER_TRACE:
                requests.append(R.create_liquid_compartment_request("LeftHeart", "Outflow", V.mL_Per_s))
            elif trace_id == "pulse-arterial-pressure-v1":
                requests.append(R.create_physiology_request("ArterialPressure", P.mmHg))
            else:
                requests.append(R.create_gas_compartment_substance_request("Trachea", "CarbonDioxide", "PartialPressure", P.mmHg))
            with tempfile.TemporaryDirectory(prefix="pulse-trace-", ignore_cleanup_errors=True) as td:
                path = Path(td) / "state.bin"
                path.write_bytes(blob)
                engine = self.engine_cls()
                engine.log_to_console(False)
                engine.set_log_filename(str(Path(td) / "native.log"))
                if not engine.serialize_from_file(str(path), M(requests)) or abs(engine._dt_s - STEP_MS / 1000) > 1e-12:
                    raise PhysiologyError("restore_blocked")

                def read(t):
                    row = list(map(float, engine.pull_data()))
                    if len(row) != 6 or not math.isfinite(row[0]) or abs(row[0] - t / 1000) > 1e-6:
                        raise PhysiologyError("restore_blocked")
                    return row

                def bound(row, values):
                    return finite_values(row[1:5]) and all(math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-6)
                                                           for a, b in zip(row[1:5], values))

                row = read(source_ms)
                if not bound(row, expected_values):
                    raise PhysiologyError("restore_blocked")
                samples = []
                for t in range(source_ms, end_ms, STEP_MS):
                    samples.append([trace_value(trace_id, row[5])])
                    if not engine.advance_time():
                        raise PhysiologyError()
                    row = read(t + STEP_MS)
                if not bound(row, end_values):
                    raise PhysiologyError("restore_blocked")
                del engine
                return samples
        except (PhysiologyError, PulseSignalUnavailable):
            raise
        except Exception as exc:
            raise PhysiologyError() from exc

class NativeSession:
    def __init__(self, runtime, blob, source_ms, condition_id=None):
        self.runtime=runtime; self.source_ms=source_ms; self.samples={}; self.condition_id=condition_id
        try:
            self.engine=runtime.engine_cls()
            self.engine.log_to_console(False)
            with tempfile.TemporaryDirectory(prefix="gate-pulse-") as td:
                p=Path(td)/"state.bin"
                if blob is None: p=runtime.initial
                else: p.write_bytes(blob)
                if not self.engine.serialize_from_file(str(p),runtime.manager()):
                    raise PhysiologyError("restore_blocked")
            if abs(self.engine._dt_s - STEP_MS/1000)>1e-12:
                raise PhysiologyError("restore_blocked")
            self.values=self._read()
        except PhysiologyError: raise
        except Exception as exc: raise PhysiologyError("restore_blocked") from exc

    def _read(self):
        row=list(map(float,self.engine.pull_data()))
        if len(row)!=5 or not finite_values(row[1:]) or not math.isfinite(row[0]) or abs(row[0]-self.source_ms/1000)>1e-6:
            raise PhysiologyError()
        return row[1:]

    def advance(self, target_ms, event=None):
        # Scalar Fixture-A's authored A/T/C and x transitions are independent
        # of Pulse. Future physiology-dependent events require explicit mapping.
        if event and (event.get("payload",{}).get("requires_pulse") or event["kind"]=="action_effect"):
            raise PhysiologyError("unsupported_physiology_event")
        end=target_ms//STEP_MS*STEP_MS
        if end<self.source_ms or end-self.source_ms>MAX_WAIT_MS: raise PhysiologyError("unsupported_physiology_time")
        try:
            while self.source_ms<end:
                if not self.engine.advance_time(): raise PhysiologyError()
                self.source_ms+=STEP_MS
                self.values=self._read()
                if self.source_ms%1000==0:self.samples[self.source_ms]=list(self.values)
            self.samples[self.source_ms]=list(self.values)
        except PhysiologyError: raise
        except Exception as exc: raise PhysiologyError() from exc

    def snapshot(self):
        try:
            with tempfile.TemporaryDirectory(prefix="gate-pulse-") as td:
                p=Path(td)/"state.bin"
                if not self.engine.serialize_to_file(str(p)): raise PhysiologyError()
                blob=p.read_bytes()
            if not 0<len(blob)<=MAX_BYTES:raise PhysiologyError()
            return blob
        except PhysiologyError:raise
        except Exception as exc:raise PhysiologyError() from exc

def metadata(play, session, blob):
    condition_id = getattr(session, "condition_id", None)
    condition = {}
    if condition_id is not None:
        _, state = pulse_conditions.descriptor(condition_id)
        condition = {"condition_id": condition_id, "initial_state_sha256": state["sha256"]}
    return {"schema":"pulse-continuation/1","profile":pulse_conditions.PROFILE if condition else PROFILE,"engine_pin":PIN,"adapter_version":VERSION,
            "format":"protobuf-binary","playthrough_id":play["playthrough_id"],"case_version_id":play["case_version_id"],
            "revision":play["revision"],"gate_time_ms":play["elapsed_ms"],"source_time_ms":session.source_ms,
            "step_ms":STEP_MS,"origin_ms":0,"remainder_ms":play["elapsed_ms"]%STEP_MS,
            "values":list(session.values),"state_sha256":digest(blob), **condition}

def monitor_packet(play, valid):
    meta=play["physiology"]
    return {"schema":"monitor-packet/1","playthrough_id":play["playthrough_id"],"revision":play["revision"],
            "clinical_time_ms":play["elapsed_ms"],"source_time_ms":meta["source_time_ms"] if valid else None,
            "status":"engineering_only" if valid else "restore_blocked","clinical_artifact":False,
            "waveform_kind":"PME_synthetic_from_targets","clock_mode":"event_driven",
            "signals":[{"id":name,"value":round(meta["values"][i], 2) if valid else None,"unit":unit,
                        "source_time_ms":meta["source_time_ms"] if valid else None,
                        "status":"available" if valid else "unavailable","display_permission":"engineering_demo"}
                       for i,(name,_,_,unit) in enumerate(FIELDS)]}

def patient_context(play, facts):
    return {"schema":"patient-context/1","playthrough_id":play["playthrough_id"],"revision":play["revision"],
            "clinical_time_ms":play["elapsed_ms"],"profile":"engineering_only",
            "facts":[dict(f) for f in facts],"monitor_observations":[]}
