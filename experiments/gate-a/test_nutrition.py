import math
import unittest
import nutrition_pathology as model
import nutrition_population as population

class NutritionCompositionTests(unittest.TestCase):
 def test_single_and_combined_effects_share_same_marrow_and_marker_state(self):
  base=model.evaluate({}).values;b12=model.evaluate({model.B12:.7}).values;folate=model.evaluate({model.FOLATE:.7}).values;iron=model.evaluate({model.IRON:.7}).values;renal=model.evaluate({model.RENAL:.7}).values
  self.assertLess(b12['serum_b12'],base['serum_b12']);self.assertGreater(b12['mma'],base['mma']);self.assertGreater(b12['homocysteine'],base['homocysteine'])
  self.assertLess(folate['serum_folate'],base['serum_folate']);self.assertEqual(folate['mma'],base['mma']);self.assertGreater(folate['homocysteine'],base['homocysteine'])
  self.assertGreater(b12['mcv'],base['mcv']);self.assertLess(iron['mcv'],base['mcv'])
  combined=model.evaluate({model.B12:.7,model.IRON:.7}).values
  self.assertLess(combined['mcv'],b12['mcv']);self.assertLess(combined['haemoglobin'],b12['haemoglobin']);self.assertLess(combined['haemoglobin'],iron['haemoglobin'])
  self.assertGreater(renal['mma'],base['mma']);self.assertGreater(renal['creatinine'],base['creatinine']);self.assertEqual(renal['serum_b12'],base['serum_b12'])
  self.assertEqual(combined,model.evaluate({model.IRON:.7,model.B12:.7}).values)
 def test_cross_nutrient_deficits_do_not_create_independent_conflicting_cbc(self):
  both=model.evaluate({model.B12:.75,model.FOLATE:.75}).values
  self.assertLess(both['marrow_reserve'],model.evaluate({model.B12:.75}).values['marrow_reserve'])
  self.assertGreater(both['marrow_reserve'],0)
  for v in (model.observations({}),model.observations({model.B12:.8,model.IRON:.8}),model.observations({model.B12:.8,model.FOLATE:.8})):
   self.assertAlmostEqual(v['haematocrit'],v['red_cells']*v['mcv']/10,delta=.1)
   self.assertAlmostEqual(v['mch'],v['haemoglobin']/v['red_cells'],delta=.1)
   self.assertAlmostEqual(v['mchc'],v['haemoglobin']*100/v['haematocrit'],delta=.6)
 def test_invalid_component_or_baseline_fails_closed(self):
  for s in ({'unknown':.5},{model.B12:float('inf')},{model.IRON:0}):
   with self.assertRaises(ValueError):model.evaluate(s)
  with self.assertRaises(ValueError):model.evaluate({}, {'baseline_hb':-10})

class NutritionPopulationTests(unittest.TestCase):
 def test_deterministic_and_bounded_concurrent_profiles(self):
  self.assertEqual(population.VERSION,'adult-nutrition-v17');self.assertEqual(population.profile(10),population.profile(10))
  neuro_normal_cbc=0;combined_normal_mcv=0
  for seed in range(900):
   p=population.profile(seed);self.assertEqual(set(p['pathologies']),set(population.PATTERNS[seed%len(population.PATTERNS)]))
   a=population.trajectory(p,0);b=population.trajectory(p,21600000)
   self.assertEqual(b,population.trajectory(p,2**31-1));self.assertTrue(all(math.isfinite(x) and x>0 for x in a.values()))
   self.assertTrue(a['systolic_pressure']>a['diastolic_pressure'])
   self.assertAlmostEqual(a['haematocrit'],a['red_cells']*a['mcv']/10,delta=.1)
   if model.B12 in p['pathologies'] and p['phenotype']['paresthesia_report'] and 80<=a['mcv']<=100 and a['haemoglobin']>=(120 if p['sex']=='female' else 130):neuro_normal_cbc+=1
   if model.B12 in p['pathologies'] and model.IRON in p['pathologies'] and 80<=a['mcv']<=100:combined_normal_mcv+=1
  self.assertGreater(neuro_normal_cbc,5);self.assertGreater(combined_normal_mcv,5)

if __name__=='__main__':unittest.main()
