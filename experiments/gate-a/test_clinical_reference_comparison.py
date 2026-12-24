"""Aggregate comparison tests use invented statistics, never clinical rows."""
import copy
import unittest
from contracts.platform_v1 import canonical_sha256
import clinical_population_audit as audit
import clinical_reference_comparison as compare
import patient_state as patient

class ReferenceComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=audit.audit([patient.VARIED_MODEL],seed_count=18,times_ms=(0,))
        group=cls.report["versions"][0]["groups"][0]
        stat=next(m for m in group["measurements"] if m["source"]=="managed_acquisition")
        cls.selection={"version":patient.VARIED_MODEL,"model_version":group["model_version"],
            "reference_components":group["reference_components"],
            **{k:stat[k] for k in ("source","panel","method","time_ms","name","unit")}}
        cls.stat=stat
    def mapping(self):
        return {"schema":"reference-aggregate-comparison/1","mappings":[{"id":"fixture",
            "selection":copy.deepcopy(self.selection),
            "reference":{"title":"Invented aggregate fixture","citation":"https://example.invalid/synthetic",
                         "population":"Invented matched cohort","measurement_context":"Fixture, not real data",
                         "unit":self.stat["unit"],"n":30,"p25":self.stat["p25"],"median":self.stat["median"],"p75":self.stat["p75"]},
            "review":{"approved":True,"note":"Synthetic mapping test only"}}]}
    def test_equal_aggregate_has_zero_difference(self):
        out=compare.compare(self.report,self.mapping())
        row=out["comparisons"][0]
        self.assertEqual(row["status"],"descriptive_comparison")
        self.assertEqual(row["median_difference"],0)
        self.assertEqual(row["iqr_intersection"],[self.stat["p25"],self.stat["p75"]])
        self.assertEqual(out["source_audit_sha256"],self.report["aggregate_sha256"])
    def test_unit_context_and_review_fail_closed(self):
        for path,value in [(("reference","unit"),"wrong"),(("reference","measurement_context"),""),
            (("review","approved"),False),(("reference","n"),True),(("reference","p25"),float("nan")),
            (("reference","median"),1e20),(("reference","citation"),""),
            (("selection","method"),"invented method")]:
            mapping=self.mapping();mapping["mappings"][0][path[0]][path[1]]=value
            row=compare.compare(self.report,mapping)["comparisons"][0]
            self.assertEqual(row["status"],"not_comparable",path)
            self.assertNotIn("median_difference",row)
    def test_mismatched_selection_does_not_fall_back_to_other_groups(self):
        mapping=self.mapping();mapping["mappings"][0]["selection"]["reference_components"]=["other"]
        self.assertEqual(compare.compare(self.report,mapping)["comparisons"][0]["status"],"not_comparable")
    def test_tamper_and_duplicate_block_whole_input(self):
        report=copy.deepcopy(self.report);report["seed_count"]+=1
        with self.assertRaises(ValueError):compare.compare(report,self.mapping())
        mapping=self.mapping();mapping["mappings"].append(copy.deepcopy(mapping["mappings"][0]))
        with self.assertRaises(ValueError):compare.compare(self.report,mapping)
    def test_reversed_interquartile_range_is_rejected(self):
        mapping=self.mapping();mapping["mappings"][0]["reference"]["p25"]=self.stat["p75"]+1
        self.assertEqual(compare.compare(self.report,mapping)["comparisons"][0]["status"],"not_comparable")
    def test_disjoint_intervals_and_small_groups(self):
        mapping=self.mapping(); row=mapping["mappings"][0]; ref=row["reference"]
        ref["p25"]=self.stat["max"]+2;ref["median"]=self.stat["max"]+3;ref["p75"]=self.stat["max"]+4
        self.assertIsNone(compare.compare(self.report,mapping)["comparisons"][0]["iqr_intersection"])
        ref["n"]=2
        self.assertEqual(compare.compare(self.report,mapping)["comparisons"][0]["status"],"not_comparable")
if __name__=="__main__":unittest.main()
