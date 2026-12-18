"""Native integration regression. Explicit GAME_PULSE_INSTALL selects verified build."""
import json, os, sqlite3, subprocess, sys, tempfile, unittest
from contextlib import closing
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from authority import SQLiteAuthority, _canonical_json
from port import Actor, Command
from pulse_adapter import NativePulseRuntime, PhysiologyError, PIN
from workers import StubWorker
from luna import LunaStub

INSTALL=os.environ.get("GAME_PULSE_INSTALL")
ROOT=Path(__file__).resolve().parents[1]
ACTOR=Actor("local-learner","learner")
OTHER=Actor("other","learner")

@unittest.skipUnless(INSTALL,"set GAME_PULSE_INSTALL for native tests")
class NativeIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime=NativePulseRuntime(INSTALL)
        cls.runtime._setup()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/"db.sqlite3"
        self.a=self.open()
        self.assertEqual(self.a.execute(ACTOR,Command("gen","catalog",None,"generate_case",{"case_id":"Fixture-A","mandatory_evidence":True})).status,"committed")
        self.start("p")
    def open(self):
        return SQLiteAuthority(self.db,worker=StubWorker(auto_prepare=True),luna=LunaStub(),physiology=self.runtime,demo_release=True)
    def start(self,p):
        self.assertEqual(self.a.execute(ACTOR,Command("start-"+p,"case:Fixture-A",None,"start_playthrough",{"playthrough_id":p})).status,"committed")
    def proj(self,p="p"):return self.a.project(ACTOR,p)
    def cmd(self,kind,payload,ident="cmd",p="p",rev=None):
        return self.a.execute(ACTOR,Command(ident,p,self.proj(p).revision if rev is None else rev,kind,payload))
    def wait(self,ms,ident="wait",p="p",rev=None):return self.cmd("wait",{"duration_ms":ms},ident,p,rev)
    def inspect(self,p="p"):
        with closing(sqlite3.connect(self.db, isolation_level=None)) as c:
            play=json.loads(c.execute("select payload from authority_state").fetchone()[0])["plays"][p]
            blob=c.execute("select snapshot from physiology_checkpoints where playthrough_id=?",(p,)).fetchone()[0]
            obs=c.execute("select source_time_ms,payload from physiology_observations where playthrough_id=? order by source_time_ms",(p,)).fetchall()
            receipts=c.execute("select count(*) from command_receipts").fetchone()[0]
        return play,blob,obs,receipts
    def compare(self,a,b):
        import math
        for x,y in zip(a,b):self.assertTrue(math.isclose(x,y,rel_tol=1e-8,abs_tol=1e-6),(x,y))
    def test_integer_ticks_and_partition(self):
        self.start("q")
        self.assertEqual(self.wait(19,"a").status,"committed")
        self.assertEqual(self.proj().data["monitor"]["source_time_ms"],0)
        self.assertEqual(self.wait(1,"b").status,"committed")
        self.assertEqual(self.proj().data["monitor"]["source_time_ms"],20)
        self.assertEqual(self.wait(59980,"c").status,"committed")
        self.assertEqual(self.wait(60000,"d","q").status,"committed")
        p=self.inspect()[0];q=self.inspect("q")[0]
        self.assertEqual(p["elapsed_ms"],q["elapsed_ms"])
        self.compare(p["physiology"]["values"],q["physiology"]["values"])
    def test_release_and_restart_and_no_double_advance(self):
        self.assertEqual(self.cmd("order_tests",{"items":[{"item_id":"A","kind":"point"},{"item_id":"T","kind":"trace"}]},"order").status,"committed")
        self.assertEqual(self.wait(8000,"w1").status,"committed")
        self.assertNotIn("T",self.proj().data["released_results"])
        rev=self.proj().revision
        self.assertEqual(self.wait(2000,"w2",rev=rev).status,"committed")
        saved=self.inspect()
        self.assertEqual(saved[0]["orders"]["T"]["result"]["released_at_ms"],9000)
        self.assertEqual(saved[0]["orders"]["T"]["result"]["samples"],[1,2,2])
        self.a=self.open()
        with patch.object(self.runtime,"open",side_effect=AssertionError("duplicate opened engine")):
            duplicate=self.wait(2000,"w2",rev=rev)
        self.assertTrue(duplicate.replayed);self.assertEqual(saved,self.inspect())
        self.assertEqual(self.wait(20,"w3").status,"committed")
        self.assertEqual(self.proj().elapsed_ms,10020)
    def test_faults_rollback_and_retry(self):
        self.cmd("order_tests",{"items":[{"item_id":"T","kind":"trace"}]},"order")
        before=self.inspect()
        with patch.object(self.runtime,"open",side_effect=PhysiologyError()):
            self.assertEqual(self.wait(9000).status,"physiology_failed")
        self.assertEqual(before,self.inspect())
        with closing(sqlite3.connect(self.db, isolation_level=None)) as c:
            c.execute("create trigger reject_receipt before insert on command_receipts begin select raise(abort,'fault'); end")
        self.assertEqual(self.wait(9000).status,"storage_failed")
        self.assertEqual(before,self.inspect())
        with closing(sqlite3.connect(self.db, isolation_level=None)) as c:c.execute("drop trigger reject_receipt")
        self.assertEqual(self.wait(9000).status,"committed")
        self.assertIn("T",self.proj().data["released_results"])
    def test_corrupt_and_authorization(self):
        self.wait(20)
        with closing(sqlite3.connect(self.db, isolation_level=None)) as c:c.execute("update physiology_checkpoints set snapshot=?",(b"corrupt",))
        self.assertEqual(self.wait(20,"later").status,"restore_blocked")
        self.assertEqual(self.proj().data["monitor"]["status"],"restore_blocked")
        self.assertEqual(self.a.project(OTHER,"p").status,"forbidden")
        self.assertNotIn("monitor",self.a.project(OTHER,"p").data)
    def test_missing_runtime_exposes_historical_values_but_blocks_continuation(self):
        self.wait(20)
        before = self.inspect()
        for runtime in (None, NativePulseRuntime(self.db.parent/"absent")):
            unavailable = SQLiteAuthority(self.db, worker=StubWorker(auto_prepare=True),
                                          physiology=runtime, demo_release=True, player_safe=True)
            p = unavailable.project(ACTOR, "p")
            self.assertEqual(p.data["continuation_status"], "restore_blocked")
            self.assertEqual(p.data["monitor"]["status"], "engineering_only")
            self.assertEqual(p.data["monitor"]["continuation_status"], "restore_blocked")
            receipt = unavailable.execute(ACTOR, Command("blocked", "p", p.revision, "wait", {"duration_ms":20}))
            self.assertEqual(receipt.status, "restore_blocked")
            self.assertEqual(before, self.inspect())

    def test_concurrent_revision(self):
        rev=self.proj().revision
        def go(i):return self.open().execute(ACTOR,Command("concurrent-"+str(i),"p",rev,"wait",{"duration_ms":100})).status
        with ThreadPoolExecutor(2) as pool: outcomes=list(pool.map(go,[1,2]))
        self.assertCountEqual(outcomes,["committed","revision_conflict"])
        self.assertEqual(self.proj().elapsed_ms,100)
    def test_offgrid_required_event(self):
        # Valid trusted scheduled event injection; recompute continuation so
        # rejection exercises the time policy rather than integrity protection.
        with closing(sqlite3.connect(self.db, isolation_level=None)) as c:
            state=json.loads(c.execute("select payload from authority_state").fetchone()[0]);p=state["plays"]["p"]
            self.a._schedule(p,19,3,"point_capture","probe",{"requires_pulse":True})
            self.a._update_continuation(p)
            c.execute("update authority_state set payload=?",(_canonical_json(state),))
        before=self.inspect()
        self.assertEqual(self.wait(20).status,"unsupported_physiology_time")
        self.assertEqual(before,self.inspect())
    def test_closeout_and_context(self):
        self.wait(20)
        self.cmd("order_tests",{"items":[{"item_id":"C","kind":"point"}]},"order")
        with patch.object(self.a.luna,"complete",return_value={"status":"unavailable"}) as model:
            self.cmd("ask_patient",{"question":"prior?"},"ask")
            context=model.call_args.args[1]["patient_context"]
            self.assertEqual(context["monitor_observations"],[])
            self.assertNotIn("state_sha256",json.dumps(context))
        self.assertEqual(self.cmd("submit_diagnosis",{"differential":["DX-A"],"leading_diagnosis":"DX-A"},"submit").status,"committed")
        before=self.inspect()
        self.assertEqual(self.wait(100,"after").status,"encounter_complete")
        self.assertEqual(before,self.inspect())
        self.assertEqual(before[0]["orders"]["C"]["status"],"closed_at_submission")
    def test_long_wait(self):
        self.cmd("order_tests",{"items":[{"item_id":"A","kind":"point"},{"item_id":"T","kind":"trace"}]},"order")
        self.assertEqual(self.wait(900000).status,"committed")
        p,blob,obs,_=self.inspect()
        self.assertEqual(p["physiology"]["source_time_ms"],900000)
        self.assertEqual(p["orders"]["T"]["result"]["released_at_ms"],9000)
        self.assertGreaterEqual(len(obs),901)
    def test_fresh_backend_process(self):
        backend=ROOT/"playable-slice"/"backend.py"
        env={**os.environ,"GAME_DB_PATH":str(self.db)}
        def call(req):
            result=subprocess.run([sys.executable,str(backend)],input=json.dumps(req)+"\n",capture_output=True,text=True,env=env,timeout=60)
            self.assertEqual(result.returncode,0,result.stderr)
            return json.loads(result.stdout)["data"]
        bootstrap=call({"op":"bootstrap","playthrough_id":"p"})
        first=bootstrap["projection"]
        result=call({"op":"command","database_id":bootstrap["database_id"],"playthrough_id":"p","kind":"wait","payload":{"duration_ms":2000},"command_id":"restart","expected_revision":first["revision"]})
        self.assertEqual(result["receipt"]["status"],"committed")
        reopened=call({"op":"bootstrap","playthrough_id":"p"})["projection"]
        self.assertEqual(reopened,result["projection"])
        self.assertEqual(reopened["elapsed_ms"],2000)
        self.assertNotIn("state_sha256",json.dumps(reopened))
        self.assertEqual([s["id"] for s in reopened["data"]["monitor"]["signals"]],["hr","sbp","dbp","rr"])

if __name__=="__main__":unittest.main()
