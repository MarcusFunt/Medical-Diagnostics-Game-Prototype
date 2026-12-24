"""Pinned synthetic acid-base teaching profiles, separate from clinical cases."""
import unittest
import acid_base_pathology as mechanism


class AcidBasePopulationTests(unittest.TestCase):
    def module(self):
        import acid_base_population
        return acid_base_population

    def test_seeded_profiles_observable_contribution_and_boundaries(self):
        m=self.module()
        masks=0
        groups=[[] for _ in range(3)]
        for seed in range(600):
            p=m.profile(seed)
            self.assertEqual(p,m.profile(seed))
            self.assertEqual(mechanism.KETOTIC in p["pathologies"],seed%3 in (0,2))
            self.assertEqual(mechanism.LACTATE in p["pathologies"],seed%3 in (1,2))
            a=m.trajectory(p,0)
            b=m.trajectory(p,m.HORIZON_MS)
            self.assertEqual(b,m.trajectory(p,2*m.HORIZON_MS))
            self.assertEqual(p["lactate_component"],a["lactate"]>=3)
            self.assertEqual(p["lactate_component"],b["lactate"]>=3)
            if mechanism.KETOTIC in p["pathologies"]:
                self.assertGreaterEqual(a["beta_hydroxybutyrate"],3)
                self.assertGreaterEqual(a["glucose"],11)
            else:
                self.assertLess(a["beta_hydroxybutyrate"],1)
            if seed%3==0:
                masks+=p["lactate_component"]
            for observed in (a,b):
                self.assertGreaterEqual(observed["arterial_bicarbonate"],11)
                self.assertLessEqual(observed["arterial_bicarbonate"],20)
                self.assertGreaterEqual(observed["arterial_ph"],7.20)
                self.assertLess(observed["arterial_ph"],7.35)
                self.assertAlmostEqual(observed["anion_gap"],observed["sodium"]-observed["chloride"]-observed["serum_total_co2"],delta=.051)
            groups[seed%3].append((p["age"],p["sex"],p["phenotype"]["known_diabetes"],a["anion_gap"]))
        self.assertGreater(masks,0)
        self.assertLess(masks,len(groups[0]))
        for group in groups:
            self.assertGreater(len({x[0] for x in group}),35)
            self.assertEqual({x[1] for x in group},{"female","male"})
            self.assertEqual({x[2] for x in group},{True,False})
            self.assertTrue(any(x[3]<=12 for x in group))

    def test_intermediate_timepoints_and_report_history(self):
        m=self.module()
        for seed in range(120):
            p=m.profile(seed)
            report=m.symptom_report(p)
            self.assertEqual("been told I have diabetes" in report["history"] and "haven't" not in report["history"],
                             p["phenotype"]["known_diabetes"])
            self.assertEqual("felt nauseous" in report["presenting"],p["phenotype"]["nauseated"])
            self.assertNotIn("ketoacidosis",report["presenting"].lower())
            for i in range(25):
                s=m.trajectory(p,i*m.HORIZON_MS//24)
                self.assertGreaterEqual(s["arterial_bicarbonate"],11)
                self.assertLessEqual(s["arterial_bicarbonate"],20)
                self.assertGreaterEqual(s["arterial_ph"],7.20)
                self.assertLess(s["arterial_ph"],7.35)
                self.assertEqual(s["lactate"]>=3,p["lactate_component"])

    def test_seeds_and_times_fail_closed(self):
        m=self.module()
        m.trajectory(m.profile(2**31-1),0)
        for seed in (-1,True,2**31,1.0):
            with self.assertRaises(ValueError):
                m.profile(seed)
        for time in (-1,True,2**31,0.5):
            with self.assertRaises(ValueError):
                m.trajectory(m.profile(0),time)
