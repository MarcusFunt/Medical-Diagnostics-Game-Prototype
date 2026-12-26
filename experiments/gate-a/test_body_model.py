"""Acceptance checks for the single whole-body physiological graph.

Three things have to hold for the model to be worth building the game on.
A well patient must read well everywhere. Every investigation must have a
value for every patient, which is what removes the "not modelled" answer.
And each mechanism must move the right measurements in the right direction,
because a graph that is merely self-consistent can still be nonsense.

These are structural and directional checks of a bounded fictional model.
They are not clinical validation and do not establish clinical accuracy.
"""
import itertools
import math
import unittest

import body_fitting as fitting
import body_model as body
import body_observations as observations
from body_spec import Constitution, DiseaseLoad, PatientSpec


def clocks(hours, **extra):
    """Every process clock at the same age, plus any other set-point."""
    return {clock: float(hours) for clock in body.CLOCKS} | extra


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
                                           clocks(hours)).values
                    self.assertTrue(all(math.isfinite(value) for value in values.values()),
                                    (name, severity, hours))

    def test_severe_combinations_saturate_rather_than_fail(self):
        every = {name: 1.0 for name in body.MECHANISMS
                 if name not in ("menstrual_iron_loss", "pregnancy")}
        values = body.evaluate(every, clocks(8760.0)).values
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
            values = body.evaluate(mechanisms, clocks(hours)).values
            for sex in ("female", "male"):
                for panel_id in observations.PANEL_IDS:
                    rows = observations.panel(values, panel_id, sex)
                    self.assertTrue(rows, (name, panel_id))
                    for row in rows:
                        self.assertTrue(row["value"] is not None or row["category"] is not None,
                                        (name, panel_id, row["code"]))

    def test_every_examination_and_topic_resolves_for_every_patient(self):
        for name, (mechanisms, hours) in sorted(self.SCENARIOS.items()):
            values = body.evaluate(mechanisms, clocks(hours)).values
            for region in observations.EXAMINATION_REGIONS:
                self.assertTrue(observations.examination(values, region), (name, region))
            reports = observations.symptom_reports(values)
            self.assertEqual(set(reports), set(observations.TOPIC_IDS))

    def test_an_irrelevant_panel_reads_normal_rather_than_absent(self):
        """A diabetic emergency has a normal thyroid, and that is a finding."""
        values = body.evaluate({"ketoacidosis": 0.9}, clocks(36.0)).values
        self.assertTrue(_in(values["thyrotropin"], 0.4, 4.0))
        self.assertTrue(_in(values["free_thyroxine"], 12, 22))
        self.assertTrue(_in(values["alanine_aminotransferase"], 5, 45))
        self.assertTrue(_in(values["alkaline_phosphatase"], 40, 130))

    def test_each_patient_volunteers_something(self):
        for name, (mechanisms, hours) in sorted(self.SCENARIOS.items()):
            values = body.evaluate(mechanisms, clocks(hours)).values
            self.assertTrue(observations.presenting_complaints(values), name)


