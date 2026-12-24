"""The electrolyte rubric binds paired released results, not hidden causes."""
from copy import deepcopy
import unittest

import water_balance_clinical as c
import water_balance_pathology as w
from water_balance_evidence import evidence_roles,PAIR_WINDOW_MS


def item(id,label,values,units,at):
    return {"id":id,"kind":"investigation","label":label,"source_ms":at,"supports":[],
            "body":{"measurements":[{"name":k,"unit":units[k],"value":v} for k,v in values.items()]}}


def samples(urine_sodium=20,offset=0):
    serum=item("serum",c.SERUM_LABEL,{"Sodium":128,"Potassium":4.0,"Chloride":96,"Glucose":5,"Urea":5,
       "Creatinine":90,"Calculated osmolarity":266,"Calculated effective osmolarity":261,
       "Simulated measured serum osmolality":269},c.SERUM,300000)
    urine=item("urine",c.URINE_LABEL,{"Urine sodium":urine_sodium,"Urine osmolality":400},c.URINE,300000+offset)
    exam={"id":"exam","kind":"examination","label":"General appearance and vital signs",
          "supports":[],"body":{"findings":[c.DRY]}}
    return [serum,urine,exam]


class WaterBalanceEvidenceTest(unittest.TestCase):
    def test_pairing_uses_collection_time_and_valid_calculations(self):
        items=samples()
        roles=evidence_roles(items)
        self.assertIn("compatible_low_effective_osmolarity",roles)
        self.assertIn("paired_low_urine_sodium",roles)
        self.assertIn("dry_mucosa",roles)
        self.assertNotIn("paired_higher_urine_sodium",roles)
        self.assertNotIn("paired_low_urine_sodium",evidence_roles(samples(offset=PAIR_WINDOW_MS+1)))
        self.assertIn("paired_low_urine_sodium",evidence_roles(samples(offset=PAIR_WINDOW_MS)))
        self.assertIn("paired_higher_urine_sodium",evidence_roles(samples(70)))
        self.assertNotIn("paired_higher_urine_sodium",evidence_roles([samples(70)[1]]))
        bad=deepcopy(items)
        next(m for m in bad[0]["body"]["measurements"] if m["name"]=="Calculated effective osmolarity")["value"]=250
        self.assertNotIn("low_sodium",evidence_roles(bad))
        self.assertNotIn("paired_low_urine_sodium",evidence_roles(bad))
        bad=deepcopy(items)
        bad[1]["body"]["measurements"][0]["unit"]="mOsm/kg"
        self.assertNotIn("paired_low_urine_sodium",evidence_roles(bad))

    def test_accuracy_and_evidence_binding_are_independent(self):
        items=samples()
        play={"_private_case":{"clinical_model":{w.SOLUTE_LOSS:True,w.WATER_RETENTION:True}},
              "clinical":{"evidence":items,"orders":{"a":{"test_id":"sodium_osmolality","status":"released"},
                                                 "b":{"test_id":"urine_osmolality_sodium","status":"released"}}}}
        catalog={**c.DIAGNOSES,"pneumonia":"Pneumonia"}
        def grade(lead,other,cited):
            return c.grade(play,{"leading_diagnosis":lead,"concurrent_diagnoses":other,
                                 "differential":[lead],"cited_evidence_ids":cited,"submitted_at_ms":1800000},catalog)["dimensions"]
        both=grade(w.SOLUTE_LOSS,[w.WATER_RETENTION],["serum","urine","exam"])
        self.assertEqual(both["diagnostic_accuracy"]["status"],"correct")
        self.assertEqual(both["evidence_binding"]["status"],"partial")
        self.assertEqual(both["evidence_binding"]["missing_diagnoses"],[w.WATER_RETENTION])
        broad=grade(c.BROAD,[],["serum"])
        self.assertEqual(broad["diagnostic_accuracy"]["status"],"appropriate_uncertainty")
        self.assertEqual(broad["evidence_binding"]["status"],"supported")
        wrong=grade("pneumonia",[],["serum","urine"])
        self.assertEqual(wrong["diagnostic_accuracy"]["status"],"incorrect")
        self.assertEqual(wrong["evidence_binding"]["status"],"insufficient")


if __name__=="__main__":
    unittest.main()
