import json
from pathlib import Path
import unittest

from contracts.platform_v1 import validate
from contracts.provider import acquisition_id, validate_provider_result

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/engineering/waveform-contract-v1.json"


class WaveformContractTests(unittest.TestCase):
    def test_shared_contracts(self):
        for case in json.loads(FIXTURE.read_text(encoding="utf-8"))["cases"]:
            with self.subTest(case=case):
                self.assertEqual(not validate(case["kind"], case["value"]), case["valid"])

    def test_order_identity_is_bound(self):
        request = json.loads(FIXTURE.read_text(encoding="utf-8"))["request"]
        self.assertEqual(acquisition_id(request), request["acquisition_id"])
        self.assertNotEqual(acquisition_id({**request, "order_id": "order-2"}), request["acquisition_id"])

    def test_failed_result_cannot_carry_artifact_manifests(self):
        path = FIXTURE.with_name("acquisition-binding-v1.json")
        fixture = json.loads(path.read_text(encoding="utf-8"))
        result = {**fixture["result"], "status": "unavailable", "observations": [], "artifact_ids": []}
        result.pop("checkpoint", None)
        with self.assertRaises(ValueError):
            validate_provider_result(result, fixture["request"], fixture["manifest"], fixture["definition"],
                                     {"unexpected": {}})

    def test_waveform_result_rejects_changed_calibration(self):
        fixture = json.loads(FIXTURE.with_name("acquisition-binding-v1.json").read_text(encoding="utf-8"))
        artifact = json.loads(FIXTURE.read_text(encoding="utf-8"))["identity_vector"]
        result = {**fixture["result"], "observations": [], "artifact_ids": [artifact["artifact_id"]]}
        definition = {**fixture["definition"], "result_schema": "ArtifactManifest"}
        args = (result, fixture["request"], fixture["manifest"], definition)
        validate_provider_result(*args, {artifact["artifact_id"]: artifact})
        limited = {**fixture["manifest"], "resource_limits": {**fixture["manifest"]["resource_limits"], "max_samples": 1}}
        with self.assertRaises(ValueError):
            validate_provider_result(result, fixture["request"], limited, definition, {artifact["artifact_id"]: artifact})
        artifact["channels"][0]["scale"] = 2
        with self.assertRaises(ValueError):
            validate_provider_result(*args, {artifact["artifact_id"]: artifact})
