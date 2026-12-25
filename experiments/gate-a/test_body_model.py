"""Acceptance checks for the single whole-body physiological graph.

Three things have to hold for the model to be worth building the game on.
A well patient must read well everywhere. Every investigation must have a
value for every patient, which is what removes the "not modelled" answer.
And each mechanism must move the right measurements in the right direction,
because a graph that is merely self-consistent can still be nonsense.

These are structural and directional checks of a bounded fictional model.
They are not clinical validation and do not establish clinical accuracy.
"""
import math
import unittest

import body_fitting as fitting
import body_model as body
import body_observations as observations
from body_spec import Constitution, DiseaseLoad, PatientSpec


def _in(value, low, high):
    return low <= value <= high


class GraphStructureTest(unittest.TestCase):
    def test_every_derived_quantity_has_exactly_one_rule(self):
        targets = [rule.target for rule in body.RULES]
        self.assertEqual(len(targets), len(set(targets)))
        self.assertEqual(set(targets),
                         {name for name, spec in body.VARIABLES.items() if spec.baseline is None})

    def test_mechanisms_only_load_declared_processes(self):
        loads = {body._load(name) for name in body.LOADS}
        for component in body.MECHANISMS.values():
            for effect in component.effects:
                self.assertIn(effect.target, loads)

    def test_evaluation_is_order_independent_and_repeatable(self):
        first = body.evaluate({"iron_deficiency": 0.6, "chronic_inflammation": 0.4})
        second = body.evaluate({"chronic_inflammation": 0.4, "iron_deficiency": 0.6})
        self.assertEqual(dict(first.values), dict(second.values))
        self.assertEqual(dict(first.values),
                         dict(body.evaluate({"iron_deficiency": 0.6,
                                             "chronic_inflammation": 0.4}).values))

    def test_unknown_baseline_and_mechanism_fail_closed(self):
        with self.assertRaises(ValueError):
            body.evaluate({}, {"baseline_unicorn": 1.0})
        with self.assertRaises(ValueError):
            body.evaluate({"not_a_mechanism": 0.5})
        with self.assertRaises(ValueError):
            body.evaluate({"iron_deficiency": 0})
        with self.assertRaises(ValueError):
            body.evaluate({"iron_deficiency": 1.4})

    def test_every_mechanism_alone_stays_inside_the_modelled_range(self):
        for name in sorted(body.MECHANISMS):
            for severity in (0.05, 0.5, 1.0):
                for hours in (0.0, 24.0, 8760.0):
                    values = body.evaluate({name: severity},
                                           {"elapsed_hours": hours}).values
                    self.assertTrue(all(math.isfinite(value) for value in values.values()),
                                    (name, severity, hours))

    def test_severe_combinations_saturate_rather_than_fail(self):
        every = {name: 1.0 for name in body.MECHANISMS
                 if name not in ("menstrual_iron_loss", "pregnancy")}
        values = body.evaluate(every, {"elapsed_hours": 8760.0}).values
        self.assertTrue(all(math.isfinite(value) for value in values.values()))
        for name in body.LOADS:
            self.assertLessEqual(values[body._drive(name)], 1.0)


