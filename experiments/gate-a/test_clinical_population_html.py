"""Static developer audit visualization: fictional aggregates only."""
import copy
import unittest
from contracts.platform_v1 import canonical_sha256
import clinical_population_audit as audit
import clinical_population_html as render
import patient_state as patient

class PopulationHtmlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=audit.audit([patient.VARIED_MODEL,patient.WATER_BALANCE_MODEL],seed_count=12,times_ms=(0,300000))
    def test_self_contained_report_includes_exact_scope_and_units(self):
        html=render.render(self.report,time_ms=0)
        self.assertIn(self.report["aggregate_sha256"],html)
        self.assertIn("Fictional population audit",html)
        self.assertIn("not clinical validation",html)
        self.assertIn("median",html.lower())
        self.assertIn("adult-water-balance-v14",html)
        self.assertIn("<svg",html)
        self.assertNotIn("<script",html)
        self.assertNotIn("https://",html)
    def test_escaped_labels_and_checksum_failure(self):
        tampered=copy.deepcopy(self.report)
        tampered["versions"][0]["groups"][0]["reference_components"]=["<script>alert(1)</script>"]
        with self.assertRaises(ValueError):render.render(tampered)
        body={k:v for k,v in tampered.items() if k!="aggregate_sha256"}
        tampered["aggregate_sha256"]=canonical_sha256(body)
        html=render.render(tampered)
        self.assertNotIn("<script>alert",html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;",html)
    def test_checksum_is_not_a_substitute_for_numeric_shape_validation(self):
        bad=copy.deepcopy(self.report)
        bad["versions"][0]["cases"]="<script>alert(1)</script>"
        bad["aggregate_sha256"]=canonical_sha256({k:v for k,v in bad.items() if k!="aggregate_sha256"})
        with self.assertRaises(ValueError):render.render(bad)
    def test_invalid_time_rejected_and_methods_not_pooled(self):
        with self.assertRaises(ValueError):render.render(self.report,time_ms=123)
        groups=render.measurement_groups(self.report["versions"][0],0)
        self.assertTrue(all(len(key)==5 for key in groups))
        for key,rows in groups.items():
            for component,stat in rows:
                self.assertEqual((stat["panel"],stat["method"],stat["name"],stat["unit"]),key[1:])
                self.assertEqual(stat["time_ms"],0)
if __name__=="__main__":unittest.main()
