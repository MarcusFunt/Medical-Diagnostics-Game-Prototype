"""Tests for the bounded v20 time and creatinine contracts."""
import math
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor, Command
import body_model_v18 as base
import clinical_cases as clinical
import patient_state as patient
import renal_kinetics_v20 as renal
import timed_iron_v20 as timed
import whole_body_cases as whole


class TimedIronTests(unittest.TestCase):
    def state(self, durations, mechanisms=None, **baselines):
        if mechanisms is None:
            mechanisms = {"iron_deficiency": .8, "chronic_inflammation": .7}
        return timed.evaluate(mechanisms, baselines, durations).values

    def test_inflammation_age_does_not_inherit_iron_age(self):
        early = self.state({"iron_deficiency": 2160, "chronic_inflammation": 24})
        late = self.state({"iron_deficiency": 2160, "chronic_inflammation": 2160})
        self.assertEqual(early["iron_progress"], late["iron_progress"])
        self.assertLess(early["inflammation_progress"], late["inflammation_progress"])
        self.assertGreater(early["haemoglobin"], late["haemoglobin"])
        self.assertGreater(early["mcv"], late["mcv"])
        # These current-state projections have no separate delay in this model.
        for key in ("ferritin", "serum_iron", "transferrin_saturation"):
            self.assertEqual(early[key], late[key])

    def test_same_age_matches_original_for_shared_outputs(self):
        mechanisms = {"iron_deficiency": .8, "chronic_inflammation": .7}
        new = self.state({key: 720 for key in mechanisms}, mechanisms, marrow_hours=720)
        old = base.evaluate(mechanisms, {"marrow_hours": 720}).values
        for key in ("red_cell_mass_ratio", "mcv", "mchc",
                    "ferritin", "serum_iron", "transferrin_saturation"):
            self.assertAlmostEqual(new[key], old[key], places=9, msg=key)

    def test_single_causes_baselines_and_zero_time(self):
        iron = {"iron_deficiency": .8}
        inflammation = {"chronic_inflammation": .7}
        for selection in (iron, inflammation):
            zero = self.state({k: 0 for k in selection}, selection)
            later = self.state({k: 2160 for k in selection}, selection)
            self.assertAlmostEqual(zero["red_cell_mass_ratio"], 1)
            self.assertLess(later["red_cell_mass_ratio"], zero["red_cell_mass_ratio"])
        a = self.state({"iron_deficiency": 2160}, iron, baseline_haemoglobin=120)
        b = self.state({"iron_deficiency": 2160}, iron, baseline_haemoglobin=160)
        self.assertLess(a["haemoglobin"], b["haemoglobin"])
        self.assertEqual(a["red_cell_mass_ratio"], b["red_cell_mass_ratio"])
        self.assertEqual(dict(a), dict(self.state({"iron_deficiency": 2160}, iron,
                                                  baseline_haemoglobin=120)))

    def test_haemoglobin_conserves_cell_and_plasma_volume(self):
        values = self.state({"iron_deficiency": 2160, "chronic_inflammation": 24})
        baseline = values["baseline_haemoglobin"]
        mass = values["red_cell_mass_ratio"]
        cell_volume = baseline * mass / values["mchc"]
        plasma_volume = (1 - baseline / 338) * values["plasma_volume_ratio"]
        self.assertAlmostEqual(values["haemoglobin"], baseline * mass / (cell_volume + plasma_volume))
        acute = timed.evaluate_general({"acute_blood_loss": .7}, {"acute_hours": 0}).values
        later = timed.evaluate_general({"acute_blood_loss": .7}, {"acute_hours": 24}).values
        self.assertAlmostEqual(acute["haemoglobin"], acute["baseline_haemoglobin"])
        self.assertLess(later["haemoglobin"], acute["haemoglobin"])

    def test_invalid_inputs_and_ownership_fail_closed(self):
        for mechanisms, durations in (({"haemolysis": .5}, {"haemolysis": 24}),
                                      ({"iron_deficiency": .5}, {}),
                                      ({"iron_deficiency": .5}, {"iron_deficiency": -1}),
                                      ({"iron_deficiency": .5}, {"iron_deficiency": float("nan")})):
            with self.assertRaises(ValueError):
                timed.evaluate(mechanisms, {}, durations)
        with self.assertRaises(ValueError):
            self.state({"iron_deficiency": 1}, {"iron_deficiency": .5}, unknown=1)
        self.assertEqual(len({rule.target for rule in timed.RULES}), len(timed.RULES))

    def test_v20_is_playable_and_preserves_cited_sample(self):
        with tempfile.TemporaryDirectory() as temp:
            auth = SQLiteAuthority(Path(temp) / "timed.sqlite3", player_safe=True)
            actor = Actor("learner")
            generated = auth.execute(actor, Command("gen", "catalog", None,
                                     "generate_clinical_case",
                                     {"seed": 0, "model_version": whole.VERSION_V3}))
            self.assertEqual(generated.status, "committed")
            started = auth.execute(actor, Command("start", "case:" + generated.data["case_id"],
                                   None, "start_playthrough", {"playthrough_id": "timed"}))
            self.assertEqual(started.status, "committed")
            for command_id, revision, kind, payload in (
                ("order", 0, "order_clinical_investigation", {"test_id": "cbc"}),
                ("wait", 1, "wait", {"duration_ms": 7200000}),
            ):
                receipt = auth.execute(actor, Command(command_id, "timed", revision, kind, payload))
                self.assertEqual(receipt.status, "committed")
            before = auth.project(actor, "timed")
            self.assertEqual(before.status, "active")
            self.assertEqual(SQLiteAuthority(Path(temp) / "timed.sqlite3",
                                             player_safe=True).project(actor, "timed"), before)

    def test_v20_all_patterns_and_v19_still_available(self):
        for seed in range(10):
            for version in (whole.VERSION_V2, whole.VERSION_V3):
                model = whole.profile(seed, version)
                snap = patient.snapshot(model, "play", "case", 21600000, 1)
                self.assertEqual(snap["model_version"], version)
                self.assertTrue(math.isfinite(snap["values"]["state.wb_haemoglobin"]["value"]))
                for panel in whole.PANEL_MAP:
                    body, _ = clinical.report(model, 21600000, panel, snap)
                    self.assertTrue(body["measurements"] or body.get("qualitative"), panel)