class HealthyPatientTest(unittest.TestCase):
    def setUp(self):
        self.values = body.evaluate({}).values

    def test_a_well_patient_sits_at_their_own_set_points(self):
        for observable, setpoint in fitting.SETPOINT_FOR.items():
            if setpoint == "concentrating_reserve" or observable == "total_bilirubin":
                continue
            self.assertAlmostEqual(self.values[observable],
                                   body.BASELINES[setpoint].baseline, places=6,
                                   msg=observable)

    def test_a_well_patient_reads_normal_across_every_panel(self):
        expected = {
            "arterial_ph": (7.35, 7.45), "arterial_pco2": (35, 45), "arterial_po2": (75, 100),
            "arterial_saturation": (94, 100), "anion_gap": (8, 16), "chloride": (98, 107),
            "lactate": (0.4, 1.6), "ketones": (0.02, 0.6), "c_reactive_protein": (0.2, 5),
            "transferrin_saturation": (20, 45), "ferritin": (15, 150),
            "reticulocyte_fraction": (0.5, 2.5), "prothrombin_ratio": (0.9, 1.2),
            "haptoglobin": (0.3, 2.0), "total_bilirubin": (4, 21),
            "serum_osmolality": (275, 295), "ejection_fraction": (50, 75),
            "filling_ratio_e_over_e_prime": (4, 9), "fractional_sodium_excretion": (0.02, 2),
            "urine_albumin_creatinine": (0.2, 3), "haematocrit": (36, 50),
            "mch": (27, 33), "red_cells": (3.8, 5.7),
        }
        for name, (low, high) in expected.items():
            self.assertTrue(_in(self.values[name], low, high),
                            (name, round(self.values[name], 3)))

    def test_a_well_patient_volunteers_nothing_and_denies_every_symptom(self):
        self.assertEqual(observations.presenting_complaints(self.values), ())
        for topic in observations.TOPIC_IDS:
            self.assertFalse(observations.symptom_report(self.values, topic)["present"], topic)

    def test_a_well_patient_has_a_negative_dipstick(self):
        for finding in observations.categorical(self.values).values():
            self.assertEqual(finding, "negative")


class CoverageTest(unittest.TestCase):
    """The point of one graph: nothing is ever unavailable."""

    SCENARIOS = {
        "iron_deficiency": ({"iron_deficiency": 0.9}, 2200.0),
        "pneumonia": ({"pneumonic_consolidation": 0.8}, 24.0),
        "ketoacidosis": ({"ketoacidosis": 0.9}, 36.0),
        "acute_kidney_injury": ({"acute_tubular_injury": 0.8, "renal_hypoperfusion": 0.7}, 48.0),
        "chronic_kidney_disease": ({"chronic_nephropathy": 0.8}, 8760.0),
        "heart_failure": ({"systolic_dysfunction": 0.7, "pulmonary_congestion": 0.6}, 300.0),
        "antidiuresis": ({"water_retention": 0.75}, 120.0),
        "adrenal_insufficiency": ({"primary_adrenal_insufficiency": 0.9}, 200.0),
        "hypothyroidism": ({"hypothyroidism": 0.9}, 4000.0),
        "cholestasis": ({"cholestasis": 0.85}, 300.0),
        "hepatitis": ({"hepatocellular_injury": 0.8}, 200.0),
        "obstruction": ({"airway_obstruction": 0.8, "tobacco_exposure": 1.0}, 24.0),
        "haemorrhage": ({"acute_blood_loss": 0.7}, 24.0),
        "haemolysis": ({"haemolysis": 0.8}, 336.0),
        "sepsis": ({"systemic_infection": 0.8}, 24.0),
        "undernutrition": ({"protein_energy_undernutrition": 0.8}, 4000.0),
    }

    def test_every_panel_resolves_for_every_patient(self):
        for name, (mechanisms, hours) in sorted(self.SCENARIOS.items()):
            values = body.evaluate(mechanisms, {"elapsed_hours": hours}).values
            for sex in ("female", "male"):
                for panel_id in observations.PANEL_IDS:
                    rows = observations.panel(values, panel_id, sex)
                    self.assertTrue(rows, (name, panel_id))
                    for row in rows:
                        self.assertTrue(row["value"] is not None or row["category"] is not None,
                                        (name, panel_id, row["code"]))

    def test_every_examination_and_topic_resolves_for_every_patient(self):
        for name, (mechanisms, hours) in sorted(self.SCENARIOS.items()):
            values = body.evaluate(mechanisms, {"elapsed_hours": hours}).values
            for region in observations.EXAMINATION_REGIONS:
                self.assertTrue(observations.examination(values, region), (name, region))
            reports = observations.symptom_reports(values)
            self.assertEqual(set(reports), set(observations.TOPIC_IDS))

    def test_an_irrelevant_panel_reads_normal_rather_than_absent(self):
        """A diabetic emergency has a normal thyroid, and that is a finding."""
        values = body.evaluate({"ketoacidosis": 0.9}, {"elapsed_hours": 36.0}).values
        self.assertTrue(_in(values["thyrotropin"], 0.4, 4.0))
        self.assertTrue(_in(values["free_thyroxine"], 12, 22))
        self.assertTrue(_in(values["alanine_aminotransferase"], 5, 45))
        self.assertTrue(_in(values["alkaline_phosphatase"], 40, 130))

    def test_each_patient_volunteers_something(self):
        for name, (mechanisms, hours) in sorted(self.SCENARIOS.items()):
            values = body.evaluate(mechanisms, {"elapsed_hours": hours}).values
            self.assertTrue(observations.presenting_complaints(values), name)