class DirectionTest(unittest.TestCase):
    """Each mechanism must move the measurements a clinician would expect."""

    def values(self, mechanisms, hours=24.0, baselines=None):
        return body.evaluate(mechanisms, clocks(hours, **(baselines or {}))).values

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

    def test_carbon_dioxide_follows_the_severity_of_the_attack(self):
        """An obstructed patient blows carbon dioxide off until they tire.

        A hypercapnic asthmatic is a patient in danger, so the model must not
        hand one out at every severity. Mild and moderate attacks run low,
        a severe attack returns to normal, which is the ominous finding, and
        only a life-threatening attack retains.
        """
        mild = self.values({"airway_obstruction": 0.35})
        self.assertLess(mild["arterial_pco2"], 39)
        self.assertGreater(mild["arterial_ph"], 7.42)
        moderate = self.values({"airway_obstruction": 0.6})
        self.assertLess(moderate["arterial_pco2"], mild["arterial_pco2"])
        self.assertLess(moderate["peak_flow_ratio"], 0.65)
        severe = self.values({"airway_obstruction": 0.85})
        self.assertGreater(severe["arterial_pco2"], moderate["arterial_pco2"])
        self.assertLess(severe["arterial_pco2"], 42)
        self.assertLess(severe["peak_flow_ratio"], 0.55)
        critical = self.values({"airway_obstruction": 1.0})
        self.assertGreater(critical["arterial_pco2"], 48)
        self.assertLess(critical["arterial_ph"], 7.33)
        self.assertLess(critical["pulse_oximetry"], 85)

    def test_a_tiring_patient_breathes_more_slowly_than_a_fighting_one(self):
        """The rate falls as the attack wins, which is why it is a danger sign."""
        fighting = self.values({"airway_obstruction": 0.75})
        tiring = self.values({"airway_obstruction": 1.0})
        self.assertGreater(fighting["respiratory_rate"], tiring["respiratory_rate"])
        self.assertLess(tiring["arterial_ph"], fighting["arterial_ph"])
        self.assertGreater(tiring["arterial_pco2"], fighting["arterial_pco2"] + 10)

    def test_an_attack_makes_the_patient_breathe_fast_and_the_heart_race(self):
        """Laboured breathing cannot sit beside a resting rate and pulse."""
        well = self.values({})
        attack = self.values({"airway_obstruction": 0.85})
        self.assertGreater(attack["respiratory_rate"], 22)
        self.assertGreater(attack["heart_rate"], well["heart_rate"] + 20)
        self.assertLess(attack["pulse_oximetry"], 93)
        moderate = self.values({"airway_obstruction": 0.5})
        self.assertGreater(moderate["respiratory_rate"], well["respiratory_rate"] + 4)
        self.assertLess(moderate["respiratory_rate"], attack["respiratory_rate"])

    def test_thyroid_excess_races_the_heart_at_rest(self):
        """Hormone acts on the heart itself, not only through oxygen demand."""
        well = self.values({})
        toxic = self.values({"thyrotoxicosis": 1.0}, 2000.0)
        self.assertGreater(toxic["free_thyroxine"], 30)
        self.assertGreater(toxic["heart_rate"], 110)
        self.assertGreater(toxic["heart_rate"], well["heart_rate"] + 35)
        mild = self.values({"thyrotoxicosis": 0.4}, 2000.0)
        self.assertGreater(mild["heart_rate"], well["heart_rate"] + 10)
        self.assertLess(mild["heart_rate"], toxic["heart_rate"])

    def test_a_depressed_respiratory_centre_breathes_slowly(self):
        """The other half of the same fault: a rate that ignored the drive."""
        well = self.values({})
        depressed = self.values({"alveolar_hypoventilation": 0.9})
        self.assertLess(depressed["respiratory_rate"], well["respiratory_rate"] - 4)
        self.assertGreater(depressed["arterial_pco2"], 55)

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
            values = body.evaluate({mechanism: 0.85}, clocks(300.0)).values
            self.assertTrue(observations.symptom_report(values, topic)["present"],
                            (mechanism, topic))

    def test_a_patient_does_not_report_what_they_do_not_have(self):
        values = body.evaluate({"cholestasis": 0.85}, clocks(300.0)).values
        for topic in ("cold_intolerance", "heat_intolerance", "salt_craving", "polyuria"
                      if "polyuria" in observations.TOPIC_IDS else "urination"):
            self.assertFalse(observations.symptom_report(values, topic)["present"], topic)


