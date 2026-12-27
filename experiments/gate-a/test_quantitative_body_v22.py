import math
import unittest

import quantitative_body_v22 as q
import timed_body_v21


class QuantitativeBodyTests(unittest.TestCase):
    def test_existing_state_is_unchanged(self):
        mechanisms = {"iron_deficiency": .85, "chronic_inflammation": .65, "chronic_nephropathy": .8}
        durations = {"iron_deficiency": 2160, "chronic_inflammation": 48, "chronic_nephropathy": 8760}
        old = timed_body_v21.evaluate(mechanisms, {}, durations).values
        new = q.evaluate(mechanisms, {}, durations).values
        self.assertEqual(dict(old), {k: new[k] for k in old})
        self.assertEqual(set(new) - set(old), set(q.VARIABLES))

    def test_formula_units_and_conservation(self):
        v = q.evaluate({}, {}, {}).values
        area = math.sqrt(v["height_cm"] * v["weight_kg"] / 3600)
        content = 1.34 * v["haemoglobin"] / 10 * v["arterial_saturation"] / 100 + .003 * v["arterial_po2"]
        self.assertAlmostEqual(v["calc_body_surface_area"], area)
        self.assertAlmostEqual(v["calc_arterial_oxygen_content"], content)
        self.assertAlmostEqual(v["calc_oxygen_delivery"], 10 * v["cardiac_output"] * content)
        self.assertAlmostEqual(v["calc_oxygen_delivery_index"], v["calc_oxygen_delivery"] / area)
        self.assertAlmostEqual(v["calc_stroke_volume"] * v["heart_rate"], 1000 * v["cardiac_output"])
        self.assertAlmostEqual(v["calc_corrected_anion_gap"], v["anion_gap"] + .25 * (40 - v["albumin"]))
        self.assertAlmostEqual(v["calc_creatinine_clearance_proxy"], v["effective_clearance"] * 1000 / 60)
        self.assertAlmostEqual(v["calc_creatinine_net_accumulation"], 0)
        self.assertAlmostEqual(v["calc_bun_creatinine_ratio"], v["urea_nitrogen"] * 88.4 / v["creatinine"])
        self.assertAlmostEqual(v["calc_absolute_reticulocytes"], 10 * v["red_cells"] * v["reticulocyte_fraction"])
        self.assertAlmostEqual(v["calc_corrected_reticulocytes"], v["reticulocyte_fraction"] * v["haematocrit"] / 45)

    def test_acute_renal_and_anaemia_changes(self):
        healthy = q.evaluate({}, {}, {}).values
        early = q.evaluate({"acute_tubular_injury": .8}, {}, {"acute_tubular_injury": 12}).values
        late = q.evaluate({"acute_tubular_injury": .8}, {}, {"acute_tubular_injury": 72}).values
        anaemia = q.evaluate({"iron_deficiency": .9}, {}, {"iron_deficiency": 2160}).values
        self.assertGreater(late["calc_creatinine_change_from_baseline"], early["calc_creatinine_change_from_baseline"])
        self.assertLess(late["calc_creatinine_clearance_proxy"], healthy["calc_creatinine_clearance_proxy"])
        self.assertLess(anaemia["calc_arterial_oxygen_content"], healthy["calc_arterial_oxygen_content"])
        self.assertLess(anaemia["calc_oxygen_delivery"], healthy["calc_oxygen_delivery"])

    def test_panels_cover_all_quantities_once(self):
        keys = [entry[0] for panel in q.PANELS.values() for entry in panel]
        self.assertEqual(set(keys), set(q.VARIABLES))
        self.assertEqual(len(keys), len(set(keys)))
        for panel in q.PANELS.values():
            for key, _, unit, _, _ in panel:
                self.assertEqual(unit, q.VARIABLES[key].unit)


if __name__ == "__main__":
    unittest.main()
