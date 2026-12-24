"""Developer-only state-field inventory, not clinical or numerical model validation."""
import unittest
import importlib.util
import clinical_cases as clinical
import patient_state as patient

class FieldCoverageTests(unittest.TestCase):
 def module(self):
  self.assertIsNotNone(importlib.util.find_spec('clinical_shared_field_audit'))
  import clinical_shared_field_audit as audit
  return audit
 def test_known_field_guard_refuses_unknown_wrong_owner_or_invalid_number(self):
  a=self.module();key='state.haemoglobin';valid={'status':'known','unit':patient.UNITS[key],'owner':patient.OWNER,'value':10}
  self.assertTrue(a.valid_field({key:valid},key,False))
  for change in ({'status':'unknown'},{'owner':'other'},{'unit':'wrong'},{'value':float('nan')},{'value':-1},{'value':True}):
   self.assertFalse(a.valid_field({key:{**valid,**change}},key,False))
  self.assertFalse(a.valid_field({},key,False))
 def test_actual_scope_never_proposes_automatic_panel_enablement(self):
  a=self.module();report=a.audit(clinical.THIRTEEN_FAMILY_PRACTICE_VERSION,replicates=2,families=(patient.THYROID_MODEL,patient.NUTRITION_MODEL))
  self.assertEqual(report['families'],2);self.assertEqual(report['snapshots'],12)
  self.assertFalse(report['automatic_enablement_allowed']);self.assertTrue(report['panels'])
  for panel in report['panels']:
   for variant in panel['variants']:
    self.assertEqual(variant['managed_families']+variant['other_spec_families']+variant['already_available_other_report_families']+variant['unmodeled_families'],2)
    self.assertEqual(variant['unmodeled_all_fields_available']+variant['unmodeled_incomplete_fields'],variant['unmodeled_families'])
 def test_invalid_scope_rejected(self):
  a=self.module()
  with self.assertRaises(ValueError):a.audit('future')
  with self.assertRaises(ValueError):a.audit(clinical.THIRTEEN_FAMILY_PRACTICE_VERSION,replicates=0)

if __name__=='__main__':unittest.main()
