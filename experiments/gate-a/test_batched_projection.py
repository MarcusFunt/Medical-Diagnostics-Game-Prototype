"""One read snapshot for multi-encounter workspace projection."""
from contextlib import closing
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import patient_state as patient


class BatchProjectionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.a=SQLiteAuthority(Path(self.temp.name)/"game.sqlite",player_safe=True)
        self.owner=Actor("learner-a")
        self.other=Actor("learner-b")
        self.serial=0
        self.plays=[]
        for i,version in enumerate((patient.VARIED_MODEL,patient.RENAL_MODEL,patient.CARDIAC_MODEL)):
            case=clinical.make_case(i,version)
            self.send(self.owner,"catalog",None,"generate_clinical_case",{"seed":i,"model_version":version})
            play=f"batch-{i}"
            who=self.other if i==2 else self.owner
            self.send(who,"case:"+case["case_id"],None,"start_playthrough",{"playthrough_id":play})
            self.plays.append(play)
        self.send(self.owner,self.plays[0],0,"order_clinical_investigation",{"test_id":"cbc"})
        self.send(self.owner,self.plays[0],1,"wait",{"duration_ms":900000})
        self.send(self.owner,self.plays[1],0,"ask_patient",{"question":"How much have you been drinking?"})
    def send(self,actor,target,revision,kind,payload):
        self.serial+=1
        receipt=self.a.execute(actor,Command("batch-command-"+str(self.serial),target,revision,kind,payload))
        self.assertEqual(receipt.status,"committed",receipt)
    def test_batch_matches_single_public_projection_and_loads_once(self):
        targets=["catalog",*self.plays,"missing",self.plays[0]]
        expected=[self.a.project(self.owner,t) for t in targets]
        with patch.object(self.a,"_load_state",wraps=self.a._load_state) as load:
            actual=self.a.project_many(self.owner,targets)
            self.assertEqual(load.call_count,1)
        self.assertEqual(actual,expected)
        self.assertEqual(actual[3].status,"forbidden")
        self.assertEqual(dict(actual[3].data),{})
        self.assertEqual(actual[4].status,"not_found")
        self.assertNotIn("_private_case",repr(actual))
        self.assertEqual(self.a.project_many(self.owner,[]),[])
    def test_concurrent_commit_does_not_mix_read_snapshots(self):
        # WAL allows another connection to commit while our reader retains
        # its established snapshot. All batched revisions must be from before.
        with closing(self.a._connect()) as con:
            self.assertEqual(con.execute("PRAGMA journal_mode=WAL").fetchone()[0],"wal")
        seen=self.a.project(self.owner,self.plays[1])
        original=self.a._project_from_snapshot
        def interleaved(actor,target,con,state):
            result=original(actor,target,con,state)
            if target==self.plays[0]:
                self.send(self.owner,self.plays[1],seen.revision,"wait",{"duration_ms":900000})
            return result
        with patch.object(self.a,"_project_from_snapshot",interleaved):
            items=self.a.project_many(self.owner,self.plays[:2])
        self.assertEqual(items[1],seen)
        after=self.a.project(self.owner,self.plays[1])
        self.assertEqual(after.revision,seen.revision+1)
        self.assertEqual(after.elapsed_ms,seen.elapsed_ms+900000)

    def test_unowned_corrupt_entry_does_not_poison_other_reads(self):
        for bad in (["damaged"],{"revision":0,"elapsed_ms":0,"status":"active"}):
            with closing(self.a._connect()) as con,con:
                data=self.a._load_state(con)
                data["plays"][self.plays[1]]=bad
                self.a._save_state(con,data)
            actual=self.a.project_many(self.owner,self.plays[:2])
            self.assertEqual(actual[0].status,"active")
            self.assertEqual(actual[1].status,"forbidden")
            self.assertEqual(dict(actual[1].data),{})

    def test_corruption_still_blocks_only_affected_encounter(self):
        with closing(self.a._connect()) as con,con:
            data=self.a._load_state(con)
            data["plays"][self.plays[1]]["clinical"]["evidence"][0]["body"]["answer"]="Modified"
            self.a._save_state(con,data)
        actual=self.a.project_many(self.owner,self.plays[:2])
        self.assertEqual([p.status for p in actual],["active","restore_blocked"])
        self.assertEqual(actual[1].data,{"continuation_status":"restore_blocked"})
        self.assertEqual(actual,[self.a.project(self.owner,t) for t in self.plays[:2]])


if __name__=="__main__":
    unittest.main()
