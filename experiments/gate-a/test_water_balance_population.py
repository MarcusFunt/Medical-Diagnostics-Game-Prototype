"""Synthetic water-balance populations are pinned and show imperfect clues."""
from collections import defaultdict
import math
import unittest
import water_balance_population as p
import water_balance_pathology as w


class WaterBalancePopulationTest(unittest.TestCase):
    def test_population_demographics_and_overlapping_clues(self):
        groups=defaultdict(list)
        for seed in range(1200):
            q=p.profile(seed)
            self.assertEqual(p.profile(seed),q)
            key=tuple(sorted(q["pathologies"]))
            v=p.trajectory(q,0)
            self.assertLess(v["sodium"],135)
            groups[key].append((q,v))
        self.assertEqual(set(groups),{(w.SOLUTE_LOSS,),(w.WATER_RETENTION,),tuple(sorted((w.SOLUTE_LOSS,w.WATER_RETENTION)))})
        for rows in groups.values():
            self.assertEqual(len(rows),400)
            self.assertEqual({q["age"] for q,_ in rows},set(range(30,69)))
            self.assertEqual({q["sex"] for q,_ in rows},{"male","female"})
            for field in ("fluid_loss_report","dry_mucosa","headache_report","nausea_report","reduced_urine_report"):
                self.assertEqual({q["phenotype"][field] for q,_ in rows},{False,True})
        for marker in ("sodium","urine_osmolality","urine_sodium"):
            self.assertLess(max(min(v[marker] for _,v in rows) for rows in groups.values()),
                            min(max(v[marker] for _,v in rows) for rows in groups.values()))

    def test_serial_observations_and_unmodeled_etiology(self):
        for seed in range(120):
            q=p.profile(seed)
            previous=None
            for t in range(0,p.HORIZON_MS+1,900000):
                v=p.trajectory(q,t)
                self.assertTrue(all(math.isfinite(x) and x>=0 for x in v.values()))
                self.assertAlmostEqual(v["calculated_osmolarity"],round(2*v["sodium"]+v["glucose"]+v["urea"],1))
                if previous is not None:
                    self.assertLessEqual(v["sodium"],previous["sodium"])
                previous=v
            self.assertEqual(p.trajectory(q,p.HORIZON_MS),p.trajectory(q,p.HORIZON_MS+1))
            self.assertNotIn("cortisol",v)
            self.assertNotIn("tsh",v)
            self.assertNotIn("antidiuresis_proxy",v)
            self.assertNotIn("SIADH",p.symptom_report(q))

    def test_invalid_identity_and_time(self):
        for seed in (-1,True,1.1,2**31):
            with self.assertRaises(ValueError):
                p.profile(seed)
        for t in (-1,True,1.1,2**31):
            with self.assertRaises(ValueError):
                p.trajectory(p.profile(0),t)


if __name__=="__main__":
    unittest.main()
