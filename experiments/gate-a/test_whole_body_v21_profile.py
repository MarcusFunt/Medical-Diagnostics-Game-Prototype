import unittest

import whole_body_cases as whole
import body_spec_v18 as spec


class ProfileTimingTests(unittest.TestCase):
    def test_acute_and_chronic_defaults(self):
        expected = {1: 8760, 2: 48, 3: 48, 4: 8760}
        for seed, hours in expected.items():
            with self.subTest(seed=seed):
                patient = whole.patient_spec(whole.profile(seed, whole.VERSION_V4))
                self.assertEqual(patient.disease.elapsed_hours, hours)
                self.assertTrue(all(patient.disease.duration_of(name) == hours
                                    for name in spec.mechanisms_for(patient)))

    def test_staggered_mechanism_ages(self):
        for seed, expected in ((0, {"iron_deficiency": 2160, "chronic_inflammation": 24}),
                               (5, {"iron_deficiency": 2160, "chronic_inflammation": 48,
                                    "chronic_nephropathy": 8760})):
            with self.subTest(seed=seed):
                patient = whole.patient_spec(whole.profile(seed, whole.VERSION_V4))
                for name, hours in expected.items():
                    self.assertEqual(patient.disease.duration_of(name), hours)


if __name__ == "__main__":
    unittest.main()
