"""Developer audit of menu-availability leakage; never inspect patient observations."""
import unittest
import importlib.util
import clinical_cases as clinical
import patient_state as patient

class AvailabilityAuditTests(unittest.TestCase):
 def module(self):
  self.assertIsNotNone(importlib.util.find_spec('clinical_availability_audit'))
  import clinical_availability_audit as audit
  return audit
 def test_status_patterns_are_not_diagnoses_or_classification_accuracy(self):
  audit=self.module()
  report=audit.summarize([('a',('ok','no')),('b',('ok','ok')),('c',('no','ok'))],
                         [('a',('ok','no')),('b',('ok','no')),('c',('no','no'))])
  self.assertEqual(report['distinct_training_status_vectors'],3)
  self.assertEqual(report['heldout_exact_single_family_matches'],1)
  self.assertEqual(report['heldout_unique_wrong_family'],1)
  self.assertEqual(report['heldout_unseen_vectors'],1)
  self.assertEqual(report['maximum_single_request_unique_families'],1)
 def test_actual_shared_catalog_initial_uniform_but_request_statuses_can_differ(self):
  audit=self.module();version=clinical.THIRTEEN_FAMILY_PRACTICE_VERSION
  result=audit.audit(version,seeds_per_family=1,families=(patient.THYROID_MODEL,patient.NUTRITION_MODEL))
  self.assertEqual(result['initial_menu_signatures'],1)
  self.assertEqual(result['training_cases'],2);self.assertEqual(result['heldout_cases'],2)
  self.assertEqual(result['distinct_training_status_vectors'],2)
  self.assertEqual(result['heldout_exact_single_family_matches'],2)
  self.assertGreater(result['unsupported_requests'],0)
  self.assertEqual(result['unsupported_mutations'],0)
  self.assertNotIn('seed',str(result));self.assertNotIn('evidence_id',str(result))
 def test_rejects_nonshared_or_invalid_scope(self):
  audit=self.module()
  for v,k in [('future',1),(clinical.PRACTICE_VERSION,1),(clinical.THIRTEEN_FAMILY_PRACTICE_VERSION,0)]:
   with self.assertRaises(ValueError):audit.audit(v,seeds_per_family=k)

if __name__=='__main__':unittest.main()
