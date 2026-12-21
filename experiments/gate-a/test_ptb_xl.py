"""Recorded PTB-XL provenance, calibration, integrity and Gate A lifecycle."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor, Command
from provider_dispatch import WaveformDispatchers
from waveform_store import decode_waveform
from workers import StubWorker
import ptb_xl


class PTBXLTests(unittest.TestCase):
    def test_pins_calibration_and_metadata(self):
        manifest = json.loads((ptb_xl.ROOT / "sources.json").read_text())
        self.assertEqual(manifest["license"], "CC BY 4.0")
        for record in manifest["records"]:
            key = record["investigation_id"]
            rows = ptb_xl.load_record(key)
            self.assertEqual((len(rows), len(rows[0])), (1000, 12))
            self.assertEqual(record["lead_order"], list(ptb_xl.LEADS))
            self.assertEqual(record["samples_sha256"], ptb_xl.RECORDS[key]["dat_sha256"])
        self.assertEqual(ptb_xl.load_record("ptb_xl_00001_lr")[0][:3], [-.119, -.055, .064])

    def test_header_data_and_calibration_fail_closed(self):
        spec = ptb_xl.RECORDS["ptb_xl_00001_lr"]
        header = (ptb_xl.ROOT / "00001_lr.hea").read_bytes()
        data = (ptb_xl.ROOT / "00001_lr.dat").read_bytes()
        for bad_header, bad_data in ((header.replace(b"1000.0(0)/mV", b"500.0(0)/mV", 1), data),
                                     (header, data[:-1]), (header, bytes([data[0] ^ 1]) + data[1:]),
                                     (header.replace(b"00001_lr 12", b"00002_lr 12", 1), data)):
            with self.assertRaises(ValueError):
                ptb_xl.parse_record(bad_header, bad_data, spec["record"])
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "00001_lr.hea").write_bytes(header)
            (root / "00001_lr.dat").write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
            with self.assertRaises(ValueError):
                ptb_xl.load_record("ptb_xl_00001_lr", root)

    def test_provider_rejects_source_or_calibration_substitution(self):
        d = WaveformDispatchers().for_configuration("ptb-xl-1")
        s = d.provider.propose_advance(d.provider.initialize(d.profile, 7), 12000)
        for key in ptb_xl.RECORDS:
            request, result, artifacts = d.acquire(s, d.definition(key, "1"), "play", 1, "order")
            m, data = next(iter(artifacts.values()))
            self.assertEqual(result["status"], "available")
            self.assertEqual(len(decode_waveform(m, data)), 1000)
            for field, value in (("sha256", "0" * 64), ("provenance_id", "other"), ("shape", [1000, 11])):
                changed = deepcopy(m)
                changed[field] = value
                with self.assertRaises(ValueError):
                    d.provider.validate_artifacts(d.definition(key, "1"), request, {m["artifact_id"]: changed})
            changed = deepcopy(m)
            changed["channels"][0]["unit"] = "uV"
            with self.assertRaises(ValueError):
                d.provider.validate_artifacts(d.definition(key, "1"), request, {m["artifact_id"]: changed})

    def test_release_restart_and_cite_without_pulse(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "db.sqlite3"
            actor = Actor("learner", "learner")
            def reopen():
                return SQLiteAuthority(db, worker=StubWorker(auto_prepare=True), demo_release=True,
                                       player_safe=True, provider_dispatch=WaveformDispatchers())
            authority = reopen()
            def execute(kind, target, revision, payload, ident):
                return authority.execute(actor, Command(ident, target, revision, kind, payload))
            self.assertEqual(execute("generate_case", "catalog", None,
                {"case_id": "Fixture-A", "mandatory_evidence": True}, "gen").status, "committed")
            self.assertEqual(execute("start_playthrough", "case:Fixture-A", None,
                {"playthrough_id": "play", "provider_configuration": "ptb-xl-1"}, "start").status, "committed")
            for revision, key in enumerate(ptb_xl.RECORDS):
                self.assertEqual(execute("order_platform_investigation", "play", revision,
                    {"order_id": "order-" + key, "investigation_id": key, "version": "1"}, key).status, "committed")
            self.assertEqual(execute("wait", "play", 2, {"duration_ms": 12000}, "wait").status, "committed")
            authority = reopen()
            projection = authority.project(actor, "play")
            artifacts = projection.data["platform"]["artifacts"]
            self.assertEqual(len(artifacts), 2)
            ids = [m["artifact_id"] for m in artifacts]
            for m in artifacts:
                self.assertEqual(m["shape"], [1000, 12])
                self.assertEqual(m["sampling"]["sample_rate_hz"], 100)
                access = authority.read_waveform(actor, "play", m["artifact_id"])
                self.assertEqual(hashlib.sha256(access.artifact["data"]).hexdigest(), m["sha256"])
                self.assertEqual(authority.read_waveform(Actor("other", "learner"), "play", m["artifact_id"]).status, "forbidden")
            self.assertEqual(execute("submit_diagnosis", "play", 3, {"leading_diagnosis": "DX-A",
                "differential": ["DX-A"], "evidence_ids": ids}, "submit").status, "committed")
            self.assertTrue(execute("submit_diagnosis", "play", 3, {"leading_diagnosis": "DX-A",
                "differential": ["DX-A"], "evidence_ids": ids}, "submit").replayed)


if __name__ == "__main__":
    unittest.main()
