"""Subject scope: real authority asks, never invent another person's health history."""
from pathlib import Path
import tempfile
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import patient_state as patient

class Model:
    supports_compound=True
    def __init__(self,topics):self.topics=topics;self.calls=[]
    def complete(self,purpose,context):self.calls.append((purpose,context));return {'status':'success','topic_ids':self.topics}

class FamilyHistoryScopeTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'fixture.sqlite3';self.actor=Actor('fictional-learner');self.serial=0
    def open(self,version,luna=None):
        self.auth=SQLiteAuthority(self.path,player_safe=True,luna=luna)
        self.model=clinical.make_case(15,version)['clinical_model']
        r=self.send('catalog',None,'generate_clinical_case',{'seed':15,'model_version':version})
        self.assertIn(r.status,('committed','case_exists'))
        self.play='scope-'+str(self.serial);self.assertEqual(self.send('case:'+r.data['case_id'],None,'start_playthrough',{'playthrough_id':self.play}).status,'committed')
    def send(self,target,revision,kind,payload):
        self.serial+=1
        return self.auth.execute(self.actor,Command(str(self.serial),target,revision,kind,payload))
    def view(self):return self.auth.project(self.actor,self.play)
    def ask(self,q,use_model=False,expected='committed'):
        r=self.send(self.play,self.view().revision,'ask_patient',{'question':q,'use_model':use_model});self.assertEqual(r.status,expected)
        if expected=='committed':return self.view().data['dialogue_history'][-1]
        return r
    def test_family_only_questions_never_reference_patient_symptoms(self):
        for version in (patient.MULTIMODAL_MODEL,patient.HEPATIC_MODEL,patient.WATER_BALANCE_MODEL,patient.ADRENAL_MODEL):
            with self.subTest(version=version):
                self.open(version)
                for q in ('Has your family had a cough or fever?','Has your mother had nausea and confusion?',
                          'Has your brother had itching or dark urine?','Has your father had skin darkening or salt cravings?'):
                    d=self.ask(q);self.assertEqual(d['fact_refs'],[]);self.assertEqual(d['answer'],"I'm not sure about that.")
    def test_mixed_question_retains_personal_clause_and_unknown(self):
        self.open(patient.ADRENAL_MODEL)
        d=self.ask('Have you had nausea and does your family have a diagnosed disease or confusion?')
        self.assertEqual(d['fact_refs'],['nausea']);self.assertIn("I'm not sure about that.",d['answer'])
        d=self.ask('Has your mother had confusion and have you yourself had nausea?')
        self.assertEqual(d['fact_refs'],['nausea']);self.assertIn("I'm not sure about that.",d['answer'])
        before=self.view();self.auth=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),before)
    def test_model_gateway_does_not_get_family_clauses_or_authorize_them(self):
        fake=Model(['fever']);self.open(patient.MULTIMODAL_MODEL,fake)
        d=self.ask('Has your mother had cough and fever?',True)
        self.assertEqual(d['fact_refs'],[]);self.assertEqual(fake.calls,[])
        before=self.view();self.ask('Have you had a cough and has your mother had fever?',True,'dialogue_blocked')
        self.assertEqual(self.view(),before)
        self.assertEqual(fake.calls[-1][1]['question'],'Have you had a cough')
        fake.topics=['cough'];d=self.ask('Have you had a cough and has your mother had fever?',True)
        self.assertEqual(d['fact_refs'],['cough']);self.assertIn("I'm not sure about that.",d['answer'])

if __name__=='__main__':unittest.main()
