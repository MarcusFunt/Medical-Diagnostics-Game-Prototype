"""Benchmark workspace restoration with generated fictional encounters only."""
import unittest
import benchmark_workspace as bench

class WorkspaceBenchmarkTest(unittest.TestCase):
    def test_isolated_small_catalog_aggregate_counts(self):
        report=bench.run((2,4),2)
        self.assertEqual([x["sessions"] for x in report["results"]],[2,4])
        self.assertEqual([x["completed"] for x in report["results"]],[1,2])
        self.assertTrue(all(x["median_ms"]>=0 and x["response_bytes"]>0 for x in report["results"]))
        self.assertNotIn("playthrough_id",repr(report))
        self.assertNotIn("database_id",repr(report))
    def test_invalid_scope_rejected(self):
        for sizes,repeats in (([],2),([2,1],2),([0],2),([1,1],2),([2],0)):
            with self.assertRaises(ValueError):bench.run(sizes,repeats)
if __name__=="__main__":unittest.main()
