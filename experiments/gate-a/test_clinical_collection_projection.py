"""Actual capture timestamps may be public; withheld observation values never are."""
import tempfile
from pathlib import Path
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import patient_state as patient

class CollectionProjectionTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.path=Path(self.temp.name)/'clock.sqlite3';self.auth=SQLiteAuthority(self.path,player_safe=True);self.actor=Actor('fictional-learner');self.serial=0
 def send(self,target,revision,kind,payload):
  self.serial+=1;r=self.auth.execute(self.actor,Command(str(self.serial),target,revision,kind,payload));self.assertEqual(r.status,'committed',r);return r
 def open(self,version):
  r=self.send('catalog',None,'generate_clinical_case',{'seed':0,'model_version':version});self.play='clock-'+str(self.serial);self.send('case:'+r.data['case_id'],None,'start_playthrough',{'playthrough_id':self.play})
 def view(self):return self.auth.project(self.actor,self.play)
 def command(self,k,p):return self.send(self.play,self.view().revision,k,p)
 def order(self,p):self.command('order_clinical_investigation',{'test_id':p});return self.view().data['clinical']['orders'][-1]
 def test_actual_processing_and_release_have_same_timestamp_without_withheld_values(self):
  self.open(patient.MULTIMODAL_MODEL);ordered=self.order('cbc');self.assertNotIn('captured_at_ms',ordered)
  self.command('wait',{'duration_ms':300000});c=self.view().data['clinical'];pending=c['orders'][0]
  self.assertEqual(pending['captured_at_ms'],300000);self.assertEqual(pending['capture_kind'],'laboratory_sample')
  self.assertNotIn('capture',pending);self.assertNotIn('acquisition',pending);self.assertEqual(c['evidence'],[])
  self.auth=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view().data['clinical']['orders'][0],pending)
  self.command('wait',{'duration_ms':600000});c=self.view().data['clinical'];self.assertEqual(c['orders'][0]['captured_at_ms'],c['evidence'][0]['source_ms'])
 def test_closed_order_only_keeps_committed_capture_and_cancelled_order_has_none(self):
  self.open(patient.MULTIMODAL_MODEL);first=self.order('cbc');cancelled=self.order('ferritin');self.command('cancel_clinical_investigation',{'order_id':cancelled['order_id']})
  self.command('wait',{'duration_ms':300000});uncollected=self.order('chemistry')
  self.command('submit_diagnosis',{'leading_diagnosis':'pneumonia','differential':['pneumonia'],'evidence_ids':[]})
  c=self.view().data['clinical'];by={o['test_id']:o for o in c['orders']}
  self.assertEqual(by['cbc']['status'],'closed_at_submission');self.assertEqual(by['cbc']['captured_at_ms'],300000)
  self.assertNotIn('captured_at_ms',by['chemistry']);self.assertNotIn('captured_at_ms',by['ferritin']);self.assertEqual(c['evidence'],[])
 def test_written_chart_and_image_capture_are_not_called_blood_samples(self):
  self.open(patient.RENAL_MODEL);self.order('prior_creatinine');self.command('wait',{'duration_ms':300000});self.assertEqual(self.view().data['clinical']['orders'][0]['capture_kind'],'historical_chart')
  self.open(patient.CARDIAC_MODEL);self.order('chest_xray');self.command('wait',{'duration_ms':300000});self.assertEqual(self.view().data['clinical']['orders'][0]['capture_kind'],'investigation_capture')

if __name__=='__main__':unittest.main()
