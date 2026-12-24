"""Exercise the normal authority path, not a standalone thyroid calculation."""
import tempfile
from pathlib import Path
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import patient_state as patient
import clinical_generation as generation
import thyroid_population as population
import thyroid_pathology as model

class ThyroidAuthorityTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.path=Path(self.temp.name)/'thyroid.sqlite3'
  self.actor=Actor('fictional-learner');self.auth=SQLiteAuthority(self.path,player_safe=True);self.serial=0
 def send(self,target,revision,kind,payload):
  self.serial+=1;return self.auth.execute(self.actor,Command(str(self.serial),target,revision,kind,payload))
 def open(self,seed):
  response=self.send('catalog',None,'generate_clinical_case',{'seed':seed,'model_version':population.VERSION})
  self.assertEqual(response.status,'committed');self.play='thyroid-'+str(seed)
  self.assertEqual(self.send('case:'+response.data['case_id'],None,'start_playthrough',{'playthrough_id':self.play}).status,'committed')
 def view(self):return self.auth.project(self.actor,self.play)
 def command(self,kind,payload,status='committed'):
  r=self.send(self.play,self.view().revision,kind,payload);self.assertEqual(r.status,status);return r
 def test_focused_route_bounded_shared_state_and_version_specific_capabilities(self):
  self.assertEqual(generation.ROUTES['new-thyroid'].model_version,population.VERSION)
  for seed in range(7):
   self.open(seed);v=self.view();c=v.data['clinical'];self.assertEqual([x['id'] for x in c['investigations']],['thyroid_function'])
   self.assertEqual([x['id'] for x in c['exams']],['general','cardiovascular'])
   self.assertNotIn('pathologies',str(v.data));self.assertNotIn('thyroid reserve deficit',c['presentation']['chief_complaint'].lower())
   self.assertEqual(set(clinical.make_case(seed,population.VERSION)['clinical_model']['pathologies']),set(population.PATTERNS[seed]))
   before=v;self.command('order_clinical_investigation',{'test_id':'cbc'},'invalid_command');self.assertEqual(self.view(),before)
 def test_subjective_question_scope_and_pinned_profile(self):
  self.open(2);q=self.view();version=population.VERSION
  self.assertEqual(clinical.classify('Have you felt unusually cold?',version),'temperature_preference')
  self.assertEqual(clinical.classify('Have you had a cold?',version),'intercurrent_illness')
  self.assertNotEqual(clinical.classify('Did your family have a cold?',version),'temperature_preference')
  self.command('ask_patient',{'question':'Has your mother had a tremor or palpitations?'})
  self.assertEqual(self.view().data['dialogue_history'][-1]['fact_refs'],[])
  self.assertEqual(self.view().data['dialogue_history'][-1]['answer'],"I'm not sure about that.")
  actual=clinical.make_case(2,version)['clinical_model'];tampered={**actual,'phenotype':{**actual['phenotype'],'onset_days':999}}
  with self.assertRaises(ValueError):patient.values_at(tampered,0)

 def test_complete_order_collection_release_and_binding(self):
  self.open(0);initial=self.view().data['clinical']['current_vitals'];self.command('ask_patient',{'question':'Have you felt hot or cold and had palpitations?', 'use_model':False})
  self.assertGreater(len(self.view().data['dialogue_history'][-1]['fact_refs']),0)
  self.command('clinical_examine',{'exam_id':'general'});self.command('order_clinical_investigation',{'test_id':'thyroid_function'})
  self.assertFalse(any(x['kind']=='investigation' for x in self.view().data['clinical']['evidence']))
  self.command('wait',{'duration_ms':3600000})
  c=self.view().data['clinical'];released=[x for x in c['evidence'] if x['kind']=='investigation'];self.assertEqual(len(released),1)
  item=released[0];self.assertEqual(item['source_ms'],300000);self.assertEqual(item['at_ms'],3600000)
  self.assertEqual(item['acquisition']['method'],'authored-thyroid-function/1')
  self.assertEqual({x['name']:x['unit'] for x in item['body']['measurements']},{'TSH':'mIU/L','Free T4':'pmol/L','Free T3':'pmol/L'})
  before=self.view();self.auth=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),before)
  self.command('submit_diagnosis',{'leading_diagnosis':model.PRIMARY,'differential':[model.PRIMARY],'concurrent_diagnoses':[],'reasoning':'Fictional marker pattern.','evidence_ids':[item['id']]})
  self.assertEqual(self.view().data['debrief']['dimensions']['diagnostic_accuracy']['status'],'correct')
  self.assertEqual(self.view().status,'encounter_complete')

if __name__=='__main__':unittest.main()
