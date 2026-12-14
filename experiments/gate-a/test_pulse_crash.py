"""Subprocess death at transaction boundaries, against the real native engine."""
import json,os,sqlite3,subprocess,sys,tempfile,unittest
from pathlib import Path
from contextlib import closing
from authority import SQLiteAuthority
from port import Actor,Command
from pulse_adapter import NativePulseRuntime
from workers import StubWorker

INSTALL=os.environ.get("GAME_PULSE_INSTALL")
ACTOR=Actor("local-learner","learner")
def open_authority(db):
    return SQLiteAuthority(db,worker=StubWorker(auto_prepare=True),physiology=NativePulseRuntime(INSTALL),demo_release=True)
def worker(db,mode):
    a=open_authority(db)
    if mode=="before":
        original=a._save_state
        def die(con,state):
            original(con,state)
            os._exit(71)
        a._save_state=die
    receipt=a.execute(ACTOR,Command("crash-wait","p",1,"wait",{"duration_ms":9000}))
    if receipt.status!="committed":raise RuntimeError(receipt.status)
    os._exit(72)
@unittest.skipUnless(INSTALL,"native only")
class CrashTests(unittest.TestCase):
    def test_before_commit_and_after_commit(self):
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/"a.db";a=open_authority(db)
            for cmd in [Command("gen","catalog",None,"generate_case",{"case_id":"Fixture-A","mandatory_evidence":True}),Command("start","case:Fixture-A",None,"start_playthrough",{"playthrough_id":"p"}),Command("order","p",0,"order_tests",{"items":[{"item_id":"T","kind":"trace"}]})]:
                self.assertEqual(a.execute(ACTOR,cmd).status,"committed")
            def contents():
                with closing(sqlite3.connect(db)) as c:
                    return [c.execute("select * from "+table).fetchall() for table in ("authority_state","physiology_checkpoints","physiology_observations","command_receipts")]
            before=contents()
            for mode,exitcode in [("before",71),("after",72)]:
                p=subprocess.run([sys.executable,str(Path(__file__).resolve()),"child",str(db),mode],capture_output=True,timeout=60)
                self.assertEqual(p.returncode,exitcode,p.stderr)
                if mode=="before":self.assertEqual(before,contents())
            after=contents()
            self.assertEqual(a.project(ACTOR,"p").elapsed_ms,9000)
            self.assertIn("T",a.project(ACTOR,"p").data["released_results"])
            replay=a.execute(ACTOR,Command("crash-wait","p",1,"wait",{"duration_ms":9000}))
            self.assertTrue(replay.replayed);self.assertEqual(after,contents())
if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="child":worker(sys.argv[2],sys.argv[3])
    else:unittest.main()
