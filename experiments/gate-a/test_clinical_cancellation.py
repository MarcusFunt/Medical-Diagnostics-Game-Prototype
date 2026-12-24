"""Clinical cancellation before scheduled collection, with exact replay and no invented evidence."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical

class ClinicalCancellationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'fixture.sqlite3';self.a=SQLiteAuthority(self.path,player_safe=True);self.actor=Actor('fictional-learner');self.serial=0
        generated=self.send('catalog',None,'generate_clinical_case',{'seed':2,'model_version':'adult-acute-v3'})
        self.play='fictional-play';self.send('case:'+generated.data['case_id'],None,'start_playthrough',{'playthrough_id':self.play})
    def send(self,target,revision,kind,payload,expected='committed'):
        self.serial+=1;r=self.a.execute(self.actor,Command(str(self.serial),target,revision,kind,payload));self.assertEqual(r.status,expected,r);return r
    def view(self):return self.a.project(self.actor,self.play)
    def act(self,kind,payload,expected='committed'):
        return self.send(self.play,self.view().revision,kind,payload,expected)
    def order(self,panel):return self.act('order_clinical_investigation',{'test_id':panel}).data['order_id']
    def test_cancel_before_collection_replays_and_only_cancels_selected_order(self):
        cbc=self.order('cbc');chem=self.order('chemistry');p=self.view()
        byid={o['order_id']:o for o in p.data['clinical']['orders']};self.assertTrue(byid[cbc]['cancel_available'])
        cmd=Command('explicit-cancel',self.play,p.revision,'cancel_clinical_investigation',{'order_id':cbc})
        r=self.a.execute(self.actor,cmd);self.assertEqual(r.status,'committed');self.assertEqual(r.revision,p.revision+1)
        q=self.view();orders={o['order_id']:o for o in q.data['clinical']['orders']}
        self.assertEqual(orders[cbc]['status'],'cancelled');self.assertEqual(orders[cbc]['cancelled_at_ms'],0);self.assertFalse(orders[cbc]['cancel_available'])
        self.assertTrue(orders[chem]['cancel_available']);self.assertEqual(q.data['clinical']['evidence'],[])
        self.assertTrue(self.a.execute(self.actor,cmd).replayed);self.assertEqual(self.view(),q)
        self.a=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),q)
        self.act('cancel_clinical_investigation',{'order_id':cbc},'cancellation_closed')
        self.act('wait',{'duration_ms':3600000});v=self.view();self.assertEqual([x['label'] for x in v.data['clinical']['evidence']],['Chemistry panel'])
        second=self.order('cbc');self.assertNotEqual(second,cbc);self.act('wait',{'duration_ms':3600000})
        v=self.view();self.assertEqual([x['label'] for x in v.data['clinical']['evidence']],['Chemistry panel','Full blood count'])
        self.a=SQLiteAuthority(self.path,player_safe=True);self.assertEqual(self.view(),v)
    def test_cutoff_authorization_malformed_and_revision(self):
        oid=self.order('cbc');p=self.view()
        stale=self.a.execute(self.actor,Command('stale',self.play,p.revision-1,'cancel_clinical_investigation',{'order_id':oid}))
        self.assertEqual(stale.status,'revision_conflict')
        forbidden=self.a.execute(Actor('other'),Command('other',self.play,p.revision,'cancel_clinical_investigation',{'order_id':oid}))
        self.assertEqual(forbidden.status,'forbidden')
        self.act('cancel_clinical_investigation',{'order_id':'missing'},'not_found')
        self.act('cancel_clinical_investigation',{'order_id':True},'invalid_command')
        self.assertEqual(self.view(),p)
        self.act('wait',{'duration_ms':300000});ready=self.view();self.assertFalse(ready.data['clinical']['orders'][0]['cancel_available'])
        self.act('cancel_clinical_investigation',{'order_id':oid},'cancellation_closed');self.assertEqual(self.view(),ready)
        self.act('wait',{'duration_ms':600000});done=self.view();self.assertEqual(done.data['clinical']['orders'][0]['status'],'released')
        self.act('cancel_clinical_investigation',{'order_id':oid},'cancellation_closed');self.assertEqual(self.view(),done)
    def test_cancelled_order_requires_evidence_free_state_and_no_scheduled_events(self):
        oid=self.order('cbc');self.act('cancel_clinical_investigation',{'order_id':oid})
        with closing(self.a._connect()) as con:play=self.a._load_state(con)['plays'][self.play]
        clinical.validate_state(play)
        for change in ('time','capture','schedule','event'):
            bad=deepcopy(play);o=bad['clinical']['orders'][oid]
            if change=='time':o['cancelled_at_ms']=o['capture_at_ms']
            elif change=='capture':o['capture']={}
            elif change=='schedule':bad['schedule'].append({'subject_id':oid,'kind':'clinical_capture','time_ms':o['capture_at_ms']})
            else:bad['events']=[e for e in bad['events'] if e['kind']!='clinical_investigation_cancelled']
            with self.subTest(change=change),self.assertRaises(ValueError):clinical.validate_state(bad)

if __name__=='__main__':unittest.main()
