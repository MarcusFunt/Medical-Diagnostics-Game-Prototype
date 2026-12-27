"""Trusted, version-pinned registry and ownership checks."""
from __future__ import annotations

from copy import deepcopy
from .platform_v1 import require_valid


class MissingProfileInput(ValueError):
    """A selected provider cannot start with the supplied profile."""

    def __init__(self, code):
        super().__init__("profile input or unit mismatch: " + code)
        self.code = code


def _index(rows, kind, fields):
    result = {}
    for row in rows:
        require_valid(kind, row)
        key = tuple(row[field] for field in fields)
        if key in result:
            raise ValueError("duplicate " + kind + ": " + str(key))
        result[key] = deepcopy(row)
    return result


class Registry:
    """Construct only from trusted setup data. No player-supplied paths or executables."""
    def __init__(self, document):
        if type(document.get("schema_version")) is not int or document["schema_version"] != 1:
            raise ValueError("unsupported registry version")
        self.profiles = _index(document["profiles"], "PatientProfile", ("profile_id", "profile_version"))
        self.providers = _index(document["providers"], "CapabilityManifest", ("provider_id", "provider_version"))
        self.investigations = _index(document["investigations"], "InvestigationDefinition", ("investigation_id", "version"))
        self.configurations = _index(document["configurations"], "Configuration", ("configuration_id",))
        self.provenance = _index(document["provenance"], "Provenance", ("provenance_id",))
        for profile in self.profiles.values():
            if (profile["provenance_id"],) not in self.provenance:
                raise ValueError("unknown profile provenance")
        for definition in self.investigations.values():
            seen = set()
            for requirement in definition["requirements"]:
                key = (requirement["provider_id"], requirement["code"])
                if key in seen:
                    raise ValueError("duplicate investigation requirement")
                seen.add(key)
                if not any(pid == key[0] and any(o["code"] == key[1] and o["unit"] == requirement["unit"]
                           for o in manifest["outputs"]) for (pid, _), manifest in self.providers.items()):
                    raise ValueError("unknown investigation output or unit: " + key[1])
        for (config_id,) in self.configurations:
            self.compile(config_id)

    def compile(self, configuration_id):
        config = self.configurations.get((configuration_id,))
        if config is None:
            raise ValueError("unknown configuration")
        profile = self.profiles.get((config["profile_id"], config["profile_version"]))
        if profile is None:
            raise ValueError("unknown profile version")
        selected = {}
        parameters = {p["code"]: p for p in profile["initial_parameters"]}
        for pin in config["providers"]:
            pid, version = pin["provider_id"], pin["provider_version"]
            if pid in selected or pid not in profile["allowed_capabilities"]:
                raise ValueError("duplicate or disallowed provider: " + pid)
            manifest = self.providers.get((pid, version))
            if manifest is None:
                raise ValueError("unknown provider version: " + pid)
            if manifest["kind"] == "continuous" and manifest["restore"] == "unsupported":
                raise ValueError("continuous provider cannot restore: " + pid)
            for rule in manifest["inputs"]:
                parameter = parameters.get(rule["code"])
                if parameter is None:
                    raise MissingProfileInput(rule["code"])
                if (parameter["unit"] != rule["unit"]
                        or not rule["min"] <= parameter["value"] <= rule["max"]):
                    raise ValueError("profile input or unit mismatch: " + rule["code"])
            selected[pid] = manifest

        order, visiting, done = [], set(), set()

        def visit(pid):
            if pid in done:
                return
            if pid in visiting:
                raise ValueError("provider dependency cycle")
            if pid not in selected:
                raise ValueError("missing provider dependency: " + pid)
            visiting.add(pid)
            for dep in selected[pid]["dependencies"]:
                visit(dep)
            visiting.remove(pid)
            done.add(pid)
            order.append(pid)

        for pid in selected:
            visit(pid)
        owners = {}
        for owner in config["owners"]:
            code, pid, unit = owner["code"], owner["provider_id"], owner["unit"]
            if code in owners:
                raise ValueError("duplicate owner: " + code)
            outputs = {} if pid not in selected else {x["code"]: x["unit"] for x in selected[pid]["outputs"]}
            if outputs.get(code) != unit:
                raise ValueError("owner output or unit mismatch: " + code)
            owners[code] = (pid, unit)
        for pid, manifest in selected.items():
            for output in manifest["outputs"]:
                if owners.get(output["code"]) != (pid, output["unit"]):
                    raise ValueError("unowned or competing output: " + output["code"])
        return deepcopy({"profile": profile, "providers": [selected[p] for p in order],
                         "owners": owners, "configuration_id": configuration_id})

    def explain(self, configuration_id, investigation_id, version):
        compiled = self.compile(configuration_id)
        definition = self.investigations.get((investigation_id, version))
        if definition is None:
            return {"status": "unsupported", "reasons": ["investigation_not_registered"]}
        providers = {p["provider_id"] for p in compiled["providers"]}
        reasons = []
        for r in definition["requirements"]:
            if r["provider_id"] not in providers:
                reasons.append("provider_not_selected:" + r["provider_id"])
            elif compiled["owners"].get(r["code"]) != (r["provider_id"], r["unit"]):
                reasons.append("owner_or_unit_mismatch:" + r["code"])
        return {"status": "unavailable" if reasons else "available", "reasons": reasons}

    @classmethod
    def preflight(cls, document, configuration_id, investigation_id, version):
        """Explain availability without making an incomplete configuration executable.

        Malformed documents and incompatible units still raise validation errors.
        """
        try:
            registry = cls(document)
        except MissingProfileInput as exc:
            return {"status": "unavailable", "reasons": ["missing_profile_input:" + exc.code]}
        return registry.explain(configuration_id, investigation_id, version)
