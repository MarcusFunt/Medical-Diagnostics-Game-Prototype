"""Grade the actual asserted conclusion separately from hidden reference truth."""
import unittest
import adrenal_clinical as clinical
import adrenal_pathology as mech
from test_adrenal_evidence import marker

CATALOG={**clinical.DIAGNOSES,'pneumonia':'Pneumonia'}


def grade(truth,selected,items,cited):
    evidence=[{**item,'id':f'e{i}','label':item.get('label','Patient report'),'supports':[]} for i,item in enumerate(items)]
    play={'_private_case':{'clinical_model':{'pathologies':{k:.6 for k in truth}}},'clinical':{'orders':{},'evidence':evidence}}
    sub={'leading_diagnosis':selected,'concurrent_diagnoses':[],'differential':[selected],
         'cited_evidence_ids':cited,'reasoning':None,'submitted_at_ms':0}
    return clinical.grade(play,sub,CATALOG)['dimensions']


class AdrenalGradingTests(unittest.TestCase):
    def test_reference_correct_without_evidence_is_not_supported(self):
        d=grade([mech.PRIMARY],mech.PRIMARY,[marker(150,90)],[])
        self.assertEqual(d['diagnostic_accuracy']['status'],'correct')
        self.assertEqual(d['evidence_binding']['status'],'none_cited')
    def test_wrong_diagnosis_does_not_inherit_supported_reference(self):
        d=grade([mech.PRIMARY],'pneumonia',[marker(150,90)],['e0'])
        self.assertEqual(d['diagnostic_accuracy']['status'],'incorrect')
        self.assertEqual(d['evidence_binding']['status'],'insufficient')
        self.assertIn(mech.PRIMARY,d['evidence_binding']['supported_diagnoses'])
    def test_supported_alternative_remains_distinct_from_reference(self):
        d=grade([mech.PRIMARY],mech.CENTRAL,[marker(150,9)],['e0'])
        self.assertEqual(d['diagnostic_accuracy']['status'],'incorrect')
        self.assertEqual(d['evidence_binding']['status'],'supported')
    def test_broad_uncertainty_credit_requires_released_support(self):
        d=grade([mech.PRIMARY],clinical.BROAD,[marker(150,40)],['e0'])
        self.assertEqual(d['diagnostic_accuracy']['status'],'appropriate_uncertainty')
        self.assertEqual(d['evidence_binding']['status'],'supported')
        d=grade([mech.PRIMARY],clinical.BROAD,[marker(420,40)],['e0'])
        self.assertNotEqual(d['diagnostic_accuracy']['status'],'appropriate_uncertainty')
        self.assertNotEqual(d['evidence_binding']['status'],'supported')

if __name__=='__main__':unittest.main()
