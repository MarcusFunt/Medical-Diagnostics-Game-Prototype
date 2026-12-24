"""Cardiorenal profiles retain independent renal and cardiac evidence."""
import math
from collections import defaultdict
import unittest

import cardiac_pathology as cardiac
import renal_pathology as renal
import cardiorenal_population as p


class CardiorenalPopulationTests(unittest.TestCase):
    def test_population_demographics_and_overlapping_markers(self):
        groups=defaultdict(list)
        for seed in range(1200):
            q=p.profile(seed)
            self.assertEqual(p.profile(seed),q)
            key=tuple(sorted(q["pathologies"]))
            groups[key].append((q,p.trajectory(q,0)))
        self.assertEqual(len(groups),6)
        for rows in groups.values():
            self.assertEqual(len(rows),200)
            self.assertGreaterEqual(len({q["age"] for q,_ in rows}),37)
            self.assertEqual({q["sex"] for q,_ in rows},{"male","female"})
            for field in ("orthopnea_report","crackles","reduced_urine_report","prior_available"):
                self.assertEqual({q["phenotype"][field] for q,_ in rows},{False,True})
        a=[v["creatinine"] for key,rows in groups.items() if renal.TUBULAR_INJURY not in key for _,v in rows]
        b=[v["creatinine"] for key,rows in groups.items() if renal.TUBULAR_INJURY in key for _,v in rows]
        self.assertLess(max(min(a),min(b)),min(max(a),max(b)))
        no_injury=[q["phenotype"]["granular_casts"] for key,rows in groups.items() if renal.TUBULAR_INJURY not in key for q,_ in rows]
        self.assertIn("several",no_injury)
        have_injury=[q["phenotype"]["granular_casts"] for key,rows in groups.items() if renal.TUBULAR_INJURY in key for q,_ in rows]
        self.assertIn("not_seen",have_injury)

    def test_serial_values_and_history_temporal_scope(self):
        for seed in range(120):
            q=p.profile(seed)
            previous=None
            for t in range(0,p.HORIZON_MS+1,900000):
                v=p.trajectory(q,t)
                self.assertTrue(all(math.isfinite(x) and x>=0 for x in v.values()))
                if previous is not None:
                    self.assertGreaterEqual(v["creatinine"],previous["creatinine"])
                    self.assertEqual(v["heart_rate"],previous["heart_rate"])
                    self.assertEqual(v["systolic_pressure"],previous["systolic_pressure"])
                previous=v
            before=p.prior_creatinine(q)
            if before is not None:
                self.assertTrue(14<=before["days_before"]<=180)
            self.assertEqual(p.trajectory(q,p.HORIZON_MS),p.trajectory(q,p.HORIZON_MS+1))
            self.assertNotIn("fluid_intake",p.symptom_report(q))
            self.assertNotIn("renal_hypoperfusion",p.symptom_report(q))

    def test_invalid_identity_and_time(self):
        for seed in (-1,True,1.1,2**31):
            with self.assertRaises(ValueError):
                p.profile(seed)
        for t in (-1,True,1.1,2**31):
            with self.assertRaises(ValueError):
                p.trajectory(p.profile(0),t)


if __name__=="__main__":
    unittest.main()
