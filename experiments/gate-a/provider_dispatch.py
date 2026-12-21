"""Opt-in Gate A dispatch for the pinned, nonclinical engineering provider."""
from __future__ import annotations

import base64
from copy import deepcopy
import json
import math
from pathlib import Path

from contracts.platform_v1 import canonical_sha256, require_valid
from contracts.provider import ConstantFixtureProvider, make_acquisition_request, validate_provider_result
from contracts.registry import Registry
from waveform_store import encode_waveform
from artifact_store import public_manifest, validate_artifact_manifest, verify_artifact

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "engineering" / "provider-dispatch-v1.json"


class EngineeringWaveformProvider(ConstantFixtureProvider):
    """A repeatable signal fixture. No clinical or ECG interpretation is implied."""
    def acquire_bundle(self, state, definition, request):
        if definition["result_schema"] == "Observation":
            return self.acquire(state, definition, request), {}
        self._check_state_request(state, request, definition)
        values = {code: (unit, value) for code, unit, value in state.quantities}
        requirements = [r for r in definition["requirements"] if r["provider_id"] == state.provider_id]
        if (not requirements or any(r["code"] not in values or values[r["code"]][0] != r["unit"]
                                    for r in requirements)):
            raise ValueError("unsupported waveform outputs")
        if state.time_ms < 1000 or len(requirements) * 100 > self._manifest["resource_limits"]["max_samples"]:
            raise ValueError("waveform window unavailable")
        channels = [{"code": r["code"], "label": r["code"], "unit": r["unit"], "scale": 1, "offset": 0}
                    for r in requirements]
        phase = (state.seed % 100) / 100 * 2 * math.pi
        rows = [[values[r["code"]][1] * math.sin(2 * math.pi * 2 * i / 100 + phase + j * math.pi / 4)
                 for j, r in enumerate(requirements)] for i in range(100)]
        manifest, data = encode_waveform(rows, channels, request=request,
            sampling={"sample_rate_hz": 100, "start_ms": state.time_ms - 1000, "duration_ms": 1000},
            provenance_id="prov-waveform-fixture")
        result = {"schema_version": 1, "provider_id": state.provider_id, "provider_version": state.provider_version,
            "acquisition_id": request["acquisition_id"], "encounter_id": request["encounter_id"],
            "source_revision": request["source_revision"], "source_time_ms": state.time_ms,
            "status": "available", "observations": [], "artifact_ids": [manifest["artifact_id"]], "warnings": []}
        artifacts = {manifest["artifact_id"]: (manifest, data)}
        validate_provider_result(result, request, self._manifest, definition, {manifest["artifact_id"]: manifest})
        return result, artifacts


