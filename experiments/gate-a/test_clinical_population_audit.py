"""Reproducible fictional population audit; no external patient input."""
import tempfile
from pathlib import Path
import unittest

import clinical_population_audit as audit
import patient_state as patient


class PopulationAuditTests(unittest.TestCase):
    def test_synthetic_output_has_no_patient_rows_or_identifiers(self):
        result=audit.audit([patient.VARIED_MODEL,patient.WATER_BALANCE_MODEL],seed_count=6,times_ms=(0,300000))
        self.assertEqual(result,audit.audit([patient.VARIED_MODEL,patient.WATER_BALANCE_MODEL],seed_count=6,times_ms=(0,300000)))
        self.assertEqual(result["seed_count"],6)
        for version in result["versions"]:
            self.assertEqual(sum(group["cases"] for group in version["groups"]),6)
            self.assertEqual(sum(group["snapshots"] for group in version["groups"]),12)
            self.assertTrue(all(stat["n"]>0 for group in version["groups"] for stat in group["measurements"]))
            self.assertTrue(all(stat["min"]<=stat["p05"]<=stat["p25"]<=stat["median"]<=stat["p75"]<=stat["p95"]<=stat["max"]
                                for group in version["groups"] for stat in group["measurements"]))
        text=repr(result)
        for field in ("playthrough_id","case_version_id","private_case","dialogue_history","patient_snapshot_sha256"):
            self.assertNotIn(field,text)

    def test_historical_availability_is_not_current_measurement(self):
        result=audit.audit([patient.RENAL_MODEL],seed_count=12,times_ms=(0,300000))
        version=result["versions"][0]
        self.assertFalse(any(stat["panel"]=="prior_creatinine" for group in version["groups"] for stat in group["measurements"]))
        n=sum(m["n"] for group in version["groups"] for m in group["availability"] if m["panel"]=="prior_creatinine")
        self.assertEqual(n,24)

    def test_new_practice_uses_actual_measured_methods(self):
        result=audit.audit(["mixed-practice/5"],seed_count=24,times_ms=(300000,))
        managed=[m for group in result["versions"][0]["groups"] for m in group["measurements"] if m["source"]=="managed_acquisition"]
        self.assertTrue(any(m["method"].startswith("fictional-lab-variation/1:") for m in managed))
        self.assertTrue(any(m["panel"]=="sodium_osmolality" and m["method"].startswith("fictional-lab-variation/1:") for m in managed))

    def test_malformed_observation_and_historical_context_fail_closed(self):
        for body in ({"collection_context":{"kind":"unknown","days_before_encounter":2}},
                     {"collection_context":{"kind":"historical_chart","days_before_encounter":0}},
                     {"collection_context":{"kind":"historical_chart","days_before_encounter":None},"measurements":[{"name":"x","value":2,"unit":"g/L"}]},
                     {"measurements":[{"name":"x","unit":"","value":2}]},
                     {"qualitative":[{"name":"x","value":"a"},{"name":"x","value":"b"}]}):
            with self.assertRaises(ValueError):
                audit._record_panel(audit._Group(),"synthetic",body,"written","fixture",0)

    def test_constant_measurements_are_flagged_as_review_hints(self):
        group=audit._Group()
        key=("managed_acquisition","abg","authored-abg/1",0,"Arterial oxygen saturation","%")
        for value in (97,97,97):
            group.observe(key,value)
        other=("managed_acquisition","abg","authored-abg/1",0,"pH","1")
        for value in (7.4,7.41,7.4):
            group.observe(other,value)
        summary=group.summarize("fixture",("fictional",))
        self.assertEqual(len(summary["constant_measurements"]),1)
        self.assertEqual(summary["constant_measurements"][0]["name"],"Arterial oxygen saturation")
        self.assertEqual(summary["constant_measurements"][0]["n"],3)
    def test_bad_scope_is_rejected(self):
        for args in ({"versions":["future"]},{"versions":[patient.MODEL,patient.MODEL]},
                     {"versions":[patient.MODEL],"seed_count":0},{"versions":[patient.MODEL],"seed_start":True},
                     {"versions":[patient.MODEL],"times_ms":(300000,0)},{"versions":[patient.MODEL],"times_ms":(0,0)}):
            with self.assertRaises(ValueError):
                audit.audit(**args)


if __name__=="__main__":
    unittest.main()
