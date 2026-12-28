import copy
import math
import unittest
import csf_cases as cases
import csf_clinical as clinical
import csf_evidence as evidence
import csf_physiology as physiology
import csf_population as population
import clinical_cases as game
import clinical_laboratory as lab
import patient_state as patient

class CSFAssessmentTests(unittest.TestCase):
    def model(self,seed):
        return game.make_case(seed,population.VERSION)["clinical_model"]

    def test_patterns_and_units(self):
        for seed in range(len(cases.ROWS)*6):
            with self.subTest(seed=seed):
                model=self.model(seed)
                v=patient.values_at(model,0)
                val=lambda key:v["state.csf_"+key]["value"]
                self.assertEqual(val("wbc"),val("neut")+val("lymph")+val("mono"))
                self.assertAlmostEqual(val("glucose_ratio"),val("glucose")/val("serum_glucose"))
                self.assertAlmostEqual(val("albumin_quotient"),val("albumin")/val("serum_albumin"))
                self.assertAlmostEqual(val("igg_index"),(val("igg")/val("albumin"))/(val("serum_igg")/val("serum_albumin")))
                self.assertAlmostEqual(val("kappa_index"),(val("kappa")/val("serum_kappa"))/(val("albumin_quotient")/1000))
                items=[]
                for panel in ("csf_cells","csf_chemistry","csf_intrathecal","csf_pressure",
                              "csf_neural","csf_serum_neural","csf_cytology_panel"):
                    body=lab.measure(v,model["sex"],panel=panel,model_version=population.VERSION)
                    items.append({"kind":"investigation","source_ms":0,"label":clinical.PANELS[panel]["label"],"body":body})
                exam,_=clinical.examine(v,"csf_neuro_exam")
                items.append({"kind":"examination","label":"Focused neurological examination","body":exam})
                roles=evidence.roles(items)
                truth=game.diagnoses(model)[0]
                self.assertTrue(all(roles&required for _,required in clinical.PATHWAYS[truth]),(truth,roles))

    def test_specimen_and_timing(self):
        model=self.model(12)
        values=patient.values_at(model,0)
        grouped=lab.measure(values,model["sex"],panel="csf_neural",model_version=population.VERSION)
        single=lab.measure(values,model["sex"],panel="csf_single_nmdar",model_version=population.VERSION)
        self.assertEqual(grouped["qualitative"][0]["value"],single["qualitative"][0]["value"])
        self.assertEqual(single["qualitative"][0]["value"],"positive")
        item={"kind":"investigation","source_ms":0,"label":"CSF neural antibodies","body":grouped}
        self.assertIn("qual:nmdar:positive",evidence.roles([item]))
        wrong=copy.deepcopy(item);wrong["label"]="Serum neural antibodies"
        self.assertNotIn("qual:nmdar:positive",evidence.roles([wrong]))
        later=patient.values_at(model,86400000)
        self.assertNotEqual(values["state.csf_albumin"]["value"],later["state.csf_albumin"]["value"])
        old=game.make_case(0,patient.extensions.AUTOIMMUNE.version)["clinical_model"]
        self.assertNotIn("csf_cells",game.investigations_for(old))
        bad=copy.deepcopy(values);bad["state.csf_wbc"]["unit"]="cells/L"
        with self.assertRaises(ValueError):lab.measure(bad,model["sex"],panel="csf_cells",model_version=population.VERSION)

    def test_invalid_and_blood_patterns(self):
        serum={"glucose":5,"albumin":40,"igg":10}
        for m,d in (({"barrier":True},{"barrier":1}),({"unknown":1},{"unknown":1}),({"barrier":.5},{"barrier":math.inf})):
            with self.assertRaises(ValueError):physiology.evaluate(m,d,serum)
        bleed=self.model(18);tap=self.model(19)
        bv=patient.values_at(bleed,0);tv=patient.values_at(tap,0)
        self.assertEqual(bv["state.csf_xanthochromia"]["value"],"present")
        self.assertEqual(tv["state.csf_xanthochromia"]["value"],"negative")
        self.assertGreater(tv["state.csf_rbc_first"]["value"],2*tv["state.csf_rbc_final"]["value"])
        self.assertEqual(bv["state.csf_rbc_first"]["value"],bv["state.csf_rbc_final"]["value"])

if __name__=="__main__":unittest.main()
