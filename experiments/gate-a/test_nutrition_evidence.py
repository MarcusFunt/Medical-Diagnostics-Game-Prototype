import unittest
import nutrition_evidence as rules

def report(label,values,source=300000):
 return {'kind':'investigation','label':label,'source_ms':source,'body':{'measurements':[{'name':name,'value':value,'unit':unit} for name,value,unit in values]}}
def vitamins(b12,folate,source=300000):return report('Vitamin B12 and folate',[('Vitamin B12',b12,'pmol/L'),('Folate',folate,'nmol/L')],source)
def functional(mma,hcy,creat,source=300000):return report('Functional vitamin markers and creatinine',[('Methylmalonic acid',mma,'umol/L'),('Homocysteine',hcy,'umol/L'),('Creatinine',creat,'umol/L')],source)

class NutritionEvidenceTests(unittest.TestCase):
 def test_compatible_complete_paired_markers_only(self):
  roles=rules.evidence_roles([vitamins(120,14),functional(.75,20,78)],'female');self.assertIn('compatible_cobalamin_pair',roles);self.assertNotIn('compatible_folate_pair',roles)
  roles=rules.evidence_roles([vitamins(350,6),functional(.15,19,80)],'female');self.assertIn('compatible_folate_pair',roles);self.assertNotIn('compatible_cobalamin_pair',roles)
  roles=rules.evidence_roles([vitamins(110,6),functional(.75,24,80)],'female');self.assertTrue({'compatible_cobalamin_pair','compatible_folate_pair'}<=roles)
 def test_renal_confounds_and_far_separated_or_uncited_panel(self):
  roles=rules.evidence_roles([vitamins(350,15),functional(.66,19,160)],'female');self.assertIn('compatible_renal_context',roles);self.assertNotIn('compatible_cobalamin_pair',roles)
  self.assertNotIn('compatible_cobalamin_pair',rules.evidence_roles([vitamins(100,14),functional(.8,20,78,7200000)],'female'))
  self.assertNotIn('compatible_cobalamin_pair',rules.evidence_roles([vitamins(110,10)],'female'))
  self.assertNotIn('compatible_cobalamin_pair',rules.evidence_roles([functional(.8,20,80)],'female'))
 def test_no_fake_support_from_malformed_report_or_neurological_symptom(self):
  bad=vitamins(120,14);bad['body']['measurements'][0]['unit']='pg/mL';self.assertEqual(rules.evidence_roles([bad],'female'),set())
  bad=vitamins(120,14);bad['body']['measurements'][1]=bad['body']['measurements'][0];self.assertEqual(rules.evidence_roles([bad],'female'),set())
  self.assertEqual(rules.evidence_roles([{'kind':'interview','body':{'answer':'My fingers tingle.'}}],'female'),set())
  self.assertEqual(rules.evidence_roles([functional(float('nan'),20,80)],'female'),set())
 def test_ferritin_marker_can_be_compatible_without_microcytosis(self):
  r=report('Serum ferritin',[('Ferritin',12,'ug/L')]);self.assertIn('low_ferritin_marker',rules.evidence_roles([r],'female'))

if __name__=='__main__':unittest.main()
