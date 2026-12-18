"""Stage 4 local inspector and fault verification against native Pulse."""
import json,os,sqlite3,subprocess,sys,tempfile,unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"gate-a"))
from pulse_adapter import NativePulseRuntime,NativeSession,PhysiologyError,FIELDS
from authority import SQLiteAuthority,_canonical_json
from port import Actor,Command
from workers import StubWorker
from inspect_pulse import inspect

INSTALL=os.environ.get("GAME_PULSE_INSTALL")
@unittest.skipUnless(INSTALL,"native runtime required")
class Stage4(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/"test.sqlite3"
        self.runtime=NativePulseRuntime(INSTALL)
        self.a=SQLiteAuthority(self.db,worker=StubWorker(auto_prepare=True),physiology=self.runtime,demo_release=True)
        self.actor=Actor("local-learner","learner")
        for c in [Command("gen","catalog",None,"generate_case",{"case_id":"Fixture-A","mandatory_evidence":True}),Command("start","case:Fixture-A",None,"start_playthrough",{"playthrough_id":"p"}),Command("order","p",0,"order_tests",{"items":[{"item_id":"T","kind":"trace"}]})]:
            self.assertEqual(self.a.execute(self.actor,c).status,"committed")
    def contents(self):
        with closing(sqlite3.connect(self.db)) as c:
            return [c.execute("SELECT * FROM "+t).fetchall() for t in ("authority_state","physiology_checkpoints","physiology_observations","command_receipts")]
    def wait(self,ident="wait"):
        return self.a.execute(self.actor,Command(ident,"p",self.a.project(self.actor,"p").revision,"wait",{"duration_ms":9000}))
    def test_inspector_exact_and_readonly(self):
        self.assertEqual(self.wait().status,"committed");before=self.contents()
        doc=inspect(self.db,"p");self.assertEqual(doc["status"],"committed_checkpoint_verified")
        self.assertEqual(doc["source_time_ms"],9000);self.assertEqual(doc["remainder_ms"],0)
        values=json.loads(before[0][0][1])["plays"]["p"]["physiology"]["values"]
        self.assertEqual([x["raw_value"] for x in doc["observations"]],values)
        learner=self.a.project(self.actor,"p").data["monitor"]
        self.assertEqual([s["value"] for s in learner["signals"]],[round(v,2) for v in values])
        self.assertEqual([s["raw_unit"] for s in doc["observations"]],[f[2] for f in FIELDS])
        self.assertEqual(doc["snapshot_bytes"],len(before[1][0][1]))
        self.assertEqual(inspect(self.db,"missing"),{"status":"not_found"})
        self.assertEqual(before,self.contents())
        p=subprocess.run([sys.executable,str(HERE/"inspect_pulse.py"),"--db",str(self.db),"--play","p"],capture_output=True,text=True,timeout=30)
        self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout),doc)
        self.assertEqual(before,self.contents())
    def test_step_failure_after_real_advance(self):
        before=self.contents();original=NativeSession.advance
        def fail(session,target,event=None):
            original(session,target,event)
            if session.source_ms>=5000:raise PhysiologyError()
        with patch.object(NativeSession,"advance",fail):
            self.assertEqual(self.wait().status,"physiology_failed")
        self.assertEqual(before,self.contents())
        self.assertEqual(self.wait().status,"committed")
    def test_snapshot_failure_after_actual_steps(self):
        before=self.contents()
        with patch.object(NativeSession,"snapshot",side_effect=PhysiologyError()):
            self.assertEqual(self.wait().status,"physiology_failed")
        self.assertEqual(before,self.contents())
        self.assertEqual(self.wait().status,"committed")
    def test_old_metadata_and_corrupt_checkpoint(self):
        before=self.contents()
        with closing(sqlite3.connect(self.db,isolation_level=None)) as c:
            state=json.loads(c.execute("SELECT payload FROM authority_state").fetchone()[0])
            play=state["plays"]["p"];play["physiology"]["engine_pin"]="old"
            self.a._update_continuation(play)
            c.execute("UPDATE authority_state SET payload=?",(_canonical_json(state),))
        tampered=self.contents()
        self.assertEqual(inspect(self.db,"p")["status"],"restore_blocked")
        self.assertEqual(self.wait().status,"restore_blocked")
        self.assertEqual(tampered,self.contents())
    def test_unknown_checkpoint_schema_and_native_value_mismatch(self):
        with closing(sqlite3.connect(self.db,isolation_level=None)) as c:
            original=json.loads(c.execute("SELECT payload FROM authority_state").fetchone()[0])
            for change in ("schema","values"):
                state=json.loads(json.dumps(original))
                play=state["plays"]["p"]
                if change=="schema":
                    play["physiology"]["schema"]="pulse-continuation/2"
                else:
                    play["physiology"]["values"][0]+=1
                self.a._update_continuation(play)
                c.execute("UPDATE authority_state SET payload=?",(_canonical_json(state),))
                before=self.contents()
                self.assertEqual(self.wait().status,"restore_blocked")
                self.assertEqual(before,self.contents())
    def test_start_retry_api(self):
        env={**os.environ,"GAME_DB_PATH":str(self.db)}
        import backend
        # This test's database is explicit; obtain the same identity as bootstrap.
        with patch.object(backend,"DB",self.db):
            backend.sessions_table()
            database_id=backend.database_identity()
        req={"op":"start","case_id":"Fixture-A","command_id":"4f28e33d-67ae-4ed8-a3ce-3211b0ea5152","database_id":database_id}
        def call():
            p=subprocess.run([sys.executable,str(HERE/"backend.py")],input=json.dumps(req)+"\n",text=True,capture_output=True,env=env,timeout=30)
            self.assertEqual(p.returncode,0,p.stderr);return json.loads(p.stdout)["data"]
        a=call();self.assertEqual(a["status"],"committed");before=self.contents()
        self.assertEqual(call(),a);self.assertEqual(self.contents(),before)
if __name__=="__main__":unittest.main()
