"""Targeted mixed practice reuses pinned authored fictional families; no medical claims."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest
import clinical_cases as clinical
import clinical_generation as generation
import clinical_laboratory as lab
import patient_state as patient
from authority import SQLiteAuthority
from port import Actor,Command
from test_shared_practice_menu import pre_order_signature,representative_seeds

VERSION="mixed-practice/10"
FAMILIES=(patient.METABOLIC_MODEL,patient.MULTISYSTEM_MODEL,patient.ACID_BASE_MODEL,
          patient.WATER_BALANCE_MODEL,patient.ADRENAL_MODEL,patient.THYROID_MODEL,patient.NUTRITION_MODEL)

class OverlapPracticeTests(unittest.TestCase):
 def test_exact_family_domain_and_route(self):
  self.assertIn(VERSION,clinical.PRACTICE_VERSIONS)
  self.assertEqual(clinical.practice_families(VERSION),FAMILIES)
  self.assertEqual(generation.ROUTES["new-practice-overlap"].payload(42),{"seed":42,"practice_version":VERSION})
  self.assertIn(VERSION,lab.VARIATION_PRACTICE_VERSIONS)
  self.assertIn(VERSION,clinical.DEFERRAL_PRACTICE_VERSIONS)
  counts=Counter(clinical.make_practice_case(s,VERSION)["clinical_model"]["version"] for s in range(1400))
  self.assertEqual(set(counts),set(FAMILIES));self.assertTrue(all(150<n<250 for n in counts.values()),counts)
  for seed in range(20):
   case=clinical.make_practice_case(seed,VERSION);self.assertEqual(case,clinical.make_practice_case(seed,VERSION))
   self.assertEqual(case["clinical_model"],clinical.make_case(seed,case["clinical_model"]["version"])["clinical_model"])
   self.assertNotEqual(case["case_id"],clinical.make_practice_case(seed,"mixed-practice/9")["case_id"])
 def test_shared_pre_order_menu_and_hidden_family_across_all_seven_families(self):
  signatures=set()
  with tempfile.TemporaryDirectory() as temp:
   for seed in representative_seeds(VERSION,1000):
    a=SQLiteAuthority(Path(temp)/f"seed-{seed}.sqlite3",player_safe=True);actor=Actor("fictional-learner");serial=0
    def send(target,revision,kind,payload,expected="committed"):
     nonlocal serial
     serial+=1;r=a.execute(actor,Command(str(serial),target,revision,kind,payload));self.assertEqual(r.status,expected,r);return r
    g=send("catalog",None,"generate_clinical_case",{"seed":seed,"practice_version":VERSION});play="play"
    send("case:"+g.data["case_id"],None,"start_playthrough",{"playthrough_id":play})
    before=a.project(actor,play);c=before.data["clinical"];signatures.add(pre_order_signature(c))
    self.assertEqual(c["presentation"]["model_version"],VERSION);self.assertEqual(len(c["investigations"]),25);self.assertEqual(len(c["exams"]),6)
    self.assertIn(clinical.DEFER,{item["id"] for item in c["diagnosis_catalog"]})
    case=clinical.make_practice_case(seed,VERSION);model=case["clinical_model"]
    unsupported=next(x["id"] for x in c["investigations"] if x["id"] not in clinical.investigations_for(model))
    send(play,before.revision,"order_clinical_investigation",{"test_id":unsupported},"not_modeled")
    self.assertEqual(a.project(actor,play),before)
    supported=next(p for p in clinical.investigations_for(model) if lab.managed(p,model["version"]))
    send(play,before.revision,"order_clinical_investigation",{"test_id":supported})
    after=a.project(actor,play);send(play,after.revision,"wait",{"duration_ms":7200000})
    after=a.project(actor,play);self.assertEqual(len(after.data["clinical"]["evidence"]),1)
    self.assertTrue(after.data["clinical"]["evidence"][0]["acquisition"]["method"].startswith("fictional-lab-variation/1:"))
    a=SQLiteAuthority(Path(temp)/f"seed-{seed}.sqlite3",player_safe=True);self.assertEqual(a.project(actor,play),after)
    send(play,after.revision,"submit_diagnosis",{"leading_diagnosis":clinical.DEFER,"differential":[clinical.DEFER],"evidence_ids":[]})
    self.assertNotEqual(a.project(actor,play).data["debrief"]["dimensions"]["diagnostic_accuracy"]["status"],"appropriate_uncertainty")
  self.assertEqual(len(signatures),1)

if __name__=="__main__":unittest.main()
