"""Versioned eleven-family shared practice preserves earlier protocols and adds measured hormones."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import clinical_generation as generation
import patient_state as patient
import adrenal_clinical as adrenal
from test_shared_practice_menu import pre_order_signature,representative_seeds

VERSION='mixed-practice/8'
OLD='mixed-practice/7'

class ElevenFamilyPracticeTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'fixture.sqlite3';self.a=SQLiteAuthority(self.path,player_safe=True);self.actor=Actor('fictional-learner');self.serial=0
    def send(self,target,revision,kind,payload,expected='committed'):
        self.serial+=1;r=self.a.execute(self.actor,Command(str(self.serial),target,revision,kind,payload));self.assertEqual(r.status,expected,r);return r
    def open(self,seed,version=VERSION):
        self.case=clinical.make_practice_case(seed,version)
        g=self.send('catalog',None,'generate_clinical_case',{'seed':seed,'practice_version':version});self.play='play-'+str(self.serial)
        self.send('case:'+g.data['case_id'],None,'start_playthrough',{'playthrough_id':self.play})
    def view(self):return self.a.project(self.actor,self.play)
    def act(self,kind,payload,expected='committed'):
        return self.send(self.play,self.view().revision,kind,payload,expected)
    def test_new_route_and_previous_contract_distinct(self):
        self.assertEqual(generation.ROUTES['new-practice-eleven'].payload(123),{'seed':123,'practice_version':VERSION})
        self.assertEqual(len(clinical.practice_families(OLD)),10)
        self.assertNotIn(patient.ADRENAL_MODEL,clinical.practice_families(OLD))
        counts=Counter(clinical.make_practice_case(s,VERSION)['clinical_model']['version'] for s in range(2200))
        self.assertEqual(len(counts),11);self.assertEqual(set(counts),set(clinical.practice_families(VERSION)))
        self.assertTrue(all(150<n<250 for n in counts.values()),counts)
        for seed in range(40):
            c=clinical.make_practice_case(seed,VERSION);self.assertEqual(c,clinical.make_practice_case(seed,VERSION))
            self.assertNotEqual(c['case_version_id'],clinical.make_practice_case(seed,OLD)['case_version_id'])
    def test_initial_menu_constant_with_new_panel_and_diagnosis_union(self):
        sigs=set()
        for seed in representative_seeds(VERSION,1000):
            self.open(seed);p=self.view().data['clinical'];sigs.add(pre_order_signature(p))
            self.assertEqual(p['presentation']['model_version'],VERSION)
            self.assertEqual(len(p['investigations']),22);self.assertEqual(len(p['exams']),5)
            self.assertIn('basal_adrenal_markers',{x['id'] for x in p['investigations']})
            self.assertIn(adrenal.BROAD,{x['id'] for x in p['diagnosis_catalog']})
        self.assertEqual(len(sigs),1)
        self.open(0,OLD);old=self.view().data['clinical'];self.assertNotIn('basal_adrenal_markers',{x['id'] for x in old['investigations']})
        self.act('order_clinical_investigation',{'test_id':'basal_adrenal_markers'},'invalid_command')
    def test_adrenal_measured_acquisition_and_restore(self):
        seed=next(s for s in range(500) if clinical.make_practice_case(s,VERSION)['clinical_model']['version']==patient.ADRENAL_MODEL)
        self.open(seed)
        for panel in clinical.investigations_for(self.case['clinical_model']):self.act('order_clinical_investigation',{'test_id':panel})
        self.act('wait',{'duration_ms':3600000});p=self.view();e=p.data['clinical']['evidence']
        hormone=next(x for x in e if x['label']=='Basal cortisol and ACTH');serum=next(x for x in e if x['label']=='Sodium and osmolality panel')
        self.assertEqual(hormone['acquisition']['method'],'fictional-lab-variation/1:basal_adrenal_markers')
        m={x['name']:x['value'] for x in serum['body']['measurements']};self.assertEqual(m['Calculated effective osmolarity'],round(2*m['Sodium']+m['Glucose'],1))
        self.assertEqual(m['Calculated osmolarity'],round(2*m['Sodium']+m['Glucose']+m['Urea'],1))
        self.act('order_clinical_investigation',{'test_id':'basal_adrenal_markers'});self.act('wait',{'duration_ms':3600000})
        p=self.view();h=[x for x in p.data['clinical']['evidence'] if x['label']=='Basal cortisol and ACTH'];self.assertEqual(len(h),2)
        self.assertNotEqual(h[0]['acquisition']['acquisition_id'],h[1]['acquisition']['acquisition_id'])
        self.a=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),p)
        self.act('submit_diagnosis',{'leading_diagnosis':'unresolved_assessment','differential':['unresolved_assessment'],'evidence_ids':[]})
        p=self.view();self.assertNotEqual(p.data['debrief']['dimensions']['diagnostic_accuracy']['status'],'appropriate_uncertainty')
        self.a=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),p)
    def test_unmodeled_new_panel_nonmutating_in_other_family(self):
        seed=next(s for s in range(500) if clinical.make_practice_case(s,VERSION)['clinical_model']['version']!=patient.ADRENAL_MODEL)
        self.open(seed);p=self.view();r=self.act('order_clinical_investigation',{'test_id':'basal_adrenal_markers'},'not_modeled');self.assertEqual(r.revision,p.revision);self.assertEqual(self.view(),p)

if __name__=='__main__':unittest.main()
