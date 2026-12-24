"""Learning metrics count only validated public completed cases."""
import unittest
from port import Projection
import learning_progress as p


def projection(id,status,*,family="adult-renal-v10",practice=None,accuracy="correct",binding="insufficient",workup="incomplete"):
    data={"clinical":{"presentation":{"model_version":family,**({"practice_version":practice} if practice else {})}},
          "debrief":{"dimensions":{"diagnostic_accuracy":{"status":accuracy},"evidence_binding":{"status":binding},
                                    "test_selection":{"status":workup}},"reference_explanation":["private detail not included"]}}
    return Projection(id,1,1000,status,data)


class ProgressTests(unittest.TestCase):
    def test_completed_metrics_distinct_and_active_not_scored(self):
        rows=[projection("a","encounter_complete",accuracy="correct",binding="insufficient"),
              projection("b","encounter_complete",family="adult-cardiac-v11",practice="mixed-practice/4",
                         accuracy="appropriate_uncertainty",binding="supported",workup="core_released"),
              projection("c","active",accuracy="incorrect"),
              projection("d","restore_blocked",accuracy="incorrect"),
              Projection("e",0,0,"encounter_complete",{"debrief":{"dimensions":{"diagnostic_accuracy":{"status":"correct"}}}}),
              projection("a","encounter_complete"),projection("f","forbidden"),projection("g","not_found")]
        result=p.summarize(rows)
        self.assertEqual(result["counts"],{"active_clinical":1,"restore_blocked":1,"engineering":1})
        overall=result["overall"]
        self.assertEqual(overall["completed"],2)
        self.assertEqual(overall["diagnostic_accuracy"]["correct"],1)
        self.assertEqual(overall["diagnostic_accuracy"]["appropriate_uncertainty"],1)
        self.assertEqual(overall["evidence_binding"]["supported"],1)
        self.assertEqual(overall["evidence_binding"]["insufficient"],1)
        self.assertEqual(overall["test_selection"]["core_released"],1)
        self.assertEqual(sum(f["completed"] for f in result["by_family"]),2)
        self.assertEqual(sum(f["completed"] for f in result["by_practice"]),2)
        self.assertEqual(result["by_practice"][0]["id"],"focused")
        self.assertNotIn("private detail",repr(result))

    def test_older_unknown_dimensions_are_not_counted_as_failure(self):
        r=p.summarize([projection("a","encounter_complete",accuracy="earlier-rubric",binding=None,workup={})])
        for dimension in p.STATUS_KEYS:
            self.assertEqual(r["overall"][dimension]["not_assessed"],1)
            self.assertEqual(sum(r["overall"][dimension].values()),1)
        self.assertEqual(r["overall"]["completed"],1)

    def test_old_noncomparable_rubrics_keep_diagnosis_but_do_not_inflate_evidence_or_workup(self):
        for version in ("adult-dyspnoea-rubric-v1","adult-acute-rubric-v2","adult-anaemia-composition-rubric/1"):
            with self.subTest(version=version):
                row=projection("a","encounter_complete",accuracy="correct",binding="supported",workup="core_released")
                row.data["debrief"]["rubric_version"]=version
                metrics=p.summarize([row])["overall"]
                self.assertEqual(metrics["diagnostic_accuracy"]["correct"],1)
                self.assertEqual(metrics["evidence_binding"]["not_assessed"],1)
                self.assertEqual(metrics["test_selection"]["not_assessed"],1)
                self.assertEqual(metrics["evidence_binding"]["supported"],0)
    def test_empty_is_not_scored_and_unknown_family_group_safe(self):
        empty=p.summarize([])
        self.assertEqual(empty["overall"]["completed"],0)
        self.assertEqual(empty["by_family"],[])
        r=p.summarize([projection("x","encounter_complete",family="bad secret text",practice="unexpected")])
        self.assertEqual(r["by_family"][0]["id"],"unknown")
        self.assertEqual(r["by_practice"][0]["id"],"focused")
        self.assertNotIn("bad secret text",repr(r))


if __name__=="__main__":
    unittest.main()
