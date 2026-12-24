"""Actual fictional v15 authority workflow with no invented unsupported observations."""
from pathlib import Path
import tempfile
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import clinical_generation as generation
import patient_state as patient
import adrenal_population as pop
import adrenal_pathology as mech
import adrenal_clinical as adrenal

VERSION='adult-adrenal-v15'

class AdrenalCasesTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'game.sqlite3';self.actor=Actor('fictional-learner');self.serial=0
        self.auth=SQLiteAuthority(self.path,player_safe=True)
    def send(self,target,revision,kind,payload,expected='committed'):
        self.serial+=1
        r=self.auth.execute(self.actor,Command(f'adrenal-{self.serial}',target,revision,kind,payload))
        self.assertEqual(r.status,expected,r);return r
    def open(self,seed):
        self.model=clinical.make_case(seed,VERSION)['clinical_model']
        g=self.send('catalog',None,'generate_clinical_case',{'seed':seed,'model_version':VERSION})
        self.play='adrenal-'+str(self.serial)
        self.send('case:'+g.data['case_id'],None,'start_playthrough',{'playthrough_id':self.play})
    def view(self):return self.auth.project(self.actor,self.play)
    def act(self,kind,payload,expected='committed'):
        return self.send(self.play,self.view().revision,kind,payload,expected)
    def test_scoped_route_and_vitals_are_pinned(self):
        self.assertEqual(generation.ROUTES['new-adrenal'].payload(123),{'seed':123,'model_version':VERSION})
        for seed in range(5):
            c=clinical.make_case(seed,VERSION)['clinical_model']
            self.assertEqual(c['phenotype'],pop.profile(seed)['phenotype'])
            self.assertEqual(tuple(clinical.investigations_for(c)),('sodium_osmolality','urine_osmolality_sodium','basal_adrenal_markers'))
            self.assertEqual(tuple(clinical.examinations_for(c)),('general','abdomen'))
            vals=patient.values_at(c,0)
            self.assertIn('state.cortisol',vals);self.assertIn('state.acth',vals)
            for hidden in ('state.body_water','state.exchangeable_solute','state.antidiuresis_proxy','state.tsh','state.aldosterone','state.haemoglobin'):
                self.assertNotIn(hidden,vals)
            tampered={**c,'phenotype':{**c['phenotype'],'onset_days':999}}
            with self.assertRaises(ValueError):patient.values_at(tampered,0)
    def test_grounded_compound_dialogue_and_no_invented_family_history(self):
        self.open(0)
        q='Have you had nausea, confusion, weight loss, skin darkening and salt cravings?'
        self.act('ask_patient',{'question':q})
        d=self.view().data['dialogue_history'][-1]
        expected=['nausea','confusion','weight_change','skin_change','salt_craving']
        self.assertEqual(d['fact_refs'],expected)
        for key in expected:self.assertIn(pop.symptom_report(self.model)[key],d['answer'])
        self.act('ask_patient',{'question':'Does your family have a diagnosed adrenal or genetic disease?'})
        self.assertEqual(self.view().data['dialogue_history'][-1]['answer'],"I'm not sure about that.")
        self.assertNotIn('salt_craving',clinical.topic_ids(patient.MULTIMODAL_MODEL))
        self.act('clinical_examine',{'exam_id':'respiratory'},'invalid_command')
        self.act('order_clinical_investigation',{'test_id':'cbc'},'invalid_command')
    def test_actual_acquisition_release_and_restore_across_five_patterns(self):
        for seed in range(5):
            with self.subTest(seed=seed):
                self.open(seed)
                self.act('clinical_examine',{'exam_id':'general'});self.act('clinical_examine',{'exam_id':'abdomen'})
                for panel in clinical.investigations_for(self.model):self.act('order_clinical_investigation',{'test_id':panel})
                self.act('wait',{'duration_ms':300000})
                mid=self.view();self.assertEqual(len(mid.data['clinical']['evidence']),2)
                self.assertTrue(all(o['status']=='processing' for o in mid.data['clinical']['orders']))
                self.auth=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),mid)
                self.act('wait',{'duration_ms':3600000})
                p=self.view();e=p.data['clinical']['evidence'];self.assertEqual(len(e),5)
                self.assertTrue(all(o['status']=='released' for o in p.data['clinical']['orders']))
                hormone=next(x for x in e if x['label']=='Basal cortisol and ACTH')
                self.assertEqual(hormone['acquisition']['method'],'authored-basal-adrenal-markers/1')
                self.assertEqual(hormone['source_ms'],300000)
                observed={x['name']:x['value'] for x in hormone['body']['measurements']};latent=pop.trajectory(self.model,300000)
                self.assertEqual(observed,{'Cortisol':latent['cortisol'],'ACTH':latent['acth']})
                self.assertFalse(any('pathologies' in x for x in map(str,e)))
                lead=clinical.diagnoses(self.model)[0];others=clinical.diagnoses(self.model)[1:]
                self.act('submit_diagnosis',{'leading_diagnosis':lead,'differential':[lead],'concurrent_diagnoses':others,'evidence_ids':[]})
                result=self.view();dims=result.data['debrief']['dimensions']
                self.assertEqual(dims['diagnostic_accuracy']['status'],'correct');self.assertEqual(dims['evidence_binding']['status'],'none_cited')
                self.auth=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),result)

if __name__=='__main__':unittest.main()
