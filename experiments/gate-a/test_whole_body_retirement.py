"""The retired whole-body version: replayed, never authored again.

`adult-whole-body-v16` runs on a frozen copy of the physiology
(`body_model_v16.py`) so that encounters played against it keep opening and
keep showing the numbers the player actually saw. The cost of a frozen copy is
that it receives no further correction, so it must not author new patients:
the five patterns are offered on the corrected graph as `adult-whole-body-v19`
instead.
"""
from contextlib import contextmanager
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor, Command
import clinical_cases as clinical
import clinical_generation as generation
import clinical_laboratory as lab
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


def play_record(model, time_ms=0):
    """The fields a stored encounter carries into restoration."""
    play_id, case_version_id, revision = "whole-body-replay", "case", 0
    return {"_private_case": {"clinical_model": model}, "playthrough_id": play_id,
            "case_version_id": case_version_id, "elapsed_ms": time_ms, "revision": revision,
            "shared_patient": patient.snapshot(model, play_id, case_version_id, time_ms, revision)}


class RetirementTests(unittest.TestCase):
    def test_the_retired_version_is_offered_nowhere(self):
        self.assertIn(whole.VERSION, patient.RETIRED_MODELS)
        self.assertNotIn(whole.VERSION, {route.model_version for route in generation.ROUTES.values()})
        self.assertIn(whole.VERSION_V2, {route.model_version for route in generation.ROUTES.values()})

    def test_the_authority_refuses_to_generate_a_retired_case(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        auth = SQLiteAuthority(Path(temp.name) / "retired.sqlite3", player_safe=True)
        actor = Actor("fictional-learner")
        for version, expected in ((whole.VERSION, "invalid_command"),
                                  (whole.VERSION_V2, "committed")):
            receipt = auth.execute(actor, Command(version, "catalog", None,
                                                  "generate_clinical_case",
                                                  {"seed": 1, "model_version": version}))
            self.assertEqual(receipt.status, expected, version)

    def test_a_retired_encounter_still_opens_after_the_model_is_corrected(self):
        """This is what the frozen copy buys, and the reason to keep it."""
        for seed in range(5):
            model = clinical.make_case(seed, whole.VERSION, replay=True)["clinical_model"]
            play = play_record(model, 300000)
            before = dict(play["shared_patient"]["values"]["state.wb_haemoglobin"])
            with corrected_live_model(1.03):
                patient.validate(play)
                self.assertEqual(play["shared_patient"]["values"]["state.wb_haemoglobin"], before)

    def test_a_tampered_retired_encounter_is_still_refused(self):
        model = clinical.make_case(0, whole.VERSION, replay=True)["clinical_model"]
        play = play_record(model)
        play["shared_patient"]["values"]["state.wb_haemoglobin"]["value"] = 42.0
        with self.assertRaises(ValueError):
            patient.validate(play)

    def test_the_frozen_graph_keeps_its_own_physiology(self):
        """The frozen copy must not quietly follow the live model."""
        import body_model
        import body_model_v16

        self.assertIsNot(body_model_v16.evaluate, body_model.evaluate)
        with corrected_live_model(1.03):
            frozen = body_model_v16.evaluate({"chronic_inflammation": 0.5}).values["haemoglobin"]
        self.assertEqual(frozen, body_model_v16.evaluate(
            {"chronic_inflammation": 0.5}).values["haemoglobin"])

    def test_a_released_result_from_a_retired_encounter_still_verifies(self):
        model = clinical.make_case(0, whole.VERSION, replay=True)["clinical_model"]
        play = play_record(model, 300000)
        snapshot = play["shared_patient"]
        captured = lab.capture(snapshot, "order-1", "cbc")
        self.assertEqual(captured["acquisition"]["patient_snapshot_sha256"], snapshot["sha256"])
        self.assertEqual(captured["acquisition"]["model_version"], whole.VERSION)


if __name__ == "__main__":
    unittest.main()
