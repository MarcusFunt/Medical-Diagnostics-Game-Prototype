import math
import unittest

from renal_adaptation_v21 import FiltrationAdaptation


class AdaptationTests(unittest.TestCase):
    def test_bounds_and_concentration(self):
        model = FiltrationAdaptation(.52, .737, .613, 10, 12852)
        self.assertAlmostEqual(model.fraction(0), .52)
        values = [model.fraction(t) for t in (0, 24, 96, 2160, 8760)]
        self.assertEqual(values, sorted(values))
        self.assertTrue(all(.52 <= v <= .737 for v in values))
        c = model.concentrations([0, 24, 48, 96], 77, 77 * 5.87, 5.87, 37.11)
        self.assertEqual(c[0], 77)
        self.assertGreater(c[1], 77)
        self.assertTrue(all(math.isfinite(x) for x in c))

    def test_reject_invalid_parameters_and_order(self):
        for args in ((.8, .5, .5, 1, 2), (.5, .8, 2, 1, 2), (.5, .8, .5, 2, 1)):
            with self.assertRaises(ValueError):
                FiltrationAdaptation(*args)
        model = FiltrationAdaptation(.5, .8, .5, 1, 2)
        with self.assertRaises(ValueError):
            model.concentrations([2, 1], 77, 450, 6, 40)


if __name__ == "__main__":
    unittest.main()
