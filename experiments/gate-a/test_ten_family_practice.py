"""Ten-family mixed practice with paired measured sodium/water panels."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import clinical_laboratory as lab
import measurement_uncertainty as noise
import patient_state as patient
import water_balance_clinical as water

VERSION="mixed-practice/5"


class TenFamilyPracticeTests(unittest.TestCase):
    def test_seed_selection_is_stable_and_distinct(self):
        counts=Counter()
        for seed in range(1800):
            q=clinical.make_practice_case(seed,VERSION)
            counts[q["clinical_model"]["version"]]+=1
            self.assertEqual(q,clinical.make_practice_case(seed,VERSION))
            if seed<30:
                for old in ("mixed-practice/1","mixed-practice/2","mixed-practice/3","mixed-practice/4"):
                    self.assertNotEqual(q["case_id"],clinical.make_practice_case(seed,old)["case_id"])
        self.assertEqual(set(counts),set(clinical.COMPREHENSIVE_PRACTICE_FAMILIES)|{patient.WATER_BALANCE_MODEL})
        self.assertTrue(all(130<n<240 for n in counts.values()),counts)
        self.assertNotIn(patient.WATER_BALANCE_MODEL,clinical.COMPREHENSIVE_PRACTICE_FAMILIES)

    def test_measured_derivations_and_exact_pairing(self):
        selected=[s for s in range(600) if clinical.make_practice_case(s,VERSION)["clinical_model"]["version"]==patient.WATER_BALANCE_MODEL]
        self.assertGreater(len(selected),20)
        changes=0
        for seed in selected[:40]:
            case=clinical.make_practice_case(seed,VERSION);model=case["clinical_model"]
            snapshot=patient.snapshot(model,"p",case["case_version_id"],300000,2)
            for panel in ("sodium_osmolality","urine_osmolality_sodium"):
                ideal=lab.measure(snapshot["values"],model["sex"],panel=panel,model_version=model["version"])
                key=noise.AcquisitionKey("p",case["case_version_id"],"order-"+panel,300000)
                measured=noise.measure(ideal,panel,model["version"],key)
                self.assertEqual(measured,noise.measure(ideal,panel,model["version"],key))
                if panel=="sodium_osmolality":
                    m={e["name"]:e["value"] for e in measured["measurements"]}
                    self.assertAlmostEqual(m["Calculated osmolarity"],2*m["Sodium"]+m["Glucose"]+m["Urea"],delta=.051)
                    self.assertAlmostEqual(m["Calculated effective osmolarity"],2*m["Sodium"]+m["Glucose"],delta=.051)
                changes+=measured["measurements"]!=ideal["measurements"]
                acquired=lab.capture(snapshot,"order-"+panel,panel,protocol=lab.measurement_protocol(case,panel))
                self.assertEqual(acquired["body"],measured)
        self.assertGreater(changes,20)

    def test_actual_case_release_and_cross_family_choice(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"game.sqlite"
            a=SQLiteAuthority(path,player_safe=True)
            actor=Actor("practice5")
            serial=0
            seed=next(s for s in range(500) if clinical.make_practice_case(s,VERSION)["clinical_model"]["version"]==patient.WATER_BALANCE_MODEL)
            def send(target,revision,kind,payload):
                nonlocal serial
                serial+=1
                r=a.execute(actor,Command("practice5-"+str(serial),target,revision,kind,payload))
                self.assertEqual(r.status,"committed",r)
                return r
            r=send("catalog",None,"generate_clinical_case",{"seed":seed,"practice_version":VERSION})
            send("case:"+r.data["case_id"],None,"start_playthrough",{"playthrough_id":"p"})
            p=a.project(actor,"p")
            self.assertEqual(p.data["clinical"]["presentation"]["model_version"],VERSION)
            self.assertTrue({water.BROAD,"cardiac_associated_renal_impairment","hepatocellular_injury"}<=
                            {x["id"] for x in p.data["clinical"]["diagnosis_catalog"]})
            for panel in ("sodium_osmolality","urine_osmolality_sodium"):
                send("p",a.project(actor,"p").revision,"order_clinical_investigation",{"test_id":panel})
            send("p",a.project(actor,"p").revision,"wait",{"duration_ms":3600000})
            evidence=a.project(actor,"p").data["clinical"]["evidence"]
            self.assertEqual(len(evidence),2)
            self.assertTrue(all(x["acquisition"]["method"].startswith("fictional-lab-variation/1:") for x in evidence))
            a=SQLiteAuthority(path,player_safe=True)
            self.assertEqual(a.project(actor,"p").data["clinical"]["evidence"],evidence)
            send("p",a.project(actor,"p").revision,"submit_diagnosis",{"leading_diagnosis":"cardiac_associated_renal_impairment",
                 "differential":["cardiac_associated_renal_impairment"],"evidence_ids":[e["id"] for e in evidence]})
            after=a.project(actor,"p")
            self.assertEqual(after.data["debrief"]["dimensions"]["diagnostic_accuracy"]["status"],"incorrect")
            self.assertEqual(after.data["clinical"]["presentation"]["model_version"],patient.WATER_BALANCE_MODEL)

    def test_water_balance_choice_is_safe_in_every_older_family(self):
        for family in clinical.COMPREHENSIVE_PRACTICE_FAMILIES:
            with self.subTest(family=family), tempfile.TemporaryDirectory() as temp:
                a=SQLiteAuthority(Path(temp)/"game.sqlite",player_safe=True)
                actor=Actor("practice5-cross")
                seed=next(s for s in range(500) if clinical.make_practice_case(s,VERSION)["clinical_model"]["version"]==family)
                created=a.execute(actor,Command("generate","catalog",None,"generate_clinical_case",{"seed":seed,"practice_version":VERSION}))
                self.assertEqual(created.status,"committed")
                started=a.execute(actor,Command("start","case:"+created.data["case_id"],None,"start_playthrough",{"playthrough_id":"p"}))
                self.assertEqual(started.status,"committed")
                submitted=a.execute(actor,Command("submit","p",0,"submit_diagnosis",{"leading_diagnosis":water.BROAD,
                    "differential":[water.BROAD],"evidence_ids":[]}))
                self.assertEqual(submitted.status,"committed")
                dims=a.project(actor,"p").data["debrief"]["dimensions"]
                self.assertEqual(dims["diagnostic_accuracy"]["status"],"incorrect")
                self.assertEqual(dims["evidence_binding"]["status"],"none_cited")


if __name__=="__main__":
    unittest.main()
