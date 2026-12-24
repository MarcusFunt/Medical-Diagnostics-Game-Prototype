"""Cardiorenal evidence pathways distinguish function, injury and mechanism."""
import unittest
from copy import deepcopy
import cardiorenal_clinical as c
import cardiac_clinical as cardiac
import renal_clinical as renal


def test_items():
    def m(name,value,unit):
        return {"name":name,"value":value,"unit":unit}
    return [
        {"id":"history","kind":"interview","label":"Patient report","supports":[],
         "body":{"answer":"I get breathless when I walk."}},
        {"id":"exam","kind":"examination","label":"Respiratory examination","supports":[],
         "body":{"findings":[cardiac.CRACKLES]}},
        {"id":"bnp","kind":"investigation","label":"BNP","supports":[],
         "body":{"measurements":[m("BNP",180,"pg/mL")]}},
        {"id":"echo","kind":"investigation","label":cardiac.WRITTEN["echo_measurements"]["label"],"supports":[],
         "body":{"measurements":[m("LV end-diastolic volume",120,"mL"),m("LV end-systolic volume",72,"mL"),
           m("Stroke volume",48,"mL"),m("LV ejection fraction",40,"%"),m("Calculated cardiac output",4.8,"L/min"),
           m("Heart rate",100,"1/min")],"findings":["No clear filling abnormality described in the written report."]}},
        {"id":"renal","kind":"investigation","label":c.RENAL_LABEL,"supports":[],"source_ms":300000,
         "body":{"measurements":[m(name,{"potassium":4.8,"serum_total_co2":22,"creatinine":140,"urea_nitrogen":26}[key],unit)
                                 for key,name,unit,_ in c.renal_specs()]}},
        {"id":"prior","kind":"investigation","label":renal.WRITTEN["prior_creatinine"]["label"],"supports":[],
         "body":{"collection_context":{"kind":"historical_chart","days_before_encounter":30},
                 "measurements":[m(renal.PRIOR_NAME,80,renal.CR_UNIT)]}},
        {"id":"sediment","kind":"investigation","label":renal.WRITTEN["urine_sediment"]["label"],"supports":[],
         "body":{"qualitative":[{"name":name,"value":"Several"} for name in renal.SEDIMENT_NAMES]}},
    ]


class CardiorenalClinicalTests(unittest.TestCase):
    def grade(self,selected,cited,*,tubular=True):
        model={"sex":"female",c.CARDIAC_SUBTYPES[0]:True,c.CARDIAC_SUBTYPES[1]:False,c.TUBULAR:tubular}
        items=test_items()
        play={"_private_case":{"clinical_model":model},"clinical":{"evidence":items,"orders":{}}}
        catalog={**c.DIAGNOSES,c.HEART:"Heart failure","pneumonia":"Pneumonia"}
        return c.grade(play,{"leading_diagnosis":selected[0],"differential":[selected[0]],
                            "concurrent_diagnoses":selected[1:],"cited_evidence_ids":cited,
                            "submitted_at_ms":1800000},catalog)["dimensions"]

    def test_correct_cardiac_subtype_counts_as_broad_reference(self):
        items=test_items()
        result=self.grade([c.CARDIAC_SUBTYPES[0],c.COUPLED,c.TUBULAR],[i["id"] for i in items])
        self.assertEqual(result["diagnostic_accuracy"]["status"],"correct")
        self.assertEqual(result["evidence_binding"]["status"],"supported")
        self.assertEqual(result["differential_quality"]["status"],"covers_reference")
        wrong=self.grade([c.CARDIAC_SUBTYPES[1],c.COUPLED,c.TUBULAR],[i["id"] for i in items])
        self.assertNotEqual(wrong["diagnostic_accuracy"]["status"],"correct")
        self.assertIn(c.CARDIAC_SUBTYPES[1],wrong["diagnostic_accuracy"]["outside_reference"])

    def test_renal_impairment_is_not_causation_or_tubular_evidence(self):
        result=self.grade([c.COUPLED],["renal","prior"])
        self.assertEqual(result["evidence_binding"]["status"],"insufficient")
        result=self.grade([c.TUBULAR],["renal","prior"])
        self.assertEqual(result["evidence_binding"]["status"],"insufficient")
        result=self.grade([c.HEART,c.COUPLED,c.TUBULAR],["history","exam","bnp","echo","renal","prior"])
        self.assertEqual(result["diagnostic_accuracy"]["status"],"correct")
        self.assertEqual(result["evidence_binding"]["status"],"partial")
        self.assertEqual(result["evidence_binding"]["missing_diagnoses"],[c.TUBULAR])

    def test_conflicting_or_malformed_measurements_cannot_support_renal_role(self):
        items=test_items()
        roles=c.evidence_roles(items,"female")
        self.assertIn("raised_creatinine",roles)
        self.assertIn("creatinine_change",roles)
        self.assertIn("tubular_sediment",roles)
        malformed=deepcopy(items[4])
        next(m for m in malformed["body"]["measurements"] if m["name"]=="Creatinine")["unit"]="mg/dL"
        self.assertFalse({"raised_creatinine","creatinine_change"}&c.evidence_roles([malformed,items[5]],"female"))
        self.assertFalse({"raised_creatinine","creatinine_change"}&c.evidence_roles([items[5]],"female"))
        false_positive=self.grade([c.TUBULAR],["renal","sediment"],tubular=False)
        self.assertEqual(false_positive["diagnostic_accuracy"]["status"],"incorrect")
        self.assertEqual(false_positive["evidence_binding"]["status"],"supported")


if __name__=="__main__":
    unittest.main()
