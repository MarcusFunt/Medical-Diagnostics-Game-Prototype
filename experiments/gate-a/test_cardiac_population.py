"""Synthetic varied cardiopulmonary phenotypes and overlap."""
from collections import defaultdict
import math
import unittest

import cardiac_population as p
import cardiac_pathology as model


class CardiacPopulationTest(unittest.TestCase):
    def test_population_independent_demographics_and_observations(self):
        groups=defaultdict(list)
        ages=defaultdict(set)
        for seed in range(1200):
            profile=p.profile(seed)
            self.assertEqual(profile,p.profile(seed))
            key=tuple(sorted(profile["pathologies"]))
            ages[key].add(profile["age"])
            groups[key].append(profile)
            a=p.trajectory(profile,0)
            b=p.trajectory(profile,p.HORIZON_MS)
            self.assertTrue(all(math.isfinite(x) for x in a.values()))
            self.assertTrue(all(math.isfinite(x) for x in b.values()))
            self.assertAlmostEqual(a["stroke_volume"],a["ventricular_edv"]-a["ventricular_esv"],delta=.051)
            self.assertAlmostEqual(a["ejection_fraction"],100*a["stroke_volume"]/a["ventricular_edv"],delta=.051)
            self.assertAlmostEqual(a["cardiac_output"],a["heart_rate"]*a["stroke_volume"]/1000,delta=.0051)
            self.assertLessEqual(a["bnp"],b["bnp"])
            self.assertNotIn("filling_pressure_proxy",a)
            self.assertNotIn("arterial_ph",a)
            self.assertEqual(p.trajectory(profile,p.HORIZON_MS+1),b)
            if key==(model.FILLING,):
                self.assertGreater(a["ejection_fraction"],50)
        self.assertEqual(sorted(len(g) for g in groups.values()),[400,400,400])
        for ages_seen in ages.values():
            self.assertEqual(len(ages_seen),39)
        for g in groups.values():
            self.assertTrue(all({x["phenotype"][k] for x in g}=={True,False} for k in
                ("orthopnea_report","swelling_report","crackles","oedema_exam","radiographic_congestion","filling_clue")))

    def test_marker_overlap_and_no_perfect_symptom_label(self):
        groups=defaultdict(list)
        reports=defaultdict(set)
        for seed in range(240):
            profile=p.profile(seed)
            key=tuple(sorted(profile["pathologies"]))
            groups[key].append(p.trajectory(profile,0)["bnp"])
            report=p.symptom_report(profile)
            reports[key].add(report["breath"])
            self.assertNotIn("heart failure"," ".join(report.values()).lower())
            self.assertNotIn("ejection fraction"," ".join(report.values()).lower())
            self.assertNotIn("history",report)
        self.assertLess(max(min(g) for g in groups.values()),min(max(g) for g in groups.values()))
        self.assertTrue(all(len(g)==2 for g in reports.values()))

    def test_invalid_identity_and_time(self):
        for seed in (-1,True,2**31,"4"):
            with self.assertRaises(ValueError):
                p.profile(seed)
        profile=p.profile(11)
        for t in (True,-1,2**31,2.4):
            with self.assertRaises(ValueError):
                p.trajectory(profile,t)


if __name__=="__main__":
    unittest.main()