class FittingTest(unittest.TestCase):
    def test_a_bounded_duration_is_respected(self):
        result = fitting.fit({"haemoglobin": 109.0, "ferritin": 3.0},
                             {"iron_deficiency": 1.0},
                             {"age_years": 31.0, "male": 0.0},
                             adjustable={"marrow_hours": (4380.0, 8760.0)})
        self.assertGreaterEqual(result.baselines["marrow_hours"], 4380.0)
        self.assertLessEqual(result.baselines["marrow_hours"], 8760.0)
        with self.assertRaises(ValueError):
            fitting.fit({"haemoglobin": 109.0}, {"iron_deficiency": 1.0},
                        adjustable={"marrow_hours": (0.0, 1e9)})

    def test_the_same_stores_can_mean_different_anaemias(self):
        """Empty stores with brisk absorption are not empty stores without it."""
        brisk = body.evaluate({"iron_deficiency": 0.95},
                              clocks(8760.0, iron_absorption_reserve=1.6)).values
        poor = body.evaluate({"iron_deficiency": 0.95},
                             clocks(8760.0, iron_absorption_reserve=0.4)).values
        self.assertLess(brisk["ferritin"], 5)
        self.assertLess(poor["ferritin"], 5)
        self.assertGreater(brisk["haemoglobin"] - poor["haemoglobin"], 50)

    def test_a_partial_kernel_is_solved_to_mechanisms(self):
        result = fitting.fit({"sodium": 118.0, "urine_osmolality": 620.0},
                             ["water_retention"], clocks(120.0))
        self.assertEqual(result.unmatched, ())
        self.assertIn("water_retention", result.mechanisms)
        self.assertAlmostEqual(result.values["sodium"], 118.0, delta=1.5)

    def test_the_unstated_rest_of_the_patient_is_derived(self):
        result = fitting.fit({"creatinine": 410.0, "potassium": 6.1, "urea_nitrogen": 68.0},
                             ["chronic_nephropathy", "renal_hypoperfusion",
                              "acute_tubular_injury"],
                             clocks(2000.0))
        self.assertEqual(result.unmatched, ())
        # Nothing in the kernel mentioned the blood count, but a kidney this
        # poor has to come with an anaemia.
        self.assertLess(result.values["haemoglobin"], 125)

    def test_fitting_is_deterministic(self):
        targets = {"glucose": 28.0, "bicarbonate": 9.0, "arterial_ph": 7.15}
        first = fitting.fit(targets, ["ketoacidosis", "volume_depletion"],
                            clocks(36.0))
        second = fitting.fit(targets, ["ketoacidosis", "volume_depletion"],
                             clocks(36.0))
        self.assertEqual(dict(first.mechanisms), dict(second.mechanisms))
        self.assertEqual(dict(first.baselines), dict(second.baselines))

    def test_an_unreachable_kernel_is_reported_not_approximated(self):
        result = fitting.fit({"sodium": 101.0}, ["water_retention"], clocks(120.0))
        self.assertEqual(result.unmatched, ("sodium",))
        self.assertGreater(result.values["sodium"], 101.0)

    def test_a_value_inside_the_healthy_range_becomes_a_person_not_a_disease(self):
        result = fitting.fit({"haemoglobin": 118.0}, ["iron_deficiency"],
                             clocks(24.0))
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
                                         "marrow_hours": (4380.0, 8760.0)})
        self.assertTrue(result.mechanisms)
        # Known limit, recorded rather than fitted away. Held to a chronic
        # duration, 19 of the 20 reported values match and the haemoglobin
        # lands about 7% low: in this model a serum iron of 3.9 umol/L forces
        # a lower haemoglobin than this patient actually had. The fit reaches
        # 109 exactly only by making the deficit a fortnight old, which
        # contradicts the report, so the shortfall is left visible.
        self.assertEqual(result.unmatched, ("haemoglobin",))
        self.assertGreater(result.values["haemoglobin"], 109.0 * 0.92)
        self.assertGreaterEqual(result.baselines["marrow_hours"], 4380.0)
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
                             {"age_years": 44.0, "male": 0.0, "marrow_hours": 8760.0},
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


class ConsistencyTest(unittest.TestCase):
    """A complete set of numbers is not the same thing as a coherent state.

    Every derived quantity is clamped into a plausible range, and clamping one
    of them on its own can break an identity that holds by definition: a
    haemoglobin, a haematocrit and a cell haemoglobin concentration cannot be
    chosen independently. These check the state, not the values.
    """

    CLOCKS = {"marrow_hours": 8760.0, "haemolysis_hours": 720.0, "acute_hours": 48.0}

    def identities(self, values):
        return {
            # Haemoglobin is cell haemoglobin concentration times packed volume.
            "mchc": (values["haemoglobin"], values["mchc"] * values["haematocrit"] / 100),
            # Haemoglobin per cell is haemoglobin over cell count.
            "mch": (values["mch"], values["haemoglobin"] / values["red_cells"]),
            # The gap is what the measured ions leave unaccounted for.
            "anion_gap": (values["anion_gap"],
                          values["sodium"] - values["chloride"] - values["bicarbonate"]),
            # Henderson-Hasselbalch ties pH to bicarbonate and carbon dioxide.
            "arterial_ph": (values["arterial_ph"],
                            6.1 + math.log10(values["bicarbonate"]
                                             / (0.03 * values["arterial_pco2"]))),
        }

    def assertConsistent(self, values, label):
        for name, (stated, implied) in self.identities(values).items():
            tolerance = 0.02 if name == "arterial_ph" else max(0.02 * abs(implied), 0.05)
            self.assertAlmostEqual(
                stated, implied, delta=tolerance,
                msg="%s is inconsistent in %s: %.4f stated, %.4f implied"
                    % (name, label, stated, implied))

    def test_every_mechanism_alone_keeps_its_identities(self):
        for mechanism in sorted(body.MECHANISMS):
            values = body.evaluate({mechanism: 1.0}, dict(self.CLOCKS)).values
            self.assertConsistent(values, mechanism)

    def test_every_pair_of_mechanisms_keeps_its_identities(self):
        """Severe pairs are where independent clamping used to show."""
        pairs = tuple(itertools.combinations(sorted(body.MECHANISMS), 2))
        self.assertGreater(len(pairs), 700)
        for first, second in pairs:
            values = body.evaluate({first: 1.0, second: 1.0}, dict(self.CLOCKS)).values
            self.assertConsistent(values, first + " + " + second)