class EngineeringDispatcher:
    """Trusted configuration only. All transitions are committed by Gate A."""
    def __init__(self, *, fixture=FIXTURE, configuration_id="waveform-1",
                 provider_class=EngineeringWaveformProvider, anchor=("engineering_snapshot", "1")):
        self.configuration_id = configuration_id
        document = json.loads(fixture.read_text(encoding="utf-8"))
        self.registry = Registry(document)
        self.identity = canonical_sha256(document)
        compiled = self.registry.compile(configuration_id)
        self.profile = compiled["profile"]
        self.manifest = compiled["providers"][0]
        self.provider = provider_class(self.manifest)
        self.anchor = self.registry.investigations[anchor]

    def for_configuration(self, configuration_id):
        if configuration_id != self.configuration_id:
            raise ValueError("unknown waveform configuration")
        return self

    def _anchor_request(self, state, encounter_id, revision):
        return make_acquisition_request(state, self.anchor, encounter_id, revision)

    def initialize(self, encounter_id, revision, seed=7):
        state = self.provider.initialize(self.profile, seed)
        descriptor, blob = self.provider.pack_checkpoint(state, self._anchor_request(state, encounter_id, revision))
        return {"configuration_id": self.configuration_id, "registry_sha256": self.identity, "seed": seed,
                "checkpoints": {state.provider_id: self._packed(descriptor, blob)}, "orders": {}}

    @staticmethod
    def _packed(descriptor, blob):
        return {"descriptor": descriptor, "blob_b64": base64.b64encode(blob).decode("ascii")}

    def restore(self, platform, encounter_id, revision, time_ms):
        if (platform["configuration_id"] != self.configuration_id or platform["registry_sha256"] != self.identity
                or set(platform["checkpoints"]) != {self.manifest["provider_id"]}):
            raise ValueError("provider configuration changed")
        packed = platform["checkpoints"][self.manifest["provider_id"]]
        descriptor = packed["descriptor"]
        if (descriptor["source_revision"] != revision or descriptor["source_time_ms"] != time_ms
                or descriptor["encounter_id"] != encounter_id):
            raise ValueError("checkpoint is not at the committed boundary")
        blob = base64.b64decode(packed["blob_b64"], validate=True)
        self._validate_orders(platform, encounter_id, revision, time_ms)
        request = {"schema_version": 1, "encounter_id": encounter_id, "source_revision": revision,
                   "source_time_ms": time_ms, "profile_id": self.profile["profile_id"],
                   "profile_version": self.profile["profile_version"], "seed": platform["seed"],
                   "investigation_id": self.anchor["investigation_id"], "investigation_version": self.anchor["version"],
                   "provider_id": self.manifest["provider_id"], "provider_version": self.manifest["provider_version"]}
        from contracts.provider import acquisition_id
        request["acquisition_id"] = acquisition_id(request)
        return self.provider.restore_packed_checkpoint(descriptor, blob, request, self.profile)

    def _validate_orders(self, platform, encounter_id, revision, time_ms):
        """Check persisted request, version, result and release bindings on recovery."""
        orders = platform["orders"]
        if not isinstance(orders, dict) or len(orders) > 64:
            raise ValueError("invalid persisted orders")
        for order_id, order in orders.items():
            require_valid("Identifier", order_id)
            definition = self.definition(order["investigation_id"], order["version"])
            if definition is None or order["status"] not in {"ordered", "processing", "released", "cancelled", "failed", "unavailable"}:
                raise ValueError("unknown persisted investigation or status")
            start = order["ordered_at_ms"]
            capture = start + definition["collection_delay_ms"]
            process = capture + definition["processing_delay_ms"]
            release = process + definition["release_delay_ms"]
            if (type(start) is not int or not 0 <= start <= time_ms or
                    (order["capture_at_ms"], order["process_at_ms"], order["release_at_ms"]) != (capture, process, release)):
                raise ValueError("persisted order timing mismatch")
            if order["result"] is None:
                if order["status"] not in {"ordered", "cancelled"} or order["manifests"] or order["validated"]:
                    raise ValueError("missing persisted result")
                continue
            request = order["request"]
            if (request.get("order_id") != order_id or request["encounter_id"] != encounter_id or
                    request["source_time_ms"] != capture or not 0 <= request["source_revision"] <= revision or
                    request["profile_id"] != self.profile["profile_id"] or
                    request["profile_version"] != self.profile["profile_version"] or
                    request["seed"] != platform["seed"] or
                    request["investigation_id"] != definition["investigation_id"] or
                    request["investigation_version"] != definition["version"]):
                raise ValueError("persisted acquisition binding mismatch")
            if order["status"] in {"failed", "unavailable"}:
                if (order["status"] != self.failure_status(definition) or order["validated"] or
                        order["manifests"] or order["result"]["status"] == "available" or capture > time_ms):
                    raise ValueError("persisted provider failure mismatch")
                validate_provider_result(order["result"], request, self.manifest, definition, {})
                continue
            if order["status"] == "ordered" or capture > time_ms:
                raise ValueError("persisted acquisition is premature")
            result = deepcopy(order["result"])
            manifests = deepcopy(order["manifests"])
            released = order["status"] == "released"
            if released and (not order["validated"] or time_ms < release):
                raise ValueError("persisted release is premature")
            if order["status"] != "cancelled" and order["validated"] != (time_ms >= process):
                raise ValueError("persisted processing boundary mismatch")
            for observation in result["observations"]:
                if released:
                    if observation["released_at_ms"] is None or not release <= observation["released_at_ms"] <= time_ms:
                        raise ValueError("persisted observation release mismatch")
                    observation["released_at_ms"] = None
                elif observation["released_at_ms"] is not None:
                    raise ValueError("private observation was released")
            for manifest in manifests.values():
                validate_artifact_manifest(manifest)
                if released:
                    if (manifest["visibility"] != "released" or manifest["released_at_ms"] is None or
                            not release <= manifest["released_at_ms"] <= time_ms):
                        raise ValueError("persisted waveform release mismatch")
                    manifest.update(visibility="private", released_at_ms=None)
            validate_provider_result(result, request, self.manifest, definition, manifests)
            self._validate_artifact_sources(definition, request, manifests)

    def _validate_artifact_sources(self, definition, request, manifests):
        check = getattr(self.provider, "validate_artifacts", None)
        if check is not None:
            check(definition, request, manifests)
        if any((m["provenance_id"],) not in self.registry.provenance for m in manifests.values()):
            raise ValueError("unregistered waveform provenance")

    @staticmethod
    def failure_status(definition):
        return "failed" if definition["failure_disposition"] == "processing_failed" else "unavailable"

    def checkpoint(self, platform, state, encounter_id, revision):
        descriptor, blob = self.provider.pack_checkpoint(state, self._anchor_request(state, encounter_id, revision))
        platform["checkpoints"][state.provider_id] = self._packed(descriptor, blob)

    def definition(self, investigation_id, version):
        definition = self.registry.investigations.get((investigation_id, version))
        if (definition is None or self.registry.explain(self.configuration_id, investigation_id, version)["status"] != "available"
                or {r["provider_id"] for r in definition["requirements"]} != {self.manifest["provider_id"]}):
            return None
        return definition

    def catalog(self):
        """Return only runnable, automatically released investigations for the player."""
        return [
            {key: definition[key] for key in
             ("investigation_id", "version", "label", "method", "result_schema",
              "collection_delay_ms", "processing_delay_ms", "release_delay_ms")}
            for (investigation, version), definition in sorted(self.registry.investigations.items())
            if definition["release_policy"] == "automatic" and self.definition(investigation, version) is not None
        ]

    def acquire(self, state, definition, encounter_id, revision, order_id):
        request = make_acquisition_request(state, definition, encounter_id, revision, order_id=order_id)
        try:
            result, artifacts = self.provider.acquire_bundle(state, definition, request)
        except Exception:
            # Convert provider execution failures into a bound, terminal result.
            # Validation below still rejects malformed or mismatched returned data.
            result = {"schema_version": 1, **{key: request[key] for key in
                      ("provider_id", "provider_version", "acquisition_id", "encounter_id",
                       "source_revision", "source_time_ms")},
                      "status": "processing_failed", "observations": [], "artifact_ids": [],
                      "warnings": ["Provider execution failed"]}
            artifacts = {}
        validate_provider_result(result, request, self.manifest, definition,
                                 {key: pair[0] for key, pair in artifacts.items()})
        if result["status"] == "available":
            self._validate_artifact_sources(definition, request, {key: pair[0] for key, pair in artifacts.items()})
        for manifest, data in artifacts.values():
            verify_artifact(manifest, data)
        return request, result, artifacts

    @staticmethod
    def release(order, time_ms):
        if order["status"] != "processing" or time_ms < order["release_at_ms"]:
            raise ValueError("result is not eligible")
        for observation in order["result"]["observations"]:
            observation["released_at_ms"] = time_ms
        for manifest in order["manifests"].values():
            manifest["visibility"] = "released"
            manifest["released_at_ms"] = time_ms
            require_valid("ArtifactManifest", manifest)
        order["status"] = "released"

    @staticmethod
    def projection(platform, encounter_id, revision, time_ms, status):
        orders, observations, artifacts = [], [], []
        for order_id, order in platform["orders"].items():
            public_order = {"order_id": order_id, "investigation_id": order["investigation_id"],
                            "status": order["status"], "ordered_at_ms": order["ordered_at_ms"]}
            if order["status"] == "released":
                public_order["artifact_ids"] = sorted(order["manifests"])
                public_order["observation_ids"] = [obs["observation_id"] for obs in order["result"]["observations"]]
                for obs in order["result"]["observations"]:
                    observations.append({key: obs[key] for key in
                        ("observation_id", "code", "value", "unit", "observed_at_ms", "acquired_at_ms",
                         "released_at_ms", "status", "quality")})
                artifacts.extend(public_manifest(m) for m in order["manifests"].values())
            orders.append(public_order)
        return require_valid("PublicProjection", {"schema_version": 1, "encounter_id": encounter_id,
            "revision": revision, "time_ms": time_ms, "status": "active" if status == "active" else "complete",
            "observations": observations, "artifacts": artifacts, "orders": orders, "allowed_actions": []})


