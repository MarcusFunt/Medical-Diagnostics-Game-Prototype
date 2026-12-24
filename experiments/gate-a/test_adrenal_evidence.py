"""Conservative marker pathways use only actual released fictional evidence."""
import unittest
import adrenal_evidence as evidence


def marker(cortisol,acth,*,source=300000,unit='nmol/L'):
    return {'kind':'investigation','label':'Basal cortisol and ACTH','source_ms':source,
            'body':{'measurements':[{'name':'Cortisol','value':cortisol,'unit':unit},
                                    {'name':'ACTH','value':acth,'unit':'pg/mL'}]}}


class AdrenalEvidenceTests(unittest.TestCase):
    def test_paired_markers_only_compatible_pattern_not_confirmed_disease(self):
        a=evidence.evidence_roles([marker(150,90)])
        b=evidence.evidence_roles([marker(150,9)])
        c=evidence.evidence_roles([marker(150,40)])
        d=evidence.evidence_roles([marker(420,90)])
        self.assertIn('primary_like_hormone_pair',a);self.assertNotIn('central_like_hormone_pair',a)
        self.assertIn('central_like_hormone_pair',b);self.assertNotIn('primary_like_hormone_pair',b)
        self.assertEqual(c,{'low_basal_cortisol_marker'})
        self.assertFalse(d)
    def test_malformed_wrong_source_duplicate_and_unpaired_bodies_do_not_credit(self):
        low=marker(100,100);low['body']['measurements'].pop()
        other=marker(400,100);other['body']['measurements'].pop(0)
        duplicate=marker(100,100);duplicate['body']['measurements'][1]['name']='Cortisol'
        self.assertFalse(evidence.evidence_roles([low,other,duplicate,marker(100,100,unit='ug/dL'),marker(100,100,source=-1),marker(True,100),marker(100,float('nan'))]))
    def test_context_alone_does_not_assert_adrenal_axis_deficit(self):
        items=[{'kind':'interview','label':'Patient report','body':{'answer':"I've had some episodes of loose stools recently."}},
               {'kind':'examination','label':'General appearance and vital signs','body':{'findings':['Mucous membranes appear dry.']}}]
        a=evidence.evidence_roles(items)
        self.assertTrue({'loss_history','dry_mucosa'}<=a)
        self.assertFalse(any('hormone' in x or 'cortisol' in x for x in a))

if __name__=='__main__':unittest.main()
