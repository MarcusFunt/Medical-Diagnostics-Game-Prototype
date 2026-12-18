import json
from pathlib import Path
import unittest

from contracts.platform_v1 import validate
from contracts.provider import acquisition_id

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
