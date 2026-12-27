import math
import unittest

import quantitative_body_v23 as q
import timed_body_v23 as timed
import timed_body_v21 as old


class LactateHistoryTests(unittest.TestCase):
    def test_exact_segment_and_composition(self):
        a = timed.advance_lactate(.9, 8.1, .5, .5)
        self.assertAlmostEqual(a, 8.1 + (.9 - 8.1) / math.e)
        self.assertAlmostEqual(timed.advance_lactate(a, 8.1, .5, .5),
                               timed.advance_lactate(.9, 8.1, 1, .5))
        self.assertLess(timed.advance_lactate(8.1, .9, .5, .5), 8.1)
        for args in ((.9, 8, -1, .5), (.9, 8, 1, 0), (float("nan"), 8, 1, .5)):
            with self.assertRaises(ValueError):
                timed.advance_lactate(*args)

    def test_onset_rise_and_downstream_acid_base(self):
        m = {"lactic_acidosis": .9}
        values = [q.evaluate(m, {}, {"lactic_acidosis": t}).values for t in (0, .5, 2, 48)]
        self.assertAlmostEqual(values[0]["lactate"], .9)
        self.assertLess(values[1]["lactate"], values[2]["lactate"])
        self.assertLess(values[2]["lactate"], values[3]["lactate"])
        self.assertGreater(values[0]["bicarbonate"], values[1]["bicarbonate"])
        self.assertGreater(values[1]["bicarbonate"], values[3]["bicarbonate"])
        for v in values:
            self.assertAlmostEqual(v["calc_lactate_net_rate"],
                                   (v["calc_lactate_target"] - v["lactate"]) /
                                   (v["calc_lactate_response_half_time"] / math.log(2)))

    def test_independent_onsets_and_slower_response(self):
        m = {"lactic_acidosis": .9, "hepatocellular_injury": .8}
        early = q.evaluate(m, {}, {"lactic_acidosis": .5, "hepatocellular_injury": 0}).values
        late = q.evaluate(m, {}, {"lactic_acidosis": .5, "hepatocellular_injury": .5}).values
        self.assertGreater(early["calc_lactate_response_half_time"], math.log(2) * .5)
        self.assertNotAlmostEqual(late["lactate"], early["lactate"])
        self.assertEqual(early["calc_lactate_target"], late["calc_lactate_target"])

    def test_unrelated_state_and_quantity_units(self):
        m, d = {"iron_deficiency": .8}, {"iron_deficiency": 2160}
        a, b = old.evaluate(m, {}, d).values, q.evaluate(m, {}, d).values
        for key in ("haemoglobin", "creatinine", "mcv", "heart_rate"):
            self.assertEqual(a[key], b[key])
        self.assertEqual({e[0] for e in q.PANELS["lactate_kinetics"]}, set(q.KINETICS))
        for key, _, unit, _, _ in q.PANELS["lactate_kinetics"]:
            self.assertEqual(q.KINETICS[key].unit, unit)


if __name__ == "__main__":
    unittest.main()
