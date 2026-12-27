import math
import unittest

import timed_body_v21 as body
import timed_iron_v20 as old
from renal_trajectory_v21 import RenalSegment, advance, simulate, tubular_at
from renal_kinetics_v20 import concentration


class HistoryTests(unittest.TestCase):
    def test_healthy_and_single_cause(self):
        healthy = body.evaluate({}, {}, {}).values
        self.assertEqual(healthy["haemoglobin"], 140)
        self.assertEqual(healthy["creatinine"], 78)
        a = body.evaluate({"iron_deficiency": .8}, {}, {"iron_deficiency": 2160}).values
        b = old.evaluate({"iron_deficiency": .8}, {}, {"iron_deficiency": 2160}).values
        self.assertAlmostEqual(a["haemoglobin"], b["haemoglobin"])
        self.assertAlmostEqual(a["mcv"], b["mcv"])

    def test_mixed_onsets_are_independent_and_ordered(self):
        m = {"iron_deficiency": .8, "chronic_inflammation": .7,
             "chronic_nephropathy": .8, "folate_deficiency": .6}
        ages = {"iron_deficiency": 2160, "chronic_inflammation": 24,
                "chronic_nephropathy": 4320, "folate_deficiency": 72}
        early = body.evaluate(m, {}, ages).values
        late = body.evaluate(m, {}, {**ages, "chronic_inflammation": 2160}).values
        reordered = body.evaluate(dict(reversed(list(m.items()))), {}, ages).values
        self.assertEqual(early, reordered)
        self.assertGreater(early["haemoglobin"], late["haemoglobin"])
        self.assertNotEqual(early["mcv"], late["mcv"])
        self.assertGreater(early["creatinine"], 78)
        self.assertGreater(early["ferritin"], 0)

    def test_injury_and_perfusion_have_separate_histories(self):
        m = {"renal_hypoperfusion": .8, "acute_tubular_injury": .8}
        early = body.evaluate(m, {}, {"renal_hypoperfusion": 24, "acute_tubular_injury": 0}).values
        late = body.evaluate(m, {}, {"renal_hypoperfusion": 24, "acute_tubular_injury": 24}).values
        self.assertEqual(early["tubular_drive"], 0)
        self.assertGreater(late["tubular_drive"], 0)
        self.assertGreater(late["creatinine"], early["creatinine"])
        self.assertLess(late["effective_clearance"], early["effective_clearance"])

    def test_broader_mixed_histories(self):
        groups = (
            ("iron_deficiency", "folate_deficiency", "cobalamin_deficiency"),
            ("haemolysis", "marrow_suppression", "chronic_inflammation"),
            ("chronic_blood_loss", "chronic_nephropathy", "iron_deficiency"),
            ("acute_blood_loss", "renal_hypoperfusion", "acute_tubular_injury"),
            ("pneumonic_consolidation", "systemic_infection", "chronic_nephropathy"),
            ("systolic_dysfunction", "renal_hypoperfusion", "acute_tubular_injury"),
        )
        for names in groups:
            with self.subTest(names=names):
                mechanisms = dict(zip(names, (.65, .55, .7)))
                ages = dict(zip(names, (2160, 72, 24)))
                result = body.evaluate(mechanisms, {}, ages).values
                reverse = body.evaluate(dict(reversed(list(mechanisms.items()))), {},
                                        dict(reversed(list(ages.items())))).values
                self.assertEqual(result, reverse)
                self.assertTrue(all(math.isfinite(v) for v in result.values()))
                self.assertGreater(result["haemoglobin"], 0)
                self.assertGreater(result["creatinine"], 0)

    def test_recovery_and_mass_balance(self):
        injury = RenalSegment(48, 2, .8, 450)
        recovery = RenalSegment(168, 6, 0, 450)
        c1, t1 = simulate(75, 40, [injury])
        c2, t2 = advance(c1, 40, t1, recovery, .25)
        self.assertGreater(c1, 75)
        self.assertLess(c2, c1)
        self.assertLess(t2, t1)
        self.assertAlmostEqual(t2, .8 * (1-math.exp(-48/18)) * math.exp(-168/72), places=10)
        fine, _ = advance(75, 40, 0, injury, .1)
        coarse, _ = advance(75, 40, 0, injury, 1)
        self.assertLess(abs(fine-coarse), .01)
        runtime, _ = advance(75, 40, 0, injury, 24)
        self.assertAlmostEqual(runtime, coarse)
        steady, _ = advance(75, 40, 0, RenalSegment(48, 6, 0, 450))
        self.assertAlmostEqual(steady, concentration(75, 450, 6, 40, 48))

    def test_validation(self):
        for durations in ({}, {"iron_deficiency": -1}, {"iron_deficiency": float("nan")}):
            with self.assertRaises(ValueError):
                body.evaluate({"iron_deficiency": .5}, {}, durations)
        with self.assertRaises(ValueError):
            body.evaluate({"not_a_mechanism": .5}, {}, {"not_a_mechanism": 1})
        with self.assertRaises(ValueError):
            RenalSegment(1, -1, 0, 2)
        with self.assertRaises(ValueError):
            tubular_at(0, 2, 1)


if __name__ == "__main__":
    unittest.main()
