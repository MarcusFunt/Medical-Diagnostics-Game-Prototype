"""Fictional liver injury and excretion mechanisms share a bilirubin pool."""
import math
import random
import unittest

import hepatic_pathology as h


class HepaticPathologyTest(unittest.TestCase):
    def test_baseline_and_exact_released_bilirubin_conservation(self):
        v=h.evaluate({}).values
        self.assertAlmostEqual(v["total_bilirubin"],v["baseline_total_bilirubin"])
        self.assertAlmostEqual(v["direct_bilirubin"]+v["indirect_bilirubin"],v["total_bilirubin"])
        for components in ({},{h.CELLULAR:.7},{h.EXCRETION:.7},{h.CELLULAR:.7,h.EXCRETION:.7}):
            o=h.observations(components)
            self.assertAlmostEqual(o["direct_bilirubin"]+o["indirect_bilirubin"],o["total_bilirubin"],places=8)
            self.assertAlmostEqual(o["liver_r_ratio"],round((o["alt"]/h.ALT_ULN)/(o["alp"]/h.ALP_ULN),2))
            self.assertNotIn("bilirubin_clearance_fraction",o)
            self.assertNotIn("inr",o)
            self.assertNotIn("albumin",o)

    def test_separate_components_have_overlapping_observations(self):
        healthy=h.evaluate({}).values
        cell=h.evaluate({h.CELLULAR:.8}).values
        excr=h.evaluate({h.EXCRETION:.8}).values
        both=h.evaluate({h.CELLULAR:.8,h.EXCRETION:.8}).values
        self.assertGreater(cell["alt"],excr["alt"])
        self.assertGreater(excr["alp"],cell["alp"])
        self.assertGreater(excr["direct_bilirubin"],cell["direct_bilirubin"])
        self.assertGreater(excr["alt"],healthy["alt"])
        self.assertGreater(cell["alp"],healthy["alp"])
        self.assertGreater(both["alt"],cell["alt"])
        self.assertGreater(both["alp"],excr["alp"])
        self.assertGreater(both["total_bilirubin"],excr["total_bilirubin"])
        self.assertLess(both["bilirubin_clearance_fraction"],excr["bilirubin_clearance_fraction"])
        self.assertEqual(h.evaluate({h.EXCRETION:.8,h.CELLULAR:.8}).values,both)

    def test_generated_ranges_and_marker_overlap(self):
        rng=random.Random(9217)
        groups=[[] for _ in range(3)]
        for idx in range(2100):
            pattern=idx%3
            baseline={k:rng.uniform(h.VARIABLES[k].minimum,h.VARIABLES[k].maximum) for k in sorted(h.BASELINE_KEYS)}
            selection={k:rng.uniform(.25,1) for k in (
                (h.CELLULAR,) if pattern==0 else (h.EXCRETION,) if pattern==1 else (h.CELLULAR,h.EXCRETION))}
            v=h.observations(selection,baseline)
            self.assertTrue(all(math.isfinite(x) and x>=0 for x in v.values()))
            self.assertLessEqual(v["direct_bilirubin"],v["total_bilirubin"])
            self.assertAlmostEqual(v["direct_bilirubin"]+v["indirect_bilirubin"],v["total_bilirubin"])
            groups[pattern].append(v)
        for marker in ("alt","alp","total_bilirubin","liver_r_ratio"):
            self.assertLess(max(min(v[marker] for v in group) for group in groups),
                            min(max(v[marker] for v in group) for group in groups),marker)

    def test_malformed_inputs_fail_closed(self):
        for case in ({h.CELLULAR:0},{h.CELLULAR:True},{h.CELLULAR:float("nan")},
                     {h.CELLULAR:1.1},{"unmodeled":.7},{h.EXCRETION:10**400}):
            with self.assertRaises(ValueError):
                h.evaluate(case)
        for baseline in ({"alt":12},{"baseline_alt":0},{"baseline_alt":False},
                         {"baseline_alt":float("inf")},{"cellular_drive":.8}):
            with self.assertRaises(ValueError):
                h.evaluate({},baseline)


if __name__=="__main__":
    unittest.main()
