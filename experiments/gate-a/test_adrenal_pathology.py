"""Bounded mechanistic invariants for the fictional adrenal-axis model."""
import math
import random
import unittest
import adrenal_pathology as model


class AdrenalCompositionTest(unittest.TestCase):
    def test_primary_central_and_extrarenal_effects_differ(self):
        base=model.evaluate({}).values
        primary=model.evaluate({model.PRIMARY:.8}).values
        central=model.evaluate({model.CENTRAL:.8}).values
        loss=model.evaluate({model.SOLUTE_LOSS:.8}).values
        for candidate in (primary,central):
            self.assertLess(candidate['cortisol'],base['cortisol'])
            self.assertLess(candidate['sodium'],base['sodium'])
            self.assertGreater(candidate['antidiuresis_proxy'],base['antidiuresis_proxy'])
            self.assertLess(candidate['glucose'],base['glucose'])
        self.assertGreater(primary['acth'],base['acth'])
        self.assertLess(central['acth'],base['acth'])
        self.assertGreater(primary['potassium'],central['potassium'])
        self.assertGreater(primary['mineralocorticoid_loss_drive'],central['mineralocorticoid_loss_drive'])
        self.assertGreater(loss['cortisol'],base['cortisol'])
        self.assertLess(loss['potassium'],base['potassium'])
        self.assertLess(loss['sodium'],base['sodium'])
    def test_independent_loss_changes_shared_state_without_double_counting(self):
        pure=model.evaluate({model.PRIMARY:.7}).values
        both=model.evaluate({model.PRIMARY:.7,model.SOLUTE_LOSS:.7}).values
        self.assertLess(both['exchangeable_solute'],pure['exchangeable_solute'])
        self.assertLess(both['sodium'],pure['sodium'])
        self.assertGreater(both['volume_deficit_drive'],pure['volume_deficit_drive'])
        self.assertLess(both['systolic_pressure'],pure['systolic_pressure'])
        self.assertAlmostEqual(both['sodium'],both['exchangeable_solute']/both['body_water'])
        self.assertEqual(model.evaluate({model.SOLUTE_LOSS:.7,model.PRIMARY:.7}).values,both)
        self.assertLess(both['potassium'],pure['potassium'])
    def test_observed_derived_ratios_recomputed_from_rounded_inputs(self):
        v=model.observations({model.CENTRAL:.61,model.SOLUTE_LOSS:.57})
        self.assertAlmostEqual(v['calculated_osmolarity'],round(2*v['sodium']+v['glucose']+v['urea'],1))
        self.assertAlmostEqual(v['effective_osmolarity'],round(2*v['sodium']+v['glucose'],1))
        self.assertTrue(all(math.isfinite(x) for x in v.values()))
    def test_invalid_configuration_rejected(self):
        for selection in ({model.PRIMARY:.5,model.CENTRAL:.5},{model.PRIMARY:True},{model.CENTRAL:1.01},
                          {model.SOLUTE_LOSS:float('inf')},{'unknown':.5}):
            with self.assertRaises(ValueError):model.evaluate(selection)
        for baseline in ({'sodium':140},{'baseline_sodium':True},{'baseline_water':1},{'baseline_acth':None}):
            with self.assertRaises(ValueError):model.evaluate({},baseline)
    def test_random_broad_profiles_are_bounded_and_finite(self):
        rng=random.Random(2224)
        patterns=((model.PRIMARY,),(model.CENTRAL,),(model.SOLUTE_LOSS,),(model.PRIMARY,model.SOLUTE_LOSS),(model.CENTRAL,model.SOLUTE_LOSS),())
        for keys in patterns:
            for i in range(500):
                b={k:rng.uniform(model.VARIABLES[k].minimum,model.VARIABLES[k].maximum) for k in model.BASELINE_KEYS}
                v=model.evaluate({k:rng.uniform(.01,1) for k in keys},b).values
                self.assertTrue(all(math.isfinite(x) and model.VARIABLES[k].minimum<=x<=model.VARIABLES[k].maximum for k,x in v.items()))
                self.assertGreater(v['systolic_pressure'],v['diastolic_pressure'])
                self.assertGreater(v['body_water'],0)

if __name__=='__main__':unittest.main()