class ConservationTest(unittest.TestCase):
    """What a bleed removes, and what refills afterwards."""

    def bleeding(self, hours):
        return body.evaluate({"acute_blood_loss": 1.0}, {"acute_hours": hours}).values

    def test_a_bleed_does_not_make_blood(self):
        """At the moment of the bleed the concentration is unchanged."""
        well = body.evaluate({}).values
        bled = self.bleeding(0.0)
        self.assertLess(bled["red_cell_mass_ratio"], 0.8)
        self.assertAlmostEqual(bled["haemoglobin"], well["haemoglobin"], delta=1.0)
        self.assertAlmostEqual(bled["plasma_volume_ratio"], bled["red_cell_mass_ratio"],
                               delta=0.02)

    def test_plasma_refills_and_the_cells_do_not(self):
        early, later = self.bleeding(2.0), self.bleeding(48.0)
        self.assertGreater(later["plasma_volume_ratio"], early["plasma_volume_ratio"])
        self.assertAlmostEqual(later["red_cell_mass_ratio"], early["red_cell_mass_ratio"],
                               delta=0.01)
        self.assertLess(later["haemoglobin"], 110)
        self.assertGreater(later["haemoglobin"], 80)

    def test_the_bleed_still_shows_as_shock(self):
        """Losing volume without losing concentration must still be visible."""
        well, bled = body.evaluate({}).values, self.bleeding(0.0)
        self.assertGreater(bled["heart_rate"], well["heart_rate"] + 10)
        self.assertLess(bled["systolic_pressure"], well["systolic_pressure"] - 15)


class ClockTest(unittest.TestCase):
    """Processes of different ages in one patient."""

    def constitution(self):
        return Constitution(age_years=58, sex="male", height_cm=176.0, weight_kg=80.0)

    def test_an_acute_illness_does_not_reset_a_chronic_one(self):
        chronic = PatientSpec(self.constitution(),
                              DiseaseLoad({"chronic_nephropathy": 0.85}, 8760.0))
        both = PatientSpec(self.constitution(),
                           DiseaseLoad({"chronic_nephropathy": 0.85, "systemic_infection": 0.7},
                                       elapsed_hours=24.0,
                                       durations={"chronic_nephropathy": 8760.0}))
        import body_spec

        alone = body.evaluate(body_spec.mechanisms_for(chronic),
                              body_spec.baselines_for(chronic)).values
        with_infection = body.evaluate(body_spec.mechanisms_for(both),
                                       body_spec.baselines_for(both)).values
        recent = PatientSpec(self.constitution(),
                             DiseaseLoad({"chronic_nephropathy": 0.85}, 24.0))
        fresh = body.evaluate(body_spec.mechanisms_for(recent),
                              body_spec.baselines_for(recent)).values
        # A year of failing kidneys is anaemic; a day of it is not yet.
        self.assertLess(alone["haemoglobin"], 115)
        self.assertGreater(fresh["haemoglobin"], alone["haemoglobin"] + 20)
        # Adding today's infection must not make the kidney a day old either.
        self.assertLess(with_infection["haemoglobin"], 115)
        self.assertGreater(with_infection["c_reactive_protein"],
                           alone["c_reactive_protein"] + 50)

    def test_each_mechanism_drives_only_its_own_clocks(self):
        self.assertEqual(body.clocks_of("acute_blood_loss"), frozenset(("acute_hours",)))
        self.assertEqual(body.clocks_of("haemolysis"), frozenset(("haemolysis_hours",)))
        self.assertEqual(body.clocks_of("iron_deficiency"), frozenset(("marrow_hours",)))
        self.assertIn("marrow_hours", body.clocks_of("systemic_infection"))
        with self.assertRaises(ValueError):
            body.clocks_of("not_a_mechanism")

    def test_a_clock_takes_the_age_of_its_oldest_driver(self):
        import body_spec

        spec = PatientSpec(self.constitution(),
                           DiseaseLoad({"chronic_nephropathy": 0.8, "systemic_infection": 0.5},
                                       elapsed_hours=12.0,
                                       durations={"chronic_nephropathy": 5000.0}))
        clocks = body_spec.clocks_for(spec)
        self.assertEqual(clocks["marrow_hours"], 5000.0)
        self.assertEqual(clocks["acute_hours"], 12.0)


