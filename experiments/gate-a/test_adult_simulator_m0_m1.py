"""Regression probes for the adult simulator baseline and catalogue identity.

These are software characterizations of a fictional graph, not clinical targets.
"""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from authority import SQLiteAuthority
from port import Actor, Command
import body_model as body
import body_observations as observations
import body_spec as spec
import whole_body_catalogue as future_catalogue
import whole_body_population as population


def probe(mechanisms, durations, hours=0, baseline_haemoglobin=135):
    constitution = spec.Constitution(
        45, "female", 172, 72,
        {"baseline_haemoglobin": baseline_haemoglobin, "baseline_ferritin": 75})
    patient = spec.PatientSpec(
        constitution, spec.DiseaseLoad(mechanisms, 24 + hours, durations))
    values = body.evaluate(spec.mechanisms_for(patient), spec.baselines_for(patient)).values
    return spec.clocks_for(patient), values


class TimingCharacterization(unittest.TestCase):
    def test_old_iron_with_recent_or_long_inflammation(self):
        iron = {"iron_deficiency": 0.8}
        inflammation = {"chronic_inflammation": 0.7}
        both = {**iron, **inflammation}
        keys = ("haemoglobin", "ferritin", "transferrin_saturation",
                "reticulocyte_fraction", "anaemia_progress", "marrow_output",
                "iron_availability", "inflammation_drive")
        for elapsed in (0, 6):
            with self.subTest(elapsed=elapsed):
                _, iron_only = probe(iron, {"iron_deficiency": 2160 + elapsed}, elapsed)
                _, recent_only = probe(inflammation, {"chronic_inflammation": 24 + elapsed}, elapsed)
                _, long_only = probe(inflammation, {"chronic_inflammation": 2160 + elapsed}, elapsed)
                recent_clocks, recent = probe(
                    both, {"iron_deficiency": 2160 + elapsed, "chronic_inflammation": 24 + elapsed}, elapsed)
                long_clocks, long = probe(
                    both, {"iron_deficiency": 2160 + elapsed,
                           "chronic_inflammation": 2160 + elapsed}, elapsed)
                self.assertEqual(recent_clocks, long_clocks)
                self.assertEqual(recent_clocks["marrow_hours"], 2160 + elapsed)
                # The shared clock currently masks the age of inflammation in a mixture.
                self.assertEqual({k: recent[k] for k in keys}, {k: long[k] for k in keys})
                self.assertGreater(recent_only["haemoglobin"], long_only["haemoglobin"])
                self.assertLess(recent["haemoglobin"], iron_only["haemoglobin"])
                for panel in ("cbc", "iron_studies"):
                    self.assertEqual(observations.panel(recent, panel, "female"),
                                     observations.panel(long, panel, "female"))

    def test_patient_baselines_remain_distinct(self):
        _, low = probe({"iron_deficiency": 0.8}, {"iron_deficiency": 2160}, baseline_haemoglobin=120)
        _, high = probe({"iron_deficiency": 0.8}, {"iron_deficiency": 2160}, baseline_haemoglobin=150)
        self.assertLess(low["haemoglobin"], high["haemoglobin"])
        self.assertEqual(low["ferritin"], high["ferritin"])

    def test_unknown_mechanism_and_out_of_bounds_baseline_are_rejected(self):
        with self.assertRaises(ValueError):
            body.evaluate({"unknown_mechanism": 0.5})
        with self.assertRaises(ValueError):
            probe({"iron_deficiency": 0.8}, {"iron_deficiency": 2160}, baseline_haemoglobin=10000)


class InventoryTests(unittest.TestCase):
    def test_inventory_and_fixture_match_the_registry(self):
        import json
        import adult_simulator_inventory as inventory
        import whole_body_catalogue_v18 as catalogue
        import whole_body_clinical as clinical

        recorded = json.loads(inventory.INVENTORY.read_text(encoding="utf-8"))
        self.assertEqual(inventory.INVENTORY.read_text(encoding="utf-8"),
                         inventory.render(inventory.inventory()))
        self.assertEqual(set(recorded["conditions_v18"]), set(catalogue.DIAGNOSES))
        self.assertEqual(set(recorded["panels_v18"]), set(clinical.PANELS))
        for panel in recorded["panels_v18"].values():
            self.assertTrue(panel["measurements"])
            for row in panel["measurements"]:
                self.assertTrue(row["source"])
                if row["graph_unit"] is not None:
                    self.assertEqual(row["graph_unit"], row["display_unit"])
        fixture = json.loads(inventory.FIXTURES.read_text(encoding="utf-8"))
        self.assertEqual(fixture, inventory.timing_fixtures())


class CatalogueIdentityTests(unittest.TestCase):
    def test_saved_v18_case_survives_a_new_future_catalogue_range(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "authority.sqlite3"
            authority = SQLiteAuthority(path, player_safe=True)
            actor = Actor("fictional-learner")
            serial = 0

            def send(target, revision, kind, payload):
                nonlocal serial
                serial += 1
                receipt = authority.execute(actor, Command(str(serial), target, revision, kind, payload))
                self.assertIn(receipt.status, ("committed", "case_exists"), receipt)
                return receipt

            generated = send("catalog", None, "generate_clinical_case",
                             {"seed": 0, "model_version": population.VERSION})
            play_id = "catalogue-identity"
            send("case:" + generated.data["case_id"], None, "start_playthrough",
                 {"playthrough_id": play_id})
            view = authority.project(actor, play_id)
            send(play_id, view.revision, "order_clinical_investigation", {"test_id": "wb_cbc"})
            view = authority.project(actor, play_id)
            send(play_id, view.revision, "wait", {"duration_ms": 900000})
            before = authority.project(actor, play_id)
            self.assertEqual(before.status, "active")
            original = future_catalogue.CONDITIONS[0]
            from dataclasses import replace
            changed = replace(original, mechanisms={**original.mechanisms,
                                                    "iron_deficiency": (0.7, 1.0)})
            with patch.object(future_catalogue, "CONDITIONS", (changed,) + future_catalogue.CONDITIONS[1:]):
                reopened = SQLiteAuthority(path, player_safe=True).project(actor, play_id)
                self.assertEqual(reopened.status, "active", reopened)
                self.assertEqual(reopened, before)


if __name__ == "__main__":
    unittest.main()
