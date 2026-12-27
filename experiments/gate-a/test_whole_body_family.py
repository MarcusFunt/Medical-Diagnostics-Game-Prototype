"""The whole-body case family as the game serves it.

These are the properties the per-family cases could not hold: every
investigation answers, every interview topic resolves, a correct answer can
always be shown from released evidence, and a saved encounter survives a
change to the physiological model.
"""
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from authority import SQLiteAuthority
from port import Actor, Command
import clinical_cases as clinical
import clinical_family_registry as extensions
import clinical_generation as generation
import clinical_laboratory as lab
import patient_state as patient
import whole_body_catalogue_v18 as catalogue
import whole_body_clinical as whole_body
import whole_body_evidence as evidence
import whole_body_population as population

SEEDS = range(len(catalogue.CONDITIONS) * 2)


def case_model(seed):
    return clinical.make_case(seed, population.VERSION)["clinical_model"]


def released(model, time_ms=0):
    """Every panel this family serves, released from one patient."""
    values = patient.snapshot(model, "p", "cv", time_ms, 0)["values"]
    return [{"kind": "investigation", "source_ms": time_ms,
             "label": whole_body.PANELS[panel]["label"],
             "body": lab.measure(values, model["sex"], panel=panel,
                                 model_version=model["version"])}
            for panel in whole_body.PANELS]


class RegistrationTest(unittest.TestCase):
    def test_the_family_is_registered_and_owns_its_own_panels(self):
        self.assertEqual(generation.ROUTES["new-whole-body"].model_version, population.VERSION)
        self.assertIn(population.VERSION, patient.SUPPORTED_MODELS)
        owned = {panel for panel in extensions.PANELS if panel.startswith("wb_")}
        self.assertEqual(len(owned), 19)
        # The older families keep the panels they already owned.
        self.assertEqual(extensions.family_for_panel("thyroid_function").version,
                         extensions.THYROID.version)
        self.assertEqual(extensions.family_for_panel("wb_thyroid_function").version,
                         population.VERSION)

    def test_the_whole_menu_is_offered_to_every_case(self):
        """No investigation is absent, so no order is a free clue."""
        menus = {tuple(clinical.investigations_for(case_model(seed))) for seed in SEEDS}
        self.assertEqual(len(menus), 1)
        self.assertEqual(set(menus.pop()), set(whole_body.PANELS))
        exams = {tuple(clinical.examinations_for(case_model(seed))) for seed in SEEDS}
        self.assertEqual(len(exams), 1)

    def test_a_wider_age_range_than_the_authored_cases(self):
        self.assertEqual(extensions.WHOLE_BODY.age_range, (18, 90))
        ages = {case_model(seed)["age"] for seed in range(400)}
        self.assertLess(min(ages), 30)
        self.assertGreater(max(ages), 68)


class AvailabilityTest(unittest.TestCase):
    def test_an_irrelevant_investigation_reads_normal_rather_than_absent(self):
        """A thyroid case still has a full blood count, and it is unremarkable."""
        thyroid = next(seed for seed in range(200)
                       if case_model(seed)["phenotype"]["condition"] == "thyrotoxicosis")
        model = case_model(thyroid)
        bodies = {item["label"]: item["body"] for item in released(model)}
        counts = {row["code"]: row["value"] for row in bodies["Full blood count"]["measurements"]}
        self.assertGreater(counts["haemoglobin"], 110)
        self.assertGreater(counts["platelets"], 140)
        thyroid_rows = {row["code"]: row["value"]
                        for row in bodies["Thyroid function"]["measurements"]}
        self.assertLess(thyroid_rows["thyrotropin"], 0.4)

    def test_every_panel_answers_for_every_case(self):
        for seed in SEEDS:
            model = case_model(seed)
            for item in released(model):
                self.assertTrue(item["body"]["measurements"] or item["body"].get("qualitative"),
                                item["label"])


