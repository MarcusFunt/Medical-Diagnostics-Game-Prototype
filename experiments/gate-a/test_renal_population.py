"""Pinned synthetic renal phenotypes and observable overlap."""
from collections import defaultdict
import math
import unittest

import renal_pathology as mechanism
import renal_population as population


class RenalPopulationTest(unittest.TestCase):
    def test_seeded_profile_domains_and_trajectory(self):
        groups=defaultdict(list)
        ages=defaultdict(set)
        for seed in range(1200):
            p=population.profile(seed)
            self.assertEqual(p,population.profile(seed))
            key=tuple(sorted(p["pathologies"]))
            ages[key].add(p["age"])
            groups[key].append(p)
            a=population.trajectory(p,0)
            b=population.trajectory(p,population.HORIZON_MS)
            self.assertLessEqual(a["creatinine"],b["creatinine"])
            self.assertLessEqual(a["urea_nitrogen"],b["urea_nitrogen"])
            self.assertTrue(all(math.isfinite(x) for x in a.values()))
            self.assertTrue(all(math.isfinite(x) for x in b.values()))
            self.assertAlmostEqual(a["haematocrit"],a["red_cells"]*a["mcv"]/10,delta=.051)
            self.assertAlmostEqual(a["mch"],a["haemoglobin"]/a["red_cells"],delta=.051)
            self.assertAlmostEqual(a["mchc"],a["haemoglobin"]*100/a["haematocrit"],delta=.051)
            self.assertGreater(a["total_protein"],a["albumin"])
            self.assertNotIn("effective_clearance",a)
            self.assertNotIn("arterial_ph",a)
            self.assertNotIn("urine_ketones",a)
            self.assertEqual(population.trajectory(p,population.HORIZON_MS+1),b)
        self.assertEqual(sorted(len(v) for v in groups.values()),[400,400,400])
        for ages_seen in ages.values():
            self.assertEqual(len(ages_seen),39)
        for group in groups.values():
            self.assertTrue(all({x["phenotype"][k] for x in group}=={True,False}
                            for k in ("prior_available","reported_low_urine","dry_mucosa","low_intake")))
            for k in ("granular_casts","tubular_cells"):
                self.assertEqual({x["phenotype"][k] for x in group},{"not_seen","few","several"})

    def test_older_baseline_observation_provenance(self):
        a=next(population.profile(s) for s in range(100) if population.profile(s)["phenotype"]["prior_available"])
        b=next(population.profile(s) for s in range(100) if not population.profile(s)["phenotype"]["prior_available"])
        self.assertIsNone(population.prior_creatinine(b))
        previous=population.prior_creatinine(a)
        self.assertEqual(previous["value"],round(a["phenotype"]["baseline"]["baseline_creatinine"],1))
        self.assertGreaterEqual(previous["days_before"],14)
        self.assertNotEqual(previous["days_before"],0)

    def test_base_marker_ranges_overlap_and_subjective_reports_do_not_reveal_truth(self):
        creatinine=defaultdict(list)
        reports=defaultdict(set)
        for seed in range(240):
            p=population.profile(seed)
            key=tuple(sorted(p["pathologies"]))
            creatinine[key].append(population.trajectory(p,0)["creatinine"])
            report=population.symptom_report(p)
            reports[key].add(report["urination"])
            self.assertNotIn("acute tubular injury"," ".join(report.values()).lower())
            self.assertNotIn("hypoperfusion"," ".join(report.values()).lower())
            self.assertNotIn("history",report)  # unrelated medical history is not authored
        self.assertLess(max(min(v) for v in creatinine.values()),min(max(v) for v in creatinine.values()))
        self.assertTrue(all(len(v)==2 for v in reports.values()))

    def test_invalid_seed_and_time(self):
        for seed in (True,-1,2**31,"4"):
            with self.assertRaises(ValueError):
                population.profile(seed)
        p=population.profile(17)
        for t in (True,-1,2**31,3.2):
            with self.assertRaises(ValueError):
                population.trajectory(p,t)


if __name__=="__main__":
    unittest.main()
