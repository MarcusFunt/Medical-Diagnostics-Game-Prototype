"""Warm workspace restoration should use one authority state snapshot."""
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import backend

class BootstrapEfficiencyTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"synthetic.sqlite3"
        self.patch=patch.object(backend,"DB",self.path);self.patch.start();self.addCleanup(self.patch.stop)
        self.env=patch.dict("os.environ",{"GAME_PULSE_INSTALL":"","GAME_PME_DIR":""});self.env.start();self.addCleanup(self.env.stop)
    def test_warm_workspace_uses_one_state_load_and_catalog_remains_complete(self):
        cold=backend.handle({"op":"bootstrap","view":"workspace"})
        self.assertEqual(len(cold["catalog"]["data"]["clinical_cases"]),9)
        original=backend.SQLiteAuthority._load_state
        calls=[]
        def counted(*args,**kwargs):
            calls.append(1)
            return original(*args,**kwargs)
        with patch.object(backend.SQLiteAuthority,"_load_state",staticmethod(counted)):
            warm=backend.handle({"op":"bootstrap","view":"workspace"})
        self.assertEqual(warm["status"],"ok")
        self.assertEqual(warm["catalog"],cold["catalog"])
        self.assertEqual(len(calls),1)
    def test_replacement_during_cold_bootstrap_cannot_create_fixture(self):
        original=backend.SQLiteAuthority.execute
        replaced=[]
        def replace_before_execute(authority,actor,command):
            if not replaced:
                with closing(sqlite3.connect(self.path)) as con,con:
                    con.execute("UPDATE local_database_identity SET instance_id=? WHERE singleton=1",("c"*32,))
                replaced.append(True)
            return original(authority,actor,command)
        with patch.object(backend.SQLiteAuthority,"execute",replace_before_execute):
            result=backend.handle({"op":"bootstrap","view":"workspace"})
        self.assertEqual(result["status"],"database_mismatch")
        self.assertTrue(replaced)
        authority=backend.SQLiteAuthority(self.path,player_safe=True)
        self.assertNotIn("Fixture-A",authority.project(backend.LEARNER,"catalog").data["playable_case_ids"])
if __name__=="__main__":unittest.main()