class EvidenceTest(unittest.TestCase):
    def test_every_diagnosis_has_a_pathway(self):
        self.assertEqual(set(evidence.PATHWAYS), set(catalogue.ALL_DIAGNOSES))

    def test_every_case_can_be_proved_from_released_evidence(self):
        """A case whose answer cannot be shown cannot be graded fairly."""
        for seed in SEEDS:
            model = case_model(seed)
            roles = evidence.evidence_roles(released(model), model["sex"])
            condition = model["phenotype"]["condition"]
            unmet = [description for description, required in evidence.PATHWAYS[condition]
                     if not roles & required]
            self.assertEqual(unmet, [], condition)

    def test_roles_are_read_from_codes_not_display_labels(self):
        model = case_model(next(seed for seed in range(200)
                                if case_model(seed)["phenotype"]["condition"] == "acute_hepatitis"))
        items = released(model)
        before = evidence.evidence_roles(items, model["sex"])
        self.assertIn("high_alanine_aminotransferase", before)
        for item in items:
            item["label"] = "Renamed panel"
            for row in item["body"]["measurements"]:
                row["name"] = "Renamed measurement"
                row["unit"] = row["unit"].replace("µ", "u")
        self.assertEqual(evidence.evidence_roles(items, model["sex"]), before)

    def test_a_measurement_without_a_code_contributes_nothing(self):
        model = case_model(0)
        items = released(model)
        for item in items:
            for row in item["body"]["measurements"]:
                row.pop("code", None)
            for row in item["body"].get("qualitative", []):
                row.pop("code", None)
        self.assertEqual(evidence.evidence_roles(items, model["sex"]), set())


class InterviewTest(unittest.TestCase):
    def test_the_patient_can_answer_every_topic(self):
        """The newer families answered "I'm not sure" to most of the standard topics."""
        for seed in SEEDS:
            model = case_model(seed)
            knowledge = patient.knowledge_for(model)
            self.assertEqual(sorted(knowledge), sorted(clinical.topic_ids(population.VERSION)))
            unsure = [topic for topic, fact in knowledge.items()
                      if fact["certainty"] == "unknown" and topic != "unknown"]
            self.assertEqual(unsure, [], model["phenotype"]["condition"])

    def test_what_the_patient_says_cannot_contradict_the_examination(self):
        for seed in SEEDS:
            model = case_model(seed)
            state = population.values(model)
            report = patient.knowledge_for(model)["jaundice"]["text"]
            findings = whole_body_examination(model, "general")
            visible = "Jaundice: absent" not in " ".join(findings)
            self.assertEqual(visible, state["symptom_jaundice"] >= 0.15,
                             (model["phenotype"]["condition"], report))

    def test_the_onset_comes_from_the_mechanism_that_is_acting(self):
        model = case_model(next(seed for seed in range(200) if case_model(seed)["phenotype"]
                                ["condition"] == "chronic_kidney_disease"))
        onset = patient.knowledge_for(model)["onset"]["text"]
        self.assertTrue("month" in onset or "year" in onset, onset)
        acute = case_model(next(seed for seed in range(200) if case_model(seed)["phenotype"]
                                ["condition"] == "diabetic_ketoacidosis"))
        acute_onset = patient.knowledge_for(acute)["onset"]["text"]
        self.assertTrue("hour" in acute_onset or "day" in acute_onset, acute_onset)


@contextmanager
def corrected_model(factor, *, flip_symptom=None):
    """Stand in for a later correction to the physiological model.

    `flip_symptom` stands for a corrected threshold, which is what moves the
    patient's own answers and an examination's findings rather than a number.
    """
    import body_model

    original = body_model.evaluate

    def corrected(mechanisms, baselines=None):
        composition = original(mechanisms, baselines)
        values = dict(composition.values)
        values["haemoglobin"] = values["haemoglobin"] * factor
        if flip_symptom is not None:
            values[flip_symptom[0]] = flip_symptom[1]
        return type(composition)(**{**composition.__dict__, "values": values}) if hasattr(
            composition, "__dict__") else composition._replace(values=values)

    body_model.evaluate = corrected
    try:
        yield
    finally:
        body_model.evaluate = original


def whole_body_examination(model, exam_id):
    values = patient.snapshot(model, "p", "cv", 0, 0)["values"]
    body, _ = whole_body.examine(values, exam_id)
    return body["findings"]


