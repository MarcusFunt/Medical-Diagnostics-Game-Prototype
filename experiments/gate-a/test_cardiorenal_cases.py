"""Playable cardiorenal simulation couples circulation to delayed renal observations."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor,Command
import cardiorenal_clinical as cr
import cardiorenal_population as population
import cardiac_pathology as cardiac
import renal_pathology as renal
import clinical_cases as clinical
import patient_state as patient

VERSION="adult-cardiorenal-v13"


class CardiorenalCaseTests(unittest.TestCase):
    def open(self,seed):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"game.sqlite"
        self.a=SQLiteAuthority(self.path,player_safe=True)
        self.actor=Actor("cardiorenal-test")
        self.serial=0
        self.case=clinical.make_case(seed,VERSION)
        self.send("catalog",None,"generate_clinical_case",{"seed":seed,"model_version":VERSION})
        self.send("case:"+self.case["case_id"],None,"start_playthrough",{"playthrough_id":"cardiorenal"})
    def send(self,target,revision,kind,payload,expected="committed"):
        self.serial+=1
        r=self.a.execute(self.actor,Command("cr-"+str(self.serial),target,revision,kind,payload))
        self.assertEqual(r.status,expected,r)
        return r
    def view(self):
        return self.a.project(self.actor,"cardiorenal")
    def act(self,kind,payload,expected="committed"):
        return self.send("cardiorenal",self.view().revision,kind,payload,expected)
    def private(self):
        with closing(self.a._connect()) as con:
            return deepcopy(self.a._load_state(con)["plays"]["cardiorenal"])

    def test_scoped_family_no_false_normal_and_single_vital_owner(self):
        for seed in range(6):
            model=clinical.make_case(seed,VERSION)["clinical_model"]
            self.assertEqual(model["phenotype"],population.profile(seed)["phenotype"])
            self.assertIn(len(clinical.diagnoses(model)),(2,3))
            self.assertEqual(tuple(clinical.investigations_for(model)),
                             ("bnp","echo_measurements","chest_xray","renal_function","prior_creatinine","urine_sediment"))
            self.assertEqual(tuple(clinical.examinations_for(model)),("general","respiratory","cardiovascular"))
            vals=patient.values_at(model,0)
            for hidden in ("state.effective_clearance","state.filling_pressure_proxy","state.arterial_ph","state.glucose"):
                self.assertNotIn(hidden,vals)
            q=model["phenotype"]
            heart=cardiac.observations({k:v for k,v in model["pathologies"].items() if k in cardiac.COMPONENTS},q["cardiac_baseline"])
            for vital in ("heart_rate","systolic_pressure","diastolic_pressure","oxygen_saturation"):
                self.assertEqual(vals["state."+vital]["value"],heart[vital])
            changed=deepcopy(model);changed["phenotype"]["coupling"]["forward_gain"]+=.01
            with self.assertRaises(ValueError):
                patient.values_at(changed,0)
        self.open(1)
        self.act("order_clinical_investigation",{"test_id":"chemistry"},"invalid_command")
        self.act("order_clinical_investigation",{"test_id":"ecg"},"invalid_command")
        self.act("ask_patient",{"question":"Are you drinking enough fluids?"})
        self.assertEqual(self.view().data["dialogue_history"][-1]["answer"],"I'm not sure about that.")

    def candidate(self):
        for seed in range(1200):
            q=population.profile(seed)
            if renal.TUBULAR_INJURY not in q["pathologies"]:
                continue
            v=population.trajectory(q,300000);phen=q["phenotype"]
            if ((phen["crackles"] or phen["oedema_exam"] or phen["radiographic_congestion"])
                and (v["bnp"]>100 or v["ejection_fraction"]<50 or phen["filling_clue"])
                and (v["creatinine"]>(90 if q["sex"]=="female" else 110))
                and ("several" in (phen["granular_casts"],phen["tubular_cells"])
                     or phen["granular_casts"]==phen["tubular_cells"]=="few")):
                return seed
        self.fail("no fictional combination")

    def test_acquisitions_and_concurrent_reference_recovery(self):
        self.open(self.candidate())
        self.act("ask_patient",{"question":"Are you breathless when you walk?"})
        self.act("clinical_examine",{"exam_id":"respiratory"})
        self.act("clinical_examine",{"exam_id":"cardiovascular"})
        orders={panel:self.act("order_clinical_investigation",{"test_id":panel}).data["order_id"]
                for panel in ("bnp","echo_measurements","chest_xray","renal_function","prior_creatinine","urine_sediment")}
        self.act("wait",{"duration_ms":3600000})
        private=self.private()
        self.assertEqual(private["clinical"]["orders"][orders["renal_function"]]["capture"]["acquisition"]["method"],
                         "authored-renal-function/1")
        self.assertEqual(private["clinical"]["orders"][orders["bnp"]]["capture"]["acquisition"]["method"],"authored-bnp/1")
        corrupt=deepcopy(private)
        corrupt["clinical"]["orders"][orders["echo_measurements"]]["capture"]["body"]["measurements"][0]["value"]+=1
        with self.assertRaisesRegex(ValueError,"invalid cardiorenal written capture"):
            clinical.validate_state(corrupt)
        evidence=self.view().data["clinical"]["evidence"]
        self.a=SQLiteAuthority(self.path,player_safe=True)
        self.assertEqual(self.view().data["clinical"]["evidence"],evidence)
        self.act("submit_diagnosis",{"leading_diagnosis":"heart_failure","differential":["heart_failure"],
                 "concurrent_diagnoses":[cr.COUPLED,cr.TUBULAR],"evidence_ids":[e["id"] for e in evidence]})
        grade=self.view().data["debrief"]
        self.assertEqual(grade["dimensions"]["diagnostic_accuracy"]["status"],"correct")
        self.assertEqual(grade["dimensions"]["evidence_binding"]["status"],"supported")
        self.a=SQLiteAuthority(self.path,player_safe=True)
        self.assertEqual(self.view().data["debrief"],grade)


if __name__=="__main__":
    unittest.main()
