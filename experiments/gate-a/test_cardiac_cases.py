"""Game-facing cardiac assessment with scoped tests and observable evidence."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor,Command
import cardiac_clinical as cardiac
import cardiac_population as population
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient

VERSION="adult-cardiac-v11"


class CardiacCaseTest(unittest.TestCase):
    def open(self,seed):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"game.sqlite3"
        self.a=SQLiteAuthority(self.path,player_safe=True)
        self.actor=Actor("cardiac-learner")
        self.serial=0
        self.case=clinical.make_case(seed,VERSION)
        r=self.send("catalog",None,"generate_clinical_case",{"seed":seed,"model_version":VERSION})
        self.assertEqual(r.data["case_id"],self.case["case_id"])
        self.send("case:"+self.case["case_id"],None,"start_playthrough",{"playthrough_id":"cardiac"})
    def send(self,target,revision,kind,payload,expected="committed"):
        self.serial+=1
        r=self.a.execute(self.actor,Command("cardiac-"+str(self.serial),target,revision,kind,payload))
        self.assertEqual(r.status,expected,r)
        return r
    def view(self):
        return self.a.project(self.actor,"cardiac")
    def act(self,kind,payload,expected="committed"):
        return self.send("cardiac",self.view().revision,kind,payload,expected)
    def private(self):
        with closing(self.a._connect()) as con:
            return deepcopy(self.a._load_state(con)["plays"]["cardiac"])
    def restore(self):
        self.a=SQLiteAuthority(self.path,player_safe=True)
        return self.view()

    def test_scoped_family_no_false_normal_or_private_pressure(self):
        for seed in range(3):
            case=clinical.make_case(seed,VERSION);model=case["clinical_model"]
            self.assertEqual(model["phenotype"],population.profile(seed)["phenotype"])
            self.assertEqual(tuple(clinical.investigations_for(model)),("bnp","echo_measurements","chest_xray"))
            self.assertEqual(tuple(clinical.examinations_for(model)),("general","respiratory","cardiovascular"))
            self.assertNotIn(VERSION,clinical.EXPANDED_PRACTICE_FAMILIES)
            self.assertTrue(lab.managed("bnp",VERSION))
            self.assertFalse(lab.managed("chemistry",VERSION))
            value=patient.values_at(model,0)
            for key in ("state.arterial_ph","state.creatinine","state.urine_ketones","state.filling_pressure_proxy"):
                self.assertNotIn(key,value)
            altered=deepcopy(model);altered["phenotype"]["crackles"]=not altered["phenotype"]["crackles"]
            with self.assertRaises(ValueError):
                patient.values_at(altered,0)
        self.open(1)
        self.act("order_clinical_investigation",{"test_id":"ecg"},"invalid_command")
        self.act("order_clinical_investigation",{"test_id":"chemistry"},"invalid_command")
        self.act("ask_patient",{"question":"Do you have a history of heart disease?"})
        self.assertEqual(self.view().data["clinical"]["evidence"][-1]["body"]["answer"],"I'm not sure about that.")

    def candidate(self,pattern=2):
        for seed in range(pattern,600,3):
            model=clinical.make_case(seed,VERSION)["clinical_model"]
            p=model["phenotype"];v=population.trajectory(model,300000)
            if (v["bnp"]>100 and p["filling_clue"] and
                (p["crackles"] or p["oedema_exam"] or p["radiographic_congestion"])
                and (v["ejection_fraction"]<50 if pattern!=1 else v["ejection_fraction"]>=50)):
                return seed
        self.fail("no synthetic marker combination")

    def test_measured_echo_arithmetic_bnp_and_written_report_restore(self):
        self.open(self.candidate())
        self.act("ask_patient",{"question":"Are you breathless when you walk?"})
        for exam in ("respiratory","cardiovascular"):
            self.act("clinical_examine",{"exam_id":exam})
        orders={panel:self.act("order_clinical_investigation",{"test_id":panel}).data["order_id"]
                for panel in ("bnp","echo_measurements","chest_xray")}
        self.act("wait",{"duration_ms":3600000})
        private=self.private()
        self.assertEqual(private["clinical"]["orders"][orders["bnp"]]["capture"]["acquisition"]["method"],
                         "authored-bnp/1")
        echo=private["clinical"]["orders"][orders["echo_measurements"]]["capture"]["body"]
        m={x["name"]:x["value"] for x in echo["measurements"]}
        self.assertAlmostEqual(m["Stroke volume"],m["LV end-diastolic volume"]-m["LV end-systolic volume"],delta=.051)
        self.assertAlmostEqual(m["LV ejection fraction"],100*m["Stroke volume"]/m["LV end-diastolic volume"],delta=.051)
        self.assertAlmostEqual(m["Calculated cardiac output"],m["Heart rate"]*m["Stroke volume"]/1000,delta=.0051)
        corrupted=deepcopy(private)
        corrupted["clinical"]["orders"][orders["echo_measurements"]]["capture"]["body"]["measurements"][0]["value"]+=1
        with self.assertRaisesRegex(ValueError,"invalid cardiac written capture"):
            clinical.validate_state(corrupted)
        evidence=self.view().data["clinical"]["evidence"]
        self.assertEqual(self.restore().data["clinical"]["evidence"],evidence)
        self.act("submit_diagnosis",{"leading_diagnosis":"systolic_pump_impairment",
                 "differential":["systolic_pump_impairment"],"concurrent_diagnoses":["filling_pressure_impairment"],
                 "evidence_ids":[e["id"] for e in evidence]})
        grade=self.view().data["debrief"]
        self.assertEqual(grade["dimensions"]["diagnostic_accuracy"]["status"],"correct")
        self.assertEqual(grade["dimensions"]["evidence_binding"]["status"],"supported")
        self.assertEqual(self.restore().data["debrief"],grade)

    def test_preserved_ef_is_not_a_normal_filling_assessment(self):
        model=clinical.make_case(self.candidate(1),VERSION)["clinical_model"]
        body=clinical.report(model,300000,"echo_measurements")[0]
        item={"kind":"investigation","label":clinical.INVESTIGATIONS["echo_measurements"]["label"],"body":body}
        roles=cardiac.evidence_roles([item])
        self.assertIn("filling_clue",roles)
        self.assertNotIn("reduced_ef",roles)
        bad=deepcopy(item)
        next(m for m in bad["body"]["measurements"] if m["name"]=="LV ejection fraction")["value"]=32
        self.assertEqual(cardiac.evidence_roles([bad]),set())

    def test_bnp_alone_does_not_confirm_a_cause_and_wrong_label_survives(self):
        self.open(self.candidate())
        self.act("order_clinical_investigation",{"test_id":"bnp"})
        self.act("wait",{"duration_ms":1800000})
        evidence=self.view().data["clinical"]["evidence"]
        self.act("submit_diagnosis",{"leading_diagnosis":"heart_failure","differential":["heart_failure"],
                 "evidence_ids":[evidence[0]["id"]]})
        grade=self.view().data["debrief"]["dimensions"]
        self.assertEqual(grade["diagnostic_accuracy"]["status"],"partial")
        self.assertEqual(grade["evidence_binding"]["status"],"insufficient")
        self.open(self.candidate(1))
        self.act("submit_diagnosis",{"leading_diagnosis":"pneumonia","differential":["pneumonia"],"evidence_ids":[]})
        grade=self.view().data["debrief"]["dimensions"]
        self.assertEqual(grade["diagnostic_accuracy"]["status"],"incorrect")
        self.assertEqual(grade["evidence_binding"]["status"],"none_cited")


if __name__=="__main__":
    unittest.main()
