"""Fictional sodium/water composition and independently reported osmolality."""
import math
import random
import unittest

import water_balance_pathology as w


class WaterBalanceTests(unittest.TestCase):
    def test_components_share_one_solute_water_ratio(self):
        healthy=w.evaluate({}).values
        loss=w.evaluate({w.SOLUTE_LOSS:.8}).values
        dilute=w.evaluate({w.WATER_RETENTION:.8}).values
        both=w.evaluate({w.WATER_RETENTION:.8,w.SOLUTE_LOSS:.8}).values
        self.assertAlmostEqual(healthy["sodium"],healthy["baseline_sodium"])
        self.assertLess(loss["body_water"],healthy["body_water"])
        self.assertLess(loss["exchangeable_solute"],healthy["exchangeable_solute"])
        self.assertGreater(dilute["body_water"],healthy["body_water"])
        self.assertEqual(dilute["exchangeable_solute"],healthy["exchangeable_solute"])
        self.assertLess(both["sodium"],min(loss["sodium"],dilute["sodium"]))
        self.assertAlmostEqual(both["sodium"],both["exchangeable_solute"]/both["body_water"])
        self.assertGreater(loss["volume_deficit_drive"],dilute["volume_deficit_drive"])
        self.assertGreater(loss["urine_osmolality"],healthy["urine_osmolality"])
        self.assertGreater(dilute["urine_osmolality"],healthy["urine_osmolality"])
        self.assertLess(loss["urine_sodium"],dilute["urine_sodium"])
        self.assertEqual(both,w.evaluate({w.SOLUTE_LOSS:.8,w.WATER_RETENTION:.8}).values)

    def test_calculated_osmolarity_and_measured_proxy_are_separate(self):
        a=w.observations({w.SOLUTE_LOSS:.75,w.WATER_RETENTION:.45},{"osm_gap_proxy":3.5})
        self.assertAlmostEqual(a["calculated_osmolarity"],round(2*a["sodium"]+a["glucose"]+a["urea"],1))
        self.assertAlmostEqual(a["effective_osmolarity"],round(2*a["sodium"]+a["glucose"],1))
        self.assertAlmostEqual(a["serum_osmolality"]-a["calculated_osmolarity"],3.5,delta=.3)
        for key in ("exchangeable_solute","body_water","antidiuresis_proxy","volume_deficit_drive","osm_gap_proxy"):
            self.assertNotIn(key,a)

    def test_broad_profiles_show_overlapping_urine_concentrations(self):
        rng=random.Random(92614)
        groups=[[] for _ in range(3)]
        for idx in range(2100):
            pattern=idx%3
            b={k:rng.uniform(w.VARIABLES[k].minimum,w.VARIABLES[k].maximum) for k in sorted(w.BASELINE_KEYS)}
            selection={k:rng.uniform(.25,1) for k in (
                (w.SOLUTE_LOSS,) if pattern==0 else (w.WATER_RETENTION,) if pattern==1 else (w.SOLUTE_LOSS,w.WATER_RETENTION))}
            v=w.observations(selection,b)
            self.assertTrue(all(math.isfinite(x) and x>=0 for x in v.values()))
            self.assertGreater(v["systolic_pressure"],v["diastolic_pressure"])
            self.assertAlmostEqual(v["calculated_osmolarity"],round(2*v["sodium"]+v["glucose"]+v["urea"],1))
            groups[pattern].append(v)
        for marker in ("sodium","urine_osmolality","urine_sodium","serum_osmolality"):
            self.assertLess(max(min(v[marker] for v in group) for group in groups),
                            min(max(v[marker] for v in group) for group in groups),marker)

    def test_invalid_inputs_fail_closed(self):
        for case in ({w.SOLUTE_LOSS:0},{w.SOLUTE_LOSS:True},{w.WATER_RETENTION:float("nan")},
                     {w.WATER_RETENTION:1.1},{"unmodeled":.7},{w.SOLUTE_LOSS:10**400}):
            with self.assertRaises(ValueError):
                w.evaluate(case)
        for baseline in ({"sodium":12},{"baseline_sodium":0},{"baseline_sodium":False},
                         {"baseline_sodium":float("inf")},{"solute_loss_drive":.8}):
            with self.assertRaises(ValueError):
                w.evaluate({},baseline)


if __name__=="__main__":
    unittest.main()
