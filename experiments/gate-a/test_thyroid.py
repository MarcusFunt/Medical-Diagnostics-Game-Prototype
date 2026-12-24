import math
import unittest
import thyroid_pathology as model
import thyroid_population as population

class ThyroidCompositionTests(unittest.TestCase):
    def test_components_produce_qualitatively_distinct_marker_patterns(self):
        base=model.evaluate({}).values
        primary=model.evaluate({model.PRIMARY:.7}).values
        central=model.evaluate({model.CENTRAL:.7}).values
        excess=model.evaluate({model.EXCESS:.7}).values
        illness=model.evaluate({model.ILLNESS:.7}).values
        self.assertLess(primary['free_t4'],base['free_t4']);self.assertGreater(primary['tsh'],base['tsh'])
        self.assertLess(central['free_t4'],base['free_t4']);self.assertLess(central['tsh'],base['tsh']*1.25)
        self.assertGreater(excess['free_t4'],base['free_t4']);self.assertLess(excess['tsh'],base['tsh'])
        self.assertLess(illness['free_t3']/base['free_t3'],illness['free_t4']/base['free_t4'])
        self.assertLess(primary['heart_rate'],base['heart_rate']);self.assertGreater(excess['heart_rate'],base['heart_rate'])
    def test_illness_modifies_shared_axis_without_replacing_primary_mechanism(self):
        single=model.evaluate({model.PRIMARY:.65}).values
        joined=model.evaluate({model.PRIMARY:.65,model.ILLNESS:.5}).values
        self.assertLess(joined['free_t3'],single['free_t3'])
        self.assertLess(joined['conversion_proxy'],single['conversion_proxy'])
        self.assertEqual(joined['primary_drive'],single['primary_drive'])
        self.assertEqual(joined,model.evaluate({model.ILLNESS:.5,model.PRIMARY:.65}).values)
    def test_mutually_exclusive_origins_and_invalid_parameters_fail_closed(self):
        for selected in ({model.PRIMARY:.4,model.CENTRAL:.5},{model.PRIMARY:.4,model.EXCESS:.5},{model.CENTRAL:.4,model.EXCESS:.5},{model.ILLNESS:float('nan')}):
            with self.assertRaises(ValueError):model.evaluate(selected)
        with self.assertRaises(ValueError):model.evaluate({}, {'baseline_tsh':-1})

class ThyroidPopulationTests(unittest.TestCase):
    def test_version_pinned_profile_and_trajectory(self):
        self.assertEqual(population.VERSION,'adult-thyroid-v16')
        self.assertEqual(population.profile(17),population.profile(17));self.assertNotEqual(population.profile(17),population.profile(24))
        for seed in range(140):
            p=population.profile(seed)
            self.assertEqual(set(p['pathologies']),set(population.PATTERNS[seed%len(population.PATTERNS)]))
            for time in (0,600000,3600000,21600000,2**31-1):
                values=population.trajectory(p,time)
                for key in ('tsh','free_t4','free_t3','heart_rate','temperature','systolic_pressure','diastolic_pressure'):
                    self.assertTrue(math.isfinite(values[key]));self.assertGreater(values[key],0)
                self.assertGreater(values['systolic_pressure'],values['diastolic_pressure'])
            self.assertEqual(population.trajectory(p,21600000),population.trajectory(p,2**31-1))
    def test_patient_symptoms_are_neither_universal_nor_disease_labels(self):
        reports={k:[] for k in range(len(population.PATTERNS))}
        for seed in range(700):
            p=population.profile(seed);report=population.symptom_report(p);reports[seed%len(reports)].append(report)
            self.assertNotIn('thyroid',report['presenting'].lower())
        for group in reports.values():
            for key in ('temperature_preference','palpitations','concentration','bowel_change','tremor'):
                self.assertGreater(len({r[key] for r in group}),1)

if __name__=='__main__':unittest.main()
