"""Playable renal teaching contract, visible evidence and replay."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient
import renal_population as population
import renal_clinical as renal

VERSION="adult-renal-v10"


class RenalCaseTest(unittest.TestCase):
    def open(self,seed):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"game.sqlite3"
        self.a=SQLiteAuthority(self.path,player_safe=True)
        self.actor=Actor("renal-learner")
        self.serial=0
        self.case=clinical.make_case(seed,VERSION)
        r=self.command("catalog",None,"generate_clinical_case",{"seed":seed,"model_version":VERSION})
        self.assertEqual(r.data["case_id"],self.case["case_id"])
        self.command("case:"+self.case["case_id"],None,"start_playthrough",{"playthrough_id":"renal"})
    def command(self,target,revision,kind,payload,expected="committed"):
        self.serial+=1
        r=self.a.execute(self.actor,Command("renal-"+str(self.serial),target,revision,kind,payload))
        self.assertEqual(r.status,expected,r)
        return r
    def view(self):
        return self.a.project(self.actor,"renal")
    def act(self,kind,payload,expected="committed"):
        return self.command("renal",self.view().revision,kind,payload,expected)
    def private(self):
        with closing(self.a._connect()) as con:
            return deepcopy(self.a._load_state(con)["plays"]["renal"])
    def restore(self):
        self.a=SQLiteAuthority(self.path,player_safe=True)
        return self.view()
    def workup(self):
        ids={panel:self.act("order_clinical_investigation",{"test_id":panel}).data["order_id"]
             for panel in ("cbc","chemistry","prior_creatinine","urine_sediment")}
        self.act("wait",{"duration_ms":300000})
        self.assertEqual([x for x in self.view().data["clinical"]["evidence"] if x["kind"]=="investigation"],[])
        self.act("wait",{"duration_ms":3300000})
        return ids

    def test_scoped_case_no_false_normal_and_pinned_profile(self):
        for seed in range(3):
            case=clinical.make_case(seed,VERSION)
            model=case["clinical_model"]
            self.assertEqual(model["phenotype"],population.profile(seed)["phenotype"])
            self.assertEqual(tuple(clinical.investigations_for(model)),("cbc","chemistry","prior_creatinine","urine_sediment"))
            self.assertEqual(tuple(clinical.examinations_for(model)),("general","cardiovascular"))
            self.assertFalse(lab.managed("abg",VERSION))
            self.assertFalse(VERSION in patient.SIGNAL_MODELS)
            self.assertNotIn(VERSION,clinical.PRACTICE_FAMILIES)
            v=patient.values_at(model,0)
            for name in ("state.arterial_ph","state.urine_ketones","state.ferritin","state.crp"):
                self.assertNotIn(name,v)
            self.assertIn("state.urine_flow_proxy",v)
            changed=deepcopy(model)
            changed["phenotype"]["prior_available"]=not changed["phenotype"]["prior_available"]
            with self.assertRaises(ValueError):
                patient.values_at(changed,0)
        self.open(56)
        view=self.view().data["clinical"]
        self.assertNotIn("clinical_model",view)
        self.assertNotIn("urine_flow_proxy",str(view))
        self.act("order_clinical_investigation",{"test_id":"abg"},"invalid_command")
        self.act("clinical_examine",{"exam_id":"respiratory"},"invalid_command")
        self.act("ask_patient",{"question":"Do you have a history of kidney disease?"})
        self.assertEqual(self.view().data["clinical"]["evidence"][-1]["body"]["answer"],"I'm not sure about that.")

    def test_captured_prior_and_sediment_are_replay_bound_and_grading_uses_visible_evidence(self):
        self.open(56)
        self.act("ask_patient",{"question":"Have you had trouble keeping up with fluids?"})
        self.act("clinical_examine",{"exam_id":"general"})
        ids=self.workup()
        before=self.view().data["clinical"]["evidence"]
        private=self.private()
        self.assertEqual(len(before),6)
        prior=next(x for x in before if x["label"]==clinical.INVESTIGATIONS["prior_creatinine"]["label"])
        self.assertEqual(prior["body"]["collection_context"]["kind"],"historical_chart")
        self.assertEqual(prior["body"]["collection_context"]["days_before_encounter"],102)
        self.assertEqual(prior["body"]["measurements"][0]["value"],96.4)
        self.assertIsNotNone(prior["source_ms"])
        self.assertEqual(lab.validate_capture(private,ids["chemistry"],private["clinical"]["orders"][ids["chemistry"]])["method"],lab.METHODS["chemistry"])
        corrupted=deepcopy(private)
        corrupted["clinical"]["orders"][ids["prior_creatinine"]]["capture"]["body"]["measurements"][0]["value"]+=1
        with self.assertRaisesRegex(ValueError,"invalid renal written capture"):
            clinical.validate_state(corrupted)
        self.assertEqual(self.restore().data["clinical"]["evidence"],before)
        self.act("submit_diagnosis",{"leading_diagnosis":"acute_tubular_injury","differential":["acute_tubular_injury"],
                 "concurrent_diagnoses":["volume_depletion"],"evidence_ids":[x["id"] for x in before]})
        grade=self.view().data["debrief"]
        self.assertEqual(grade["dimensions"]["diagnostic_accuracy"]["status"],"correct")
        self.assertEqual(grade["dimensions"]["evidence_binding"]["status"],"supported")
        self.assertEqual(grade["dimensions"]["test_selection"]["status"],"core_released")
        self.assertEqual(self.restore().data["debrief"],grade)

    def test_missing_historical_record_is_never_numeric(self):
        seed=next(s for s in range(100) if not population.profile(s)["phenotype"]["prior_available"])
        self.open(seed)
        self.act("order_clinical_investigation",{"test_id":"prior_creatinine"})
        self.act("wait",{"duration_ms":1800000})
        e=self.view().data["clinical"]["evidence"][0]
        self.assertNotIn("measurements",e["body"])
        self.assertIsNone(e["body"]["collection_context"]["days_before_encounter"])
        self.assertIn("No prior creatinine result is available.",e["body"]["findings"])
        self.assertEqual(renal.evidence_roles([e],self.case["clinical_model"]["sex"]),set())
        self.assertEqual(self.restore().data["clinical"]["evidence"],[e])

    def test_incomplete_diagnostic_evidence_and_uncertainty(self):
        self.open(56)
        self.act("order_clinical_investigation",{"test_id":"chemistry"})
        self.act("wait",{"duration_ms":1800000})
        e=self.view().data["clinical"]["evidence"][0]
        self.act("submit_diagnosis",{"leading_diagnosis":"renal_dysfunction_unspecified",
                 "differential":["renal_dysfunction_unspecified"],"evidence_ids":[e["id"]]})
        grade=self.view().data["debrief"]["dimensions"]
        self.assertEqual(grade["diagnostic_accuracy"]["status"],"appropriate_uncertainty")
        self.assertEqual(grade["evidence_binding"]["status"],"supported")
        self.assertEqual(grade["test_selection"]["status"],"incomplete")
        self.open(56)
        self.act("submit_diagnosis",{"leading_diagnosis":"acute_tubular_injury",
                 "differential":["acute_tubular_injury"],"evidence_ids":[]})
        grade=self.view().data["debrief"]["dimensions"]
        self.assertEqual(grade["evidence_binding"]["status"],"none_cited")
        self.assertEqual(grade["diagnostic_accuracy"]["status"],"partial")

    def test_creatinine_comparison_needs_distinct_times_or_valid_historical_context(self):
        model=clinical.make_case(56,VERSION)["clinical_model"]
        body=clinical.report(model,300000,"chemistry")[0]
        first={"kind":"investigation","label":"Chemistry panel","source_ms":300000,"body":body}
        next(m for m in body["measurements"] if m["name"]=="Creatinine")["value"]=70
        second=deepcopy(first)
        next(m for m in second["body"]["measurements"] if m["name"]=="Creatinine")["value"]=82
        self.assertEqual(renal.evidence_roles([first,second],"female"),set())
        second["source_ms"]=1200000
        self.assertEqual(renal.evidence_roles([first,second],"female"),{"creatinine_change"})
        invalid={"kind":"investigation","label":clinical.INVESTIGATIONS["prior_creatinine"]["label"],
                 "source_ms":300000,"body":{"measurements":[{"name":renal.PRIOR_NAME,"value":50,
                        "unit":renal.CR_UNIT}]}}
        self.assertEqual(renal.evidence_roles([first,invalid],"female"),set())
        invalid["body"]["collection_context"]={"kind":"historical_chart","days_before_encounter":30}
        self.assertEqual(renal.evidence_roles([first,invalid],"female"),{"creatinine_change"})

    def test_invalid_units_and_duplicate_measurements_do_not_create_roles(self):
        model=clinical.make_case(56,VERSION)["clinical_model"]
        body=clinical.report(model,300000,"chemistry")[0]
        item={"kind":"investigation","label":clinical.INVESTIGATIONS["chemistry"]["label"],"source_ms":300000,"body":body}
        self.assertIn("raised_creatinine",renal.evidence_roles([item],model["sex"]))
        wrong=deepcopy(item)
        next(x for x in wrong["body"]["measurements"] if x["name"]=="Creatinine")["unit"]="mg/dL"
        self.assertEqual(renal.evidence_roles([wrong],model["sex"]),set())
        duplicate=deepcopy(item)
        duplicate["body"]["measurements"].append(duplicate["body"]["measurements"][0])
        self.assertEqual(renal.evidence_roles([duplicate],model["sex"]),set())


if __name__=="__main__":
    unittest.main()
