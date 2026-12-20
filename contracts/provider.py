"""Host-controlled provider contracts. Providers return candidates for Gate A to commit."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from typing import Any, Mapping, Protocol

from .platform_v1 import canonical_sha256, require_valid


@dataclass(frozen=True)
class CandidateState:
    provider_id: str
    provider_version: str
    profile_id: str
    profile_version: str
    time_ms: int
    seed: int
    quantities: tuple[tuple[str, str, float], ...]


class DescribedProvider(Protocol):
    def describe(self) -> Mapping[str, Any]: ...


class ContinuousProvider(DescribedProvider, Protocol):
    def initialize(self, profile: Mapping[str, Any], seed: int) -> CandidateState: ...
    def restore(self, checkpoint: Mapping[str, Any], profile: Mapping[str, Any], seed: int) -> CandidateState: ...
    def propose_advance(self, state: CandidateState, target_ms: int) -> CandidateState: ...
    def checkpoint(self, state: CandidateState) -> Mapping[str, Any]: ...


class AcquisitionProvider(DescribedProvider, Protocol):
    def acquire(self, state: CandidateState, definition: Mapping[str, Any],
                request: Mapping[str, Any]) -> Mapping[str, Any]: ...


def acquisition_id(fields):
    """Authority-derived identity for an exact, versioned acquisition request."""
    data = {k: v for k, v in fields.items() if k != "acquisition_id"}
    require_valid("AcquisitionRequest", {**data, "acquisition_id": "pending"})
    return "acq-" + canonical_sha256(data)


def waveform_artifact_id(manifest):
    """Bind the byte checksum to the immutable waveform interpretation."""
    fields = ("encounter_id", "acquisition_id", "source_revision", "modality", "format", "byte_length",
              "sha256", "shape", "channels", "sampling", "acquired_at_ms", "provenance_id")
    bound = {key: manifest[key] for key in fields if key in manifest}
    for key in ("spatial", "cine", "annotations"):
        if key in manifest:
            bound[key] = manifest[key]
    return "art-" + canonical_sha256(bound)


def make_acquisition_request(state, definition, encounter_id, source_revision, order_id=None):
    fields = {"schema_version": 1, "encounter_id": encounter_id, "source_revision": source_revision,
              "source_time_ms": state.time_ms, "profile_id": state.profile_id,
              "profile_version": state.profile_version, "seed": state.seed,
              "investigation_id": definition["investigation_id"], "investigation_version": definition["version"],
              "provider_id": state.provider_id, "provider_version": state.provider_version}
    if order_id is not None:
        fields["order_id"] = order_id
    return {**fields, "acquisition_id": acquisition_id(fields)}


def _check_request(request, manifest, definition=None):
    require_valid("AcquisitionRequest", request)
    require_valid("CapabilityManifest", manifest)
    if (request["acquisition_id"] != acquisition_id(request) or request["provider_id"] != manifest["provider_id"]
            or request["provider_version"] != manifest["provider_version"]):
        raise ValueError("acquisition identity or provider mismatch")
    if definition is not None:
        require_valid("InvestigationDefinition", definition)
        if (request["investigation_id"], request["investigation_version"]) != (definition["investigation_id"], definition["version"]):
            raise ValueError("investigation version mismatch")


def verify_checkpoint_descriptor(descriptor, blob, request, manifest):
    """Verify bytes and all host-owned bindings before any restore operation."""
    _check_request(request, manifest)
    require_valid("Checkpoint", descriptor)
    if (not isinstance(blob, bytes) or not 0 < len(blob) <= 8_000_000
            or hashlib.sha256(blob).hexdigest() != descriptor["sha256"]
            or descriptor["kind"] != manifest["restore"]
            or any(descriptor[k] != request[k] for k in
                   ("provider_id", "provider_version", "encounter_id", "profile_id", "profile_version", "seed"))
            or descriptor["source_revision"] > request["source_revision"]
            or descriptor["source_time_ms"] > request["source_time_ms"]):
        raise ValueError("checkpoint descriptor or bytes do not match request")


def validate_provider_result(result, request, manifest, definition, artifacts=None):
    """Reject unbound or incomplete candidates before Gate A may consider release."""
    _check_request(request, manifest, definition)
    require_valid("ProviderResult", result)
    for key in ("acquisition_id", "encounter_id", "source_revision", "source_time_ms", "provider_id", "provider_version"):
        if result[key] != request[key]:
            raise ValueError("provider result binding mismatch: " + key)
    if result["status"] != "available":
        if artifacts:
            raise ValueError("failed result has artifacts")
        return result
    expected = {r["code"]: r["unit"] for r in definition["requirements"] if r["provider_id"] == request["provider_id"]}
    outputs = {o["code"]: o["unit"] for o in manifest["outputs"]}
    if not expected or any(outputs.get(code) != unit for code, unit in expected.items()):
        raise ValueError("unavailable requested output")
    if definition["result_schema"] == "Observation":
        actual = {}
        if result["artifact_ids"]:
            raise ValueError("unexpected artifact")
        for obs in result["observations"]:
            code = obs["code"]["code"]
            if obs["code"]["system"] != "local" or code in actual:
                raise ValueError("duplicate or nonlocal observation")
            actual[code] = obs["unit"]
        if actual != expected:
            raise ValueError("observation outputs do not match investigation")
    else:
        if result["observations"] or artifacts is None or set(artifacts) != set(result["artifact_ids"]):
            raise ValueError("artifact manifests required")
        actual = {}
        sample_count = 0
        for aid, artifact in artifacts.items():
            require_valid("ArtifactManifest", artifact)
            if artifact["format"] in ("f32le", "u16le-volume", "u16le-cine"):
                if aid != waveform_artifact_id(artifact):
                    raise ValueError("waveform identity does not match metadata")
                sample_count += math.prod(artifact["shape"])
                if sample_count > manifest["resource_limits"]["max_samples"]:
                    raise ValueError("waveform sample limit exceeded")
            if (artifact["artifact_id"] != aid or artifact["visibility"] != "private" or artifact["released_at_ms"] is not None
                    or any(artifact[k] != request[k] for k in ("acquisition_id", "encounter_id", "source_revision"))
                    or artifact["acquired_at_ms"] != request["source_time_ms"]):
                raise ValueError("artifact binding mismatch")
            for channel in artifact["channels"]:
                if channel["code"] in actual:
                    raise ValueError("duplicate artifact channel")
                actual[channel["code"]] = channel["unit"]
        if actual != expected:
            raise ValueError("artifact outputs do not match investigation")
    if "checkpoint" in result:
        cp = result["checkpoint"]
        if (any(cp[k] != request[k] for k in ("profile_id", "profile_version", "seed"))
                or cp["kind"] != manifest["restore"]):
            raise ValueError("checkpoint profile, seed or restore mode mismatch")
    return result


class ConstantFixtureProvider:
    """Deterministic engineering double. It makes no physiological predictions.

    States are immutable candidates. No method writes to the authority or its clock.
    """
    def __init__(self, manifest):
        from copy import deepcopy
        require_valid("CapabilityManifest", manifest)
        if manifest["kind"] != "continuous" or manifest["restore"] != "serialized":
            raise ValueError("fixture requires a serializable continuous manifest")
        self._manifest = deepcopy(manifest)
        self._inputs = {p["code"]: dict(p) for p in manifest["inputs"]}
        self._outputs = {p["code"]: dict(p) for p in manifest["outputs"]}
        if any(code not in self._inputs or self._inputs[code]["unit"] != out["unit"]
               for code, out in self._outputs.items()):
            raise ValueError("constant fixture outputs must match inputs")

    def describe(self):
        import copy
        return copy.deepcopy(self._manifest)

    def _values(self, quantities):
        values = {}
        for item in quantities:
            require_valid("Quantity", item)
            code, unit, value = item["code"], item["unit"], item["value"]
            rule = self._inputs.get(code)
            if code in values or rule is None or rule["unit"] != unit or not rule["min"] <= value <= rule["max"]:
                raise ValueError("invalid fixture parameter: " + code)
            values[code] = (code, unit, value)
        if set(values) != set(self._inputs):
            raise ValueError("missing fixture parameter")
        return tuple(values[k] for k in sorted(values))

    def initialize(self, profile, seed):
        require_valid("PatientProfile", profile)
        if type(seed) is not int or not 0 <= seed <= 2147483647:
            raise ValueError("invalid seed")
        if self._manifest["provider_id"] not in profile["allowed_capabilities"]:
            raise ValueError("provider not allowed for profile")
        selected = [q for q in profile["initial_parameters"] if q["code"] in self._inputs]
        return CandidateState(self._manifest["provider_id"], self._manifest["provider_version"],
                              profile["profile_id"], profile["profile_version"], 0, seed, self._values(selected))

    def _check(self, state):
        if (not isinstance(state, CandidateState) or state.provider_id != self._manifest["provider_id"]
                or state.provider_version != self._manifest["provider_version"]
                or type(state.time_ms) is not int or not 0 <= state.time_ms <= 2147483647
                or type(state.seed) is not int or not 0 <= state.seed <= 2147483647):
            raise ValueError("candidate identity or time mismatch")
        require_valid("Identifier", state.profile_id)
        require_valid("Identifier", state.profile_version)
        self._values([dict(zip(("code", "unit", "value"), q)) for q in state.quantities])

    def propose_advance(self, state, target_ms):
        from dataclasses import replace
        self._check(state)
        if (type(target_ms) is not int or not state.time_ms <= target_ms <= 2147483647
                or target_ms - state.time_ms > self._manifest["resource_limits"]["max_advance_ms"]):
            raise ValueError("unsupported advance")
        return replace(state, time_ms=target_ms)

    def checkpoint(self, state):
        self._check(state)
        payload = {"provider_id": state.provider_id, "provider_version": state.provider_version,
                   "profile_id": state.profile_id, "profile_version": state.profile_version,
                   "time_ms": state.time_ms, "seed": state.seed,
                   "quantities": [dict(zip(("code", "unit", "value"), q)) for q in state.quantities]}
        return {"payload": payload, "sha256": canonical_sha256(payload)}

    def restore(self, checkpoint, profile, seed):
        initial = self.initialize(profile, seed)
        if not isinstance(checkpoint, dict) or set(checkpoint) != {"payload", "sha256"}:
            raise ValueError("invalid checkpoint envelope")
        p = checkpoint["payload"]
        if (not isinstance(p, dict) or set(p) != {"provider_id", "provider_version", "profile_id", "profile_version",
                "time_ms", "seed", "quantities"} or canonical_sha256(p) != checkpoint["sha256"]
                or any(p[key] != getattr(initial, key) for key in
                       ("provider_id", "provider_version", "profile_id", "profile_version", "seed"))):
            raise ValueError("checkpoint identity mismatch")
        quantities = self._values(p["quantities"])
        if quantities != initial.quantities:
            raise ValueError("constant fixture checkpoint changed parameters")
        restored = CandidateState(initial.provider_id, initial.provider_version, initial.profile_id,
                                  initial.profile_version, p["time_ms"], seed, quantities)
        self._check(restored)
        return restored

    def _check_state_request(self, state, request, definition=None):
        self._check(state)
        _check_request(request, self._manifest, definition)
        if any(getattr(state, k) != request[k] for k in
               ("provider_id", "provider_version", "profile_id", "profile_version", "seed")) or state.time_ms != request["source_time_ms"]:
            raise ValueError("candidate state does not match acquisition")

    def pack_checkpoint(self, state, request):
        self._check_state_request(state, request)
        binding = {k: request[k] for k in ("provider_id", "provider_version", "encounter_id", "profile_id",
                                            "profile_version", "source_revision", "source_time_ms", "seed")}
        envelope = {"schema": "fixture-checkpoint/1", "binding": binding, "state": self.checkpoint(state)}
        blob = json.dumps(envelope, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
        digest = hashlib.sha256(blob).hexdigest()
        descriptor = {"provider_id": state.provider_id, "provider_version": state.provider_version,
                      "kind": "serialized", "reference": "cp-" + digest, "sha256": digest,
                      "source_time_ms": state.time_ms, "seed": state.seed,
                      "encounter_id": request["encounter_id"], "source_revision": request["source_revision"],
                      "profile_id": state.profile_id, "profile_version": state.profile_version}
        verify_checkpoint_descriptor(descriptor, blob, request, self._manifest)
        return descriptor, blob

    def restore_packed_checkpoint(self, descriptor, blob, request, profile):
        verify_checkpoint_descriptor(descriptor, blob, request, self._manifest)
        try:
            envelope = json.loads(blob.decode("utf-8"))
            keys = ("provider_id", "provider_version", "encounter_id", "profile_id", "profile_version",
                    "source_revision", "source_time_ms", "seed")
            if (not isinstance(envelope, dict) or set(envelope) != {"schema", "binding", "state"}
                    or envelope["schema"] != "fixture-checkpoint/1"
                    or canonical_sha256(envelope["binding"]) != canonical_sha256({k: descriptor[k] for k in keys})):
                raise ValueError("checkpoint envelope binding mismatch")
            state = self.restore(envelope["state"], profile, request["seed"])
        except (UnicodeError, TypeError, KeyError, ValueError, OverflowError) as exc:
            raise ValueError("invalid checkpoint payload") from exc
        if (state.profile_id != request["profile_id"] or state.profile_version != request["profile_version"]
                or state.time_ms != descriptor["source_time_ms"]):
            raise ValueError("checkpoint payload does not match descriptor")
        return state

    def acquire(self, state, definition, request):
        self._check_state_request(state, request, definition)
        provider_id = self._manifest["provider_id"]
        values = {code: (unit, value) for code, unit, value in state.quantities}
        requirements = [r for r in definition["requirements"] if r["provider_id"] == provider_id]
        base = {
                "schema_version": 1, "provider_id": provider_id, "provider_version": state.provider_version,
                "acquisition_id": request["acquisition_id"], "encounter_id": request["encounter_id"],
                "source_revision": request["source_revision"], "source_time_ms": state.time_ms,
                "status": "unsupported", "observations": [], "artifact_ids": [], "warnings": []}
        if (definition["result_schema"] != "Observation" or not requirements or
                any(r["code"] not in self._outputs or self._outputs[r["code"]]["unit"] != r["unit"] for r in requirements)):
            base["warnings"] = ["Requirement unavailable"]
            return validate_provider_result(base, request, self._manifest, definition)
        observations = []
        for r in requirements:
            unit, value = values[r["code"]]
            identity = [request["acquisition_id"], r["code"]]
            observations.append(require_valid("Observation", {
                "schema_version": 1, "observation_id": "obs-" + canonical_sha256(identity)[:32],
                "acquisition_id": request["acquisition_id"], "encounter_id": request["encounter_id"],
                "source_revision": request["source_revision"],
                "code": {"system": "local", "code": r["code"]}, "value": value, "unit": unit,
                "observed_at_ms": state.time_ms, "acquired_at_ms": state.time_ms, "released_at_ms": None,
                "status": "available", "quality": "engineering_only", "provenance_id": "prov-fixture",
                "uncertainty": None}))
        base.update(status="available", observations=observations)
        return validate_provider_result(base, request, self._manifest, definition)
