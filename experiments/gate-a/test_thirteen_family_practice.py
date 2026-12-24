"""Thirteen-family shared menu and measured acquisitions are versioned, not retrofitted."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import clinical_generation as generation
import patient_state as patient
import clinical_laboratory as lab
from test_shared_practice_menu import pre_order_signature,representative_seeds
VERSION='mixed-practice/9';OLD='mixed-practice/8'

class ThirteenFamilyPracticeTest(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.path=Path(self.temp.name)/'fixture.sqlite3';self.a=SQLiteAuthority(self.path,player_safe=True);self.actor=Actor('fictional-learner');self.serial=0
 def send(self,target,revision,kind,payload,expected='committed'):
  self.serial+=1;r=self.a.execute(self.actor,Command(str(self.serial),target,revision,kind,payload));self.assertEqual(r.status,expected,r);return r
 def open(self,seed,version=VERSION):
  self.case=clinical.make_practice_case(seed,version);g=self.send('catalog',None,'generate_clinical_case',{'seed':seed,'practice_version':version});self.play='play-'+str(self.serial);self.send('case:'+g.data['case_id'],None,'start_playthrough',{'playthrough_id':self.play})
 def view(self):return self.a.project(self.actor,self.play)
 def act(self,k,p,expected='committed'):return self.send(self.play,self.view().revision,k,p,expected)
 def seed_for(self,family):return next(s for s in range(500) if clinical.make_practice_case(s,VERSION)['clinical_model']['version']==family)
 def test_new_route_family_and_menu_are_pinned_separately_from_previous_protocols(self):
  self.assertEqual(generation.ROUTES['new-practice-thirteen'].payload(123),{'seed':123,'practice_version':VERSION})
  counts=Counter(clinical.make_practice_case(s,VERSION)['clinical_model']['version'] for s in range(2600));self.assertEqual(len(counts),13);self.assertEqual(set(counts),set(clinical.practice_families(VERSION)));self.assertTrue(all(150<n<250 for n in counts.values()),counts)
  self.assertEqual(len(clinical.practice_families(OLD)),11)
  self.assertNotEqual(clinical.make_practice_case(0,VERSION)['case_version_id'],clinical.make_practice_case(0,OLD)['case_version_id'])
  signatures=set()
  for seed in representative_seeds(VERSION,1000):
   self.open(seed);c=self.view().data['clinical'];signatures.add(pre_order_signature(c));self.assertEqual(c['presentation']['model_version'],VERSION)
   self.assertEqual(len(c['investigations']),25);self.assertEqual(len(c['exams']),6);self.assertIn('neuro_sensation_gait',{x['id'] for x in c['exams']})
   self.assertTrue({'thyroid_function','nutritional_vitamin_markers','nutritional_functional_markers'}<={x['id'] for x in c['investigations']})
  self.assertEqual(len(signatures),1);self.open(0,OLD);c=self.view().data['clinical'];self.assertEqual(len(c['investigations']),22);self.assertEqual(len(c['exams']),5)
  self.act('order_clinical_investigation',{'test_id':'thyroid_function'},'invalid_command');self.act('clinical_examine',{'exam_id':'neuro_sensation_gait'},'invalid_command')
 def test_unsupported_shared_panel_or_exam_is_not_an_observation_or_mutation(self):
  self.open(self.seed_for(patient.RENAL_MODEL));before=self.view();self.act('order_clinical_investigation',{'test_id':'nutritional_vitamin_markers'},'not_modeled');self.act('clinical_examine',{'exam_id':'neuro_sensation_gait'},'not_modeled');self.assertEqual(self.view(),before)
 def test_new_marker_panels_measured_repeat_and_compatibility(self):
  for family in (patient.THYROID_MODEL,patient.NUTRITION_MODEL):
   self.open(self.seed_for(family));model=self.case['clinical_model']
   for panel in clinical.investigations_for(model):self.act('order_clinical_investigation',{'test_id':panel})
   self.act('wait',{'duration_ms':7200000});v=self.view();reports=v.data['clinical']['evidence'];self.assertEqual(len(reports),len(clinical.investigations_for(model)))
   self.assertTrue(all(e['acquisition']['method'].startswith('fictional-lab-variation/1:') for e in reports))
   if family==patient.NUTRITION_MODEL:
    c=next(e for e in reports if e['label']=='Full blood count');x={m['name']:m['value'] for m in c['body']['measurements']}
    self.assertEqual(x['Haematocrit'],round(x['Red cell count']*x['MCV']/10,1));self.assertEqual(x['MCH'],round(x['Haemoglobin']/x['Red cell count'],1));self.assertEqual(x['MCHC'],round(x['Haemoglobin']*100/x['Haematocrit'],1))
   panel='thyroid_function' if family==patient.THYROID_MODEL else 'nutritional_functional_markers';first=next(e for e in reports if e['acquisition']['method'].endswith(':'+panel))
   self.act('order_clinical_investigation',{'test_id':panel});self.act('wait',{'duration_ms':7200000});after=self.view();second=next(e for e in after.data['clinical']['evidence'] if e['acquisition']['method'].endswith(':'+panel) and e['id']!=first['id']);self.assertNotEqual(first['acquisition']['acquisition_id'],second['acquisition']['acquisition_id'])
   self.a=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),after)
   self.act('submit_diagnosis',{'leading_diagnosis':'unresolved_assessment','differential':['unresolved_assessment'],'evidence_ids':[]});self.assertNotEqual(self.view().data['debrief']['dimensions']['diagnostic_accuracy']['status'],'appropriate_uncertainty')

if __name__=='__main__':unittest.main()
