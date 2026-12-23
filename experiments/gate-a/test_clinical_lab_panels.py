"""Clinical laboratory panels through the shared patient and Gate A."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import math
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor, Command
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient


class ClinicalLaboratoryPanelsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "game.sqlite3"
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.actor = Actor("lab-panel-learner")
        self.serial = 0

    def tearDown(self):
        self.temp.cleanup()

    def send(self, target, revision, kind, payload, command_id=None):
        self.serial += 1
        return self.authority.execute(self.actor, Command(command_id or f"lab-cmd-{self.serial}",
            target, revision, kind, payload))

    def view(self, play):
        result = self.authority.project(self.actor, play)
        self.assertNotEqual(result.status, "restore_blocked")
        return result

    def act(self, play, kind, payload, command_id=None):
        return self.send(play, self.view(play).revision, kind, payload, command_id)

    def start(self, seed):
        case = self.send("catalog", None, "generate_clinical_case", {"seed": seed})
        self.assertIn(case.status, {"committed", "case_exists"})
        return self.start_case(case.data["case_id"])

    def start_case(self, case_id):
        play = f"lab-play-{self.serial}"
        result = self.send("case:" + case_id, None, "start_playthrough", {"playthrough_id": play})
        self.assertEqual(result.status, "committed")
        return play

    def private(self, play):
        with closing(self.authority._connect()) as con:
            return self.authority._load_state(con)["plays"][play]

    def mutate(self, play, change):
        with closing(self.authority._connect()) as con, con:
            state = self.authority._load_state(con)
            change(state["plays"][play])
            self.authority._update_continuation(state["plays"][play])
            self.authority._save_state(con, state)

    def wait(self, play, ms):
        self.assertEqual(self.act(play, "wait", {"duration_ms": ms}).status, "committed")

    def order(self, play, panel):
        result = self.act(play, "order_clinical_investigation", {"test_id": panel})
        self.assertEqual(result.status, "committed")
        return result.data["order_id"]

    def test_all_panels_follow_the_same_patient_and_units(self):
        for seed in range(30):
            with self.subTest(seed=seed):
                model = clinical.make_case(seed)["clinical_model"]
                for time in (0, 7200000, 21600000):
                    values = patient.values_at(model, time)
                    for panel, spec in lab.PANELS.items():
                        body = lab.measure(values, model["sex"], panel=panel)
                        self.assertEqual(len(body["measurements"]), len(spec))
                        for result, (key, name, unit, _) in zip(body["measurements"], spec):
                            self.assertEqual((result["name"], result["unit"], result["value"]),
                                             (name, unit, values["state." + key]["value"]))
                    v = lambda key: values["state." + key]["value"]
                    self.assertAlmostEqual(v("haematocrit"), v("red_cells") * v("mcv") / 10, delta=.06)
                    self.assertAlmostEqual(v("mch"), v("haemoglobin") / v("red_cells"), delta=.06)
                    self.assertAlmostEqual(v("mchc"), v("haemoglobin") * 100 / v("haematocrit"), delta=.7)
                    self.assertAlmostEqual(v("arterial_ph"),
                        6.1 + math.log10(v("arterial_bicarbonate") / (.03 * v("arterial_pco2"))), delta=.0006)
                    self.assertAlmostEqual(v("serum_total_co2"),
                        v("arterial_bicarbonate") + .03 * v("arterial_pco2"), delta=.06)
                    self.assertEqual(v("arterial_saturation"), v("oxygen_saturation") - 1)

    def test_case_patterns_change_expected_measurements(self):
        models = [clinical.make_case(seed)["clinical_model"] for seed in (0, 1, 2)]
        values = [patient.values_at(model, 0) for model in models]
        self.assertGreater(values[0]["state.white_cells"]["value"], values[1]["state.white_cells"]["value"])
        self.assertLess(values[1]["state.haemoglobin"]["value"], values[0]["state.haemoglobin"]["value"])
        self.assertLess(values[2]["state.mcv"]["value"], values[0]["state.mcv"]["value"])
        self.assertLess(values[2]["state.arterial_po2"]["value"], values[1]["state.arterial_po2"]["value"])
        self.assertLess(values[2]["state.arterial_pco2"]["value"], values[1]["state.arterial_pco2"]["value"])

    def test_collection_release_reopening_and_new_samples(self):
        play = self.start(2)
        orders = {panel: self.order(play, panel) for panel in lab.PANELS}
        self.assertEqual(self.act(play, "order_clinical_investigation", {"test_id": "abg"}).status, "order_pending")
        self.wait(play, 300000)
        private = self.private(play)
        samples = {panel: deepcopy(private["clinical"]["orders"][order]["capture"])
                   for panel, order in orders.items()}
        self.assertEqual(self.view(play).data["clinical"]["evidence"], [])
        self.wait(play, 600000)
        evidence = self.view(play).data["clinical"]["evidence"]
        self.assertEqual(len(evidence), 2)
        self.wait(play, 900000)
        evidence = self.view(play).data["clinical"]["evidence"]
        self.assertEqual(len(evidence), 3)
        self.assertEqual({e["acquisition"]["method"] for e in evidence}, set(lab.METHODS.values()))
        self.assertEqual(len({e["acquisition"]["acquisition_id"] for e in evidence}), 3)
        self.assertTrue(all(e["source_ms"] == 300000 for e in evidence))
        self.wait(play, 7200000)
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.view(play).data["clinical"]["evidence"], evidence)
        self.assertEqual({panel: self.private(play)["clinical"]["orders"][order]["capture"]
                          for panel, order in orders.items()}, samples)
        second = self.order(play, "abg")
        self.wait(play, 900000)
        newer = self.private(play)["clinical"]["orders"][second]["capture"]
        self.assertNotEqual(newer["body"], samples["abg"]["body"])
        self.assertNotEqual(newer["acquisition"]["acquisition_id"], samples["abg"]["acquisition"]["acquisition_id"])

    def test_invalid_units_missing_values_and_changed_snapshot_fail_closed(self):
        model = clinical.make_case(2)["clinical_model"]
        source = patient.snapshot(model, "play", "case", 0, 0)
        for panel, specs in lab.PANELS.items():
            for key, *_ in specs:
                for change in (None, {"unit": "wrong"}, {"status": "unknown"}, {"owner": "other"},
                               {"value": float("nan")}, {"value": True}):
                    values = deepcopy(source["values"])
                    if change is None:
                        del values["state." + key]
                    else:
                        values["state." + key].update(change)
                    with self.subTest(panel=panel, key=key, change=change), self.assertRaises(ValueError):
                        lab.measure(values, model["sex"], panel=panel)
        source["values"]["state.sodium"]["value"] += 1
        with self.assertRaises(ValueError):
            lab.capture(source, "order", "chemistry")

    def test_tampered_capture_or_private_evidence_blocks_recovery(self):
        for panel in lab.PANELS:
            for corruption in ("body", "identity", "missing", "supports", "event"):
                with self.subTest(panel=panel, corruption=corruption):
                    play = self.start(2)
                    order_id = self.order(play, panel)
                    self.wait(play, 1800000)
                    def corrupt(p):
                        order = p["clinical"]["orders"][order_id]
                        capture = order["capture"]
                        if corruption == "body":
                            capture["body"]["measurements"][0]["value"] += 1
                        elif corruption == "identity":
                            capture["acquisition"]["panel_id"] = "other"
                        elif corruption == "missing":
                            del capture["acquisition"]
                        elif corruption == "supports":
                            capture["supports"] = ["invented"]
                        else:
                            event = next(e for e in p["events"] if e["kind"] == "clinical_investigation_captured")
                            event["payload"]["sha256"] = "0" * 64
                    self.mutate(play, corrupt)
                    self.authority = SQLiteAuthority(self.db, player_safe=True)
                    self.assertEqual(self.authority.project(self.actor, play).status, "restore_blocked")

    def test_legacy_model_is_preserved_and_cannot_order_new_panels(self):
        case = clinical.make_case(2, patient.MODEL)
        with closing(self.authority._connect()) as con, con:
            state = self.authority._load_state(con)
            state["cases"][case["case_id"]] = case
            self.authority._save_state(con, state)
        play = self.start_case(case["case_id"])
        ids = {x["id"] for x in self.view(play).data["clinical"]["investigations"]}
        self.assertNotIn("chemistry", ids)
        self.assertNotIn("abg", ids)
        self.assertEqual(self.act(play, "order_clinical_investigation", {"test_id": "abg"}).status, "invalid_command")
        self.order(play, "cbc")
        self.wait(play, 900000)
        evidence = self.view(play).data["clinical"]["evidence"][0]
        self.assertEqual(len(evidence["body"]["measurements"]), 3)
        self.assertEqual(evidence["acquisition"]["method"], "authored-cbc/1")
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.view(play).data["clinical"]["evidence"][0], evidence)


if __name__ == "__main__":
    unittest.main()
