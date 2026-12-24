"""New measured-practice contract; old cases and latent state are unchanged."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor, Command
import clinical_cases as clinical
import clinical_laboratory as lab
import measurement_uncertainty as noise
import patient_state as patient

OLD = "mixed-practice/1"
NEW = "mixed-practice/2"


class MeasuredPracticeTest(unittest.TestCase):
    def open(self, seed, version=NEW, play="measured-practice"):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/"game.sqlite3"
        self.authority = SQLiteAuthority(self.path, player_safe=True)
        self.actor = Actor("measured-learner")
        self.play = play
        self.serial = 0
        self.case = clinical.make_practice_case(seed, version)
        generated = self.command("catalog",None,"generate_clinical_case",{"seed":seed,"practice_version":version})
        self.assertEqual(generated.data["case_id"],self.case["case_id"])
        self.command("case:"+self.case["case_id"],None,"start_playthrough",{"playthrough_id":play})

    def command(self,target,revision,kind,payload,expected="committed"):
        self.serial+=1
        receipt=self.authority.execute(self.actor,Command(f"measure-{self.serial}",target,revision,kind,payload))
        self.assertEqual(receipt.status,expected,receipt)
        return receipt

    def view(self):
        return self.authority.project(self.actor,self.play)

    def act(self,kind,payload,expected="committed"):
        return self.command(self.play,self.view().revision,kind,payload,expected)

    def private(self):
        with closing(self.authority._connect()) as con:
            return deepcopy(self.authority._load_state(con)["plays"][self.play])

    def restore(self):
        self.authority=SQLiteAuthority(self.path,player_safe=True)
        return self.view()

    def find_seed(self,model):
        return next(seed for seed in range(300) if clinical.make_practice_case(seed)["clinical_model"]["version"]==model)

    def test_explicit_new_case_contract_does_not_change_old_truth(self):
        for seed in range(100):
            old=clinical.make_practice_case(seed)
            new=clinical.make_practice_case(seed,NEW)
            self.assertEqual(old,clinical.make_practice_case(seed,OLD))
            self.assertEqual(new["clinical_model"],old["clinical_model"])
            self.assertNotEqual(new["case_id"],old["case_id"])
            self.assertEqual(new["practice_version"],NEW)
            self.assertTrue(new["case_version_id"].endswith(":"+NEW))
            self.assertEqual(clinical.public_case(new)["label"],"Mixed clinical practice (measurement variation)")
        with self.assertRaises(ValueError):
            clinical.make_practice_case(1,"unknown")

    def test_measured_cbc_releases_reconstructs_and_repeats_in_all_families(self):
        for version in sorted(clinical.PRACTICE_FAMILIES):
            with self.subTest(version=version):
                self.open(self.find_seed(version))
                self.assertEqual(self.view().data["clinical"]["presentation"]["practice_version"],NEW)
                first=self.act("order_clinical_investigation",{"test_id":"cbc"}).data["order_id"]
                self.act("wait",{"duration_ms":300000})
                self.assertEqual(self.view().data["clinical"]["evidence"],[])
                captured=self.private()["clinical"]["orders"][first]["capture"]
                self.assertEqual(captured["acquisition"]["measurement_protocol"],noise.PROTOCOL)
                self.assertEqual(captured["acquisition"]["method"],noise.PROTOCOL+":cbc")
                raw=clinical.report(self.case["clinical_model"],300000,"cbc")[0]
                self.assertNotEqual(captured["body"]["measurements"],raw["measurements"])
                self.assertEqual(self.restore().data["clinical"]["evidence"],[])
                self.assertEqual(self.private()["clinical"]["orders"][first]["capture"],captured)
                self.act("wait",{"duration_ms":600000})
                evidence=self.view().data["clinical"]["evidence"][0]
                self.assertEqual(evidence["body"],captured["body"])
                self.assertNotIn("measurement_protocol",evidence["acquisition"])
                self.assertEqual(lab.validate_capture(self.private(),first,self.private()["clinical"]["orders"][first]),evidence["acquisition"])
                second=self.act("order_clinical_investigation",{"test_id":"cbc"}).data["order_id"]
                self.act("wait",{"duration_ms":900000})
                after=self.view().data["clinical"]["evidence"]
                self.assertNotEqual(after[-1]["body"]["measurements"],evidence["body"]["measurements"])
                self.assertEqual(self.restore().data["clinical"]["evidence"],after)
                corrupt=self.private()
                corrupt["clinical"]["orders"][first]["capture"]["body"]["measurements"][0]["value"]+=1
                with self.assertRaises(ValueError):
                    lab.validate_capture(corrupt,first,corrupt["clinical"]["orders"][first])

    def test_old_and_unmodified_panels_keep_original_acquisition(self):
        seed=self.find_seed(patient.MULTISYSTEM_MODEL)
        self.open(seed,OLD)
        old=self.act("order_clinical_investigation",{"test_id":"cbc"}).data["order_id"]
        self.act("wait",{"duration_ms":900000})
        self.assertEqual(self.private()["clinical"]["orders"][old]["capture"]["acquisition"]["method"],lab.METHODS["cbc"])
        self.assertEqual(self.restore().data,self.view().data)
        self.open(seed,NEW,play="urine-practice")
        urine=self.act("order_clinical_investigation",{"test_id":"urinalysis"}).data["order_id"]
        self.act("wait",{"duration_ms":1800000})
        record=self.private()["clinical"]["orders"][urine]["capture"]
        self.assertEqual(record["acquisition"]["method"],lab.URINE_METHOD)
        self.assertNotIn("measurement_protocol",record["acquisition"])
        self.assertEqual(self.restore().data,self.view().data)

    def test_acid_base_panel_methods_and_snapshot_binding(self):
        seed=self.find_seed(patient.ACID_BASE_MODEL)
        self.open(seed)
        panels=("abg","chemistry","beta_hydroxybutyrate","lactate")
        orders={panel:self.act("order_clinical_investigation",{"test_id":panel}).data["order_id"] for panel in panels}
        self.act("wait",{"duration_ms":3600000})
        private=self.private()
        self.assertEqual(len(private["clinical"]["evidence"]),4)
        for panel,oid in orders.items():
            order=private["clinical"]["orders"][oid]
            capture=order["capture"]
            self.assertEqual(capture["acquisition"]["method"],noise.PROTOCOL+":"+panel)
            self.assertEqual(capture["acquisition"]["source_ms"],300000)
            source=patient.snapshot(self.case["clinical_model"],self.play,self.case["case_version_id"],300000,
                                    capture["acquisition"]["source_revision"])
            with self.assertRaisesRegex(ValueError,"measurement protocol mismatch"):
                lab.capture(source,oid,panel)
            expected=lab.capture(source,oid,panel,protocol=noise.PROTOCOL)
            self.assertEqual(expected["body"],capture["body"])
            self.assertEqual(expected["acquisition"],capture["acquisition"])
            self.assertEqual(lab.validate_capture(private,oid,order)["method"],noise.PROTOCOL+":"+panel)
        self.assertEqual(self.restore().data,self.view().data)

    def test_evidence_supports_follow_released_measurement_at_borderline(self):
        # Search only synthetic model profiles; pick a case whose ferritin
        # measurement crosses the existing illustrative role threshold.
        candidate=None
        for seed in range(2500):
            old=clinical.make_practice_case(seed)
            model=old["clinical_model"]
            if model["version"] not in patient.ANAEMIA_MODELS:
                continue
            new=clinical.make_practice_case(seed,NEW)
            raw=lab.measure(patient.values_at(model,300000),model["sex"],panel="ferritin",model_version=model["version"])
            perturbed=noise.measure(raw,"ferritin",model["version"],noise.AcquisitionKey(
                "measured-practice",new["case_version_id"],"clinical-order-0001",300000))
            if lab.evidence_roles(perturbed,model["sex"],"ferritin") != lab.evidence_roles(raw,model["sex"],"ferritin"):
                candidate=(seed,raw,perturbed)
                break
        self.assertIsNotNone(candidate)
        seed,raw,perturbed=candidate
        self.open(seed)
        order=self.act("order_clinical_investigation",{"test_id":"ferritin"}).data["order_id"]
        self.act("wait",{"duration_ms":3600000})
        private=self.private()
        record=private["clinical"]["orders"][order]["capture"]
        self.assertEqual(record["body"],perturbed)
        sex=self.case["clinical_model"]["sex"]
        roles=lab.evidence_roles(perturbed,sex,"ferritin")
        ideal_roles=lab.evidence_roles(raw,sex,"ferritin")
        self.assertNotEqual(roles,ideal_roles)
        expected=["iron_deficiency_anemia"] if "low_ferritin" in roles else []
        self.assertEqual(record["supports"],expected)
        self.assertEqual(private["clinical"]["evidence"][0]["roles"],roles)
        self.assertEqual(private["clinical"]["evidence"][0]["supports"],expected)
        corrupt=deepcopy(private)
        corrupt["clinical"]["orders"][order]["capture"]["supports"]=(
            [] if expected else ["iron_deficiency_anemia"])
        with self.assertRaisesRegex(ValueError,"invalid laboratory assessment binding"):
            clinical.validate_state(corrupt)
        before=self.view().data
        self.assertEqual(self.restore().data,before)
        self.act("submit_diagnosis",{"leading_diagnosis":"iron_deficiency_anemia",
                "differential":["iron_deficiency_anemia"],"evidence_ids":[before["clinical"]["evidence"][0]["id"]]})
        self.assertEqual(self.restore().data,self.view().data)


if __name__=="__main__":
    unittest.main()
