"""Acceptance checks for shared patient state and the clinical CBC workflow.

Run from the repository root with unittest discovery. All cases and model
responses are fictional. Each workflow uses a temporary SQLite database.
"""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from authority import SQLiteAuthority
from contracts.registry import Registry
from port import Actor, Command
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient
import pulse_laboratory


ROOT = Path(__file__).resolve().parents[2]
LEARNER = Actor("patient-acceptance-learner")
INVENTED = "The patient has a newly invented finding."


def registry_document():
    return json.loads((ROOT / "fixtures/engineering/platform-v1.json").read_text(encoding="utf-8"))


class SuppliedModel:
    def __init__(self, response):
        self.response = response

    def complete(self, purpose, context):
        if purpose != "clinical_dialogue":
            raise AssertionError("unexpected model purpose")
        return self.response


class PatientAcceptanceTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "game.sqlite3"
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.serial = 0

    def tearDown(self):
        self.temp.cleanup()

    def send(self, target, revision, kind, payload):
        self.serial += 1
        return self.authority.execute(LEARNER, Command(f"accept-{self.serial}", target, revision, kind, payload))

    def start(self, seed):
        created = self.send("catalog", None, "generate_clinical_case", {"seed": seed})
        self.assertIn(created.status, {"committed", "case_exists"})
        play = f"accept-play-{self.serial}"
        result = self.send("case:" + created.data["case_id"], None, "start_playthrough",
                           {"playthrough_id": play})
        self.assertEqual(result.status, "committed")
        return play

    def view(self, play):
        result = self.authority.project(LEARNER, play)
        self.assertNotEqual(result.status, "restore_blocked")
        return result

    def act(self, play, kind, payload):
        return self.send(play, self.view(play).revision, kind, payload)

    def private(self, play):
        with closing(self.authority._connect()) as con:
            return self.authority._load_state(con)["plays"][play]

    def wait(self, play, ms):
        self.assertEqual(self.act(play, "wait", {"duration_ms": ms}).status, "committed")

    def collect_cbc(self, play):
        order = self.act(play, "order_clinical_investigation", {"test_id": "cbc"})
        self.assertEqual(order.status, "committed")
        self.wait(play, 300000)
        capture = self.private(play)["clinical"]["orders"][order.data["order_id"]]["capture"]
        return order.data["order_id"], deepcopy(capture)

    def test_01_two_providers_claim_one_variable(self):
        doc = registry_document()
        copy = deepcopy(doc["providers"][0])
        copy.update(provider_id="fixture-vitals-copy", pin="fixture-vitals-copy")
        doc["providers"].append(copy)
        doc["profiles"][0]["allowed_capabilities"].append(copy["provider_id"])
        config = doc["configurations"][0]
        config["providers"].append({"provider_id": copy["provider_id"], "provider_version": "1"})
        config["owners"].append({"provider_id": copy["provider_id"], "code": "heart_rate", "unit": "1/min"})
        with self.assertRaisesRegex(ValueError, "duplicate_owner_or_provider"):
            Registry(doc)

    @unittest.expectedFailure
    def test_02_missing_required_input_reports_unavailable(self):
        # Known gap: construction rejects the whole configuration instead.
        doc = registry_document()
        doc["profiles"][0]["initial_parameters"] = [
            p for p in doc["profiles"][0]["initial_parameters"] if p["code"] != "heart_rate"
        ]
        try:
            registry = Registry(doc)
        except ValueError as exc:
            self.fail(f"Configuration rejected before capability status was available: {exc}")
        self.assertEqual(registry.explain("combined-1", "vital_snapshot", "1")["status"], "unavailable")

    def test_02b_missing_required_input_fails_closed(self):
        doc = registry_document()
        doc["profiles"][0]["initial_parameters"] = [
            p for p in doc["profiles"][0]["initial_parameters"] if p["code"] != "heart_rate"
        ]
        with self.assertRaisesRegex(ValueError, "profile input or unit mismatch: heart_rate"):
            Registry(doc)
        # A valid configuration with the provider omitted has an unavailable capability.
        self.assertEqual(Registry(registry_document()).explain("respiratory-1", "vital_snapshot", "1")["status"],
                         "unavailable")

    def test_03_units_are_converted_or_rejected(self):
        model = clinical.make_case(2)["clinical_model"]
        values = patient.values_at(model, 0)
        self.assertEqual(lab.measure(values, model["sex"])["measurements"][0]["unit"], "g/L")
        values["state.haemoglobin"]["unit"] = "g/dL"
        with self.assertRaisesRegex(ValueError, "unavailable CBC input"):
            lab.measure(values, model["sex"])
        # Native Pulse haemoglobin is converted from mg/dL to g/dL.
        converted = pulse_laboratory.convert([7.4, .46, 5000000, 7000, 14, 95, 1.5, 15000])[-1]
        self.assertEqual((converted["unit"], converted["status"]), ("g/dL", "available"))
        self.assertAlmostEqual(converted["value"], 15)

    def test_04_state_advances_without_mutating_the_sample(self):
        play = self.start(2)
        order_id, capture = self.collect_cbc(play)
        source = self.private(play)["shared_patient"]
        self.wait(play, 7200000)
        later = self.private(play)
        self.assertNotEqual(source["values"]["state.heart_rate"], later["shared_patient"]["values"]["state.heart_rate"])
        self.assertEqual(later["clinical"]["orders"][order_id]["capture"], capture)
        evidence = self.view(play).data["clinical"]["evidence"][0]
        self.assertEqual(evidence["body"], capture["body"])
        self.assertEqual(evidence["source_ms"], 300000)

    def test_05_reopening_result_is_identical(self):
        play = self.start(1)
        _, capture = self.collect_cbc(play)
        self.wait(play, 600000)
        first = self.view(play)
        self.assertEqual(first.data["clinical"]["evidence"][0]["body"], capture["body"])
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        second = self.view(play)
        self.assertEqual(second.revision, first.revision)
        self.assertEqual(second.data["clinical"]["evidence"], first.data["clinical"]["evidence"])

    def test_06_independent_samples_follow_authored_model(self):
        play = self.start(2)
        _, first = self.collect_cbc(play)
        self.wait(play, 7200000)
        _, second = self.collect_cbc(play)
        a, b = first["acquisition"], second["acquisition"]
        self.assertNotEqual(a["acquisition_id"], b["acquisition_id"])
        self.assertGreater(b["source_ms"], a["source_ms"])
        model = self.private(play)["_private_case"]["clinical_model"]
        for sample in (first, second):
            at = sample["acquisition"]["source_ms"]
            self.assertEqual(sample["body"], lab.measure(patient.values_at(model, at), model["sex"]))
        # This authored model has no CBC noise or time variation.
        self.assertEqual(first["body"], second["body"])

    def test_07_unknown_patient_fact_is_uncertain(self):
        play = self.start(0)
        self.assertEqual(self.act(play, "ask_patient", {"question": "What is your middle name?"}).status, "committed")
        answer = self.view(play).data["clinical"]["evidence"][0]["body"]["answer"]
        self.assertEqual(answer, "I'm not sure about that.")

    @unittest.skipUnless(shutil.which("node"), "Node.js is required to exercise the production model gateway")
    def test_08_gateway_rejects_invented_ai_finding(self):
        script = """
          const {normalizeLunaResult} = await import(process.argv[1]);
          const raw = (await import("node:fs")).readFileSync(0, "utf8");
          process.stdout.write(JSON.stringify(normalizeLunaResult("clinical_dialogue", raw)));
        """
        raw = json.dumps({"topic_id": "cough", "answer": INVENTED})
        proc = subprocess.run(["node", "--input-type=module", "-e", script,
                               (ROOT / "experiments/playable-slice/server.mjs").as_uri()],
                              input=raw, text=True, capture_output=True, check=True, timeout=20)
        response = json.loads(proc.stdout)
        self.assertEqual(response["status"], "unsupported_assertion")
        self.authority = SQLiteAuthority(self.db, player_safe=True, luna=SuppliedModel(response))
        play = self.start(0)
        before = self.view(play).revision
        result = self.act(play, "ask_patient", {"question": "Do you have a cough?", "use_model": True})
        self.assertEqual(result.status, "dialogue_blocked")
        self.assertEqual(self.view(play).revision, before)
        self.assertEqual(self.view(play).data["clinical"]["evidence"], [])

    def test_09_restore_preserves_state_and_evidence(self):
        play = self.start(2)
        self.collect_cbc(play)
        self.wait(play, 600000)
        before = self.view(play)
        shared = deepcopy(self.private(play)["shared_patient"])
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        after = self.view(play)
        self.assertEqual((after.status, after.revision, after.data), (before.status, before.revision, before.data))
        self.assertEqual(self.private(play)["shared_patient"], shared)

    def test_10_model_version_change_requires_decision(self):
        model = clinical.make_case(2)["clinical_model"]
        changed = {**model, "version": "future-model/2"}
        with self.assertRaisesRegex(ValueError, "invalid shared patient input"):
            patient.snapshot(changed, "play", "case-version", 0, 0)
        play = self.start(2)
        with closing(self.authority._connect()) as con, con:
            state = self.authority._load_state(con)
            p = state["plays"][play]
            p["_private_case"]["clinical_model"]["version"] = "future-model/2"
            self.authority._update_continuation(p)
            self.authority._save_state(con, state)
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.authority.project(LEARNER, play).status, "restore_blocked")

    def test_11_two_conditions_have_defined_interaction(self):
        base = clinical.make_case(2)["clinical_model"]
        v = base["variation"]
        expected = {(False, False): 94 + 2 * v, (False, True): 94 + 2 * v,
                    (True, False): 98 + 2 * v, (True, True): 101 + 2 * v}
        for (infection, iron), heart_rate in expected.items():
            with self.subTest(infection=infection, iron=iron):
                model = {**base, "infection": infection, "iron_deficiency": iron}
                values = patient.values_at(model, 0)
                self.assertEqual(values["state.heart_rate"]["value"], heart_rate)
        later = patient.values_at(base, 7200000)
        self.assertEqual(later["state.heart_rate"]["value"], expected[(True, True)] + 2)

    def test_12_insufficient_evidence_preserves_uncertainty(self):
        for cite_cbc in (False, True):
            with self.subTest(cite_cbc=cite_cbc):
                play = self.start(1)
                cited = []
                if cite_cbc:
                    self.collect_cbc(play)
                    self.wait(play, 600000)
                    cited = [self.view(play).data["clinical"]["evidence"][0]["id"]]
                result = self.act(play, "submit_diagnosis", {
                    "leading_diagnosis": "iron_deficiency_anemia",
                    "differential": ["iron_deficiency_anemia"], "evidence_ids": cited,
                })
                self.assertEqual(result.status, "committed")
                debrief = self.view(play).data["debrief"]
                binding = debrief["dimensions"]["evidence_binding"]
                self.assertEqual(binding["status"], "partial" if cite_cbc else "none_cited")
                self.assertEqual(binding["supported_diagnoses"], [])
                self.assertEqual(binding["missing_diagnoses"], ["iron_deficiency_anemia"])
                self.assertIn("not established", debrief["uncertainty"]["cause"])
                # Accuracy measures the submitted label independently of evidence.
                self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"], "correct")

    @unittest.expectedFailure
    def test_13_authority_rejects_unexpected_model_assertions(self):
        # Defense in depth if an adapter bypasses the production normalizer.
        response = {"status": "success", "topic_id": "cough", "answer": INVENTED}
        self.authority = SQLiteAuthority(self.db, player_safe=True, luna=SuppliedModel(response))
        play = self.start(0)
        result = self.act(play, "ask_patient", {"question": "Do you have a cough?", "use_model": True})
        self.assertEqual(result.status, "dialogue_blocked")
        self.assertEqual(self.view(play).data["clinical"]["evidence"], [])

    def test_13b_direct_model_text_never_becomes_patient_evidence(self):
        response = {"status": "success", "topic_id": "cough", "answer": INVENTED}
        self.authority = SQLiteAuthority(self.db, player_safe=True, luna=SuppliedModel(response))
        play = self.start(0)
        result = self.act(play, "ask_patient", {"question": "Do you have a cough?", "use_model": True})
        self.assertEqual(result.status, "committed")
        evidence = self.view(play).data["clinical"]["evidence"]
        self.assertEqual(len(evidence), 1)
        self.assertNotIn(INVENTED, json.dumps(evidence))
        self.assertEqual(evidence[0]["body"]["answer"], clinical.answer(
            clinical.make_case(0)["clinical_model"], "Do you have a cough?", "cough")[1])


if __name__ == "__main__":
    unittest.main()