class WaveformDispatchers:
    """Select a trusted, versioned dispatcher using the persisted configuration."""
    def __init__(self):
        from waveform_adapters import AdapterWaveformProvider
        from engineering_investigations import EngineeringInvestigationProvider
        from advanced_investigations import AdvancedInvestigationProvider
        from reference_investigations import ReferenceInvestigationProvider
        from ptb_xl import PTBXLReferenceProvider
        self.dispatchers = {
            "waveform-1": EngineeringDispatcher(),
            "waveform-adapters-1": EngineeringDispatcher(
                fixture=FIXTURE.with_name("waveform-adapters-v1.json"),
                configuration_id="waveform-adapters-1", provider_class=AdapterWaveformProvider,
                anchor=("engineering_generated_leads", "1")),
            "investigations-1": EngineeringDispatcher(
                fixture=FIXTURE.with_name("investigations-v1.json"), configuration_id="investigations-1",
                provider_class=EngineeringInvestigationProvider, anchor=("engineering_image_stack", "1")),
            "reference-data-1": EngineeringDispatcher(
                fixture=FIXTURE.with_name("reference-data-v1.json"), configuration_id="reference-data-1",
                provider_class=ReferenceInvestigationProvider, anchor=("engineering_image_stack", "1")),
            "ptb-xl-1": EngineeringDispatcher(
                fixture=FIXTURE.with_name("ptb-xl-v1.json"), configuration_id="ptb-xl-1",
                provider_class=PTBXLReferenceProvider, anchor=("engineering_image_stack", "1")),
            "investigations-2": EngineeringDispatcher(
                fixture=FIXTURE.with_name("investigations-v2.json"), configuration_id="investigations-2",
                provider_class=AdvancedInvestigationProvider, anchor=("engineering_image_stack", "1")),
        }

    def for_configuration(self, configuration_id):
        if not isinstance(configuration_id, str) or configuration_id not in self.dispatchers:
            raise ValueError("unknown waveform configuration")
        return self.dispatchers[configuration_id]

    def catalog(self):
        import shutil
        from waveform_adapters import wfdb_available
        rows = self.dispatchers["waveform-1"].catalog()
        for row in self.dispatchers["waveform-adapters-1"].catalog():
            available = (shutil.which("node") is not None if row["investigation_id"] == "engineering_generated_leads"
                         else wfdb_available())
            if available:
                rows.append({**row, "configuration_id": "waveform-adapters-1"})
        rows.extend({**row, "configuration_id": "investigations-1"}
                    for row in self.dispatchers["investigations-1"].catalog())
        rows.extend({**row, "configuration_id": "investigations-2"}
                    for row in self.dispatchers["investigations-2"].catalog())
        rows.extend({**row, "configuration_id": "reference-data-1"}
                    for row in self.dispatchers["reference-data-1"].catalog())
        rows.extend({**row, "configuration_id": "ptb-xl-1"}
                    for row in self.dispatchers["ptb-xl-1"].catalog())
        return rows
