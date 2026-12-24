"""Old clinical case capabilities are immutable allowlists."""
import unittest
from unittest.mock import patch

import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient
from contracts.platform_v1 import canonical_sha256


EXAMS=("general","respiratory","cardiovascular","pallor","abdomen")

BASE=("cbc","ferritin","chest_xray","crp","ecg")
CHEM=("cbc","chemistry","abg","ferritin","chest_xray","crp","ecg")
URINE=CHEM+("urinalysis",)
IRON=("cbc","chemistry","abg","ferritin","iron_studies","soluble_transferrin_receptor",
      "chest_xray","crp","ecg","urinalysis")
ABG={"cbc","chemistry","abg"}
EXPECTED={
    patient.MODEL:(BASE,{"cbc"},False,False),
    patient.LAB_MODEL:(CHEM,ABG,True,False),
    patient.MULTIMODAL_MODEL:(URINE,ABG|{"urinalysis"},True,True),
    patient.COMPOSED_MODEL:(IRON,ABG|{"ferritin","iron_studies","soluble_transferrin_receptor","crp","urinalysis"},True,True),
    patient.VARIED_MODEL:(IRON,ABG|{"ferritin","iron_studies","soluble_transferrin_receptor","crp","urinalysis"},True,True),
    patient.METABOLIC_MODEL:(URINE,ABG|{"urinalysis"},True,True),
    patient.MULTISYSTEM_MODEL:(IRON,ABG|{"ferritin","iron_studies","soluble_transferrin_receptor","crp","urinalysis"},True,True),
    patient.RESPIRATORY_MODEL:(("cbc","chemistry","abg","chest_xray","crp","ecg","urinalysis"),ABG|{"crp","urinalysis"},True,True),
    patient.ACID_BASE_MODEL:(("cbc","chemistry","abg","chest_xray","crp","ecg","beta_hydroxybutyrate","lactate"),
                             ABG|{"beta_hydroxybutyrate","lactate"},True,True),
}