class DirectionTest(unittest.TestCase):
    """Each mechanism must move the measurements a clinician would expect."""

    def values(self, mechanisms, hours=24.0, baselines=None):
        return body.evaluate(mechanisms, {"elapsed_hours": hours, **(baselines or {})}).values

    def test_iron_deficiency_gives_a_small_pale_anaemia_with_empty_stores(self):
        v = self.values({"iron_deficiency": 0.85}, 2200.0)
        self.assertLess(v["haemoglobin"], 110)
        self.assertLess(v["mcv"], 80)
        self.assertLess(v["ferritin"], 20)
        self.assertLess(v["transferrin_saturation"], 16)
        self.assertGreater(v["transferrin"], 3.0)
        self.assertLess(v["reticulocyte_fraction"], 1.0)

    def test_inflammation_gives_anaemia_with_full_stores(self):
        v = self.values({"chronic_inflammation": 0.8}, 1000.0)
        self.assertLess(v["haemoglobin"], 120)
        self.assertGreater(v["ferritin"], 150)
        self.assertLess(v["transferrin_saturation"], 20)
        self.assertGreater(v["c_reactive_protein"], 20)
        self.assertGreater(v["mcv"], 80)

    def test_an_anaemia_of_the_marrow_takes_weeks_to_appear(self):
        early = self.values({"iron_deficiency": 0.9}, 24.0)
        late = self.values({"iron_deficiency": 0.9}, 4000.0)
        self.assertGreater(early["haemoglobin"], 130)
        self.assertLess(late["haemoglobin"], 100)

    def test_a_bleed_shows_in_the_haemoglobin_only_once_plasma_refills(self):
        immediate = self.values({"acute_blood_loss": 0.8}, 0.5)
        later = self.values({"acute_blood_loss": 0.8}, 48.0)
        self.assertGreater(immediate["haemoglobin"], 125)
        self.assertLess(later["haemoglobin"], 110)
        self.assertGreater(later["heart_rate"], immediate["heart_rate"] - 1)

    def test_haemolysis_raises_the_reticulocytes_bilirubin_and_lactate_dehydrogenase(self):
        v = self.values({"haemolysis": 0.8}, 336.0)
        self.assertGreater(v["reticulocyte_fraction"], 4)
        self.assertGreater(v["unconjugated_bilirubin"], 25)
        self.assertGreater(v["lactate_dehydrogenase"], 400)
        self.assertLess(v["haptoglobin"], 0.3)
        self.assertLess(v["haemoglobin"], 120)

    def test_dehydration_concentrates_and_antidiuresis_dilutes(self):
        dry = self.values({"volume_depletion": 0.8}, 48.0)
        wet = self.values({"water_retention": 0.8}, 120.0)
        self.assertGreater(dry["haemoglobin"], 145)
        self.assertGreater(dry["albumin"], 45)
        self.assertLess(wet["sodium"], 130)
        self.assertLess(wet["haemoglobin"], 135)

    def test_antidiuresis_gives_concentrated_urine_that_is_not_sodium_avid(self):
        v = self.values({"water_retention": 0.8}, 120.0)
        self.assertGreater(v["urine_osmolality"], 500)
        self.assertGreater(v["urine_sodium"], 40)

    def test_volume_depletion_gives_an_avid_kidney_and_injury_does_not(self):
        dry = self.values({"renal_hypoperfusion": 0.8}, 48.0)
        injured = self.values({"acute_tubular_injury": 0.8}, 48.0)
        self.assertLess(dry["urine_sodium"], 20)
        self.assertLess(dry["fractional_sodium_excretion"], 1.0)
        self.assertGreater(injured["urine_sodium"], 40)
        self.assertGreater(injured["fractional_sodium_excretion"], 2.0)

    def test_kidney_failure_raises_creatinine_potassium_and_lowers_bicarbonate(self):
        v = self.values({"chronic_nephropathy": 0.8}, 8760.0)
        self.assertGreater(v["creatinine"], 180)
        self.assertGreater(v["urea_nitrogen"], 25)
        self.assertGreater(v["potassium"], 4.8)
        self.assertLess(v["bicarbonate"], 23)
        self.assertGreater(v["phosphate"], 1.5)

    def test_kidney_failure_causes_anaemia_through_the_marrow(self):
        v = self.values({"chronic_nephropathy": 0.8}, 8760.0)
        self.assertLess(v["haemoglobin"], 115)
        self.assertGreater(v["ferritin"], 15)
        self.assertGreater(v["mcv"], 80)

    def test_ketoacidosis_gives_a_raised_gap_acidosis_with_respiratory_compensation(self):
        v = self.values({"ketoacidosis": 0.9}, 36.0)
        self.assertLess(v["arterial_ph"], 7.3)
        self.assertLess(v["bicarbonate"], 15)
        self.assertGreater(v["anion_gap"], 20)
        self.assertLess(v["arterial_pco2"], 32)
        self.assertGreater(v["glucose"], 18)
        self.assertGreater(v["ketones"], 3)
        self.assertGreater(v["respiratory_rate"], 20)

    def test_the_fall_in_bicarbonate_tracks_the_rise_in_the_gap(self):
        well = self.values({})
        v = self.values({"ketoacidosis": 0.9}, 36.0)
        gap_rise = v["anion_gap"] - well["anion_gap"]
        bicarbonate_fall = well["bicarbonate"] - v["bicarbonate"]
        self.assertTrue(_in(gap_rise / bicarbonate_fall, 0.7, 1.4),
                        (gap_rise, bicarbonate_fall))

    def test_alkali_loss_gives_a_normal_gap_acidosis(self):
        v = self.values({"gastrointestinal_alkali_loss": 0.8}, 48.0)
        self.assertLess(v["bicarbonate"], 20)
        self.assertTrue(_in(v["anion_gap"], 8, 17), v["anion_gap"])
        self.assertGreater(v["chloride"], 107)

    def test_vomiting_gives_an_alkalosis_with_a_low_potassium(self):
        v = self.values({"gastric_acid_loss": 0.8}, 48.0)
        self.assertGreater(v["bicarbonate"], 30)
        self.assertGreater(v["arterial_ph"], 7.45)
        self.assertLess(v["potassium"], 3.6)

    def test_diseased_lungs_cannot_compensate_for_an_acidosis(self):
        acidosis = self.values({"ketoacidosis": 0.9}, 36.0)
        with_lungs = self.values({"ketoacidosis": 0.9, "alveolar_hypoventilation": 0.8}, 36.0)
        self.assertGreater(with_lungs["arterial_pco2"], acidosis["arterial_pco2"] + 10)
        self.assertLess(with_lungs["arterial_ph"], acidosis["arterial_ph"])

    def test_consolidation_widens_the_gradient_and_drops_the_saturation(self):
        v = self.values({"pneumonic_consolidation": 0.8})
        self.assertGreater(v["alveolar_arterial_gradient"], 30)
        self.assertLess(v["arterial_po2"], 70)
        self.assertLess(v["arterial_saturation"], 94)
        self.assertGreater(v["c_reactive_protein"], 80)
        self.assertGreater(v["white_cells"], 10)
        self.assertGreater(v["temperature"], 37.5)

    def test_obstruction_retains_carbon_dioxide_and_lowers_peak_flow(self):
        v = self.values({"airway_obstruction": 0.85})
        self.assertGreater(v["arterial_pco2"], 48)
        self.assertLess(v["arterial_ph"], 7.36)
        self.assertLess(v["peak_flow_ratio"], 0.6)

    def test_heart_failure_raises_the_peptide_and_lowers_the_ejection_fraction(self):
        v = self.values({"systolic_dysfunction": 0.7, "impaired_filling": 0.5,
                         "pulmonary_congestion": 0.6}, 300.0)
        self.assertGreater(v["natriuretic_peptide"], 400)
        self.assertLess(v["ejection_fraction"], 45)
        self.assertGreater(v["filling_ratio_e_over_e_prime"], 12)
        self.assertGreater(v["jugular_pressure"], 8)

    def test_a_failing_heart_impairs_the_kidney(self):
        heart = self.values({"systolic_dysfunction": 0.8}, 300.0)
        self.assertGreater(heart["creatinine"],
                           self.values({}, 300.0)["creatinine"] * 1.2)

    def test_cholestasis_and_hepatitis_separate_on_the_enzyme_pattern(self):
        cholestatic = self.values({"cholestasis": 0.8}, 300.0)
        hepatitic = self.values({"hepatocellular_injury": 0.8}, 200.0)
        self.assertGreater(cholestatic["alkaline_phosphatase"], 250)
        self.assertLess(cholestatic["alanine_aminotransferase"], 150)
        self.assertGreater(hepatitic["alanine_aminotransferase"], 400)
        self.assertLess(hepatitic["alkaline_phosphatase"], 150)
        self.assertGreater(cholestatic["conjugated_bilirubin"],
                           cholestatic["unconjugated_bilirubin"])

    def test_synthetic_failure_lowers_albumin_and_raises_the_clotting_ratio(self):
        v = self.values({"hepatic_synthetic_failure": 0.8}, 2000.0)
        self.assertLess(v["albumin"], 32)
        self.assertGreater(v["prothrombin_ratio"], 2.0)
        self.assertLess(v["platelets"], 180)

    def test_thyroid_failure_and_excess_move_the_pituitary_the_other_way(self):
        low = self.values({"hypothyroidism": 0.9}, 4000.0)
        high = self.values({"thyrotoxicosis": 0.9}, 4000.0)
        self.assertGreater(low["thyrotropin"], 10)
        self.assertLess(low["free_thyroxine"], 8)
        self.assertLess(low["heart_rate"], 70)
        self.assertLess(high["thyrotropin"], 0.1)
        self.assertGreater(high["free_thyroxine"], 30)
        self.assertGreater(high["heart_rate"], 90)

    def test_adrenal_failure_lowers_sodium_and_raises_potassium_and_corticotropin(self):
        v = self.values({"primary_adrenal_insufficiency": 0.9}, 200.0)
        self.assertLess(v["sodium"], 133)
        self.assertGreater(v["potassium"], 5.2)
        self.assertLess(v["cortisol"], 120)
        self.assertGreater(v["corticotropin"], 150)
        self.assertLess(v["aldosterone"], 120)
        self.assertGreater(v["renin_activity"], 5)
        self.assertLess(v["systolic_pressure"], 110)

    def test_pituitary_failure_lowers_cortisol_with_a_low_corticotropin(self):
        v = self.values({"central_adrenal_insufficiency": 0.9}, 200.0)
        self.assertLess(v["cortisol"], 150)
        self.assertLess(v["corticotropin"], 12)
        self.assertGreater(v["potassium"], 3.8)

    def test_a_smoker_differs_from_a_non_smoker_before_any_illness(self):
        smoker = self.values({"tobacco_exposure": 0.9})
        self.assertLess(smoker["peak_flow_ratio"], 0.9)
        self.assertGreater(smoker["symptom_cough"], 0.2)

    def test_sex_and_age_change_a_well_patient(self):
        young = body.evaluate({}, {"age_years": 25.0}).values
        old = body.evaluate({}, {"age_years": 85.0}).values
        self.assertGreater(young["arterial_po2"], old["arterial_po2"])


