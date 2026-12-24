"""Playable water-balance cases and true source-time evidence pairing."""
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor,Command
import water_balance_clinical as water
import water_balance_population as population
import water_balance_pathology as mechanism
import clinical_cases as clinical
import patient_state as patient

VERSION="adult-water-balance-v14"


class ScopedModel:
    supports_compound=True
    def __init__(self,result):
        self.result=result
        self.calls=[]
    def complete(self,purpose,context):
        self.calls.append((purpose,context))
        return self.result


class WaterBalanceCaseTests(unittest.TestCase):
    def open(self,seed,version=VERSION,luna=None):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"game.sqlite"
        self.a=SQLiteAuthority(self.path,player_safe=True,luna=luna)
        self.actor=Actor("water-test")
        self.serial=0
        self.case=clinical.make_case(seed,version)
        self.send("catalog",None,"generate_clinical_case",{"seed":seed,"model_version":version})
        self.send("case:"+self.case["case_id"],None,"start_playthrough",{"playthrough_id":"water"})
    def send(self,target,revision,kind,payload,expected="committed"):
        self.serial+=1
        r=self.a.execute(self.actor,Command("water-"+str(self.serial),target,revision,kind,payload))
        self.assertEqual(r.status,expected,r)
        return r
    def view(self):
        return self.a.project(self.actor,"water")
    def act(self,kind,payload,expected="committed"):
        return self.send("water",self.view().revision,kind,payload,expected)

    def test_scoped_panels_and_vocabulary(self):
        for seed in range(3):
            model=clinical.make_case(seed,VERSION)["clinical_model"]
            self.assertEqual(model["phenotype"],population.profile(seed)["phenotype"])
            self.assertEqual(tuple(clinical.investigations_for(model)),("sodium_osmolality","urine_osmolality_sodium"))
            self.assertEqual(tuple(clinical.examinations_for(model)),("general",))
            vals=patient.values_at(model,0)
            for hidden in ("state.body_water","state.exchangeable_solute","state.antidiuresis_proxy","state.cortisol","state.tsh"):
                self.assertNotIn(hidden,vals)
        self.assertNotIn("headache",clinical.topic_ids())
        self.assertIn("headache",clinical.topic_ids(VERSION))
        self.assertNotIn("itch",clinical.topic_ids(VERSION))
        q="Have you had a headache, nausea and diarrhoea?"
        expected=["headache","nausea","fluid_loss"]
        self.assertEqual(clinical.classify_many(q,VERSION),expected)
        fake=ScopedModel({"status":"success","topic_ids":["fluid_loss","headache","nausea"]})
        self.open(0,luna=fake)
        self.act("ask_patient",{"question":q})
        self.assertEqual(self.view().data["dialogue_history"][-1]["fact_refs"],expected)
        self.act("ask_patient",{"question":q,"use_model":True})
        self.assertEqual(self.view().data["dialogue_history"][-1]["fact_refs"],expected)
        self.assertEqual(fake.calls[-1][1]["topics"],clinical.topic_ids(VERSION))
        self.assertEqual(set(fake.calls[-1][1]),{"question","topics"})
        self.act("order_clinical_investigation",{"test_id":"chemistry"},"invalid_command")
        self.act("ask_patient",{"question":"Have you been diagnosed with an adrenal disorder?"})
        self.assertEqual(self.view().data["dialogue_history"][-1]["answer"],"I'm not sure about that.")
        self.open(0,patient.MULTIMODAL_MODEL,luna=fake)
        self.act("ask_patient",{"question":q,"use_model":True},"dialogue_blocked")

    def candidate(self):
        for seed in range(0,1200,3):
            q=population.profile(seed)
            v=population.trajectory(q,300000)
            if (v["urine_sodium"]<30 and q["phenotype"]["dry_mucosa"] and
                v["sodium"]<135 and v["effective_osmolarity"]<275):
                return seed
        self.fail("no fictional marker combination")

    def paired_case(self,delay):
        self.open(self.candidate())
        self.act("clinical_examine",{"exam_id":"general"})
        self.act("order_clinical_investigation",{"test_id":"sodium_osmolality"})
        if delay:
            self.act("wait",{"duration_ms":delay})
        self.act("order_clinical_investigation",{"test_id":"urine_osmolality_sodium"})
        self.act("wait",{"duration_ms":3600000})
        evidence=self.view().data["clinical"]["evidence"]
        serum=next(e for e in evidence if e["label"]==water.SERUM_LABEL)
        urine=next(e for e in evidence if e["label"]==water.URINE_LABEL)
        self.assertEqual(urine["source_ms"]-serum["source_ms"],delay)
        self.assertEqual(serum["acquisition"]["method"],"authored-sodium-osmolality/1")
        self.assertEqual(urine["acquisition"]["method"],"authored-spot-urine-osmolality-sodium/1")
        m={x["name"]:x["value"] for x in serum["body"]["measurements"]}
        self.assertAlmostEqual(m["Calculated osmolarity"],2*m["Sodium"]+m["Glucose"]+m["Urea"],delta=.051)
        self.assertAlmostEqual(m["Calculated effective osmolarity"],2*m["Sodium"]+m["Glucose"],delta=.051)
        self.a=SQLiteAuthority(self.path,player_safe=True)
        self.assertEqual(self.view().data["clinical"]["evidence"],evidence)
        self.act("submit_diagnosis",{"leading_diagnosis":mechanism.SOLUTE_LOSS,
                 "differential":[mechanism.SOLUTE_LOSS],"evidence_ids":[e["id"] for e in evidence]})
        grade=self.view().data["debrief"]
        self.a=SQLiteAuthority(self.path,player_safe=True)
        self.assertEqual(self.view().data["debrief"],grade)
        return grade["dimensions"]

    def test_collection_time_pairing_changes_evidence_not_reference_accuracy(self):
        together=self.paired_case(0)
        self.assertEqual(together["diagnostic_accuracy"]["status"],"correct")
        self.assertEqual(together["evidence_binding"]["status"],"supported")
        separated=self.paired_case(1800000)
        self.assertEqual(separated["diagnostic_accuracy"]["status"],"correct")
        self.assertEqual(separated["evidence_binding"]["status"],"insufficient")


if __name__=="__main__":
    unittest.main()