class SpecIntegrityTest(unittest.TestCase):
    """A validated patient has to stay the patient that was validated."""

    def constitution(self, **extra):
        return Constitution(age_years=45, sex="female", height_cm=166.0, weight_kg=68.0, **extra)

    def test_a_set_point_cannot_contradict_a_declared_field(self):
        for override in ({"age_years": 80.0}, {"male": 1.0}, {"weight_kg": 120.0},
                         {"acute_hours": 0.0}, {"marrow_hours": 0.0}):
            with self.assertRaises(ValueError):
                self.constitution(baselines=override)

    def test_an_unrelated_set_point_is_still_allowed(self):
        constitution = self.constitution(baselines={"baseline_haemoglobin": 142.0})
        self.assertEqual(constitution.baselines["baseline_haemoglobin"], 142.0)

    def test_a_validated_patient_cannot_be_edited_afterwards(self):
        disease = DiseaseLoad({"iron_deficiency": 0.5}, 2000.0)
        spec = PatientSpec(self.constitution(baselines={"baseline_haemoglobin": 142.0}),
                           disease, {"menstrual_blood_loss": 0.6})
        for mapping, key, value in ((spec.disease.mechanisms, "iron_deficiency", 1.0),
                                    (spec.disease.durations, "iron_deficiency", 1.0),
                                    (spec.constitution.baselines, "baseline_haemoglobin", 90.0),
                                    (spec.exposures, "menstrual_blood_loss", 0.1)):
            with self.assertRaises(TypeError):
                mapping[key] = value

    def test_a_chronic_illness_may_be_older_than_a_year(self):
        """A year plus the encounter's own hours has to fit."""
        import body_spec

        spec = PatientSpec(self.constitution(),
                           DiseaseLoad({"chronic_nephropathy": 0.8}, elapsed_hours=30.0,
                                       durations={"chronic_nephropathy": 43800.0}))
        self.assertEqual(body_spec.clocks_for(spec)["marrow_hours"], 43800.0)
        with self.assertRaises(ValueError):
            DiseaseLoad({"chronic_nephropathy": 0.8},
                        durations={"chronic_nephropathy": body_spec.MAX_HOURS + 1})

    def test_a_duration_must_belong_to_a_mechanism_of_the_case(self):
        with self.assertRaises(ValueError):
            DiseaseLoad({"iron_deficiency": 0.5}, durations={"haemolysis": 100.0})
        with self.assertRaises(ValueError):
            DiseaseLoad({"iron_deficiency": 0.5}, durations={"iron_deficiency": -1.0})


class FitConstraintTest(unittest.TestCase):
    """What the caller states, the fit may not overrule."""

    def test_the_fit_respects_the_callers_bounds(self):
        result = fitting.fit({"haemoglobin": 105.0}, {"iron_deficiency": 1.0},
                             {"marrow_hours": 8760.0},
                             adjustable={"baseline_haemoglobin": (135.0, 145.0)})
        self.assertGreaterEqual(result.baselines["baseline_haemoglobin"], 135.0)
        self.assertLessEqual(result.baselines["baseline_haemoglobin"], 145.0)
        self.assertTrue(result.matched)
        # The anaemia has to come from the disease, not from a rewritten patient.
        self.assertGreater(result.mechanisms["iron_deficiency"], 0.2)

    def test_the_fit_keeps_the_asserted_diagnosis_active(self):
        """A normal value must not switch the hidden diagnosis off."""
        without = fitting.fit({"haemoglobin": 138.0}, {"iron_deficiency": 1.0},
                              {"marrow_hours": 8760.0})
        self.assertEqual(dict(without.mechanisms), {})
        kept = fitting.fit({"haemoglobin": 138.0}, {"iron_deficiency": 1.0},
                           {"marrow_hours": 8760.0}, required=("iron_deficiency",))
        self.assertGreaterEqual(kept.mechanisms["iron_deficiency"], fitting.ACTIVE_SEVERITY)
        self.assertEqual(kept.inactive, ())
        self.assertTrue(kept.matched)

    def test_a_required_mechanism_must_be_a_candidate(self):
        with self.assertRaises(ValueError):
            fitting.fit({"haemoglobin": 120.0}, {"iron_deficiency": 1.0},
                        required=("haemolysis",))


