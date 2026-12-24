"""Seeded respiratory profile and course acceptance (no game integration yet)."""
import unittest
import respiratory_pathology as mechanism


class RespiratoryPopulationTest(unittest.TestCase):
    def module(self):
        import respiratory_population
        return respiratory_population

    def test_population_has_shared_bounded_gases_and_realistic_ambiguity(self):
        m = self.module()
        groups = [[], [], []]
        for seed in range(600):
            profile = m.profile(seed)
            self.assertEqual(profile, m.profile(seed))
            self.assertEqual(mechanism.INFECTION in profile["pathologies"], seed % 3 in (0, 2))
            self.assertEqual(mechanism.OBSTRUCTION in profile["pathologies"], seed % 3 in (1, 2))
            start = m.trajectory(profile, 0)
            end = m.trajectory(profile, m.HORIZON_MS)
            self.assertEqual(end, m.trajectory(profile, 2*m.HORIZON_MS))
            self.assertGreaterEqual(start["arterial_po2"], 60)
            self.assertGreaterEqual(end["arterial_po2"], 60)
            self.assertGreaterEqual(start["arterial_ph"], 7.30)
            self.assertLessEqual(end["arterial_ph"], 7.55)
            self.assertEqual(start["oxygen_saturation"], round(start["arterial_saturation"]))
            self.assertEqual(end["oxygen_saturation"], round(end["arterial_saturation"]))
            self.assertIn(start["airway_wheeze"], ("present", "absent"))
            self.assertIn(start["radiographic_opacity"], ("present", "absent"))
            groups[seed % 3].append((profile, start, end))
        for group in groups:
            self.assertGreater(len({p["age"] for p, _, _ in group}), 35)
            self.assertEqual({p["sex"] for p, _, _ in group}, {"female", "male"})
            self.assertEqual({s["airway_wheeze"] for _, s, _ in group}, {"present", "absent"})
            self.assertEqual({p["phenotype"]["prior_wheeze"] for p, _, _ in group}, {True, False})
        self.assertEqual({s["radiographic_opacity"] for _, s, _ in groups[1]}, {"absent"})
        self.assertEqual({s["radiographic_opacity"] for _, s, _ in groups[0]}, {"present", "absent"})
        self.assertLess(min(s["crp"] for _, s, _ in groups[0]), max(s["crp"] for _, s, _ in groups[1]))
        self.assertLess(min(s["white_cells"] for _, s, _ in groups[0]), max(s["white_cells"] for _, s, _ in groups[1]))
        self.assertTrue(any(s["arterial_pco2"] != e["arterial_pco2"] for group in groups for _, s, e in group))

    def test_all_intermediate_samples_remain_in_teaching_slice(self):
        m = self.module()
        for seed in range(180):
            profile = m.profile(seed)
            for i in range(25):
                result = m.trajectory(profile, i * m.HORIZON_MS // 24)
                self.assertGreaterEqual(result["arterial_po2"], 60)
                self.assertGreaterEqual(result["arterial_ph"], 7.30)
                self.assertLessEqual(result["arterial_ph"], 7.55)
                self.assertLessEqual(result["arterial_pco2"], 50)

    def test_history_is_authored_and_not_equivalent_to_truth(self):
        m = self.module()
        for seed in range(120):
            profile = m.profile(seed)
            facts = m.symptom_report(profile)
            phenotype = profile["phenotype"]
            self.assertEqual("spells of wheezing" in facts["history"], phenotype["prior_wheeze"])
            self.assertEqual("yellowish phlegm" in facts["sputum"], phenotype["productive"])
            self.assertEqual("wheezing" in facts["breath"], phenotype["current_wheeze"])
            self.assertNotIn("you have asthma", facts["history"].lower())
            self.assertIn("days", facts["onset"])
            self.assertNotEqual(facts["presenting"], "")

    def test_seed_time_and_invalid_baseline_inputs(self):
        m = self.module()
        m.trajectory(m.profile(2**31 - 1), 0)
        for seed in (-1, True, 2**31, 1.0, "1"):
            with self.assertRaises(ValueError):
                m.profile(seed)
        for time in (-1, True, 2**31, 0.1):
            with self.assertRaises(ValueError):
                m.trajectory(m.profile(0), time)