GOLDEN = {
    "adult-acid-base-v9":"290b7ba0788d428da9e0ae8716622aad278506e085518bc17949fdcd58806fe9",
    "adult-acute-v3":"945a61b98d410c54e73543c0cda39227b7dd1f92153b715e5816b09f6b03635a",
    "adult-dyspnoea-v1":"bbcc012f1d6b81cd3b5b2b7567d6f292083978414ad1471f93fc7e3b8f65f8ab",
    "adult-dyspnoea-v2":"973f7fbc24656f0f9094f30d33cb4d477569bb23aaf7272f7369c2053a532b07",
    "adult-metabolic-v6":"570155773de81cae62ff2b57cda042c6e1e5d088dbf5fecd069339c032ad63ab",
    "adult-multisystem-v7":"b8e0a7b5afe11432f705deac1444b36cab00323e3368412e949dc882740c5afe",
    "adult-pathology-v4":"5ddbe726a06e666c119a24231577443da56051f9bc8939b78acb40655b6b2d76",
    "adult-pathology-v5":"1823b90725277268883de585e8145f679ef983b0811402c004744a5850a0a01f",
    "adult-respiratory-v8":"b4dc1476302a8cde2f658cf42072df7a5625ba8eb8e2d486370da5ed4ea198c0",
    "adult-renal-v10":"3187a3cc6e55785fefda7918579bc3ede8db60b4b6c43263ff7fabfda9a3689a",
    "adult-cardiac-v11":"ac2fb02c57e113f7e3abc4827fe7472e60811426092f5c1c203594573e6b8b79",
    "adult-hepatic-v12":"a2f427ed0b131da457bb02eb9035ad82a9a5bd30b26a2813c3aa2fe18e6b5b73",
    "adult-cardiorenal-v13":"5ba36d17dd9f07055f43c6bf19ed33028d741c2d65eaba81abb78c5fd0fcae74",
    "adult-water-balance-v14":"606c39685b1cb33cd8a023bc4011148a4ce2e40e292166f7e5cdef50078c17ee",
    "adult-adrenal-v15":"50c25d39228ad721ec659cfe369a07a644ca86b1addc76f81ad2092b70e9972a",
    "adult-thyroid-v16":"c773994d0f1988c04b7f5be3d0f789ec90083d35e9e5d661f4edeffa412485c6",
    "adult-nutrition-v17":"df308cba9c766e788c135a5c10ad47d2a3accec1614d4d18b4060f3dfe53f269",
    "mixed-practice/1":"89e98ff18764295429d18baae61ec7f468180a2604e5edf1c2e78850236ac30f",
    "mixed-practice/2":"06cc009e06c39078b3aff07ab9dc922252bc2783a3b4b94df72ceb9601eed16a",
    "mixed-practice/3":"c290accf3e079c6fbdecaf353aad3d31bac14ef4afa5d4a416c0b2c69ab8a8aa",
    "mixed-practice/4":"8257bc928de7904bbf58a26f24305778ccc0ef27b66a4b3b71cb3eceae3a03f2",
    "mixed-practice/5":"a248c237a01cf16c5bef4bedcda40ac4618877615bb350358cb0a5935ba85d39",
    "mixed-practice/6":"e1bdeae15687dd49666bb6b6879bcd697f9a62bf1e3294b3664830c420317ba3",
    "mixed-practice/7":"d4c5e52e5256e64643ee4ee9fc5f60c84435aefeab650dccc35f22262447056c",
    "mixed-practice/8":"089cd167d695e64b8f51a3af55fa348acc0f7a973cf035e1186b4b72b775c635",
    "mixed-practice/9":"e7c77e9fa3bcfb58964168b7f356e807eba6139531094202e17fbdc2f97b7c3f",
    "mixed-practice/10":"977291c343a9a86eaab701b4b25d88cfd6d599eb11ab2c73ac7b62f5f39545bb",
}
PRACTICE_SEEDS=(11,0,1,4,5)
EXPANDED_SEEDS=(29,1,5,6,2,0)
COMPREHENSIVE_SEEDS=(17,5,1,7,4,9,2,3,0)
TEN_FAMILY_SEEDS=(10,2,13,22,24,1,7,15,6,0)
ELEVEN_FAMILY_SEEDS=(0,1,15,8,9,7,11,18,2,4,3)
THIRTEEN_FAMILY_SEEDS=(2,13,3,28,0,16,20,21,8,5,9,10,14)
OVERLAP_SEEDS=(13,1,5,2,3,6,0)


def fingerprint(cases):
    records=[]
    for case in cases:
        model=case["clinical_model"]
        items=[]
        for time in (0,7200000,21600000):
            snap=patient.snapshot(model,"golden-play",case["case_version_id"],time,42)
            labs=[lab.capture(snap,"golden-order-"+panel,panel,protocol=lab.measurement_protocol(case,panel))
                  for panel in clinical.investigations_for(model) if lab.managed(panel,model["version"])]
            items.append({"snapshot":snap,"captures":labs})
        records.append({"case":case,"available":list(clinical.investigations_for(model)),"snapshots":items})
    return canonical_sha256(records)