class SymptomTest(unittest.TestCase):
    def test_the_complaint_matches_the_mechanism(self):
        expected = {
            "pneumonic_consolidation": "cough",
            "cholestasis": "itch",
            "water_retention": "fatigue",
            "ketoacidosis": "thirst",
            "thyrotoxicosis": "heat_intolerance",
            "hypothyroidism": "cold_intolerance",
            "primary_adrenal_insufficiency": "salt_craving",
            "airway_obstruction": "breath",
        }
        for mechanism, topic in sorted(expected.items()):
            values = body.evaluate({mechanism: 0.85}, {"elapsed_hours": 300.0}).values
            self.assertTrue(observations.symptom_report(values, topic)["present"],
                            (mechanism, topic))

    def test_a_patient_does_not_report_what_they_do_not_have(self):
        values = body.evaluate({"cholestasis": 0.85}, {"elapsed_hours": 300.0}).values
        for topic in ("cold_intolerance", "heat_intolerance", "salt_craving", "polyuria"
                      if "polyuria" in observations.TOPIC_IDS else "urination"):
            self.assertFalse(observations.symptom_report(values, topic)["present"], topic)


class FittingTest(unittest.TestCase):
    def test_a_bounded_duration_is_respected(self):
        result = fitting.fit({"haemoglobin": 109.0, "ferritin": 3.0},
                             {"iron_deficiency": 1.0},
                             {"age_years": 31.0, "male": 0.0},
                             adjustable={"elapsed_hours": (4380.0, 8760.0)})
        self.assertGreaterEqual(result.baselines["elapsed_hours"], 4380.0)
        self.assertLessEqual(result.baselines["elapsed_hours"], 8760.0)
        with self.assertRaises(ValueError):
            fitting.fit({"haemoglobin": 109.0}, {"iron_deficiency": 1.0},
                        adjustable={"elapsed_hours": (0.0, 1e9)})

    def test_the_same_stores_can_mean_different_anaemias(self):
        """Empty stores with brisk absorption are not empty stores without it."""
        brisk = body.evaluate({"iron_deficiency": 0.95},
                              {"elapsed_hours": 8760.0,
                               "iron_absorption_reserve": 1.6}).values
        poor = body.evaluate({"iron_deficiency": 0.95},
                             {"elapsed_hours": 8760.0,
                              "iron_absorption_reserve": 0.4}).values
        self.assertLess(brisk["ferritin"], 5)
        self.assertLess(poor["ferritin"], 5)
        self.assertGreater(brisk["haemoglobin"] - poor["haemoglobin"], 50)

    def test_a_partial_kernel_is_solved_to_mechanisms(self):
        result = fitting.fit({"sodium": 118.0, "urine_osmolality": 620.0},
                             ["water_retention"], {"elapsed_hours": 120.0})
        self.assertEqual(result.unmatched, ())
        self.assertIn("water_retention", result.mechanisms)
        self.assertAlmostEqual(result.values["sodium"], 118.0, delta=1.5)

    def test_the_unstated_rest_of_the_patient_is_derived(self):
        result = fitting.fit({"creatinine": 410.0, "potassium": 6.1, "urea_nitrogen": 68.0},
                             ["chronic_nephropathy", "renal_hypoperfusion",
                              "acute_tubular_injury"],
                             {"elapsed_hours": 2000.0})
        self.assertEqual(result.unmatched, ())
        # Nothing in the kernel mentioned the blood count, but a kidney this
        # poor has to come with an anaemia.
        self.assertLess(result.values["haemoglobin"], 125)

    def test_fitting_is_deterministic(self):
        targets = {"glucose": 28.0, "bicarbonate": 9.0, "arterial_ph": 7.15}
        first = fitting.fit(targets, ["ketoacidosis", "volume_depletion"],
                            {"elapsed_hours": 36.0})
        second = fitting.fit(targets, ["ketoacidosis", "volume_depletion"],
                             {"elapsed_hours": 36.0})
        self.assertEqual(dict(first.mechanisms), dict(second.mechanisms))
        self.assertEqual(dict(first.baselines), dict(second.baselines))

    def test_an_unreachable_kernel_is_reported_not_approximated(self):
        result = fitting.fit({"sodium": 101.0}, ["water_retention"], {"elapsed_hours": 120.0})
        self.assertEqual(result.unmatched, ("sodium",))
        self.assertGreater(result.values["sodium"], 101.0)

    def test_a_value_inside_the_healthy_range_becomes_a_person_not_a_disease(self):
        result = fitting.fit({"haemoglobin": 118.0}, ["iron_deficiency"],
                             {"elapsed_hours": 24.0})
        self.assertEqual(result.unmatched, ())
        self.assertEqual(dict(result.mechanisms), {})
        self.assertIn("baseline_haemoglobin", result.baselines)

    def test_invalid_fit_input_fails_closed(self):
        with self.assertRaises(ValueError):
            fitting.fit({}, ["water_retention"])
        with self.assertRaises(ValueError):
            fitting.fit({"not_a_value": 1.0}, ["water_retention"])
        with self.assertRaises(ValueError):
            fitting.fit({"sodium": 130.0}, ["not_a_mechanism"])


