"""Synthetic kidney mechanism invariants; no patient calibration."""
import math
import random
import unittest

import renal_pathology as renal


class RenalPathologyTests(unittest.TestCase):
    def test_constant_clearance_kinetics_analytic_solution_and_limit(self):
        # Fictional arbitrary concentrations and volumes, not a patient.
        self.assertAlmostEqual(renal.kinetic_concentration(80,480,3,40,24),
                               160+(80-160)*math.exp(-3*24/40),places=10)
        self.assertEqual(renal.kinetic_concentration(80,480,6,40,100),80)
        self.assertEqual(renal.kinetic_concentration(80,480,0,40,24),368)
        self.assertAlmostEqual(renal.kinetic_concentration(80,480,1e-320,40,24),368,places=10)
        self.assertEqual(renal.kinetic_concentration(80,480,3,40,0),80)

    def test_perfusion_and_injury_have_independent_composed_clearance(self):
        baseline=renal.evaluate({}).values
        perf=renal.evaluate({renal.HYPOPERFUSION:.8}).values
        tubular=renal.evaluate({renal.TUBULAR_INJURY:.8}).values
        both=renal.evaluate({renal.HYPOPERFUSION:.8,renal.TUBULAR_INJURY:.8}).values
        self.assertEqual(baseline["clearance_ratio"],1)
        self.assertAlmostEqual(both["clearance_ratio"],perf["clearance_ratio"]*tubular["clearance_ratio"])
        self.assertLess(both["clearance_ratio"],min(perf["clearance_ratio"],tubular["clearance_ratio"]))
        self.assertGreater(both["creatinine"],max(perf["creatinine"],tubular["creatinine"]))
        self.assertEqual(tubular["perfusion_drive"],0)
        self.assertEqual(perf["tubular_drive"],0)
        self.assertEqual(both,renal.evaluate({renal.TUBULAR_INJURY:.8,renal.HYPOPERFUSION:.8}).values)

    def test_creatinine_lag_and_distinct_urine_output(self):
        selected={renal.TUBULAR_INJURY:.8}
        early=renal.evaluate(selected,{"elapsed_hours":0}).values
        hours=renal.evaluate(selected,{"elapsed_hours":24}).values
        late=renal.evaluate(selected,{"elapsed_hours":72}).values
        self.assertLess(early["clearance_ratio"],1)
        self.assertEqual(early["creatinine"],early["baseline_creatinine"])
        self.assertLess(early["creatinine"],hours["creatinine"])
        self.assertLess(hours["creatinine"],late["creatinine"])
        self.assertLess(late["creatinine"],late["baseline_creatinine"]/late["clearance_ratio"])
        self.assertEqual(early["urine_output"],late["urine_output"])
        self.assertLess(early["urine_output"],early["baseline_urine_output"])
        self.assertEqual(early["potassium"],early["baseline_potassium"])
        self.assertGreater(hours["potassium"],early["potassium"])
        preserved_output=renal.evaluate(selected,{"baseline_urine_output":1.5,"urine_reserve":1.3}).values
        poor_output=renal.evaluate(selected,{"baseline_urine_output":.8,"urine_reserve":.65}).values
        self.assertGreater(preserved_output["urine_output"],.8)
        self.assertLess(poor_output["urine_output"],.5)
        self.assertEqual(preserved_output["creatinine"],poor_output["creatinine"])

    def test_urea_kinetics_are_not_a_perfect_diagnostic_ratio(self):
        a=renal.evaluate({renal.HYPOPERFUSION:.65},{"baseline_urea_nitrogen":9,
                "baseline_creatinine":100,"elapsed_hours":18}).values
        b=renal.evaluate({renal.TUBULAR_INJURY:.65},{"baseline_urea_nitrogen":18,
                "baseline_creatinine":60,"elapsed_hours":18}).values
        self.assertGreater(a["urea_nitrogen"],a["baseline_urea_nitrogen"])
        self.assertGreater(b["urea_nitrogen"],b["baseline_urea_nitrogen"])
        self.assertLess(a["urea_nitrogen"]/a["creatinine"],b["urea_nitrogen"]/b["creatinine"])

    def test_invalid_inputs_fail_closed(self):
        for arguments in ((-1,1,1,1,1),(1,-1,1,1,1),(1,1,-1,1,1),(1,1,1,0,1),
                          (1,1,1,1,-1),(True,1,1,1,1),(1.,1,1,1,float("nan")),
                          (10**400,1,1,1,1)):
            with self.subTest(arguments=arguments),self.assertRaises(ValueError):
                renal.kinetic_concentration(*arguments)
        for selection,baseline in (({"unknown":.5},{}),({renal.HYPOPERFUSION:True},{}),
                                   ({renal.TUBULAR_INJURY:1.1},{ }),({},{"elapsed_hours":73}),
                                   ({},{"baseline_creatinine":None}),({},{"clearance_ratio":1}),
                                   ({},{"baseline_clearance":float("inf")})):
            with self.subTest(selection=selection,baseline=baseline),self.assertRaises(ValueError):
                renal.evaluate(selection,baseline)

    def test_corner_profiles_are_finite_at_exact_bounds(self):
        for high in (False,True):
            baseline={k:(renal.VARIABLES[k].maximum if high else renal.VARIABLES[k].minimum)
                      for k in sorted(renal.BASELINE_KEYS)}
            normal=renal.evaluate({},baseline).values
            self.assertEqual(normal["creatinine"],normal["baseline_creatinine"])
            self.assertEqual(normal["urea_nitrogen"],normal["baseline_urea_nitrogen"])
            self.assertEqual(normal["urine_output"],normal["baseline_urine_output"])
            for t in (0,72):
                both=renal.evaluate({renal.HYPOPERFUSION:1,renal.TUBULAR_INJURY:1},
                                    {**baseline,"elapsed_hours":t}).values
                self.assertAlmostEqual(both["clearance_ratio"],.45*.38)
                self.assertTrue(all(math.isfinite(x) for x in both.values()))

    def test_seeded_parameter_sweep_no_envelope_violations(self):
        rng=random.Random(741)
        for i in range(1200):
            baseline={k:rng.uniform(renal.VARIABLES[k].minimum,renal.VARIABLES[k].maximum)
                      for k in sorted(renal.BASELINE_KEYS)}
            selection={key:rng.uniform(.25,1) for key in
                       ((renal.HYPOPERFUSION,), (renal.TUBULAR_INJURY,),
                        (renal.HYPOPERFUSION,renal.TUBULAR_INJURY))[i%3]}
            prev=None
            for t in (0,6,24,48,72):
                v=renal.evaluate(selection,{**baseline,"elapsed_hours":t}).values
                self.assertTrue(all(math.isfinite(x) for x in v.values()))
                self.assertTrue(0<v["clearance_ratio"]<1)
                self.assertGreater(v["urea_nitrogen"],0)
                self.assertGreater(v["urine_output"],0)
                self.assertGreater(v["systolic_pressure"],v["diastolic_pressure"])
                if prev is not None:
                    self.assertGreater(v["creatinine"],prev)
                prev=v["creatinine"]


if __name__=="__main__":
    unittest.main()