class HaematinicTest(unittest.TestCase):
    """A megaloblastic marrow has two causes and they are not interchangeable."""

    def deficiency(self, mechanism):
        return body.evaluate({mechanism: 0.9}, {"marrow_hours": 8760.0}).values

    def test_both_deficiencies_enlarge_the_cells(self):
        for mechanism in ("cobalamin_deficiency", "folate_deficiency"):
            values = self.deficiency(mechanism)
            self.assertGreater(values["mcv"], 98)
            self.assertLess(values["haemoglobin"], 110)

    def test_the_measurements_separate_them(self):
        cobalamin, folate = self.deficiency("cobalamin_deficiency"), self.deficiency("folate_deficiency")
        well = body.evaluate({}).values
        self.assertLess(cobalamin["serum_cobalamin"], 150)
        self.assertGreater(cobalamin["serum_folate"], 7)
        self.assertLess(folate["serum_folate"], 7)
        self.assertGreater(folate["serum_cobalamin"], 150)
        # Methylmalonic acid is the discriminator; homocysteine rises in both.
        self.assertGreater(cobalamin["methylmalonic_acid"], 0.5)
        self.assertAlmostEqual(folate["methylmalonic_acid"], well["methylmalonic_acid"], delta=0.03)
        for values in (cobalamin, folate):
            self.assertGreater(values["homocysteine"], 15)

    def test_only_the_cobalamin_arm_harms_the_cord(self):
        cobalamin, folate = self.deficiency("cobalamin_deficiency"), self.deficiency("folate_deficiency")
        self.assertLess(cobalamin["vibration_sense"], 0.4)
        self.assertGreater(cobalamin["symptom_paraesthesia"], 0.5)
        self.assertEqual(folate["symptom_paraesthesia"], 0.0)
        self.assertEqual(folate["vibration_sense"], 1.0)
        self.assertEqual(observations.examination(folate, "neurological")["vibration_sense"],
                         "intact to the ankle")
        self.assertNotEqual(observations.examination(cobalamin, "neurological")["vibration_sense"],
                            "intact to the ankle")

    def test_the_panel_reports_all_four_markers(self):
        rows = observations.panel(self.deficiency("cobalamin_deficiency"), "haematinics", "female")
        self.assertEqual(tuple(row["code"] for row in rows),
                         ("serum_cobalamin", "serum_folate", "methylmalonic_acid", "homocysteine"))


class ProvenanceTest(unittest.TestCase):
    """A simulated value must never pass as something a source documented."""

    def values(self):
        return body.evaluate({"iron_deficiency": 0.9}, {"marrow_hours": 8760.0}).values

    def test_a_replay_marks_only_what_the_source_states(self):
        rows = observations.panel(self.values(), "cbc", "female",
                                 reported={"haemoglobin", "mcv"})
        sources = {row["code"]: row["source"] for row in rows}
        self.assertEqual(sources["haemoglobin"], observations.REPORTED)
        self.assertEqual(sources["mcv"], observations.REPORTED)
        self.assertEqual(sources["white_cells"], observations.SIMULATED)

    def test_an_invented_patient_claims_nothing(self):
        for row in observations.panel(self.values(), "cbc", "female"):
            self.assertEqual(row["source"], observations.SIMULATED)
        for row in observations.vitals(self.values()):
            self.assertEqual(row["source"], observations.SIMULATED)

    def test_an_undocumented_topic_is_not_a_denial(self):
        reports = observations.symptom_reports(self.values(), reported={"fatigue"})
        self.assertEqual(reports["fatigue"]["source"], observations.REPORTED)
        self.assertEqual(reports["numbness"]["source"], observations.SIMULATED)
        self.assertIn("present", reports["numbness"])


if __name__ == "__main__":
    unittest.main()
