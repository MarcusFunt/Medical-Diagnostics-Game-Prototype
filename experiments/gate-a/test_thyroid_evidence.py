import unittest
import thyroid_evidence as rules

def report(tsh,ft4,ft3,source=1000):
 return {'kind':'investigation','label':'Thyroid function panel','source_ms':source,'body':{'measurements':[{'name':k,'value':v,'unit':u} for k,v,u in (('TSH',tsh,'mIU/L'),('Free T4',ft4,'pmol/L'),('Free T3',ft3,'pmol/L'))]}}

class ThyroidEvidenceTests(unittest.TestCase):
 def test_exact_paired_marker_roles_not_diagnoses(self):
  self.assertIn('primary_like_panel',rules.evidence_roles([report(12,8,2.4)]))
  self.assertIn('central_like_panel',rules.evidence_roles([report(1.2,8,2.4)]))
  self.assertIn('excess_like_panel',rules.evidence_roles([report(.08,25,7)]))
  self.assertNotIn('central_like_panel',rules.evidence_roles([report(8,15,4.7)]))
  self.assertIn('low_conversion_panel',rules.evidence_roles([report(2,15,2.1)]))
 def test_malformed_incomplete_duplicate_and_unmatched_panels_provide_no_roles(self):
  good=report(12,8,2.4)
  for item in ({**good,'source_ms':True},{**good,'label':'Other test'},{**good,'kind':'interview'},
    {**good,'body':{'measurements':good['body']['measurements'][:2]}},
    {**good,'body':{'measurements':[*good['body']['measurements'][:2],good['body']['measurements'][1]]}},
    report(12,float('nan'),2.4),report(-1,8,2.4)):
   self.assertEqual(rules.evidence_roles([item]),set())
  wrong=report(12,8,2.4);wrong['body']['measurements'][1]['unit']='ng/dL'
  self.assertEqual(rules.evidence_roles([wrong]),set())
 def test_only_cited_matrix_and_positive_context_can_support_concurrent_illness(self):
  negative={'kind':'interview','body':{'answer':"I haven't noticed a separate recent illness."}}
  positive={'kind':'interview','body':{'answer':"I've felt generally ill lately, separate from the tiredness."}}
  self.assertNotIn('illness_context',rules.evidence_roles([report(2,15,2.1),negative]))
  self.assertIn('illness_context',rules.evidence_roles([positive,report(2,15,2.1)]))
  self.assertNotIn('low_conversion_panel',rules.evidence_roles([positive]))
  self.assertEqual(rules.evidence_roles([{'kind':'interview','body':{'answer':None}}]),set())
 def test_disagreeing_complete_panels_do_not_support_conflicting_origins(self):
  roles=rules.evidence_roles([report(12,8,2.4),report(1.2,8,2.4,source=2000)])
  self.assertTrue('low_ft4_marker' in roles and 'discordant_origin_panels' in roles)
  self.assertNotIn('primary_like_panel',roles);self.assertNotIn('central_like_panel',roles)

if __name__=='__main__':unittest.main()
