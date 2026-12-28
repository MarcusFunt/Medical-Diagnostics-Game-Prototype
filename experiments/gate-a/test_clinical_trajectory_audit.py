"""Fictional same-case trajectory audit; no clinical data or external services."""
import importlib.util
import unittest
from unittest.mock import patch

import clinical_laboratory as lab
import patient_state as patient

class ClinicalTrajectoryAuditTests(unittest.TestCase):
    def audit(self,versions,baseline_ms=21600000,followup_ms=43200000,seed_count=30):
        self.assertIsNotNone(importlib.util.find_spec("clinical_trajectory_audit"),"paired trajectory audit not implemented")
        from clinical_trajectory_audit import audit
        return audit(versions,seed_count=seed_count,baseline_ms=baseline_ms,followup_ms=followup_ms)

    def test_static_latent_observation_distinct_from_measurement_variation(self):
        r=self.audit([patient.THYROID_MODEL,"focused-judgment/thyroid/1"])
        plain,varied=r["versions"]
        def rows(version):return [m for g in version["groups"] for m in g["measurements"]]
        self.assertEqual(sum(g["cases"] for g in plain["groups"]),30)
        self.assertTrue(all(m["ideal_unchanged"]==m["n"] and m["observed_unchanged"]==m["n"]
                            and m["measurement_component_nonzero"]==0 for m in rows(plain)))
        self.assertTrue(all(m["ideal_unchanged"]==m["n"] for m in rows(varied)))
        self.assertGreater(sum(m["observed_changed_when_ideal_unchanged"] for m in rows(varied)),0)
        self.assertTrue(all(m["ideal_delta"]["min"]==0 and m["ideal_delta"]["max"]==0 for m in rows(varied)))

    def test_dynamic_model_and_unvaried_acquisition_match(self):
        r=self.audit([patient.METABOLIC_MODEL],baseline_ms=0,followup_ms=7200000)
        rows=[m for g in r["versions"][0]["groups"] for m in g["measurements"]]
        self.assertGreater(sum(m["n"]-m["ideal_unchanged"] for m in rows),0)
        self.assertTrue(all(m["ideal_delta"]==m["observed_delta"] and m["measurement_component_nonzero"]==0 for m in rows))
        self.assertEqual(r,self.audit([patient.METABOLIC_MODEL],baseline_ms=0,followup_ms=7200000))
        self.assertEqual(r["scope"],"Developer-only paired authored fictional acquisitions; no clinical validation")
        self.assertIn("aggregate_sha256",r)

    def test_malformed_acquisition_checksum_rejected(self):
        original=lab.capture
        def tampered(*args,**kwargs):
            result=original(*args,**kwargs)
            result["acquisition"]["body_sha256"]="0"*64
            return result
        with patch.object(lab,"capture",tampered):
            with self.assertRaisesRegex(ValueError,"acquisition binding"):
                self.audit([patient.THYROID_MODEL],seed_count=1)

    def test_invalid_time_or_version_scope_rejected(self):
        for versions,first,last,count in ((["future"],0,1,1),([patient.THYROID_MODEL],10,10,1),
                                          ([patient.THYROID_MODEL],0,1,0),([patient.THYROID_MODEL],True,1,1),
                                          ([patient.THYROID_MODEL],0,patient.MAX_TIME_MS+1,1)):
            with self.subTest(versions=versions,first=first,last=last,count=count):
                with self.assertRaises(ValueError):self.audit(versions,first,last,count)

    def test_csf_kinetics_change_across_six_hour_boundary(self):
        from csf_population import VERSION
        result=self.audit([VERSION],baseline_ms=21600000,followup_ms=43200000,seed_count=2)
        groups=result["versions"][0]["groups"]
        self.assertTrue(any(g["state_unchanged_cases"]<g["cases"] for g in groups))
        self.assertTrue(any(m["ideal_unchanged"]<m["n"] for g in groups for m in g["measurements"]))

    def test_common_six_hour_boundary_is_invariant_across_public_versions(self):
        import clinical_cases as clinical
        # Earlier authored versions freeze at this boundary. Whole-body and
        # CSF models explicitly evolve their kinetic inputs and are tested separately.
        from csf_population import VERSION as CSF_VERSION
        versions=tuple(sorted(patient.SUPPORTED_MODELS - patient.WHOLE_BODY_MODELS - {CSF_VERSION}))+tuple(clinical.PRACTICE_VERSIONS)
        result=self.audit(versions,seed_count=5)
        for version in result["versions"]:
            with self.subTest(version=version["version"]):
                for group in version["groups"]:
                    self.assertEqual(group["state_unchanged_cases"],group["cases"])
                    self.assertTrue(all(m["ideal_unchanged"]==m["n"] for m in group["measurements"]))
