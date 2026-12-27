"""Retired whole-body saves are explicitly unsupported and never reinterpreted."""
from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor, Command
import clinical_cases as clinical
import patient_state as patient
import whole_body_cases as whole


@contextmanager
def corrected_live_model(factor, *, flip_symptom=None):
    """Stand in for a later correction to the live physiological model.

    `factor` scales the haemoglobin and the heart rate, standing for a
    corrected measurement and a corrected vital sign. `flip_symptom` turns one
    symptom on or off, standing for a corrected threshold: that is what moves a
    patient's own answers and an examination's findings.
    """
    import body_model

    original = body_model.evaluate

    def corrected(mechanisms, baselines=None):
        composition = original(mechanisms, baselines)
        values = dict(composition.values)
        values["haemoglobin"] = values["haemoglobin"] * factor
        values["heart_rate"] = values["heart_rate"] * factor
        if flip_symptom is not None:
            name, level = flip_symptom
            values[name] = level
        return composition.__class__(**{**composition.__dict__, "values": values})

    body_model.evaluate = corrected
    try:
        yield
    finally:
        body_model.evaluate = original


class RetirementTests(unittest.TestCase):
    def test_retired_version_cannot_generate_or_replay(self):
        self.assertIn(whole.VERSION, patient.RETIRED_MODELS)
        self.assertNotIn(whole.VERSION, patient.SUPPORTED_MODELS)
        for replay in (False, True):
            with self.assertRaisesRegex(ValueError, "unsupported model version"):
                clinical.make_case(0, whole.VERSION, replay=replay)
        self.assertIn(whole.VERSION_V2, patient.SUPPORTED_MODELS)
        self.assertIn(patient.THYROID_MODEL, patient.SUPPORTED_MODELS)

    def test_saved_v16_is_reported_as_unsupported_without_mutating_the_save(self):
        old_case = json.loads((Path(__file__).parent / "fixtures" /
                               "whole-body-v16-retired-case.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "retirement.sqlite3"
            auth = SQLiteAuthority(path, player_safe=True)
            actor = Actor("fictional-learner")
            generated = auth.execute(actor, Command("generate", "catalog", None,
                                     "generate_clinical_case",
                                     {"seed": 0, "model_version": whole.VERSION_V2}))
            self.assertEqual(generated.status, "committed")
            case_id = generated.data["case_id"]
            started = auth.execute(actor, Command("start", "case:" + case_id, None,
                                   "start_playthrough", {"playthrough_id": "old-play"}))
            self.assertEqual(started.status, "committed")
            with closing(sqlite3.connect(path)) as connection, connection:
                payload = json.loads(connection.execute(
                    "SELECT payload FROM authority_state WHERE singleton=1").fetchone()[0])
                payload["plays"]["old-play"]["_private_case"] = old_case
                payload["cases"][old_case["case_id"]] = old_case
                encoded = json.dumps(payload)
                connection.execute("UPDATE authority_state SET payload=? WHERE singleton=1", (encoded,))
            projection = auth.project(actor, "old-play")
            self.assertEqual(projection.status, "unsupported_model_version")
            self.assertEqual(projection.data["continuation_status"], "unsupported_model_version")
            self.assertEqual(auth.project(Actor("other-learner"), "old-play").status, "forbidden")
            receipt = auth.execute(actor, Command("attempt", "old-play", 0, "advance_time",
                                                  {"duration_ms": 1000}))
            self.assertEqual(receipt.status, "unsupported_model_version")
            restarted = auth.execute(actor, Command("start-retired", "case:" + old_case["case_id"], None,
                                                  "start_playthrough", {"playthrough_id": "new-old"}))
            self.assertEqual(restarted.status, "unsupported_model_version")
            with closing(sqlite3.connect(path)) as connection, connection:
                after = connection.execute(
                    "SELECT payload FROM authority_state WHERE singleton=1").fetchone()[0]
            self.assertEqual(after, encoded)


if __name__ == "__main__":
    unittest.main()