class CreatinineTests(unittest.TestCase):
    def test_mass_balance_step_and_semigroup(self):
        initial, production, clearance, volume = 80, 480, 2, 40
        expected = 240 + (80 - 240) * math.exp(-2 * 24 / 40)
        self.assertAlmostEqual(renal.concentration(initial, production, clearance, volume, 24), expected)
        first = renal.concentration(initial, production, clearance, volume, 6)
        self.assertAlmostEqual(renal.concentration(first, production, clearance, volume, 18), expected)
        self.assertEqual(renal.concentration(80, 160, 2, 40, 100), 80)
        self.assertEqual(renal.concentration(80, 480, 0, 40, 2), 104)
        self.assertEqual(renal.concentration(80, 480, 2, 40, 0), 80)

    def test_invalid_units_and_values(self):
        for args in ((80, 480, -1, 40, 2), (80, 480, 2, 0, 2),
                     (80, 480, 2, 40, float("inf")), (True, 480, 2, 40, 2)):
            with self.assertRaises(ValueError):
                renal.concentration(*args)

    def test_general_graph_uses_body_water_once(self):
        values = timed.evaluate_general({"renal_hypoperfusion": .7},
                                        {"acute_hours": 24}).values
        expected = renal.concentration(values["steady_creatinine"],
            values["steady_creatinine"] * values["chronic_clearance"] *
            (1 - .25 * values["undernutrition_drive"]), values["effective_clearance"],
            values["total_body_water"], 24)
        self.assertAlmostEqual(values["creatinine"], min(1600, max(30, expected)))
        early = timed.evaluate_general({"renal_hypoperfusion": .7}, {"acute_hours": 0}).values
        self.assertLess(early["creatinine"], values["creatinine"])


if __name__ == "__main__":
    unittest.main()
