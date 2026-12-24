"""Shared pre-order catalog for a new fictional practice version."""
import tempfile
import unittest
from pathlib import Path
from authority import SQLiteAuthority
from port import Actor, Command
import clinical_cases as clinical
import clinical_generation as generation

VERSION='mixed-practice/7'
OLD='mixed-practice/6'


def pre_order_signature(c):
    return (tuple((x['id'],x['label']) for x in c['investigations']),
            tuple((x['id'],x['label']) for x in c['exams']),
            tuple((x['label'],x['reason']) for x in c.get('unavailable_modalities',[])),
            tuple((x['id'],x['label']) for x in c['diagnosis_catalog']))


def representative_seeds(version,start=0):
    for family in clinical.practice_families(version):
        yield next(s for s in range(start,start+500) if clinical.make_practice_case(s,version)['clinical_model']['version']==family)


class SharedPracticeMenuTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'fixture.sqlite3';self.actor=Actor('fictional-learner')
        self.auth=SQLiteAuthority(self.path,player_safe=True);self.serial=0
    def send(self,target,revision,kind,payload):
        self.serial+=1
        return self.auth.execute(self.actor,Command(str(self.serial),target,revision,kind,payload))
    def open(self,seed,version=VERSION):
        generated=self.send('catalog',None,'generate_clinical_case',{'seed':seed,'practice_version':version})
        self.assertEqual(generated.status,'committed')
        self.play='fictional-'+str(self.serial)
        self.assertEqual(self.send('case:'+generated.data['case_id'],None,'start_playthrough',{'playthrough_id':self.play}).status,'committed')
        return self.view()
    def view(self):return self.auth.project(self.actor,self.play)
    def act(self,kind,payload,expected='committed'):
        result=self.send(self.play,self.view().revision,kind,payload)
        self.assertEqual(result.status,expected)
        return result
    def test_versioned_route_reuses_latent_model_but_distinct_save_identity(self):
        self.assertIn('new-practice-shared',generation.ROUTES)
        self.assertEqual(generation.ROUTES['new-practice-shared'].payload(123),{'seed':123,'practice_version':VERSION})
        for seed in range(40):
            old=clinical.make_practice_case(seed,OLD);new=clinical.make_practice_case(seed,VERSION)
            self.assertEqual(old['clinical_model'],new['clinical_model'])
            self.assertNotEqual(old['case_version_id'],new['case_version_id'])
    def test_old_menu_discloses_family_but_new_menu_constant_across_heldout_seeds(self):
        sigs={version:set() for version in (OLD,VERSION)}
        for version in sigs:
            for start in (0,1000):
                for seed in representative_seeds(version,start):
                    p=self.open(seed,version).data['clinical']
                    sigs[version].add(pre_order_signature(p))
                    self.assertEqual(p['presentation']['model_version'],version)
                    self.assertEqual(p['orders'],[]);self.assertEqual(p['evidence'],[])
        self.assertEqual(len(sigs[OLD]),9)
        self.assertEqual(len(sigs[VERSION]),1)
        sig=next(iter(sigs[VERSION]));self.assertEqual(len(sig[0]),21);self.assertEqual(len(sig[1]),5)
    def test_unsupported_menu_action_is_honest_non_mutation_and_unknown_remains_invalid(self):
        seed=next(s for s in range(500) if clinical.make_practice_case(s,OLD)['clinical_model']['version']=='adult-hepatic-v12')
        before=self.open(seed)
        for kind,payload in [('order_clinical_investigation',{'test_id':'cbc'}),('clinical_examine',{'exam_id':'respiratory'})]:
            r=self.act(kind,payload,'not_modeled')
            self.assertEqual(r.revision,before.revision)
            self.assertEqual(self.view(),before)
        self.act('order_clinical_investigation',{'test_id':'imaginary_test'},'invalid_command')
        self.act('clinical_examine',{'exam_id':'unknown'},'invalid_command')
        self.assertEqual(self.view(),before)
        self.auth=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),before)
        self.act('clinical_examine',{'exam_id':'abdomen'})
        self.act('order_clinical_investigation',{'test_id':'liver_enzymes'})
        self.act('wait',{'duration_ms':7200000})
        released=self.view().data['clinical']
        self.assertEqual(len(released['orders']),1);self.assertEqual(released['orders'][0]['status'],'released')
        self.assertEqual(len(released['evidence']),2)
        self.assertNotIn('Full blood count',[e['label'] for e in released['evidence']])
    def test_deferral_does_not_count_unmodeled_menu_options_and_old_behavior_unchanged(self):
        seed=next(s for s in range(500) if clinical.make_practice_case(s,OLD)['clinical_model']['version']=='adult-hepatic-v12')
        self.open(seed,OLD)
        self.act('order_clinical_investigation',{'test_id':'cbc'},'invalid_command')
        self.open(seed,VERSION)
        self.act('order_clinical_investigation',{'test_id':'cbc'},'not_modeled')
        self.act('clinical_examine',{'exam_id':'respiratory'},'not_modeled')
        self.act('submit_diagnosis',{'leading_diagnosis':'unresolved_assessment','differential':['unresolved_assessment'],'evidence_ids':[]})
        p=self.view();d=p.data['debrief'];self.assertNotEqual(d['dimensions']['diagnostic_accuracy']['status'],'appropriate_uncertainty')
        self.assertEqual(d['dimensions']['test_selection']['required'],['bilirubin_fractionation','liver_enzymes'])
        self.auth=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),p)

if __name__=='__main__':unittest.main()