class NormalValuesTest(unittest.TestCase):
    """Every well person used to share the model's own defaults."""

    WIDE_SEEDS = range(300)

    def test_an_untouched_value_differs_from_patient_to_patient(self):
        """An identical normal value is a free clue that an organ is innocent."""
        seen = {}
        for seed in self.WIDE_SEEDS:
            values = population.values(case_model(seed))
            for code in ("thyrotropin", "white_cells", "platelets",
                         "alanine_aminotransferase", "haemoglobin"):
                seen.setdefault(code, set()).add(round(values[code], 2))
        for code, distinct in seen.items():
            self.assertGreater(len(distinct), len(self.WIDE_SEEDS) // 2, code)

    def test_a_set_point_stays_inside_its_reference_interval(self):
        """A normal value drawn outside the range would read as the disease."""
        for seed in self.WIDE_SEEDS:
            model = case_model(seed)
            points = population.set_points(seed, model["sex"])
            self.assertEqual(set(points), set(population._SET_POINTS))
            for key, value in points.items():
                interval = population._SET_POINTS[key]
                low, _usual, high = (interval[model["sex"]] if isinstance(interval, dict)
                                     else interval)
                self.assertLessEqual(low, value, key)
                self.assertLessEqual(value, high, key)

    def test_the_same_seed_draws_the_same_person(self):
        """The set-points are derived, not stored, so they must not drift."""
        for seed in (0, 17, 204):
            model = case_model(seed)
            self.assertEqual(population.set_points(seed, model["sex"]),
                             population.set_points(seed, model["sex"]))
            self.assertEqual(population.values(model)["thyrotropin"],
                             population.values(case_model(seed))["thyrotropin"])

    def test_sex_moves_the_normal_values_that_differ_by_sex(self):
        points = population.set_points(5, "female"), population.set_points(5, "male")
        for key in ("baseline_haemoglobin", "baseline_creatinine", "baseline_ferritin",
                    "baseline_alanine_aminotransferase"):
            self.assertLess(points[0][key], points[1][key], key)


class ProvabilityTest(unittest.TestCase):
    """A case the player cannot prove cannot be graded, whoever the patient is."""

    def test_every_drawn_case_can_be_proved(self):
        for seed in range(300):
            model = case_model(seed)
            condition = model["phenotype"]["condition"]
            roles = evidence.evidence_roles(released(model), model["sex"])
            unmet = [description for description, required in evidence.PATHWAYS[condition]
                     if not roles & required]
            self.assertEqual(unmet, [], (seed, condition))

    def test_the_generator_and_the_grader_agree(self):
        """One set of rules, read from the body and from what was released."""
        for seed in range(60):
            model = case_model(seed)
            state = population.values(model)
            self.assertEqual(evidence.roles_from_state(state, model["sex"]),
                             evidence.evidence_roles(released(model), model["sex"]),
                             seed)

    def test_severity_is_only_raised_as_far_as_the_catalogue_allows(self):
        raised = 0
        for seed in range(300):
            model = case_model(seed)
            condition = catalogue.BY_ID[model["phenotype"]["condition"]]
            for name, severity in model["pathologies"].items():
                low, high = condition.mechanisms[name]
                self.assertLessEqual(severity, high, (seed, name))
                self.assertGreaterEqual(severity, low, (seed, name))
                drawn = population._draw(seed, "severity:" + name, low, high)
                if severity > drawn + 1e-9:
                    raised += 1
                    self.assertIn(name, condition.defining, (seed, name))
        # A safety net, not the normal path: a drawn severity is kept wherever
        # that patient's own normal values still let the answer be shown.
        self.assertLess(raised, 30)

    def test_a_case_that_cannot_be_proved_is_escalated(self):
        """Without the escalation these patients would be ungradable."""
        unprovable = 0
        for seed in range(300):
            model = case_model(seed)
            condition = catalogue.BY_ID[model["phenotype"]["condition"]]
            drawn = {name: population._draw(seed, "severity:" + name, low, high)
                     for name, (low, high) in condition.mechanisms.items()}
            if drawn == dict(model["pathologies"]):
                continue
            as_drawn = dict(model, pathologies=drawn)
            if evidence.unmet_pathways(condition.condition_id,
                                       population.values(as_drawn), model["sex"]):
                unprovable += 1
        self.assertGreater(unprovable, 0)


class DisplayTest(unittest.TestCase):
    """What the player actually reads. Playing the game is what found these."""

    def test_the_diagnosis_list_offers_each_condition_once(self):
        model = case_model(0)
        offered = clinical.diagnosis_catalog_for(model)
        labels = list(offered.values())
        self.assertEqual(sorted(labels), sorted(set(labels)))
        # The original nine labels are not merged in beside the catalogue, so
        # neither iron deficiency anaemia nor pneumonia is listed twice, and
        # "Heart failure" no longer sits next to "Systolic heart failure".
        self.assertNotIn("pneumonia", offered)
        self.assertNotIn("heart_failure", offered)
        self.assertEqual(set(offered), set(catalogue.ALL_DIAGNOSES))
        self.assertIn(catalogue.UNRESOLVED, offered)
        for seed in SEEDS:
            self.assertIn(case_model(seed)["phenotype"]["condition"], offered)

    def test_urea_is_reported_in_one_unit(self):
        model = case_model(11)
        rows = {}
        for item in released(model):
            for row in item["body"]["measurements"]:
                if row["code"] in ("urea", "urea_nitrogen"):
                    rows.setdefault(row["code"], set()).add((row["value"], row["unit"]))
        self.assertEqual(set(rows), {"urea"})
        self.assertEqual(len(rows["urea"]), 1, "the same patient reported two ureas")
        self.assertEqual(next(iter(rows["urea"]))[1], "mmol/L")
        # The role that reads it moved with it, or a raised urea would vanish.
        high = next(seed for seed in range(200) if case_model(seed)["phenotype"]["condition"]
                    == "chronic_kidney_disease")
        roles = evidence.evidence_roles(released(case_model(high)), case_model(high)["sex"])
        self.assertIn("high_urea", roles)

    def test_every_examination_finding_is_written_for_a_reader(self):
        for seed in SEEDS:
            model = case_model(seed)
            values = patient.snapshot(model, "p", "cv", 0, 0)["values"]
            for exam_id in whole_body.EXAMS:
                body, _ = whole_body.examine(values, exam_id)
                for line in body["findings"][:-1]:
                    label = line.split(":")[0]
                    with self.subTest(exam=exam_id, line=line):
                        # No internal name, and no unit buried in the label.
                        self.assertNotIn("_", label)
                        self.assertFalse(label.endswith((" mmhg", " seconds", " cm")))
                        self.assertEqual(label, label.strip())
                        self.assertTrue(label[0].isupper())

    def test_a_measured_finding_carries_its_unit(self):
        model = case_model(0)
        values = patient.snapshot(model, "p", "cv", 0, 0)["values"]
        lines = []
        for exam_id in ("general", "cardiovascular", "respiratory"):
            body, _ = whole_body.examine(values, exam_id)
            lines.extend(body["findings"])
        for expected in ("Capillary refill: ", " s", "Postural systolic drop: ", " mmHg",
                         "Respiratory rate: ", " breaths/min", "Oxygen saturation: ", " %"):
            self.assertTrue(any(expected in line for line in lines), expected)

    def test_the_added_sound_over_the_chest_is_named(self):
        """A wheeze and crackles are different findings, not both "widespread"."""
        sounds = {}
        for condition in ("acute_asthma", "systolic_heart_failure"):
            seed = next(seed for seed in range(200)
                        if case_model(seed)["phenotype"]["condition"] == condition)
            model = case_model(seed)
            values = patient.snapshot(model, "p", "cv", 0, 0)["values"]
            body, _ = whole_body.examine(values, "respiratory")
            sounds[condition] = next(line for line in body["findings"] if "Added sounds" in line)
        self.assertIn("wheeze", sounds["acute_asthma"])
        self.assertIn("crackles", sounds["systolic_heart_failure"])

    def test_the_card_says_what_the_patient_came_in_with(self):
        generic = 0
        for seed in SEEDS:
            model = case_model(seed)
            complaint = clinical.presentation(model)["chief_complaint"]
            spoken = patient.knowledge_for(model)["presenting"]["text"]
            with self.subTest(condition=model["phenotype"]["condition"]):
                if "not felt right" in spoken:
                    generic += 1
                    continue
                self.assertNotIn("cause not yet established", complaint)
                self.assertTrue(complaint[0].isupper())
                self.assertFalse(complaint.endswith("."))
        self.assertLess(generic, len(SEEDS) // 2)


class PlaythroughTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "whole-body.sqlite3"
        self.auth = SQLiteAuthority(self.path, player_safe=True)
        self.actor = Actor("fictional-learner")
        self.serial = 0

    def send(self, target, revision, kind, payload):
        self.serial += 1
        receipt = self.auth.execute(self.actor, Command(str(self.serial), target, revision,
                                                        kind, payload))
        self.assertEqual(receipt.status, "committed", receipt)
        return receipt

    def open(self, seed):
        receipt = self.send("catalog", None, "generate_clinical_case",
                            {"seed": seed, "model_version": population.VERSION})
        self.play = "whole-body-" + str(seed)
        self.send("case:" + receipt.data["case_id"], None, "start_playthrough",
                  {"playthrough_id": self.play})

    def view(self):
        return self.auth.project(self.actor, self.play)

    def command(self, kind, payload):
        return self.send(self.play, self.view().revision, kind, payload)

    def test_a_case_plays_through_to_a_correct_answer(self):
        seed = next(seed for seed in range(200)
                    if case_model(seed)["phenotype"]["condition"] == "thyrotoxicosis")
        self.open(seed)
        self.command("ask_patient", {"question": "What brings you in, and how long for?"})
        self.assertEqual(self.view().data["dialogue_history"][-1]["fact_refs"],
                         ["presenting", "onset"])
        self.command("clinical_examine", {"exam_id": "general"})
        for panel in ("wb_thyroid_function", "wb_cbc"):
            self.command("order_clinical_investigation", {"test_id": panel})
        self.command("wait", {"duration_ms": 7200000})
        reports = [item for item in self.view().data["clinical"]["evidence"]
                   if item["kind"] == "investigation"]
        self.assertEqual(len(reports), 2)
        # Reopening the database must not change a thing.
        before = self.view()
        self.auth = SQLiteAuthority(self.path, player_safe=True)
        self.assertEqual(self.view(), before)
        self.command("submit_diagnosis", {"leading_diagnosis": "thyrotoxicosis",
                                          "differential": ["thyrotoxicosis"],
                                          "concurrent_diagnoses": [],
                                          "evidence_ids": [item["id"] for item in reports]})
        debrief = self.view().data["debrief"]
        self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"], "correct")

    def test_a_saved_encounter_survives_a_change_to_the_model(self):
        """A released result is verified through its own chain, not recomputed.

        Recomputing the patient on load made every saved game a hostage to the
        physiological model: a three per cent change to one quantity turned a
        finished encounter into `restore_blocked`.
        """
        self.open(3)
        self.command("order_clinical_investigation", {"test_id": "wb_cbc"})
        self.command("wait", {"duration_ms": 7200000})
        self.assertEqual(self.view().status, "active")
        play = self._play_record()
        order_id, order = self._first_order(play)
        released_before = dict(order["capture"]["body"]["measurements"][0])
        stored_before = dict(play["shared_patient"]["values"]["state.wb_haemoglobin"])

        with corrected_model(1.03):
            # The live graph correction cannot change the pinned v18 model.
            recomputed = patient.snapshot(play["_private_case"]["clinical_model"],
                                          play["playthrough_id"], play["case_version_id"],
                                          play["elapsed_ms"], play["revision"])
            self.assertEqual(recomputed["values"]["state.wb_haemoglobin"], stored_before)
            # The save is still valid, and what was released stays released.
            patient.validate(play)
            lab.validate_capture(play, order_id, order)
            self.assertEqual(self.view().status, "active")
        self.assertEqual(order["capture"]["body"]["measurements"][0], released_before)
        self.assertEqual(play["shared_patient"]["values"]["state.wb_haemoglobin"], stored_before)

    def _play_record(self):
        from contextlib import closing

        with closing(self.auth._connect()) as connection:
            connection.execute("BEGIN")
            return self.auth._load_state(connection)["plays"][self.play]

    def _first_order(self, play):
        order_id, order = next(iter(play["clinical"]["orders"].items()))
        return order_id, order

    def test_history_and_examinations_survive_a_change_to_the_model(self):
        """The catalogue's saves hold answers and findings, not only numbers."""
        self.open(5)
        self.command("ask_patient", {"question": "Are you short of breath?"})
        self.command("clinical_examine", {"exam_id": "general"})
        self.command("order_clinical_investigation", {"test_id": "wb_cbc"})
        self.command("wait", {"duration_ms": 7200000})
        before = self.view()
        self.assertEqual({item["kind"] for item in before.data["clinical"]["evidence"]},
                         {"interview", "examination", "investigation"})
        with corrected_model(1.03, flip_symptom=("symptom_dyspnoea", 0.9)):
            self.auth = SQLiteAuthority(self.path, player_safe=True)
            self.assertEqual(self.view().status, "active")
            self.assertEqual(self.view().data["clinical"]["evidence"],
                             before.data["clinical"]["evidence"])
            self.assertEqual(self.view().data["dialogue_history"],
                             before.data["dialogue_history"])

    def test_a_tampered_result_is_still_refused(self):
        self.open(3)
        self.command("order_clinical_investigation", {"test_id": "wb_cbc"})
        self.command("wait", {"duration_ms": 7200000})
        play = self._play_record()
        order_id, order = self._first_order(play)
        order["capture"]["body"]["measurements"][0]["value"] = 42.0
        with self.assertRaises(ValueError):
            lab.validate_capture(play, order_id, order)

    def test_a_tampered_patient_is_still_refused(self):
        self.open(3)
        self.command("wait", {"duration_ms": 600000})
        play = self._play_record()
        play["shared_patient"]["values"]["state.wb_haemoglobin"]["value"] = 42.0
        with self.assertRaises(ValueError):
            patient.validate(play)
        play = self._play_record()
        play["shared_patient"]["profile"]["age"] = 99
        with self.assertRaises(ValueError):
            patient.validate(play)


if __name__ == "__main__":
    unittest.main()
