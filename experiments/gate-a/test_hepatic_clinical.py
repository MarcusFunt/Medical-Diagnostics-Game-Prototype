"""Fictional marker pathways depend on released measurements, not labels."""
from copy import deepcopy
import unittest

import hepatic_clinical as c
import hepatic_pathology as h


def evidence(label, values, units, id="ev"):
    return {"id":id,"kind":"investigation","label":label,"supports":[],
            "body":{"measurements":[{"name":k,"unit":units[k],"value":v} for k,v in values.items()]}}


def panels():
    # Deliberately constructed fictional test readings, not clinical advice.
    enzymes=evidence(c.ENZYME_LABEL,{"ALT":240,"AST":150,"Alkaline phosphatase":240,"GGT":140,
                                              "ALT/ALP R ratio":3},c.ENZYMES,"enzymes")
    bilirubin=evidence(c.BILIRUBIN_LABEL,{"Total bilirubin":50,"Direct bilirubin":35,"Indirect bilirubin":15},
                       c.BILIRUBIN,"bilirubin")
    return [enzymes,bilirubin]


class HepaticEvidenceTest(unittest.TestCase):
    def test_exact_ratio_and_fraction_binding(self):
        items=panels()
        expected={"abnormal_liver_enzymes","compatible_cellular_pattern","compatible_excretory_enzymes",
                  "raised_bilirubin","direct_predominant_bilirubin"}
        self.assertEqual(c.evidence_roles(items),expected)
        for panel,name,value in ((0,"ALT/ALP R ratio",4),(0,"Alkaline phosphatase",0),
                                 (1,"Indirect bilirubin",10),(1,"Direct bilirubin",60),
                                 (0,"ALT",float("inf"))):
            with self.subTest(panel=panel,name=name,value=value):
                bad=deepcopy(items[panel])
                next(m for m in bad["body"]["measurements"] if m["name"]==name)["value"]=value
                self.assertEqual(c.evidence_roles([bad]),set())
        bad=deepcopy(items[1]);bad["body"]["measurements"][0]["unit"]="mg/dL"
        self.assertEqual(c.evidence_roles([bad]),set())

    def test_high_alt_does_not_alone_establish_cellular_contributor(self):
        item=panels()[0]
        next(m for m in item["body"]["measurements"] if m["name"]=="Alkaline phosphatase")["value"]=480
        next(m for m in item["body"]["measurements"] if m["name"]=="ALT/ALP R ratio")["value"]=1.5
        roles=c.evidence_roles([item])
        self.assertIn("abnormal_liver_enzymes",roles)
        self.assertIn("compatible_excretory_enzymes",roles)
        self.assertNotIn("compatible_cellular_pattern",roles)

    def test_concurrent_evidence_never_borrows_hidden_truth(self):
        items=panels()
        play={"_private_case":{"clinical_model":{h.CELLULAR:True,h.EXCRETION:True}},
              "clinical":{"evidence":items,"orders":{"a":{"test_id":"liver_enzymes","status":"released"},
                                                 "b":{"test_id":"bilirubin_fractionation","status":"released"}}}}
        catalog={**c.DIAGNOSES,"pneumonia":"Pneumonia"}
        def grade(lead,other,cited):
            return c.grade(play,{"leading_diagnosis":lead,"concurrent_diagnoses":other,
                                 "differential":[lead],"cited_evidence_ids":cited,"submitted_at_ms":1800000},catalog)["dimensions"]
        both=grade(h.CELLULAR,[h.EXCRETION],["enzymes","bilirubin"])
        self.assertEqual(both["diagnostic_accuracy"]["status"],"correct")
        self.assertEqual(both["evidence_binding"]["status"],"supported")
        no_fraction=grade(h.CELLULAR,[h.EXCRETION],["enzymes"])
        self.assertEqual(no_fraction["evidence_binding"]["status"],"partial")
        self.assertEqual(no_fraction["evidence_binding"]["missing_diagnoses"],[h.EXCRETION])
        broad=grade(c.BROAD,[],["enzymes"])
        self.assertEqual(broad["diagnostic_accuracy"]["status"],"appropriate_uncertainty")
        wrong=grade("pneumonia",[],["enzymes","bilirubin"])
        self.assertEqual(wrong["diagnostic_accuracy"]["status"],"incorrect")
        self.assertEqual(wrong["evidence_binding"]["status"],"insufficient")


if __name__=="__main__":
    unittest.main()
