import copy
import math
import unittest
import autoimmune_catalog as catalog
import autoimmune_clinical as clinical
import autoimmune_evidence as evidence
import autoimmune_pathology as immune
import autoimmune_population as population
import clinical_cases as cases
import clinical_laboratory as lab
import patient_state as patient

class AutoimmuneSerologyTests(unittest.TestCase):
    def model(self,seed):
        return cases.make_case(seed,population.VERSION)["clinical_model"]

    def test_catalog_and_all_profiles(self):
        for seed in range(len(immune.ROWS)+len(immune.CONTROLS)):
            with self.subTest(seed=seed):
                model=self.model(seed)
                values=patient.values_at(model,0)
                self.assertEqual(set(model["phenotype"]["results"]),catalog.ALL_KEYS)
                self.assertTrue(all(x in catalog.RESULTS for x in model["phenotype"]["results"].values()))
                panel=lab.measure(values,model["sex"],panel="ai_organ_context",model_version=population.VERSION)
                self.assertTrue(all(math.isfinite(m["value"]) for m in panel["measurements"]))
                self.assertEqual(len(cases.diagnoses(model)),1)
                self.assertTrue(set(cases.diagnoses(model))<=set(clinical.DIAGNOSES))
                self.assertEqual(model, self.model(seed))
        self.assertNotIn("ai_nuclear",cases.investigations_for(cases.make_case(0,patient.WHOLE_BODY_V11_MODEL)["clinical_model"]))

    def test_shared_results_and_specimens(self):
        for ident in ("lupus","coeliac_iga_low","nmdar","islet","thyroid_low"):
            seed=next(i for i,row in enumerate(immune.ROWS) if row[0]==ident)
            model=self.model(seed)
            values=patient.values_at(model,0)
            for name,(label,keys) in catalog.PANELS.items():
                group=lab.measure(values,model["sex"],panel="ai_"+name,model_version=population.VERSION)
                grouped={q["code"]:q["value"] for q in group["qualitative"]}
                for key in keys:
                    single=lab.measure(values,model["sex"],panel="ai_single_"+key,model_version=population.VERSION)
                    self.assertEqual(grouped[key],single["qualitative"][0]["value"])
            if ident=="nmdar":
                self.assertEqual(values["state.ai_csf_nmdar"]["value"],"positive")
                self.assertIn(values["state.ai_nmdar"]["value"],catalog.RESULTS)
            if ident=="coeliac_iga_low":
                self.assertLess(values["state.ai_total_iga"]["value"],.1)
                self.assertEqual(values["state.ai_ttg_a"]["value"],"negative")
                self.assertEqual(values["state.ai_ttg_g"]["value"],"positive")
            later=patient.values_at(model,1800000)
            self.assertEqual(values["state.ai_ana"]["value"],later["state.ai_ana"]["value"])

    def test_evidence_requires_organ_and_correct_specimen(self):
        model=self.model(0)
        values=patient.values_at(model,0)
        body=lab.measure(values,model["sex"],panel="ai_nuclear",model_version=population.VERSION)
        item={"kind":"investigation","label":clinical.PANELS["ai_nuclear"]["label"],"source_ms":0,"body":body}
        roles=evidence.evidence_roles([item])
        self.assertIn("ab:dsdna",roles)
        self.assertNotIn("sign:lupus",roles)
        exam,_=clinical.examine(values,"immune_focused_exam")
        roles=evidence.evidence_roles([item,{"kind":"examination","label":"Focused immune examination","body":exam}])
        self.assertIn("sign:lupus",roles)
        wrong=copy.deepcopy(item)
        wrong["label"]="Neural antibodies, CSF"
        self.assertNotIn("ab:dsdna",evidence.evidence_roles([wrong]))
        wrong=copy.deepcopy(item)
        wrong["body"]["qualitative"][1]["value"]="equivocal"
        self.assertNotIn("ab:dsdna",evidence.evidence_roles([wrong]))
        bad=copy.deepcopy(values)
        bad["state.ai_dsdna"]["owner"]="other"
        with self.assertRaises(ValueError):
            lab.measure(bad,model["sex"],panel="ai_nuclear",model_version=population.VERSION)

    def test_seronegative_and_incidental(self):
        count=len(immune.ROWS)+len(immune.CONTROLS)
        negative=self.model(count*7)
        self.assertEqual(cases.diagnoses(negative),[immune.UNRESOLVED])
        self.assertTrue(all(x=="negative" for x in negative["phenotype"]["results"].values()))
        incidental=self.model(count-1)
        self.assertEqual(incidental["phenotype"]["results"]["ana"],"positive")
        self.assertEqual(cases.diagnoses(incidental),[immune.UNRESOLVED])
        changed=copy.deepcopy(self.model(0))
        changed["phenotype"]["results"]["dsdna"]="negative"
        with self.assertRaises(ValueError):patient.values_at(changed,0)

if __name__=="__main__":unittest.main()
