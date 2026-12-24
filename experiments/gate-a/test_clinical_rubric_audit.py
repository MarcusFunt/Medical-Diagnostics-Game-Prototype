"""Rubric audit uses only generated fictional cases and disposable authority DBs."""
import unittest
import clinical_rubric_audit as audit
import patient_state as patient

class RubricAuditTest(unittest.TestCase):
    def test_scored_correctness_and_cited_support_remain_independent(self):
        row=audit.run_case(patient.VARIED_MODEL,2)
        self.assertEqual(row["correct_without_evidence"]["accuracy"],"correct")
        self.assertEqual(row["correct_without_evidence"]["binding"],"none_cited")
        self.assertEqual(row["correct_with_evidence"]["accuracy"],"correct")
        self.assertNotEqual(row["wrong_with_evidence"]["accuracy"],"correct")
        self.assertGreaterEqual(row["alternative_choices_tested"],5)
        self.assertEqual(row["alternative_uncited_binding_violations"],0)
        self.assertTrue(row["invalid_evidence_rejected"])
        self.assertTrue(row["restored_same_feedback"])
        self.assertEqual(row["issues"],[])
    def test_newest_case_and_practice_use_exact_authority(self):
        for version in (patient.CARDIORENAL_MODEL,patient.WATER_BALANCE_MODEL,"mixed-practice/5"):
            with self.subTest(version=version):
                row=audit.run_case(version,0)
                self.assertEqual(row["correct_without_evidence"]["binding"],"none_cited")
                self.assertEqual(row["correct_with_evidence"]["accuracy"],"correct")
                self.assertEqual(row["issues"],[])
    def test_comprehensive_history_reuses_same_observations(self):
        row=audit.run_case(patient.VARIED_MODEL,2,comprehensive_history=True)
        self.assertEqual(row["baseline_with_evidence"]["accuracy"],"correct")
        self.assertEqual(row["correct_with_evidence"]["accuracy"],"correct")
        self.assertGreater(row["additional_history_items"],0)
        self.assertEqual(row["issues"],[])
    def test_scope_and_aggregation(self):
        report=audit.audit([(patient.VARIED_MODEL,0),(patient.VARIED_MODEL,1)])
        self.assertEqual(report["cases"],2)
        self.assertEqual(sum(r["cases"] for r in report["groups"]),2)
        self.assertEqual(report["issues"],[])
        self.assertNotIn("playthrough_id",repr(report))
        self.assertNotIn("patient_snapshot",repr(report))
        for scope in ([],[("bad",0)],[(patient.MODEL,True)],[(patient.MODEL,0),(patient.MODEL,0)]):
            with self.assertRaises(ValueError):audit.audit(scope)
if __name__=="__main__":unittest.main()
