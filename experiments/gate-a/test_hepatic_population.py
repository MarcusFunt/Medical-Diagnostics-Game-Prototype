"""Version-pinned fictional hepatobiliary population tests."""
from collections import defaultdict
import math
import unittest

import hepatic_population as p
import hepatic_pathology as h


class HepaticPopulationTest(unittest.TestCase):
    def test_population_demographics_and_intersecting_markers(self):
        groups=defaultdict(list)
        for seed in range(1200):
            q=p.profile(seed)
            self.assertEqual(p.profile(seed),q)
            key=tuple(sorted(q["pathologies"]))
            groups[key].append((q,p.trajectory(q,0)))
            self.assertEqual(p.trajectory(q,p.HORIZON_MS+1),p.trajectory(q,p.HORIZON_MS))
        self.assertEqual(set(groups),{(h.CELLULAR,),(h.EXCRETION,),tuple(sorted((h.CELLULAR,h.EXCRETION)))})
        for group in groups.values():
            self.assertEqual(len(group),400)
            self.assertEqual({q["age"] for q,_ in group},set(range(30,69)))
            self.assertEqual({q["sex"] for q,_ in group},{"female","male"})
            for field in ("itch_report","dark_urine_report","pale_stool_report","jaundice_report",
                          "scleral_icterus_exam","ruq_discomfort_report","ruq_tenderness_exam","nausea_report"):
                self.assertEqual({q["phenotype"][field] for q,_ in group},{False,True})
        for marker in ("alt","alp","total_bilirubin","liver_r_ratio"):
            self.assertLess(max(min(v[marker] for _,v in group) for group in groups.values()),
                            min(max(v[marker] for _,v in group) for group in groups.values()),marker)

    def test_state_time_validity_and_distinct_subjective_reports(self):
        for seed in range(120):
            q=p.profile(seed)
            reports=p.symptom_report(q)
            self.assertIn("itch",reports)
            self.assertIn("dark_urine",reports)
            self.assertIn("pale_stool",reports)
            self.assertNotEqual(reports["dark_urine"],reports["pale_stool"])
            for time in range(0,p.HORIZON_MS+1,900000):
                v=p.trajectory(q,time)
                self.assertTrue(all(math.isfinite(x) and x>=0 for x in v.values()))
                self.assertAlmostEqual(v["direct_bilirubin"]+v["indirect_bilirubin"],v["total_bilirubin"])
                self.assertGreater(v["systolic_pressure"],v["diastolic_pressure"])
                self.assertNotIn("inr",v)
                self.assertNotIn("bilirubin_clearance_fraction",v)

    def test_invalid_identity_and_time(self):
        for seed in (-1,True,3.3,2**31,"4"):
            with self.assertRaises(ValueError):
                p.profile(seed)
        for t in (-1,True,1.1,2**31):
            with self.assertRaises(ValueError):
                p.trajectory(p.profile(1),t)


if __name__=="__main__":
    unittest.main()
