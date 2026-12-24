"""Replay-safe mixed clinical practice across the verified case families."""
from collections import Counter
import json
import tempfile
from pathlib import Path
import unittest

import clinical_cases as clinical
import patient_state as patient
from authority import SQLiteAuthority
from port import Actor, Command

PRACTICE = "mixed-practice/1"


class MixedPracticeTests(unittest.TestCase):
    def make(self,seed):
        return clinical.make_practice_case(seed)

    def test_domain_separated_family_selection_and_identity(self):
        counts=Counter()
        patterns={}
        for seed in range(500):
            case=self.make(seed)
            m=case["clinical_model"]
            counts[m["version"]]+=1
            patterns.setdefault(m["version"],set()).add(seed%3)
            self.assertEqual(case,self.make(seed))
            focused=clinical.make_case(seed,m["version"])
            self.assertEqual(focused["clinical_model"],m)
            self.assertNotEqual(case["case_id"],focused["case_id"])
            self.assertEqual(case["practice_version"],PRACTICE)
            self.assertTrue(case["case_version_id"].endswith(":"+PRACTICE))
            self.assertEqual(clinical.public_case(case)["label"],"Mixed clinical practice")
        self.assertEqual(set(counts),{patient.VARIED_MODEL,patient.METABOLIC_MODEL,
            patient.MULTISYSTEM_MODEL,patient.RESPIRATORY_MODEL,patient.ACID_BASE_MODEL})
        self.assertTrue(all(n>65 for n in counts.values()),counts)
        self.assertTrue(all(values=={0,1,2} for values in patterns.values()))
        with self.assertRaises(ValueError):
            self.make(True)

    def encounter(self,seed,check):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"game.sqlite3"
            authority=SQLiteAuthority(path,player_safe=True)
            actor=Actor("practice-learner")
            serial=0
            def command(target,revision,kind,payload,expected="committed"):
                nonlocal serial
                serial+=1
                receipt=authority.execute(actor,Command(f"practice-{serial}",target,revision,kind,payload))
                self.assertEqual(receipt.status,expected,receipt)
                return receipt
            gen=command("catalog",None,"generate_clinical_case",{"seed":seed,"practice_version":PRACTICE})
            self.assertEqual(gen.data["case_id"],self.make(seed)["case_id"])
            command("case:"+gen.data["case_id"],None,"start_playthrough",{"playthrough_id":"practice"})
            def view():
                return authority.project(actor,"practice")
            def act(kind,payload,expected="committed"):
                return command("practice",view().revision,kind,payload,expected)
            def restore():
                nonlocal authority
                authority=SQLiteAuthority(path,player_safe=True)
                return view()
            catalog=authority.project(actor,"catalog").data
            self.assertTrue(any(c["id"]==gen.data["case_id"] and c["label"]=="Mixed clinical practice"
                                for c in catalog["clinical_cases"]))
            check(view,act,restore)

    def test_practice_union_catalog_and_outside_family_choices(self):
        for version in (patient.VARIED_MODEL,patient.METABOLIC_MODEL,patient.MULTISYSTEM_MODEL,patient.RESPIRATORY_MODEL):
            seed=next(s for s in range(100) if self.make(s)["clinical_model"]["version"]==version)
            with self.subTest(version=version):
                def check(view,act,restore):
                    prior=view().data
                    self.assertEqual(prior["clinical"]["presentation"]["model_version"],PRACTICE)
                    self.assertEqual(prior["clinical"]["presentation"]["practice_version"],PRACTICE)
                    self.assertNotIn("clinical_model",prior["clinical"])
                    self.assertNotIn("seed",prior["clinical"]["presentation"])
                    self.assertNotIn(version,json.dumps(prior))
                    labels={x["id"] for x in prior["clinical"]["diagnosis_catalog"]}
                    self.assertIn("ketotic_acidosis",labels)
                    self.assertIn("pneumonia",labels)
                    self.assertEqual(restore().data,prior)
                    act("submit_diagnosis",{"leading_diagnosis":"ketotic_acidosis","differential":["ketotic_acidosis"],"evidence_ids":[]})
                    after=view().data
                    self.assertEqual(after["debrief"]["dimensions"]["diagnostic_accuracy"]["status"],"incorrect")
                    self.assertNotIn("ketotic_acidosis",after["debrief"]["dimensions"]["evidence_binding"]["supported_diagnoses"])
                    self.assertEqual(after["clinical"]["presentation"]["model_version"],version)
                    self.assertEqual(restore().data,after)
                self.encounter(seed,check)

    def test_replay_conflicts_and_old_case_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            authority=SQLiteAuthority(Path(temp)/"game.sqlite3",player_safe=True)
            actor=Actor("practice-learner")
            req=Command("practice-generate","catalog",None,"generate_clinical_case",{"seed":13,"practice_version":PRACTICE})
            first=authority.execute(actor,req)
            self.assertEqual(first.status,"committed")
            replay=authority.execute(actor,req)
            self.assertTrue(replay.replayed)
            self.assertEqual(first.data,replay.data)
            self.assertEqual(authority.execute(actor,Command("bad-practice","catalog",None,"generate_clinical_case",
                {"seed":13,"practice_version":PRACTICE,"model_version":patient.VARIED_MODEL})).status,"invalid_command")
            self.assertEqual(authority.execute(actor,Command("bad-marker","catalog",None,"generate_clinical_case",
                {"seed":13,"practice_version":"unknown"})).status,"invalid_command")
            focused=authority.execute(actor,Command("focused","catalog",None,"generate_clinical_case",
                                                   {"seed":13,"model_version":patient.VARIED_MODEL}))
            self.assertEqual(focused.status,"committed")
            self.assertNotEqual(first.data["case_id"],focused.data["case_id"])
