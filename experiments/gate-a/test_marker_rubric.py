import unittest
from marker_rubric import MarkerRubric

CATALOG={'a':'Example A','b':'Example B','broad':'Defer origin','outside':'Outside family'}
RUBRIC=MarkerRubric(version='example/1',pathways={'a':(('A role',frozenset({'role-a'})),),'b':(('B role',frozenset({'role-b'})),),'broad':(('Broad role',frozenset({'common'})),)},broad=frozenset({'broad'}),required=frozenset({'panel'}))
def grade(selected,truth,ids=(),items=(),orders=()):
 play={'clinical':{'orders':{f'o{i}':x for i,x in enumerate(orders)},'evidence':[{'id':f'e{i}','label':'fictional','supports':[],'roles':roles} for i,roles in enumerate(items)]}}
 submission={'leading_diagnosis':selected[0],'concurrent_diagnoses':selected[1:],'differential':selected,'cited_evidence_ids':list(ids),'reasoning':'example','submitted_at_ms':10}
 return RUBRIC.grade(play,submission,CATALOG,set(truth),lambda evidence:{r for x in evidence for r in x['roles']},['Fictional example.'],{'scope':'Fictional'},[])['dimensions']

class MarkerRubricTests(unittest.TestCase):
 def test_correct_guess_and_supported_alternate_are_distinct(self):
  d=grade(['a'],['a'],items=[['role-a']]);self.assertEqual(d['diagnostic_accuracy']['status'],'correct');self.assertEqual(d['evidence_binding']['status'],'none_cited')
  d=grade(['b'],['a'],['e0'],[['role-b']]);self.assertEqual(d['diagnostic_accuracy']['status'],'incorrect');self.assertEqual(d['evidence_binding']['status'],'supported')
  d=grade(['outside'],['a'],['e0'],[['role-a']]);self.assertEqual(d['evidence_binding']['status'],'insufficient');self.assertEqual(d['evidence_binding']['supported_diagnoses'],['a'])
 def test_broad_uncertainty_requires_compatible_cited_role_and_absent_specific_support(self):
  d=grade(['broad'],['a'],['e0'],[['common']]);self.assertEqual(d['diagnostic_accuracy']['status'],'appropriate_uncertainty')
  d=grade(['broad'],['a'],['e0'],[['common','role-a']]);self.assertNotEqual(d['diagnostic_accuracy']['status'],'appropriate_uncertainty')
  d=grade(['broad'],['a'],[],[['common']]);self.assertNotEqual(d['diagnostic_accuracy']['status'],'appropriate_uncertainty')
  d=grade(['a','outside'],['a'],['e0'],[['role-a']]);self.assertEqual(d['evidence_binding']['status'],'partial')
 def test_only_released_required_panel_counts_and_no_free_text_grade(self):
  d=grade(['a'],['a'],orders=[{'test_id':'panel','status':'cancelled'},{'test_id':'panel','status':'processing'}]);self.assertEqual(d['test_selection']['status'],'incomplete')
  d=grade(['a'],['a'],orders=[{'test_id':'panel','status':'released'}]);self.assertEqual(d['test_selection']['status'],'core_released');self.assertEqual(d['reasoning']['status'],'recorded_unassessed')

if __name__=='__main__':unittest.main()
