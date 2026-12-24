"""The workspace publishes clinical cases without changing the legacy player's catalog."""
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import backend
import patient_state


class ClinicalBackendTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "game.sqlite3"
        self.patch_db = patch.object(backend, "DB", self.db)
        self.patch_env = patch.dict(os.environ, {"GAME_PULSE_INSTALL": ""})
        self.patch_db.start()
        self.patch_env.start()
        self.boot = backend.handle({"op": "bootstrap", "view": "workspace"})
        self.db_id = self.boot["database_id"]

    def tearDown(self):
        self.patch_env.stop()
        self.patch_db.stop()
        self.temp.cleanup()

    def test_generate_start_replay_and_legacy_isolation(self):
        self.assertEqual(len(self.boot["catalog"]["data"]["clinical_cases"]), 9)
        request = {"op": "start", "case_id": "new-clinical", "command_id": str(uuid.uuid4()),
                   "database_id": self.db_id}
        first, replay = backend.handle(request), backend.handle(request)
        self.assertEqual(first["status"], "committed")
        self.assertEqual(first["playthrough_id"], replay["playthrough_id"])
        self.assertIn("clinical", first["projection"]["data"])
        workspace = backend.handle({"op": "bootstrap", "view": "workspace",
                                    "playthrough_id": first["playthrough_id"]})
        self.assertEqual(len(workspace["sessions"]), 1)
        self.assertIn(first["projection"]["data"]["case_id"],
                      workspace["catalog"]["data"]["playable_case_ids"])
        legacy = backend.handle({"op": "bootstrap", "playthrough_id": first["playthrough_id"]})
        self.assertEqual(legacy["catalog"]["data"]["playable_case_ids"], ["Fixture-A"])
        self.assertEqual(legacy["sessions"], [])
        self.assertIsNone(legacy["projection"])
        rejected = backend.handle({**request, "database_id": "0" * 32})
        self.assertEqual(rejected["status"], "database_mismatch")

    def test_varied_anaemia_start_is_recoverable_without_retargeting_legacy(self):
        for route, version in (("new-anaemia", "adult-pathology-v4"),
                               ("new-anaemia-varied", "adult-pathology-v5")):
            request = {"op": "start", "case_id": route, "command_id": str(uuid.uuid4()),
                       "database_id": self.db_id}
            first, replay = backend.handle(request), backend.handle(request)
            self.assertEqual(first["status"], "committed")
            self.assertEqual(first["playthrough_id"], replay["playthrough_id"])
            self.assertEqual(first["projection"]["data"]["clinical"]["presentation"]["model_version"], version)

    def test_metabolic_start_is_explicit_and_replayable(self):
        request = {"op": "start", "case_id": "new-metabolic", "command_id": str(uuid.uuid4()),
                   "database_id": self.db_id}
        first, replay = backend.handle(request), backend.handle(request)
        self.assertEqual(first["status"], "committed")
        self.assertEqual(first["playthrough_id"], replay["playthrough_id"])
        self.assertEqual(first["projection"]["data"]["clinical"]["presentation"]["model_version"],
                         "adult-metabolic-v6")

    def test_mixed_system_start_is_explicit_and_replayable(self):
        request = {"op": "start", "case_id": "new-multisystem", "command_id": str(uuid.uuid4()),
                   "database_id": self.db_id}
        first, replay = backend.handle(request), backend.handle(request)
        self.assertEqual(first["status"], "committed")
        self.assertEqual(first["playthrough_id"], replay["playthrough_id"])
        self.assertEqual(first["projection"]["data"]["clinical"]["presentation"]["model_version"],
                         "adult-multisystem-v7")

    def test_respiratory_start_is_explicit_and_replayable(self):
        request = {"op": "start", "case_id": "new-respiratory", "command_id": str(uuid.uuid4()),
                   "database_id": self.db_id}
        first, replay = backend.handle(request), backend.handle(request)
        self.assertEqual(first["status"], "committed")
        self.assertEqual(first["playthrough_id"], replay["playthrough_id"])
        self.assertEqual(first["projection"]["data"]["clinical"]["presentation"]["model_version"],
                         "adult-respiratory-v8")

    def test_acid_base_start_is_explicit_and_replayable(self):
        request = {"op": "start", "case_id": "new-acid-base", "command_id": str(uuid.uuid4()),
                   "database_id": self.db_id}
        first, replay = backend.handle(request), backend.handle(request)
        self.assertEqual(first["status"], "committed")
        self.assertEqual(first["playthrough_id"], replay["playthrough_id"])
        self.assertEqual(first["projection"]["data"]["clinical"]["presentation"]["model_version"],
                         "adult-acid-base-v9")

    def test_mixed_practice_start_is_recoverable_without_family_announcement(self):
        request = {"op": "start", "case_id": "new-practice", "command_id": str(uuid.uuid4()),
                   "database_id": self.db_id}
        first, replay = backend.handle(request), backend.handle(request)
        self.assertEqual(first["status"], "committed")
        self.assertEqual(first["playthrough_id"], replay["playthrough_id"])
        self.assertEqual(first["projection"]["data"]["clinical"]["presentation"]["model_version"], "mixed-practice/1")
        self.assertIn("ketotic_acidosis", [x["id"] for x in first["projection"]["data"]["clinical"]["diagnosis_catalog"]])
        conflict = backend.handle({**request,"case_id":"new-acid-base"})
        self.assertNotEqual(conflict["status"],"committed")
        restored = backend.handle({"op":"bootstrap","view":"workspace","playthrough_id": first["playthrough_id"]})
        self.assertEqual(len(restored["sessions"]),1)
        self.assertEqual(restored["projection"]["data"]["clinical"]["presentation"]["model_version"],"mixed-practice/1")

    def test_measured_practice_start_and_lab_replay(self):
        request = {"op": "start", "case_id": "new-practice-measured", "command_id": str(uuid.uuid4()),
                   "database_id": self.db_id}
        first, replay = backend.handle(request), backend.handle(request)
        self.assertEqual(first["status"], "committed")
        self.assertEqual(first["playthrough_id"], replay["playthrough_id"])
        self.assertEqual(first["projection"]["data"]["clinical"]["presentation"]["model_version"], "mixed-practice/2")
        play = first["playthrough_id"]
        def command(kind,payload,revision):
            return backend.handle({"op":"command","kind":kind,"payload":payload,
                "playthrough_id":play,"database_id":self.db_id,"expected_revision":revision,
                "command_id":str(uuid.uuid4())})
        order = command("order_clinical_investigation", {"test_id":"cbc"}, 0)
        self.assertEqual(order["receipt"]["status"],"committed")
        wait = command("wait", {"duration_ms":900000}, 1)
        self.assertEqual(wait["receipt"]["status"],"committed")
        restored=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":play})
        evidence=restored["projection"]["data"]["clinical"]["evidence"]
        self.assertEqual(evidence[0]["acquisition"]["method"],"fictional-lab-variation/1:cbc")
        self.assertIn("not calibrated analyzer performance"," ".join(evidence[0]["body"]["notes"]))
        other=backend.handle({**request,"case_id":"new-practice"})
        self.assertNotEqual(other["status"],"committed")

    def test_renal_start_and_historical_chart_retrieval(self):
        request={"op":"start","case_id":"new-renal","command_id":str(uuid.uuid4()),"database_id":self.db_id}
        first,replay=backend.handle(request),backend.handle(request)
        self.assertEqual(first["status"],"committed")
        self.assertEqual(first["playthrough_id"],replay["playthrough_id"])
        clinical=first["projection"]["data"]["clinical"]
        self.assertEqual(clinical["presentation"]["model_version"],patient_state.RENAL_MODEL)
        self.assertEqual([x["id"] for x in clinical["investigations"]],
                         ["cbc","chemistry","prior_creatinine","urine_sediment"])
        play=first["playthrough_id"]
        def command(kind,payload,revision):
            return backend.handle({"op":"command","kind":kind,"payload":payload,"playthrough_id":play,
                "database_id":self.db_id,"expected_revision":revision,"command_id":str(uuid.uuid4())})
        self.assertEqual(command("order_clinical_investigation",{"test_id":"prior_creatinine"},0)["receipt"]["status"],"committed")
        self.assertEqual(command("wait",{"duration_ms":900000},1)["receipt"]["status"],"committed")
        restored=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":play})
        e=restored["projection"]["data"]["clinical"]["evidence"][0]
        self.assertEqual(e["body"]["collection_context"]["kind"],"historical_chart")

    def test_cardiac_start_and_written_echo_restore(self):
        request={"op":"start","case_id":"new-cardiac","command_id":str(uuid.uuid4()),"database_id":self.db_id}
        first,replay=backend.handle(request),backend.handle(request)
        self.assertEqual(first["status"],"committed")
        self.assertEqual(first["playthrough_id"],replay["playthrough_id"])
        clinical=first["projection"]["data"]["clinical"]
        self.assertEqual(clinical["presentation"]["model_version"],patient_state.CARDIAC_MODEL)
        self.assertEqual([x["id"] for x in clinical["investigations"]],
                         ["bnp","echo_measurements","chest_xray"])
        play=first["playthrough_id"]
        def command(kind,payload,revision):
            return backend.handle({"op":"command","kind":kind,"payload":payload,"playthrough_id":play,
                "database_id":self.db_id,"expected_revision":revision,"command_id":str(uuid.uuid4())})
        self.assertEqual(command("order_clinical_investigation",{"test_id":"echo_measurements"},0)["receipt"]["status"],"committed")
        self.assertEqual(command("wait",{"duration_ms":3600000},1)["receipt"]["status"],"committed")
        restored=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":play})
        e=restored["projection"]["data"]["clinical"]["evidence"][0]
        self.assertIn("fictional", " ".join(e["body"]["notes"]).lower())
        self.assertIn("LV ejection fraction",{m["name"] for m in e["body"]["measurements"]})

    def test_expanded_practice_start_has_new_union_and_stable_request(self):
        request={"op":"start","case_id":"new-practice-expanded","command_id":str(uuid.uuid4()),"database_id":self.db_id}
        first,replay=backend.handle(request),backend.handle(request)
        self.assertEqual(first["status"],"committed")
        self.assertEqual(first["playthrough_id"],replay["playthrough_id"])
        clinical=first["projection"]["data"]["clinical"]
        self.assertEqual(clinical["presentation"]["model_version"],"mixed-practice/3")
        self.assertTrue({"renal_dysfunction_unspecified","acute_tubular_injury","ketotic_acidosis"} <=
                        {x["id"] for x in clinical["diagnosis_catalog"]})
        conflict=backend.handle({**request,"case_id":"new-practice-measured"})
        self.assertNotEqual(conflict["status"],"committed")
        restored=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":first["playthrough_id"]})
        self.assertEqual(restored["projection"]["data"]["clinical"],clinical)

    def test_workspace_bootstrap_uses_one_batch_and_hides_other_owner(self):
        from contextlib import closing
        import sqlite3
        from port import Actor,Command
        first=backend.handle({"op":"start","case_id":"new-renal","command_id":str(uuid.uuid4()),
                              "database_id":self.db_id})
        second=backend.handle({"op":"start","case_id":"new-cardiac","command_id":str(uuid.uuid4()),
                               "database_id":self.db_id})
        self.assertEqual(first["status"],"committed")
        self.assertEqual(second["status"],"committed")
        authority=backend.SQLiteAuthority(self.db,player_safe=True)
        other=Actor("other-learner")
        case_id=first["projection"]["data"]["case_id"]
        hidden="other-owner-"+uuid.uuid4().hex
        r=authority.execute(other,Command(str(uuid.uuid4()),"case:"+case_id,None,"start_playthrough",
                                         {"playthrough_id":hidden}))
        self.assertEqual(r.status,"committed")
        with closing(sqlite3.connect(self.db)) as con,con:
            con.execute("INSERT INTO local_sessions VALUES (?,?)",(hidden,case_id))
            con.execute("INSERT INTO local_sessions VALUES (?,?)",("orphan-index",case_id))
        original=backend.SQLiteAuthority.project_many
        calls=[]
        def record(a,actor,targets):
            calls.append(tuple(targets))
            return original(a,actor,targets)
        with patch.object(backend.SQLiteAuthority,"project_many",record):
            state=backend.handle({"op":"bootstrap","view":"workspace",
                                  "playthrough_id":first["playthrough_id"]})
        self.assertEqual(len(calls),1)
        self.assertEqual(set(calls[0]),{"catalog",first["playthrough_id"],second["playthrough_id"],hidden,"orphan-index"})
        self.assertEqual({x["playthrough_id"] for x in state["sessions"]},
                         {first["playthrough_id"],second["playthrough_id"]})
        self.assertEqual(state["projection"],first["projection"])
        forbidden=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":hidden})
        self.assertIsNone(forbidden["projection"])
        self.assertNotIn(hidden,{x["playthrough_id"] for x in forbidden["sessions"]})

    def test_bootstrap_index_is_not_authoritative_and_database_identity_must_match(self):
        from contextlib import closing
        import sqlite3
        first=backend.handle({"op":"start","case_id":"new-cardiac","command_id":str(uuid.uuid4()),
                              "database_id":self.db_id})
        self.assertEqual(first["status"],"committed")
        play=first["playthrough_id"]
        with closing(sqlite3.connect(self.db)) as con,con:
            con.execute("UPDATE local_sessions SET case_id=? WHERE playthrough_id=?",("incorrect-index-case",play))
        state=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":play})
        self.assertEqual(state["sessions"][0]["case_id"],first["projection"]["data"]["case_id"])
        self.assertEqual(state["projection"],first["projection"])
        with patch.object(backend,"database_identity",side_effect=[self.db_id,"c"*32]):
            rejected=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":play})
        self.assertEqual(rejected,{"status":"database_mismatch"})

    def test_generation_manifest_is_public_and_legacy_client_remains_separate(self):
        manifest=self.boot["clinical_generation_routes"]
        self.assertEqual(len(manifest),len({x["id"] for x in manifest}))
        self.assertTrue({"new-clinical","new-cardiac","new-practice-expanded"} <= {x["id"] for x in manifest})
        self.assertTrue(all(set(x)=={"id","label","group","description"} for x in manifest))
        legacy=backend.handle({"op":"bootstrap"})
        self.assertNotIn("clinical_generation_routes",legacy)
        refreshed=backend.handle({"op":"bootstrap","view":"workspace"})
        self.assertEqual(refreshed["clinical_generation_routes"],manifest)
        request={"op":"start","case_id":"new-cardiac","command_id":str(uuid.uuid4()),
                 "database_id":self.db_id}
        self.assertEqual(backend.handle({**request,"provider_configuration":"waveform-1"})["status"],"invalid_command")
        self.assertEqual(backend.handle({**request,"pulse_condition":"baseline"})["status"],"invalid_command")
        first=backend.handle(request)
        self.assertEqual(first["status"],"committed")
        self.assertEqual(backend.handle(request)["playthrough_id"],first["playthrough_id"])

    def test_hepatic_route_catalog_and_capture_methods_survive_restart(self):
        manifest=self.boot["clinical_generation_routes"]
        self.assertIn("new-hepatic",{x["id"] for x in manifest})
        request={"op":"start","case_id":"new-hepatic","command_id":str(uuid.uuid4()),"database_id":self.db_id}
        first,replay=backend.handle(request),backend.handle(request)
        self.assertEqual(first["status"],"committed")
        self.assertEqual(first["playthrough_id"],replay["playthrough_id"])
        clinical=first["projection"]["data"]["clinical"]
        self.assertEqual(clinical["presentation"]["model_version"],patient_state.HEPATIC_MODEL)
        self.assertEqual([x["id"] for x in clinical["investigations"]],["liver_enzymes","bilirubin_fractionation"])
        play=first["playthrough_id"]
        def command(kind,payload,revision):
            return backend.handle({"op":"command","kind":kind,"payload":payload,"playthrough_id":play,
                "database_id":self.db_id,"expected_revision":revision,"command_id":str(uuid.uuid4())})
        self.assertEqual(command("order_clinical_investigation",{"test_id":"liver_enzymes"},0)["receipt"]["status"],"committed")
        self.assertEqual(command("wait",{"duration_ms":3600000},1)["receipt"]["status"],"committed")
        state=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":play})
        e=state["projection"]["data"]["clinical"]["evidence"][0]
        self.assertEqual(e["acquisition"]["method"],"authored-liver-enzymes/1")

    def test_cardiorenal_route_and_scoped_panel_recover(self):
        manifest=self.boot["clinical_generation_routes"]
        self.assertIn("new-cardiorenal",{x["id"] for x in manifest})
        request={"op":"start","case_id":"new-cardiorenal","command_id":str(uuid.uuid4()),"database_id":self.db_id}
        first,replay=backend.handle(request),backend.handle(request)
        self.assertEqual(first["status"],"committed")
        self.assertEqual(first["playthrough_id"],replay["playthrough_id"])
        clinical=first["projection"]["data"]["clinical"]
        self.assertEqual(clinical["presentation"]["model_version"],patient_state.CARDIORENAL_MODEL)
        self.assertEqual([x["id"] for x in clinical["investigations"]],
                         ["bnp","echo_measurements","chest_xray","renal_function","prior_creatinine","urine_sediment"])
        play=first["playthrough_id"]
        def command(kind,payload,revision):
            return backend.handle({"op":"command","kind":kind,"payload":payload,"playthrough_id":play,
                "database_id":self.db_id,"expected_revision":revision,"command_id":str(uuid.uuid4())})
        self.assertEqual(command("order_clinical_investigation",{"test_id":"renal_function"},0)["receipt"]["status"],"committed")
        self.assertEqual(command("wait",{"duration_ms":3600000},1)["receipt"]["status"],"committed")
        state=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":play})
        e=state["projection"]["data"]["clinical"]["evidence"][0]
        self.assertEqual(e["acquisition"]["method"],"authored-renal-function/1")
        self.assertEqual(len(e["body"]["measurements"]),4)

    def test_comprehensive_practice_route_is_distinct_and_replayable(self):
        manifest=self.boot["clinical_generation_routes"]
        self.assertIn("new-practice-comprehensive",{x["id"] for x in manifest})
        request={"op":"start","case_id":"new-practice-comprehensive","command_id":str(uuid.uuid4()),"database_id":self.db_id}
        first,replay=backend.handle(request),backend.handle(request)
        self.assertEqual(first["status"],"committed")
        self.assertEqual(first["playthrough_id"],replay["playthrough_id"])
        clinical=first["projection"]["data"]["clinical"]
        self.assertEqual(clinical["presentation"]["model_version"],"mixed-practice/4")
        self.assertTrue({"cardiac_associated_renal_impairment","hepatocellular_injury","systolic_pump_impairment"}<=
                        {x["id"] for x in clinical["diagnosis_catalog"]})
        self.assertNotEqual(backend.handle({**request,"case_id":"new-practice-expanded"})["status"],"committed")
        restored=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":first["playthrough_id"]})
        self.assertEqual(restored["projection"]["data"]["clinical"],clinical)

    def test_water_balance_route_replay_and_scoped_panel(self):
        manifest=self.boot["clinical_generation_routes"]
        self.assertIn("new-water-balance",{x["id"] for x in manifest})
        request={"op":"start","case_id":"new-water-balance","command_id":str(uuid.uuid4()),"database_id":self.db_id}
        first,replay=backend.handle(request),backend.handle(request)
        self.assertEqual(first["status"],"committed")
        self.assertEqual(first["playthrough_id"],replay["playthrough_id"])
        clinical=first["projection"]["data"]["clinical"]
        self.assertEqual(clinical["presentation"]["model_version"],patient_state.WATER_BALANCE_MODEL)
        self.assertEqual([x["id"] for x in clinical["investigations"]],
                         ["sodium_osmolality","urine_osmolality_sodium"])
        play=first["playthrough_id"]
        def command(kind,payload,revision):
            return backend.handle({"op":"command","kind":kind,"payload":payload,"playthrough_id":play,
                "database_id":self.db_id,"expected_revision":revision,"command_id":str(uuid.uuid4())})
        self.assertEqual(command("order_clinical_investigation",{"test_id":"sodium_osmolality"},0)["receipt"]["status"],"committed")
        self.assertEqual(command("wait",{"duration_ms":3600000},1)["receipt"]["status"],"committed")
        state=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":play})
        e=state["projection"]["data"]["clinical"]["evidence"][0]
        self.assertEqual(e["acquisition"]["method"],"authored-sodium-osmolality/1")
        self.assertTrue({"Calculated osmolarity","Calculated effective osmolarity","Simulated measured serum osmolality"}
                        <= {m["name"] for m in e["body"]["measurements"]})

    def test_ten_family_practice_route_is_distinct_and_replayable(self):
        manifest=self.boot["clinical_generation_routes"]
        self.assertIn("new-practice-ten-family",{x["id"] for x in manifest})
        request={"op":"start","case_id":"new-practice-ten-family","command_id":str(uuid.uuid4()),"database_id":self.db_id}
        first,replay=backend.handle(request),backend.handle(request)
        self.assertEqual(first["status"],"committed")
        self.assertEqual(first["playthrough_id"],replay["playthrough_id"])
        clinical=first["projection"]["data"]["clinical"]
        self.assertEqual(clinical["presentation"]["model_version"],"mixed-practice/5")
        self.assertTrue({"cardiac_associated_renal_impairment","hepatocellular_injury","hypotonic_sodium_imbalance_unspecified"}<=
                        {x["id"] for x in clinical["diagnosis_catalog"]})
        self.assertNotEqual(backend.handle({**request,"case_id":"new-practice-comprehensive"})["status"],"committed")
        restored=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":first["playthrough_id"]})
        self.assertEqual(restored["projection"]["data"]["clinical"],clinical)

    def test_judgment_practice_route_replay_and_deferral_catalog(self):
        manifest=self.boot["clinical_generation_routes"]
        self.assertIn("new-practice-judgment",{x["id"] for x in manifest})
        request={"op":"start","case_id":"new-practice-judgment","command_id":str(uuid.uuid4()),"database_id":self.db_id}
        first,replay=backend.handle(request),backend.handle(request)
        self.assertEqual(first["status"],"committed")
        self.assertEqual(first["playthrough_id"],replay["playthrough_id"])
        clinical=first["projection"]["data"]["clinical"]
        self.assertEqual(clinical["presentation"]["practice_version"],"mixed-practice/6")
        self.assertIn("unresolved_assessment",{x["id"] for x in clinical["diagnosis_catalog"]})
        self.assertNotEqual(backend.handle({**request,"case_id":"new-practice-ten-family"})["status"],"committed")
        self.assertEqual(backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":first["playthrough_id"]})["projection"]["data"]["clinical"],clinical)

    def test_progress_aggregates_only_verified_completed_clinical_encounters(self):
        from contextlib import closing
        def start(route):
            r=backend.handle({"op":"start","case_id":route,"command_id":str(uuid.uuid4()),"database_id":self.db_id})
            self.assertEqual(r["status"],"committed")
            return r["playthrough_id"]
        complete=start("new-hepatic")
        active=start("new-cardiorenal")
        fixture=start("Fixture-A")
        submitted=backend.handle({"op":"command","kind":"submit_diagnosis","payload":{
            "leading_diagnosis":"pneumonia","differential":["pneumonia"],"evidence_ids":[]},
            "playthrough_id":complete,"command_id":str(uuid.uuid4()),"database_id":self.db_id,"expected_revision":0})
        self.assertEqual(submitted["receipt"]["status"],"committed")
        state=backend.handle({"op":"bootstrap","view":"workspace"})
        progress=state["clinical_progress"]
        self.assertEqual(progress["counts"],{"active_clinical":1,"restore_blocked":0,"engineering":1})
        self.assertEqual(progress["overall"]["completed"],1)
        self.assertEqual(progress["overall"]["diagnostic_accuracy"]["incorrect"],1)
        self.assertEqual(progress["overall"]["evidence_binding"]["none_cited"],1)
        self.assertEqual(progress["by_family"][0]["id"],patient_state.HEPATIC_MODEL)
        self.assertEqual(len(progress["by_family"]),1)
        self.assertFalse(any(play in repr(progress) for play in (complete,active,fixture)))
        self.assertEqual(backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":complete})["clinical_progress"],progress)
        authority=backend.SQLiteAuthority(self.db,player_safe=True)
        with closing(authority._connect()) as con,con:
            data=authority._load_state(con)
            data["plays"][active]["revision"]+=1
            authority._save_state(con,data)
        changed=backend.handle({"op":"bootstrap","view":"workspace"})["clinical_progress"]
        self.assertEqual(changed["counts"],{"active_clinical":0,"restore_blocked":1,"engineering":1})
        self.assertEqual(changed["overall"],progress["overall"])
        self.assertNotIn("clinical_progress",backend.handle({"op":"bootstrap"}))

    def test_pending_question_and_release_restore(self):
        case_id = self.boot["catalog"]["data"]["clinical_cases"][0]["id"]
        start = backend.handle({"op": "start", "case_id": case_id, "command_id": str(uuid.uuid4()),
                                "database_id": self.db_id})
        play = start["playthrough_id"]
        def command(kind, payload, revision, command_id=None):
            return backend.handle({"op": "command", "kind": kind, "payload": payload,
                "playthrough_id": play, "database_id": self.db_id, "expected_revision": revision,
                "command_id": command_id or str(uuid.uuid4())})
        self.assertEqual(command("ask_patient", {"question": "What brings you in?"}, 0)["receipt"]["status"], "committed")
        order = command("order_clinical_investigation", {"test_id": "cbc"}, 1, "order-id")
        self.assertEqual(order["receipt"]["status"], "committed")
        self.assertTrue(command("order_clinical_investigation", {"test_id": "cbc"}, 1, "order-id")["receipt"]["replayed"])
        self.assertEqual(command("wait", {"duration_ms": 900000}, 2)["receipt"]["status"], "committed")
        restored = backend.handle({"op": "bootstrap", "view": "workspace", "playthrough_id": play})
        evidence = restored["projection"]["data"]["clinical"]["evidence"]
        self.assertEqual([e["kind"] for e in evidence], ["interview", "investigation"])

    def test_existing_starter_receipts_do_not_hide_new_model_cases(self):
        with patch.object(backend, "DB", Path(self.temp.name) / "old.sqlite3"):
            authority = backend.SQLiteAuthority(backend.DB, player_safe=True)
            make_case = backend.clinical.make_case
            with patch.object(backend.clinical, "make_case",
                              side_effect=lambda seed: make_case(seed, patient_state.MODEL)):
                for seed in range(3):
                    receipt = authority.execute(backend.LEARNER, backend.Command(
                        f"clinical-starter-{seed}", "catalog", None, "generate_clinical_case", {"seed": seed}))
                    self.assertEqual(receipt.status, "committed")
            boot = backend.handle({"op": "bootstrap", "view": "workspace"})
            ids = {case["id"] for case in boot["catalog"]["data"]["clinical_cases"]}
            for seed in range(3):
                self.assertIn(make_case(seed, patient_state.MODEL)["case_id"], ids)
                self.assertIn(make_case(seed)["case_id"], ids)
                self.assertIn(make_case(seed, patient_state.COMPOSED_MODEL)["case_id"], ids)
            again = backend.handle({"op": "bootstrap", "view": "workspace"})
            self.assertEqual(boot["catalog"]["data"]["clinical_cases"], again["catalog"]["data"]["clinical_cases"])


if __name__ == "__main__":
    unittest.main()
