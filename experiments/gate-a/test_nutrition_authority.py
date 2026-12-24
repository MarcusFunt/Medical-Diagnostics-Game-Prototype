import tempfile
from pathlib import Path
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import patient_state as patient
import clinical_laboratory as lab
import clinical_generation as generation
import nutrition_population as population
import nutrition_pathology as model

class NutritionAuthorityTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.path=Path(self.temp.name)/'nutrition.sqlite3';self.auth=SQLiteAuthority(self.path,player_safe=True);self.actor=Actor('fictional-learner');self.serial=0
 def send(self,target,revision,kind,payload):
  self.serial+=1;r=self.auth.execute(self.actor,Command(str(self.serial),target,revision,kind,payload));self.assertEqual(r.status,'committed',r);return r
 def open(self,seed):
  r=self.send('catalog',None,'generate_clinical_case',{'seed':seed,'model_version':population.VERSION});self.play='nutrition-'+str(seed);self.send('case:'+r.data['case_id'],None,'start_playthrough',{'playthrough_id':self.play})
 def view(self):return self.auth.project(self.actor,self.play)
 def command(self,k,p):return self.send(self.play,self.view().revision,k,p)
 def test_focused_registered_reuse_panel_does_not_change_older_capabilities(self):
  self.assertEqual(generation.ROUTES['new-nutrition'].model_version,population.VERSION)
  for seed in range(len(population.PATTERNS)):
   m=clinical.make_case(seed,population.VERSION)['clinical_model'];self.assertEqual(tuple(clinical.investigations_for(m)),('cbc','ferritin','nutritional_vitamin_markers','nutritional_functional_markers'));self.assertEqual(clinical.investigations_for(m)['cbc'],clinical.INVESTIGATIONS['cbc'])
   self.assertEqual(tuple(clinical.examinations_for(m)),('general','neuro_sensation_gait'))
   self.assertEqual(lab.specifications('cbc',population.VERSION),lab.CBC)
   self.assertFalse(lab.managed('nutritional_vitamin_markers',patient.MULTIMODAL_MODEL))
  self.assertNotIn('neuro_sensation_gait',clinical.examinations_for(clinical.make_case(0,patient.MULTIMODAL_MODEL)['clinical_model']))
 def test_actual_case_history_neuro_cbc_and_two_marker_panels_restore_and_grade(self):
  self.open(4)
  self.command('ask_patient',{'question':'Have you had tingling in your hands and trouble with balance and concentration?'})
  self.assertEqual(self.view().data['dialogue_history'][-1]['fact_refs'],['paresthesia','imbalance','concentration'])
  self.command('clinical_examine',{'exam_id':'neuro_sensation_gait'});self.command('clinical_examine',{'exam_id':'general'})
  for panel in ('cbc','ferritin','nutritional_vitamin_markers','nutritional_functional_markers'):self.command('order_clinical_investigation',{'test_id':panel})
  self.command('wait',{'duration_ms':300000});c=self.view().data['clinical'];self.assertEqual(len([e for e in c['evidence'] if e['kind']=='investigation']),0);self.assertTrue(all(o['captured_at_ms']==300000 for o in c['orders']))
  self.command('wait',{'duration_ms':7200000});c=self.view().data['clinical'];reports=[e for e in c['evidence'] if e['kind']=='investigation'];self.assertEqual(len(reports),4)
  self.assertEqual({e['acquisition']['method'] for e in reports},{'authored-nutritional-cbc/1','authored-nutritional-ferritin/1','authored-nutritional-vitamins/1','authored-nutritional-functional-markers/1'})
  for e in reports:self.assertEqual(e['source_ms'],300000)
  before=self.view();self.auth=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),before)
  self.command('submit_diagnosis',{'leading_diagnosis':model.B12,'differential':[model.B12],'concurrent_diagnoses':[model.IRON],'evidence_ids':[e['id'] for e in reports]})
  self.assertEqual(self.view().data['debrief']['dimensions']['diagnostic_accuracy']['status'],'correct')
  before=self.view();self.auth=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),before)

if __name__=='__main__':unittest.main()
