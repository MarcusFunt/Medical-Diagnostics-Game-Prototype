"""Fictional coupled cardiorenal physiology with one circulation owner."""
import math
import random
import unittest

import cardiac_pathology as cardiac
import renal_pathology as renal
import cardiorenal_pathology as c


class CardiorenalTests(unittest.TestCase):
    def test_baseline_and_functional_clearance_without_tubular_damage(self):
        healthy=c.evaluate({},elapsed_hours=24)
        self.assertEqual(healthy.functional_drive,0)
        self.assertEqual(healthy.renal["clearance_ratio"],1)
        self.assertEqual(healthy.renal["creatinine"],healthy.renal["baseline_creatinine"])
        filling=c.evaluate({cardiac.FILLING:.8},elapsed_hours=24)
        self.assertGreater(filling.functional_drive,0)
        self.assertLess(filling.renal["clearance_ratio"],1)
        self.assertGreater(filling.renal["creatinine"],healthy.renal["creatinine"])
        self.assertEqual(filling.renal["tubular_drive"],0)
        self.assertEqual(filling.cardiac["ejection_fraction"],healthy.cardiac["ejection_fraction"])

    def test_two_independent_cardiac_inputs_and_tubular_capacity(self):
        both={cardiac.SYSTOLIC:.7,cardiac.FILLING:.7}
        f=c.evaluate(both,elapsed_hours=24,coupling={"forward_gain":1.1,"congestion_gain":0})
        b=c.evaluate(both,elapsed_hours=24,coupling={"forward_gain":0,"congestion_gain":1.2})
        combined=c.evaluate(both,elapsed_hours=24,coupling={"forward_gain":1.1,"congestion_gain":1.2})
        self.assertGreater(combined.functional_drive,max(f.functional_drive,b.functional_drive))
        self.assertLess(combined.renal["clearance_ratio"],min(f.renal["clearance_ratio"],b.renal["clearance_ratio"]))
        injury=c.evaluate({**both,renal.TUBULAR_INJURY:.7},elapsed_hours=24)
        no_injury=c.evaluate(both,elapsed_hours=24)
        self.assertEqual(injury.functional_drive,no_injury.functional_drive)
        self.assertEqual(injury.cardiac,no_injury.cardiac)
        self.assertLess(injury.renal["clearance_ratio"],no_injury.renal["clearance_ratio"])
        self.assertGreater(injury.renal["creatinine"],no_injury.renal["creatinine"])

    def test_lag_and_only_one_released_vital_owner(self):
        selection={cardiac.SYSTOLIC:.8,cardiac.FILLING:.6,renal.TUBULAR_INJURY:.5}
        initial=c.evaluate(selection,elapsed_hours=0)
        later=c.evaluate(selection,elapsed_hours=30)
        self.assertEqual(initial.renal["creatinine"],initial.renal["baseline_creatinine"])
        self.assertGreater(later.renal["creatinine"],initial.renal["creatinine"])
        self.assertEqual(initial.cardiac,later.cardiac)
        o=c.observations(selection,elapsed_hours=30)
        cardiac_output=cardiac.observations({cardiac.SYSTOLIC:.8,cardiac.FILLING:.6})
        for key in ("heart_rate","systolic_pressure","diastolic_pressure","oxygen_saturation","cardiac_output","ejection_fraction"):
            self.assertEqual(o[key],cardiac_output[key])
        self.assertNotIn("effective_clearance",o)
        self.assertNotIn("filling_pressure_proxy",o)
        self.assertNotIn("functional_drive",o)

    def test_broad_synthetic_sweep_and_fail_closed(self):
        rng=random.Random(3107)
        for i in range(1800):
            s={k:rng.uniform(.05,1) for k in (cardiac.SYSTOLIC,cardiac.FILLING,renal.TUBULAR_INJURY)
               if rng.random()<.65}
            cb={k:rng.uniform(cardiac.VARIABLES[k].minimum,cardiac.VARIABLES[k].maximum) for k in sorted(cardiac.BASELINE_KEYS)}
            rb={k:rng.uniform(renal.VARIABLES[k].minimum,renal.VARIABLES[k].maximum) for k in sorted(renal.BASELINE_KEYS)
                if k!="elapsed_hours"}
            coupling={k:rng.uniform(*bounds) for k,bounds in c.COUPLING_BOUNDS.items()}
            out=c.observations(s,cardiac_baseline=cb,renal_baseline=rb,coupling=coupling,elapsed_hours=rng.uniform(0,72))
            self.assertTrue(all(math.isfinite(x) and x>=0 for x in out.values()))
            self.assertGreater(out["systolic_pressure"],out["diastolic_pressure"])
        for bad in ({renal.HYPOPERFUSION:.8},{cardiac.SYSTOLIC:0},{cardiac.SYSTOLIC:float("nan")},{"other":.5}):
            with self.assertRaises(ValueError):
                c.evaluate(bad)
        for coupling in ({"forward_gain":True},{"congestion_gain":-1},{"x":1},{"forward_gain":float("inf")}):
            with self.assertRaises(ValueError):
                c.evaluate({},coupling=coupling)


if __name__=="__main__":
    unittest.main()
