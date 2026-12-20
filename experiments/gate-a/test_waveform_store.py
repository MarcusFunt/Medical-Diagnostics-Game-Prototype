"""Independent contract tests for generic waveform storage."""
import hashlib
import math
import sqlite3
import struct
import unittest

from waveform_store import (create_tables, decode_waveform, encode_waveform, get,
                            public_manifest, put, verify_waveform)


class WaveformStoreTests(unittest.TestCase):
    def setUp(self):
        self.request = {"acquisition_id":"acq-1", "encounter_id":"enc-1", "source_revision":2,
                        "source_time_ms":1000}
        self.channels = [{"code":"a", "label":"A", "unit":"mV", "scale":2, "offset":1},
                         {"code":"b", "label":"B", "unit":"uV", "scale":0.5, "offset":-1}]
        self.sampling = {"sample_rate_hz":2, "start_ms":0, "duration_ms":1000}
        self.manifest, self.data = encode_waveform([[1, 2], [-3, 4]], self.channels,
            request=self.request, sampling=self.sampling, provenance_id="prov-1")

    def test_frame_major_little_endian_and_calibration(self):
        self.assertEqual(self.data, struct.pack("<ffff", 1, 2, -3, 4))
        self.assertEqual(decode_waveform(self.manifest, self.data), [(3, 0), (-5, 1)])
        self.assertEqual(self.manifest["sha256"], hashlib.sha256(self.data).hexdigest())
        with self.assertRaises(ValueError):
            public_manifest(self.manifest)
        self.manifest.update(visibility="released", released_at_ms=2000)
        public = public_manifest(self.manifest)
        self.assertEqual(decode_waveform(public, self.data), [(3, 0), (-5, 1)])
        self.assertEqual(public["acquired_at_ms"], 1000)
        self.assertEqual(public["released_at_ms"], 2000)
        self.assertNotIn("provenance_id", public)
        self.assertNotIn("acquisition_id", public)

    def test_reject_invalid_samples_timing_and_corruption(self):
        for rows in ([[float("nan"), 1], [1, 2]], [[float("inf"), 1], [1, 2]], [[True, 1], [1, 2]],
                     [[1], [1, 2]], [[1e100, 1], [1, 2]], [[10**400, 1], [1, 2]]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                encode_waveform(rows, self.channels, request=self.request, sampling=self.sampling, provenance_id="prov-1")
        for patch in ({"sha256":"0"*64}, {"byte_length":12}, {"sampling":{**self.sampling, "duration_ms":500}},
                      {"sampling":{**self.sampling, "start_ms":1}}, {"channels":[{**self.channels[0],"scale":0}, self.channels[1]]}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                verify_waveform({**self.manifest, **patch}, self.data)
        bad = struct.pack("<ffff", math.nan, 2, -3, 4)
        with self.assertRaises(ValueError):
            verify_waveform({**self.manifest, "sha256":hashlib.sha256(bad).hexdigest()}, bad)
        with self.assertRaises(ValueError):
            verify_waveform(self.manifest, self.data[:-1])

    def test_content_addressed_deduplication_and_corruption(self):
        with sqlite3.connect(":memory:") as c:
            create_tables(c)
            put(c, self.manifest, self.data)
            put(c, self.manifest, self.data)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM waveform_blobs").fetchone()[0], 1)
            self.assertEqual(get(c, self.manifest), self.data)
            c.execute("UPDATE waveform_blobs SET payload=?", (b"bad",))
            with self.assertRaises(ValueError):
                get(c, self.manifest)
            with self.assertRaises(ValueError):
                put(c, self.manifest, self.data)

    def test_artifact_identity_binds_calibration_and_provenance(self):
        channels = [dict(c) for c in self.channels]
        channels[0]["scale"] = 3
        other, data = encode_waveform([[1, 2], [-3, 4]], channels,
            request=self.request, sampling=self.sampling, provenance_id="prov-1")
        self.assertEqual(data, self.data)
        self.assertNotEqual(other["artifact_id"], self.manifest["artifact_id"])
        changed_provenance, _ = encode_waveform([[1, 2], [-3, 4]], self.channels,
            request=self.request, sampling=self.sampling, provenance_id="prov-2")
        self.assertNotEqual(changed_provenance["artifact_id"], self.manifest["artifact_id"])
        with self.assertRaises(ValueError):
            verify_waveform({**self.manifest, "channels": channels}, self.data)