class CaseCapabilitiesTest(unittest.TestCase):
    def test_pinned_case_snapshot_and_acquisition_fingerprints(self):
        for version,expected in GOLDEN.items():
            with self.subTest(version=version):
                seeds=OVERLAP_SEEDS if version=="mixed-practice/10" else THIRTEEN_FAMILY_SEEDS if version=="mixed-practice/9" else ELEVEN_FAMILY_SEEDS if version=="mixed-practice/8" else TEN_FAMILY_SEEDS if version in ("mixed-practice/5","mixed-practice/6","mixed-practice/7") else COMPREHENSIVE_SEEDS if version=="mixed-practice/4" else EXPANDED_SEEDS if version=="mixed-practice/3" else PRACTICE_SEEDS
                cases=([clinical.make_practice_case(seed,version) for seed in seeds]
                       if version.startswith('mixed-practice/') else
                       [clinical.make_case(seed,version) for seed in (range(6) if version==patient.CARDIORENAL_MODEL else range(5) if version==patient.ADRENAL_MODEL else range(7) if version==patient.THYROID_MODEL else range(9) if version==patient.NUTRITION_MODEL else (0,1,2))])
                self.assertEqual(fingerprint(cases),expected)

    def test_old_labels_order_delays_and_diagnosis_catalogs_are_pinned(self):
        records=[]
        for version in sorted(EXPECTED):
            model=clinical.make_case(0,version)["clinical_model"]
            records.append({"v":version,
                "investigations":[[k,v] for k,v in clinical.investigations_for(model).items()],
                "examinations":[[k,v] for k,v in clinical.examinations_for(model).items()],
                "diagnoses":[[k,v] for k,v in clinical.diagnosis_catalog_for(model).items()],
                "practice_diagnoses":[[k,v] for k,v in clinical.diagnosis_catalog_for(model,True).items()]})
        self.assertEqual(canonical_sha256(records),
                         "ac32f7b4ac057fcdb816204891e91228519b0e72542179ee11862a23cd01fbb5")

    def test_focused_renal_case_metadata_and_written_reports_are_pinned(self):
        v="adult-renal-v10"
        model=clinical.make_case(0,v)["clinical_model"]
        metadata={"v":v,"investigations":[[k,val] for k,val in clinical.investigations_for(model).items()],
              "examinations":[[k,val] for k,val in clinical.examinations_for(model).items()],
              "diagnoses":[[k,val] for k,val in clinical.diagnosis_catalog_for(model).items()]}
        self.assertEqual(canonical_sha256(metadata),"f15e69cc55673426994e4a6bcad9cfd7e4dcdd98aff49e6a09d4888813672393")
        rows=[]
        for seed in range(3):
            case=clinical.make_case(seed,v); model=case["clinical_model"]
            for time in (300000,7200000,21600000):
                snap=patient.snapshot(model,"golden-play",case["case_version_id"],time,42)
                for panel in ("prior_creatinine","urine_sediment"):
                    body,supports=clinical.report(model,time,panel,snap)
                    rows.append({"seed":seed,"time":time,"panel":panel,"body":body,"supports":supports})
        self.assertEqual(canonical_sha256(rows),"1f70068370cd8ff89da9c5b941e3b654eab7a4c0fbd09119ff1adb48a9ccc869")

    def test_focused_cardiac_metadata_and_written_reports_are_pinned(self):
        v=patient.CARDIAC_MODEL
        model=clinical.make_case(0,v)["clinical_model"]
        metadata={"v":v,"investigations":[[k,val] for k,val in clinical.investigations_for(model).items()],
              "examinations":[[k,val] for k,val in clinical.examinations_for(model).items()],
              "diagnoses":[[k,val] for k,val in clinical.diagnosis_catalog_for(model).items()]}
        self.assertEqual(canonical_sha256(metadata),"2abf8df21b2f7ed51c5b7d2efcb988a6725c7d1dda6ff903a4135fda927c29cc")
        rows=[]
        for seed in range(3):
            case=clinical.make_case(seed,v); model=case["clinical_model"]
            for time in (300000,7200000,21600000):
                snap=patient.snapshot(model,"golden-play",case["case_version_id"],time,42)
                for panel in ("echo_measurements","chest_xray"):
                    body,supports=clinical.report(model,time,panel,snap)
                    rows.append({"seed":seed,"time":time,"panel":panel,"body":body,"supports":supports})
        self.assertEqual(canonical_sha256(rows),"2ef6dd4d41223fa55f80a25ed1b78c5fe09e7e0beea7b04fb45fd77a212f1284")

    def test_focused_hepatic_metadata_is_pinned(self):
        v=patient.HEPATIC_MODEL
        model=clinical.make_case(0,v)["clinical_model"]
        metadata={"v":v,"investigations":[[k,val] for k,val in clinical.investigations_for(model).items()],
              "examinations":[[k,val] for k,val in clinical.examinations_for(model).items()],
              "diagnoses":[[k,val] for k,val in clinical.diagnosis_catalog_for(model).items()]}
        self.assertEqual(canonical_sha256(metadata),"ece5bed425fe28a5b8c63d2c74e66bb53442bbeaf182e193c712950415eb5dd5")

    def test_focused_cardiorenal_metadata_and_written_reports_are_pinned(self):
        v=patient.CARDIORENAL_MODEL
        model=clinical.make_case(0,v)["clinical_model"]
        metadata={"v":v,"investigations":[[k,val] for k,val in clinical.investigations_for(model).items()],
              "examinations":[[k,val] for k,val in clinical.examinations_for(model).items()],
              "diagnoses":[[k,val] for k,val in clinical.diagnosis_catalog_for(model).items()]}
        self.assertEqual(canonical_sha256(metadata),"412ba099baf0ae8953099f874bfa66c308d96364bf36acf80cd9d872c55ab1e9")
        rows=[]
        for seed in range(6):
            case=clinical.make_case(seed,v); model=case["clinical_model"]
            for time in (300000,7200000,21600000):
                snap=patient.snapshot(model,"golden-play",case["case_version_id"],time,42)
                for panel in ("echo_measurements","chest_xray","prior_creatinine","urine_sediment"):
                    body,supports=clinical.report(model,time,panel,snap)
                    rows.append({"seed":seed,"time":time,"panel":panel,"body":body,"supports":supports})
        self.assertEqual(canonical_sha256(rows),"91550fddcf334aa04b507ad365db67708a95c9b2a5c0e58eaa962cbc15e90b9b")

    def test_focused_water_balance_metadata_is_pinned(self):
        v=patient.WATER_BALANCE_MODEL
        model=clinical.make_case(0,v)["clinical_model"]
        metadata={"v":v,"investigations":[[k,val] for k,val in clinical.investigations_for(model).items()],
              "examinations":[[k,val] for k,val in clinical.examinations_for(model).items()],
              "diagnoses":[[k,val] for k,val in clinical.diagnosis_catalog_for(model).items()]}
        self.assertEqual(canonical_sha256(metadata),"0f99705836ed5829f025e7c80ea3e6731ca3c44e512bdcbe0bc8eed42d866c46")

    def test_new_global_investigation_cannot_leak_into_old_saved_cases(self):
        with patch.dict(clinical.INVESTIGATIONS,{"future-unmodeled-test":{"label":"Future laboratory","delay_ms":900000}}):
            for version,(available,managed,shared,ecg) in EXPECTED.items():
                with self.subTest(version=version):
                    model=clinical.make_case(0,version)["clinical_model"]
                    self.assertEqual(tuple(clinical.investigations_for(model)),available)
                    self.assertFalse(lab.managed("future-unmodeled-test",version))
                    with self.assertRaises(ValueError):
                        clinical.report(model,0,"future-unmodeled-test")

    def test_nine_legacy_case_contracts_are_explicit_and_exact(self):
        self.assertTrue(set(EXPECTED).issubset(patient.SUPPORTED_MODELS))
        for version,(available,managed,shared,ecg) in EXPECTED.items():
            cap=patient.CASE_CAPABILITIES[version]
            self.assertEqual(cap.investigations,available)
            self.assertEqual(cap.examinations,EXAMS)
            self.assertEqual(tuple(clinical.examinations_for(clinical.make_case(0,version)["clinical_model"])),EXAMS)
            self.assertEqual(cap.managed_panels,frozenset(managed))
            self.assertEqual(cap.requires_shared_patient,shared)
            self.assertEqual(cap.waveform_ecg,ecg)
            self.assertEqual(cap.modality_gaps,ecg)
            for panel in clinical.INVESTIGATIONS:
                self.assertEqual(lab.managed(panel,version),panel in managed)
            self.assertEqual(version in patient.SIGNAL_MODELS,ecg)
            self.assertTrue(managed.issubset(available))
        with self.assertRaises(TypeError):
            patient.CASE_CAPABILITIES["future"]=patient.CASE_CAPABILITIES[patient.MODEL]

    def test_new_global_examination_cannot_leak_into_existing_case(self):
        model=clinical.make_case(0,patient.VARIED_MODEL)["clinical_model"]
        with patch.dict(clinical.EXAMS,{"future-unmodeled-exam":"Future exam"}):
            self.assertEqual(tuple(clinical.examinations_for(model)),EXAMS)
            with self.assertRaises(ValueError):
                clinical.exam(model,0,"future-unmodeled-exam")

    def test_unknown_case_cannot_silently_expose_legacy_investigations(self):
        self.assertFalse(lab.managed("cbc","future"))
        with self.assertRaises(ValueError):
            clinical.investigations_for({"version":"future"})


if __name__=="__main__":
    unittest.main()
