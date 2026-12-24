"""Synthetic developer benchmark must isolate its database and export only aggregates."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import backend
from workspace_performance import benchmark,write_report

class WorkspacePerformanceTests(unittest.TestCase):
    def test_isolated_deterministic_workload_restores_original_database(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'must-not-touch.sqlite3';path.write_bytes(b'preserve')
            with patch.object(backend,'DB',path):
                result=benchmark([1,2],repeats=2,profile='long')
                self.assertEqual(backend.DB,path)
                self.assertEqual(path.read_bytes(),b'preserve')
            self.assertEqual([r['sessions'] for r in result['rows']],[1,2])
            self.assertEqual([r['completed'] for r in result['rows']],[0,1])
            self.assertTrue(all(r['load_calls']==[1,1] for r in result['rows']))
            self.assertTrue(all(r['response_bytes']>0 and r['db_bytes']>0 for r in result['rows']))
            text=json.dumps(result)
            for private in ('synthetic-play','database_id','playthrough_id','case_id','leading_diagnosis','What brings you in today'):
                self.assertNotIn(private,text)
            self.assertEqual(result['schema'],'fictional-workspace-performance/1')
            report=Path(td)/'report.json';write_report(report,result)
            self.assertEqual(json.loads(report.read_bytes()),result)
            with self.assertRaises(FileExistsError):write_report(report,result)
    def test_invalid_budget_rejected_before_backend_called(self):
        for checkpoints,reps,profile in [([],2,'short'),([2,1],2,'short'),([1,1],2,'short'),([0],2,'short'),([101],2,'short'),([True],2,'short'),([1],0,'short'),([1],21,'short'),([1],2,'bad'),([1],2,[])]:
            with patch.object(backend,'handle',side_effect=AssertionError('backend touched')):
                with self.assertRaises(ValueError):benchmark(checkpoints,reps,profile)
if __name__=='__main__':unittest.main()
