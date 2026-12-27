"""Mechanism, collection and evidence tests for the fictional v24 extension."""
import math
import unittest

import body_model_v24 as body
import quantitative_body_v24 as quantities
import whole_body_cases as whole
import whole_body_v24_cases as cases


def state(mechanisms, durations=None):
    if durations is None:
        durations = {k: 2160 for k in mechanisms}
    return body.evaluate(mechanisms, {}, durations)[0].values


def evidence(model, panels, time_ms=0):
    values = whole.state_values(model, time_ms, "clinical")
    return [{"kind": "investigation", "source_ms": time_ms,
             "body": whole.measure(values, model["sex"], panel, "clinical")} for panel in panels]


class ExtendedPhysiologyTests(unittest.TestCase):
    def test_platelet_destruction_and_consumption_differ(self):
        immune = state({"immune_platelet_destruction": .9})
        consumption = state({"consumptive_coagulopathy": .9})
        self.assertLess(immune["platelets"], 80)
        self.assertGreater(immune["immature_platelet_fraction"], 8)
        self.assertAlmostEqual(immune["inr_estimate"], 1)
        self.assertGreater(consumption["inr_estimate"], 1.5)
        self.assertLess(consumption["fibrinogen"], 2)
        self.assertGreater(consumption["d_dimer"], 1)

    def test_coagulation_factor_patterns(self):
        k = state({"vitamin_k_factor_impairment": .8})
        viii = state({"factor_viii_deficiency": .9})
        self.assertLess(k["factor_vii_activity"], 40)
        self.assertAlmostEqual(k["factor_v_activity"], 100)
        self.assertGreater(k["inr_estimate"], 1.5)
        self.assertLess(viii["factor_viii_activity"], 30)
        self.assertGreater(viii["aptt_seconds"], 45)
        self.assertAlmostEqual(viii["inr_estimate"], 1)

    def test_fibrin_turnover_does_not_imply_consumption(self):
        v = state({"fibrinolytic_activation": .9})
        self.assertGreater(v["d_dimer"], 1)
        self.assertAlmostEqual(v["platelets"], 252)
        self.assertGreater(v["fibrinogen"], 2)

    def test_mineral_feedback_and_distinct_causes(self):
        p = state({"primary_parathyroid_excess": .9})
        load = state({"calcium_load_excess": .95})
        failure = state({"parathyroid_failure": .98})
        d = state({"vitamin_d_deficiency": .98})
        mg = state({"magnesium_depletion": .95})
        self.assertGreater(p["calcium"], 2.6)
        self.assertGreater(p["pth"], 65)
        self.assertGreater(load["calcium"], 2.6)
        self.assertLess(load["pth"], 15)
        self.assertLess(failure["calcium"], 2.15)
        self.assertLess(failure["pth"], 15)
        self.assertLess(d["vitamin_d_25"], 30)
        self.assertGreater(d["pth"], 65)
        self.assertLess(mg["magnesium"], .55)
        self.assertLess(mg["pth"], 40)

    def test_insulin_and_cpeptide_are_paired_with_glucose(self):
        endo = state({"endogenous_insulin_excess": .55})
        exo = state({"exogenous_insulin_excess": .55})
        non = state({"hepatic_glucose_output_loss": .95})
        for v in (endo, exo, non):
            self.assertLess(v["glucose"], 3.2)
        self.assertGreater(endo["c_peptide"], .5)
        self.assertLess(exo["c_peptide"], .2)
        self.assertLess(non["insulin"], 3)
        self.assertLess(endo["ketones"], non["ketones"])

    def test_independent_onsets_and_mixed_effects(self):
        mechanisms = {"immune_platelet_destruction": .85, "vitamin_k_factor_impairment": .8}
        early = state(mechanisms, {"immune_platelet_destruction": 96, "vitamin_k_factor_impairment": 0})
        late = state(mechanisms, {"immune_platelet_destruction": 96, "vitamin_k_factor_impairment": 120})
        self.assertLess(early["platelets"], 80)
        self.assertAlmostEqual(early["inr_estimate"], 1)
        self.assertAlmostEqual(early["platelets"], late["platelets"])
        self.assertGreater(late["inr_estimate"], 1.5)

    def test_invalid_inputs_fail_closed(self):
        for mechanisms, durations in (
            ({"immune_platelet_destruction": 0}, {"immune_platelet_destruction": 1}),
            ({"immune_platelet_destruction": math.nan}, {"immune_platelet_destruction": 1}),
            ({"immune_platelet_destruction": .5}, {}),
            ({"immune_platelet_destruction": .5}, {"immune_platelet_destruction": -1}),
            ({"not_a_mechanism": .5}, {"not_a_mechanism": 1}),
        ):
            with self.subTest(mechanisms=mechanisms, durations=durations):
                with self.assertRaises(ValueError):
                    body.evaluate(mechanisms, {}, durations)

    def test_all_reference_patterns_are_observable_across_variation(self):
        for seed in range(len(cases.SCENARIOS) * 5):
            model = whole.profile(seed, whole.VERSION_V7)
            panels = cases.REQUIRED[model["scenario"]]
            roles = cases.roles_for(evidence(model, panels))
            for diagnosis in whole.truth(model):
                with self.subTest(seed=seed, diagnosis=diagnosis):
                    self.assertTrue(all(roles & alternatives for _, alternatives in cases.PATHWAYS[diagnosis]))

    def test_wrong_units_missing_times_and_separate_samples_do_not_pair(self):
        model = whole.profile(11, whole.VERSION_V7)
        items = evidence(model, ("hypoglycaemia_sample",))
        self.assertIn("paired_high_cpeptide", cases.roles_for(items))
        items[0]["body"]["measurements"][-2]["unit"] = "wrong"
        self.assertNotIn("paired_high_cpeptide", cases.roles_for(items))
        items = evidence(model, ("hypoglycaemia_sample",))
        copy = {"kind": "investigation", "source_ms": 1800000,
                "body": {"measurements": [items[0]["body"]["measurements"].pop(2)]}}
        self.assertNotIn("paired_high_cpeptide", cases.roles_for(items + [copy]))
        items[0]["source_ms"] = None
        self.assertFalse(cases.roles_for(items))

    def test_legacy_version_and_new_observation_ownership(self):
        old = whole.profile(0, whole.VERSION_V6)
        self.assertNotIn("coagulation_screen", whole.panels_for(whole.VERSION_V6))
        self.assertNotIn("state.wb_pth", whole.state_values(old, 0, "clinical"))
        model = whole.profile(5, whole.VERSION_V7)
        values = whole.state_values(model, 0, "clinical")
        for field in ("unit", "owner", "status"):
            bad = {k: dict(v) for k,v in values.items()}
            bad["state.wb_pth"][field] = "wrong"
            with self.assertRaises(ValueError):
                whole.measure(bad, model["sex"], "mineral_hormones", "clinical")
        self.assertTrue(set(quantities.PUBLIC_VARIABLES) <= {k[9:] for k in values})


if __name__ == "__main__":
    unittest.main()
