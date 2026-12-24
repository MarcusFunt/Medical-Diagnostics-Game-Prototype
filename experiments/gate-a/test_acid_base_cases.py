"""Playable acid-base case acceptance, using only fictional teaching data."""
import copy
from pathlib import Path
import tempfile
import unittest

import acid_base_pathology as mechanism
import acid_base_population as population
import clinical_cases as clinical
import patient_state as patient
import clinical_laboratory as lab
from authority import SQLiteAuthority
from port import Actor, Command

VERSION = "adult-acid-base-v9"


class AcidBaseCaseTests(unittest.TestCase):
    def make(self,seed):
        return clinical.make_case(seed,VERSION)

    def test_scoped_catalog_and_no_false_normal_urine(self):
        for seed in range(60):
            case=self.make(seed)
            m=case["clinical_model"]
            self.assertEqual(case,self.make(seed))
            v=patient.values_at(m,0)
            for key,expected in population.trajectory(m,0).items():
                self.assertEqual(v["state."+key]["value"],expected)
            self.assertFalse(any(key.startswith("state.urine_") for key in v))
            self.assertNotIn("state.volume_status",v)
            self.assertNotIn("urinalysis",clinical.investigations_for(m))
            self.assertNotIn("ferritin",clinical.investigations_for(m))
            self.assertIn("beta_hydroxybutyrate",clinical.investigations_for(m))
            self.assertIn("lactate",clinical.investigations_for(m))
            self.assertIn("ketotic_acidosis",clinical.diagnosis_catalog_for(m))
        old=clinical.make_case(3,patient.METABOLIC_MODEL)["clinical_model"]
        self.assertIn("urinalysis",clinical.investigations_for(old))
        self.assertNotIn("beta_hydroxybutyrate",clinical.investigations_for(old))
        self.assertNotIn("ketotic_acidosis",clinical.diagnosis_catalog_for(old))
        self.assertEqual(clinical.diagnosis_catalog_for(old),clinical.DIAGNOSES)
        m=self.make(3)["clinical_model"]
        self.assertNotIn(mechanism.LACTATE,m["pathologies"])
        self.assertEqual(set(clinical.diagnoses(m)),{"ketotic_acidosis","lactate_associated_acidosis"})
        changed=copy.deepcopy(m); changed["phenotype"]["known_diabetes"]=int(changed["phenotype"]["known_diabetes"])
        with self.assertRaises(ValueError):
            patient.values_at(changed,0)
        with self.assertRaises(ValueError):
            patient.values_at({**m,"lactate_component":False},0)

    def test_history_and_nausea_are_version_scoped(self):
        m=self.make(3)["clinical_model"]
        self.assertEqual(clinical.classify_many("Have you been diagnosed with diabetes?",VERSION),["history"])
        self.assertEqual(clinical.classify_many("Have you been diagnosed with diabetes?"),["unknown"])
        refs,text,_,_=clinical.answer_many(m,"Have you been diagnosed with diabetes?",["history"])
        self.assertEqual(refs,["history"])
        self.assertIn("I've been told I have diabetes",text)
        refs,text,_,_=clinical.answer_many(m,"Have you previously had kidney disease?",["history"])
        self.assertEqual(refs,[])
        self.assertEqual(text,"I'm not sure about that.")
        self.assertEqual(clinical.classify_many("Have you felt nauseous?",VERSION),["presenting"])

    def encounter(self,seed,check,version=VERSION):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"game.sqlite3"
            authority=SQLiteAuthority(path,player_safe=True)
            actor=Actor("acid-base-learner")
            serial=0
            def command(target,revision,kind,payload,expected="committed"):
                nonlocal serial
                serial+=1
                receipt=authority.execute(actor,Command(f"acid-base-{serial}",target,revision,kind,payload))
                self.assertEqual(receipt.status,expected,receipt)
                return receipt
            generation=command("catalog",None,"generate_clinical_case",{"seed":seed,"model_version":version})
            command("case:"+generation.data["case_id"],None,"start_playthrough",{"playthrough_id":"acid-base"})
            def view():
                return authority.project(actor,"acid-base")
            def act(kind,payload,expected="committed"):
                return command("acid-base",view().revision,kind,payload,expected)
            def restore():
                nonlocal authority
                authority=SQLiteAuthority(path,player_safe=True)
                return view()
            check(view,act,restore)

    def test_captured_panel_and_secondary_lactate_gets_credit(self):
        def check(view,act,restore):
            m=self.make(3)["clinical_model"]
            for panel in ("abg","chemistry","beta_hydroxybutyrate","lactate","ecg"):
                act("order_clinical_investigation",{"test_id":panel})
            act("wait",{"duration_ms":1800000})
            prior=view().data
            expected=patient.values_at(m,300000)
            for panel in ("abg","chemistry","beta_hydroxybutyrate","lactate"):
                item=next(e for e in prior["clinical"]["evidence"] if e["label"]==clinical.INVESTIGATIONS[panel]["label"])
                self.assertEqual(item["body"]["measurements"],
                                 lab.measure(expected,m["sex"],panel=panel,model_version=VERSION)["measurements"])
                self.assertEqual(item["acquisition"]["source_ms"],300000)
                if panel=="chemistry":
                    self.assertEqual(item["acquisition"]["method"],"authored-acid-base-chemistry/1")
            ecg=next(e for e in prior["clinical"]["evidence"] if e["label"]=="12-lead ECG report")
            self.assertTrue(any(f'at {expected["state.heart_rate"]["value"]} /min.' in value for value in ecg["body"]["findings"]))
            self.assertEqual(restore().data,prior)
            act("submit_diagnosis",{"leading_diagnosis":"ketotic_acidosis","differential":["ketotic_acidosis"],
                "concurrent_diagnoses":["lactate_associated_acidosis"],"evidence_ids":[e["id"] for e in prior["clinical"]["evidence"]]})
            feedback=view().data["debrief"]
            self.assertEqual(feedback["rubric_version"],"adult-acid-base-rubric/1")
            self.assertEqual(feedback["dimensions"]["diagnostic_accuracy"]["status"],"correct")
            self.assertEqual(feedback["dimensions"]["evidence_binding"]["status"],"supported")
            self.assertTrue(any("secondary" in x.lower() for x in feedback["reference_explanation"]))
            self.assertEqual(restore().data["debrief"],feedback)
        self.encounter(3,check)

    def test_abg_only_supports_unspecified_disorder_not_cause(self):
        def check(view,act,restore):
            act("order_clinical_investigation",{"test_id":"abg"})
            act("wait",{"duration_ms":1800000})
            cited=[e["id"] for e in view().data["clinical"]["evidence"]]
            act("submit_diagnosis",{"leading_diagnosis":"metabolic_acidosis_unspecified",
                "differential":["metabolic_acidosis_unspecified"],"evidence_ids":cited})
            dims=view().data["debrief"]["dimensions"]
            self.assertEqual(dims["diagnostic_accuracy"]["status"],"appropriate_uncertainty")
            self.assertEqual(dims["evidence_binding"]["status"],"supported")
            self.assertIn("lactate",dims["test_selection"]["missing_released"])
            self.assertNotIn("ketotic_acidosis",dims["evidence_binding"]["supported_diagnoses"])
            self.assertNotIn("lactate_associated_acidosis",dims["evidence_binding"]["supported_diagnoses"])
        self.encounter(3,check)

    def test_low_gap_does_not_exclude_lactate_component(self):
        seed=next(s for s in range(1,300,3) if population.trajectory(population.profile(s),300000)["anion_gap"]<=12)
        def check(view,act,restore):
            for panel in ("abg","chemistry","lactate"):
                act("order_clinical_investigation",{"test_id":panel})
            act("wait",{"duration_ms":1800000})
            act("submit_diagnosis",{"leading_diagnosis":"lactate_associated_acidosis","differential":["lactate_associated_acidosis"],
                "evidence_ids":[e["id"] for e in view().data["clinical"]["evidence"]]})
            dims=view().data["debrief"]["dimensions"]
            self.assertEqual(dims["diagnostic_accuracy"]["status"],"correct")
            self.assertEqual(dims["evidence_binding"]["status"],"supported")
        self.encounter(seed,check)

    def test_old_cases_cannot_submit_new_version_labels(self):
        def check(view,act,restore):
            before=view().data
            act("submit_diagnosis",{"leading_diagnosis":"ketotic_acidosis","differential":["ketotic_acidosis"],
                                     "evidence_ids":[]},expected="invalid_command")
            self.assertEqual(view().data,before)
        self.encounter(0,check,version=patient.METABOLIC_MODEL)

    def test_incomplete_or_wrong_unit_panel_never_establishes_lactate(self):
        m=self.make(3)["clinical_model"]
        body=lab.measure(patient.values_at(m,0),m["sex"],panel="lactate",model_version=VERSION)
        item={"kind":"investigation","label":"Blood lactate","body":body,
              "roles":["lactate_marker"],"supports":["lactate_associated_acidosis"]}
        self.assertIn("lactate_marker",clinical.acid_base_evidence_roles(item))
        bad=copy.deepcopy(item); bad["body"]["measurements"][0]["unit"]="mg/dL"
        self.assertEqual(clinical.acid_base_evidence_roles(bad),set())
        bad=copy.deepcopy(item); bad["body"]["measurements"]=[]
        self.assertEqual(clinical.acid_base_evidence_roles(bad),set())

    def test_extreme_malformed_abg_fails_closed(self):
        m=self.make(3)["clinical_model"]
        body=lab.measure(patient.values_at(m,0),m["sex"],panel="abg",model_version=VERSION)
        item={"kind":"investigation","label":"Arterial blood gas","body":body}
        self.assertIn("metabolic_acidosis",clinical.acid_base_evidence_roles(item))
        bad=copy.deepcopy(item)
        next(x for x in bad["body"]["measurements"] if x["unit"]=="mmHg")["value"]=5e-324
        self.assertEqual(clinical.acid_base_evidence_roles(bad),set())

    def test_repeat_ketones_change_and_first_capture_is_preserved(self):
        def check(view,act,restore):
            act("order_clinical_investigation",{"test_id":"beta_hydroxybutyrate"})
            act("wait",{"duration_ms":1800000})
            first=view().data["clinical"]["evidence"][-1]
            for _ in range(3): act("wait",{"duration_ms":7200000})
            act("order_clinical_investigation",{"test_id":"beta_hydroxybutyrate"})
            act("wait",{"duration_ms":1800000})
            evidence=view().data["clinical"]["evidence"]
            self.assertEqual(evidence[0],first)
            self.assertNotEqual(evidence[0]["body"]["measurements"],evidence[1]["body"]["measurements"])
            self.assertNotEqual(evidence[0]["acquisition"]["acquisition_id"],evidence[1]["acquisition"]["acquisition_id"])
            self.assertEqual(restore().data["clinical"]["evidence"],evidence)
        self.encounter(3,check)

    def test_wrong_diagnosis_without_borrowed_support(self):
        def check(view,act,restore):
            for panel in ("abg","chemistry","beta_hydroxybutyrate","lactate"):
                act("order_clinical_investigation",{"test_id":panel})
            act("wait",{"duration_ms":1800000})
            act("submit_diagnosis",{"leading_diagnosis":"pneumonia","differential":["pneumonia"],
                "evidence_ids":[e["id"] for e in view().data["clinical"]["evidence"]]})
            dims=view().data["debrief"]["dimensions"]
            self.assertEqual(dims["diagnostic_accuracy"]["status"],"incorrect")
            self.assertEqual(dims["evidence_binding"]["status"],"insufficient")
            self.assertTrue({"ketotic_acidosis","lactate_associated_acidosis"} <= set(dims["evidence_binding"]["supported_diagnoses"]))
        self.encounter(3,check)