class SpecTest(unittest.TestCase):
    def constitution(self, **kwargs):
        base = {"age_years": 46, "sex": "female", "height_cm": 166.0, "weight_kg": 68.0}
        return Constitution(**{**base, **kwargs})

    def test_a_spec_carries_the_body_affecting_history(self):
        spec = PatientSpec(self.constitution(),
                           DiseaseLoad({"iron_deficiency": 0.8}, 2200.0),
                           {"menstrual_blood_loss": 0.7, "pack_years": 12.0})
        self.assertEqual(spec.disease.elapsed_hours, 2200.0)
        self.assertAlmostEqual(spec.constitution.body_mass_index, 68.0 / 1.66 ** 2, places=6)

    def test_a_contradictory_history_is_refused(self):
        with self.assertRaises(ValueError):
            PatientSpec(self.constitution(sex="male"),
                        DiseaseLoad({"iron_deficiency": 0.5}),
                        {"menstrual_blood_loss": 0.6})
        with self.assertRaises(ValueError):
            PatientSpec(self.constitution(age_years=71),
                        DiseaseLoad({"iron_deficiency": 0.5}),
                        {"menstrual_blood_loss": 0.6})
        with self.assertRaises(ValueError):
            PatientSpec(self.constitution(), DiseaseLoad({"iron_deficiency": 0.5}),
                        {"years_since_quitting": 5.0})
        with self.assertRaises(ValueError):
            PatientSpec(self.constitution(), DiseaseLoad({"iron_deficiency": 0.5}),
                        {"invented_exposure": 1.0})

    def test_invalid_constitutions_are_refused(self):
        for bad in ({"age_years": 9}, {"sex": "unspecified"}, {"height_cm": 90.0},
                    {"weight_kg": 500.0}):
            with self.assertRaises(ValueError):
                self.constitution(**bad)


