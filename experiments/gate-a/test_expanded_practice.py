"""Expanded practice is a new replay contract, never a migration of v1/v2."""
from collections import Counter
from contextlib import closing
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import clinical_laboratory as lab
import measurement_uncertainty as noise
import patient_state as patient

VERSION="mixed-practice/3"


class ExpandedPracticeTest(unittest.TestCase):
    def open(self,seed):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"game.sqlite3"
        self.a=SQLiteAuthority(self.path,player_safe=True)
        self.actor=Actor("expanded-learner")
        self.serial=0
        self.case=clinical.make_practice_case(seed,VERSION)
        r=self.send("catalog",None,"generate_clinical_case",{"seed":seed,"practice_version":VERSION})
        self.assertEqual(r.data["case_id"],self.case["case_id"])
        self.send("case:"+self.case["case_id"],None,"start_playthrough",{"playthrough_id":"expanded"})
    def send(self,target,revision,kind,payload,expected="committed"):
        self.serial+=1
        r=self.a.execute(self.actor,Command("expanded-"+str(self.serial),target,revision,kind,payload))
        self.assertEqual(r.status,expected,r)
        return r
    def view(self):
        return self.a.project(self.actor,"expanded")
    def act(self,kind,payload,expected="committed"):
        return self.send("expanded",self.view().revision,kind,payload,expected)
    def private(self):
        with closing(self.a._connect()) as con:
            return self.a._load_state(con)["plays"]["expanded"]
    def restore(self):
        self.a=SQLiteAuthority(self.path,player_safe=True)
        return self.view()
    def seed_for(self,family):
        return next(s for s in range(300) if clinical.make_practice_case(s,VERSION)["clinical_model"]["version"]==family)

    def test_expanded_six_families_own_domain_and_pinned_old_practice(self):
        counts=Counter()
        for seed in range(1200):
            new=clinical.make_practice_case(seed,VERSION)
            old1=clinical.make_practice_case(seed,"mixed-practice/1")
            old2=clinical.make_practice_case(seed,"mixed-practice/2")
            self.assertEqual(new,clinical.make_practice_case(seed,VERSION))
            self.assertEqual(old1["clinical_model"],old2["clinical_model"])
            self.assertNotEqual(old1["case_id"],new["case_id"])
            self.assertNotEqual(old2["case_id"],new["case_id"])
            counts[new["clinical_model"]["version"]]+=1
            self.assertEqual(new["clinical_model"],clinical.make_case(seed,new["clinical_model"]["version"])["clinical_model"])
            self.assertTrue(new["case_version_id"].endswith(":"+VERSION))
        self.assertEqual(set(counts),set(clinical.PRACTICE_FAMILIES)|{patient.RENAL_MODEL})
        self.assertTrue(all(n>150 for n in counts.values()),counts)
        self.assertNotIn(patient.RENAL_MODEL,clinical.PRACTICE_FAMILIES)

    def test_renal_in_expanded_practice_measurements_and_historical_unchanged(self):
        self.open(self.seed_for(patient.RENAL_MODEL))
        c=self.view().data["clinical"]
        self.assertEqual(c["presentation"]["practice_version"],VERSION)
        self.assertEqual(c["presentation"]["model_version"],VERSION)
        allowed={d["id"] for d in c["diagnosis_catalog"]}
        self.assertTrue({"renal_dysfunction_unspecified","acute_tubular_injury","ketotic_acidosis","pneumonia"}<=allowed)
        model=self.case["clinical_model"]
        orders={panel:self.act("order_clinical_investigation",{"test_id":panel}).data["order_id"]
                for panel in ("cbc","chemistry","prior_creatinine","urine_sediment")}
        self.act("wait",{"duration_ms":3600000})
        p=self.private()
        for panel in ("cbc","chemistry"):
            captured=p["clinical"]["orders"][orders[panel]]["capture"]
            self.assertEqual(captured["acquisition"]["method"],noise.PROTOCOL+":"+panel)
            snapshot=patient.snapshot(model,"expanded",self.case["case_version_id"],300000,
                                      captured["acquisition"]["source_revision"])
            with self.assertRaisesRegex(ValueError,"measurement protocol mismatch"):
                lab.capture(snapshot,orders[panel],panel)
            self.assertNotEqual(captured["body"]["measurements"],clinical.report(model,300000,panel)[0]["measurements"])
        for panel in ("prior_creatinine","urine_sediment"):
            captured=p["clinical"]["orders"][orders[panel]]["capture"]
            self.assertEqual(captured["body"],clinical.report(model,300000,panel)[0])
            self.assertNotIn("acquisition",captured)
        before=self.view().data
        self.assertEqual(self.restore().data,before)
        self.act("submit_diagnosis",{"leading_diagnosis":"ketotic_acidosis","differential":["ketotic_acidosis"],
                 "evidence_ids":[]})
        after=self.view().data
        self.assertEqual(after["debrief"]["dimensions"]["diagnostic_accuracy"]["status"],"incorrect")
        self.assertIn("no modeled evidence pathway",str(after["debrief"]["dimensions"]["evidence_binding"]))
        self.assertEqual(after["clinical"]["presentation"]["model_version"],patient.RENAL_MODEL)
        self.assertEqual(self.restore().data,after)

    def test_unrelated_new_label_never_crashes_old_family_feedback(self):
        for family in clinical.PRACTICE_FAMILIES:
            with self.subTest(family=family):
                self.open(self.seed_for(family))
                c=self.view().data["clinical"]
                self.assertIn("acute_tubular_injury",{d["id"] for d in c["diagnosis_catalog"]})
                self.act("submit_diagnosis",{"leading_diagnosis":"acute_tubular_injury",
                         "differential":["acute_tubular_injury"],"evidence_ids":[]})
                after=self.view().data
                self.assertEqual(after["debrief"]["dimensions"]["diagnostic_accuracy"]["status"],"incorrect")
                self.assertNotIn("acute_tubular_injury",after["debrief"]["dimensions"]["evidence_binding"]["supported_diagnoses"])
                self.assertEqual(after["clinical"]["presentation"]["model_version"],family)
                self.assertEqual(self.restore().data,after)

    def test_v3_renal_borderline_supports_use_measured_body(self):
        # Find a synthetic renal case crossing the existing high-creatinine
        # marker under the new capture protocol, not an actual patient.
        candidate=None
        for seed in range(3000):
            case=clinical.make_practice_case(seed,VERSION)
            model=case["clinical_model"]
            if model["version"]!=patient.RENAL_MODEL:
                continue
            raw=lab.measure(patient.values_at(model,300000),model["sex"],panel="chemistry",model_version=patient.RENAL_MODEL)
            out=noise.measure(raw,"chemistry",patient.RENAL_MODEL,noise.AcquisitionKey(
                "expanded",case["case_version_id"],"clinical-order-0001",300000))
            ideal="raised_creatinine" in lab.evidence_roles(raw,model["sex"],"chemistry")
            measured="raised_creatinine" in lab.evidence_roles(out,model["sex"],"chemistry")
            if ideal!=measured:
                candidate=(seed,out,measured)
                break
        self.assertIsNotNone(candidate)
        seed,out,measured=candidate
        self.open(seed)
        order=self.act("order_clinical_investigation",{"test_id":"chemistry"}).data["order_id"]
        self.act("wait",{"duration_ms":1800000})
        private=self.private()
        record=private["clinical"]["orders"][order]["capture"]
        self.assertEqual(record["body"],out)
        self.assertEqual(record["supports"],["renal_dysfunction_unspecified"] if measured else [])
        self.assertEqual(self.restore().data,self.view().data)


if __name__=="__main__":
    unittest.main()
