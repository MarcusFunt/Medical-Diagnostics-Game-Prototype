"""Pinned native Pulse continuation for the opt-in engineering fixture."""
from __future__ import annotations
import hashlib
import math
import os
from pathlib import Path
import sys
import tempfile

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
        integers = ("revision","gate_time_ms","source_time_ms","step_ms","origin_ms","remainder_ms")
        return (isinstance(meta,dict) and set(meta)==fields and meta["schema"]=="pulse-continuation/1" and
                all(type(meta[k]) is int and meta[k]>=0 for k in integers) and
                type(play["revision"]) is int and type(play["elapsed_ms"]) is int and
                meta["profile"] == PROFILE and meta["engine_pin"] == PIN and
                meta["adapter_version"] == VERSION and meta["format"] == "protobuf-binary" and
                meta["playthrough_id"] == play["playthrough_id"] and
                meta["case_version_id"] == play["case_version_id"] and
                meta["revision"] == play["revision"] and meta["gate_time_ms"] == play["elapsed_ms"] and
                meta["step_ms"] == STEP_MS and meta["origin_ms"] == 0 and
                meta["source_time_ms"] == play["elapsed_ms"] // STEP_MS * STEP_MS and
                meta["remainder_ms"] == play["elapsed_ms"] % STEP_MS and
                finite_values(meta["values"]) and isinstance(blob,bytes) and 0 < len(blob) <= MAX_BYTES and
                digest(blob)==meta["state_sha256"])
    except (KeyError,TypeError,ValueError):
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

    def open(self, blob=None, source_ms=0):
        self._setup()
        return NativeSession(self,blob,source_ms)

class NativeSession:
    def __init__(self, runtime, blob, source_ms):
        self.runtime=runtime; self.source_ms=source_ms; self.samples={}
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
    return {"schema":"pulse-continuation/1","profile":PROFILE,"engine_pin":PIN,"adapter_version":VERSION,
            "format":"protobuf-binary","playthrough_id":play["playthrough_id"],"case_version_id":play["case_version_id"],
            "revision":play["revision"],"gate_time_ms":play["elapsed_ms"],"source_time_ms":session.source_ms,
            "step_ms":STEP_MS,"origin_ms":0,"remainder_ms":play["elapsed_ms"]%STEP_MS,
            "values":list(session.values),"state_sha256":digest(blob)}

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