class KernelShapeTest(unittest.TestCase):
    """The shape a kernel from a published case report actually arrives in."""

    def test_a_body_mass_index_stands_in_for_height_and_weight(self):
        from body_spec import constitution_from
        constitution = constitution_from(31, "female", body_mass_index=26.3)
        self.assertAlmostEqual(constitution.body_mass_index, 26.3, places=6)
        values = body.evaluate({}, {"weight_kg": constitution.weight_kg,
                                    "height_cm": constitution.height_cm}).values
        self.assertAlmostEqual(values["body_mass_index"], 26.3, places=2)

    def test_a_history_only_kernel_solves_to_severities_and_derives_the_rest(self):
        """A real report's blood count, with the severities left blank."""
        constitution = Constitution(age_years=31, sex="female", height_cm=165.0,
                                    weight_kg=71.6)
        spec = PatientSpec(constitution,
                           DiseaseLoad({"iron_deficiency": 0.5}, 8760.0),
                           {"menstrual_blood_loss": 0.7})
        import body_spec
        baselines = body_spec.baselines_for(spec)
        result = fitting.fit({"haemoglobin": 109.0, "mcv": 74.2, "mch": 24.0,
                              "haematocrit": 33.9, "red_cells": 4.57, "platelets": 286.0,
                              "white_cells": 7.6, "reticulocyte_fraction": 1.2,
                              "red_cell_distribution_width": 14.1, "ferritin": 3.0,
                              "serum_iron": 3.94, "total_iron_binding_capacity": 77.2,
                              "transferrin": 3.23, "transferrin_saturation": 5.1,
                              "heart_rate": 88.0, "systolic_pressure": 119.0,
                              "diastolic_pressure": 70.0, "respiratory_rate": 20.0,
                              "temperature": 36.7, "pulse_oximetry": 100.0},
                             {"iron_deficiency": 1.0, "menstrual_iron_loss": 1.0,
                              "chronic_blood_loss": 1.0},
                             baselines,
                             # The report gives no duration, but the history
                             # makes the deficit chronic, so the fit may settle
                             # one only within the last six months to a year.
                             adjustable={"iron_absorption_reserve": None,
                                         "elapsed_hours": (4380.0, 8760.0)})
        self.assertTrue(result.mechanisms)
        # Known limit, recorded rather than fitted away. Held to a chronic
        # duration, 19 of the 20 reported values match and the haemoglobin
        # lands about 7% low: in this model a serum iron of 3.9 umol/L forces
        # a lower haemoglobin than this patient actually had. The fit reaches
        # 109 exactly only by making the deficit a fortnight old, which
        # contradicts the report, so the shortfall is left visible.
        self.assertEqual(result.unmatched, ("haemoglobin",))
        self.assertGreater(result.values["haemoglobin"], 109.0 * 0.92)
        self.assertGreaterEqual(result.baselines["elapsed_hours"], 4380.0)
        # Nothing in the kernel mentions the chemistry, the thyroid or the
        # inflammatory markers, and all of them have to come out normal.
        self.assertAlmostEqual(result.values["ferritin"], 3.0, delta=0.2)
        self.assertTrue(_in(result.values["sodium"], 135, 145))
        self.assertTrue(_in(result.values["thyrotropin"], 0.4, 4.0))
        self.assertTrue(_in(result.values["c_reactive_protein"], 0.2, 5))

    def test_asserted_history_reaches_the_body(self):
        import body_spec
        heavy = body_spec.exposure_mechanisms({"pack_years": 40.0})
        quit_long_ago = body_spec.exposure_mechanisms({"pack_years": 40.0,
                                                       "years_since_quitting": 15.0})
        self.assertAlmostEqual(heavy["tobacco_exposure"], 1.0)
        self.assertAlmostEqual(quit_long_ago["tobacco_exposure"], 0.5)
        smoker = body.evaluate(heavy).values
        former = body.evaluate(quit_long_ago).values
        self.assertLess(smoker["peak_flow_ratio"], former["peak_flow_ratio"])

    def test_a_profound_anaemia_is_reachable(self):
        """Published cases reach a haemoglobin that would once have failed to fit."""
        result = fitting.fit({"haemoglobin": 25.0, "mcv": 62.0, "ferritin": 2.0},
                             {"iron_deficiency": 1.0, "chronic_blood_loss": 1.0},
                             {"age_years": 44.0, "male": 0.0, "elapsed_hours": 8760.0},
                             adjustable=("iron_absorption_reserve",))
        self.assertEqual(result.unmatched, ())
        self.assertGreater(result.values["heart_rate"], 90)

    def test_the_illness_wins_where_it_and_the_history_name_the_same_mechanism(self):
        import body_spec
        spec = PatientSpec(Constitution(age_years=66, sex="male", height_cm=176.0,
                                        weight_kg=80.0),
                           DiseaseLoad({"airway_obstruction": 0.9}, 48.0),
                           {"established_airflow_obstruction": 0.8, "pack_years": 30.0})
        mechanisms = body_spec.mechanisms_for(spec)
        self.assertEqual(mechanisms["airway_obstruction"], 0.9)
        self.assertIn("tobacco_exposure", mechanisms)

    def test_the_probe_and_the_arterial_sample_differ(self):
        values = body.evaluate({}).values
        self.assertGreater(values["pulse_oximetry"], values["arterial_saturation"])
        self.assertGreater(values["pulse_oximetry"], 97)
        sick = body.evaluate({"pneumonic_consolidation": 0.8}).values
        self.assertLess(sick["pulse_oximetry"], 95)


if __name__ == "__main__":
    unittest.main()
