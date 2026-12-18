"""Validate persisted Pulse metadata without loading the native runtime."""
import copy
from types import SimpleNamespace
import unittest
from pulse_adapter import metadata, valid_checkpoint


class PulseDescriptorTests(unittest.TestCase):
    def setUp(self):
        self.play = {"playthrough_id": "p", "case_version_id": "case:v1", "revision": 3, "elapsed_ms": 41}
        self.blob = b"checkpoint fixture"
        self.meta = metadata(self.play, SimpleNamespace(source_ms=40, values=[72, 115, 75, 12]), self.blob)

    def test_requires_exact_supported_version_and_binding(self):
        self.assertTrue(valid_checkpoint(self.meta, self.blob, self.play))
        for key, value in (("schema", "pulse-continuation/2"), ("adapter_version", "other"),
                           ("engine_pin", "other"), ("revision", True), ("source_time_ms", 41),
                           ("remainder_ms", 2), ("playthrough_id", "other"), ("values", [True, 1, 2, 3])):
            with self.subTest(key=key):
                self.assertFalse(valid_checkpoint({**self.meta, key: value}, self.blob, self.play))
        missing = dict(self.meta)
        del missing["schema"]
        self.assertFalse(valid_checkpoint(missing, self.blob, self.play))
        self.assertFalse(valid_checkpoint(self.meta, self.blob + b"changed", self.play))
        self.assertFalse(valid_checkpoint({**self.meta, "unexpected": 1}, self.blob, self.play))


if __name__ == "__main__":
    unittest.main()
