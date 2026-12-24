"""Synthetic measurement repeatability and panel-invariant regression tests."""
from copy import deepcopy
from dataclasses import replace
import math
import unittest

import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient
import measurement_uncertainty as noise
from respiratory_pathology import reference_saturation


class MeasurementUncertaintyTests(unittest.TestCase):
    def ideal(self, panel, version=patient.ACID_BASE_MODEL, seed=13, time=300000):
        model = clinical.make_case(seed, version)["clinical_model"]
        return lab.measure(patient.values_at(model, time), model["sex"],
                           panel=panel, model_version=version)

    def key(self, order="order-1", play="play-1", time=300000):
        return noise.AcquisitionKey(play, "fictional-case", order, time)

    def measured(self, panel, version=patient.ACID_BASE_MODEL, seed=13, time=300000, key=None):
        body = self.ideal(panel, version, seed, time)
        before = deepcopy(body)
        result = noise.measure(body, panel, version, key or self.key(time=time))
        self.assertEqual(body, before)
        self.assertEqual([(m["name"], m["unit"], m["reference"]) for m in result["measurements"]],
                         [(m["name"], m["unit"], m["reference"]) for m in body["measurements"]])
        self.assertIn("fictional", " ".join(result["notes"]).lower())
        return {m["name"]: m["value"] for m in result["measurements"]}

    def test_exact_replay_and_new_orders(self):
        first = self.measured("cbc")
        self.assertEqual(first, self.measured("cbc"))
        self.assertNotEqual(first, self.measured("cbc", key=self.key(order="order-2")))
        self.assertNotEqual(first, self.measured("cbc", key=self.key(play="play-2")))
        self.assertNotEqual(first, self.measured("cbc", key=self.key(time=400000)))
        self.assertNotEqual(first, {m["name"]: m["value"] for m in self.ideal("cbc")["measurements"]})

    def test_bias_stable_across_order_time_and_same_analyte_panels(self):
        a = noise.offsets(self.key(), "iron_studies", "ferritin")
        b = noise.offsets(self.key(order="order-2", time=400000), "ferritin", "ferritin")
        self.assertEqual(a[0], b[0])
        self.assertNotEqual(a[1], b[1])
        for value in a + b:
            self.assertLessEqual(abs(value), 1)
        self.assertNotEqual(a[0], noise.offsets(self.key(play="other"), "iron_studies", "ferritin")[0])

    def test_cbc_derived_indices_follow_released_primitives(self):
        for seed in range(60):
            v = self.measured("cbc", seed=seed)
            self.assertAlmostEqual(v["Haematocrit"], v["Red cell count"] * v["MCV"] / 10, delta=.051)
            self.assertAlmostEqual(v["MCH"], v["Haemoglobin"] / v["Red cell count"], delta=.051)
            self.assertAlmostEqual(v["MCHC"], v["Haemoglobin"] * 100 / v["Haematocrit"], delta=.051)

    def test_abg_derived_quantities_and_separate_chemistry_measurement(self):
        unequal = 0
        for seed in range(60):
            v = self.measured("abg", seed=seed)
            self.assertAlmostEqual(v["Calculated bicarbonate"], .03 * v["PaCO\u2082"] *
                                   10 ** (v["Arterial pH"] - 6.1), delta=.051)
            self.assertAlmostEqual(v["Arterial oxygen saturation"], reference_saturation(v["PaO\u2082"]), delta=.051)
            c = self.measured("chemistry", seed=seed)
            self.assertAlmostEqual(c["Anion gap"], c["Sodium"] - c["Chloride"] -
                                   c["Serum total CO\u2082"], delta=.051)
            self.assertAlmostEqual(c["Albumin-adjusted anion gap"], c["Anion gap"] +
                                   .25 * (40 - c["Albumin"]), delta=.051)
            unequal += abs(c["Serum total CO\u2082"] - v["Calculated bicarbonate"] - .03*v["PaCO\u2082"]) > .1
        self.assertGreater(unequal, 30)

    def test_iron_saturation_derived_and_repeat_variation_near_threshold(self):
        version = patient.VARIED_MODEL
        for seed in range(60):
            v = self.measured("iron_studies", version, seed)
            self.assertAlmostEqual(v["Transferrin saturation"], 100*v["Serum iron"] /
                                   (25.1*v["Transferrin"]), delta=.051)
        body = self.ideal("ferritin", version)
        body["measurements"][0]["value"] = 30.0
        values = [noise.measure(body, "ferritin", version, self.key(order=str(s)))["measurements"][0]["value"]
                  for s in range(100)]
        self.assertLess(min(values), 30)
        self.assertGreater(max(values), 30)
        self.assertTrue(all(27 < v < 33 for v in values))

    def test_invalid_identity_unknown_qualitative_or_corrupt_panel_fails_closed(self):
        body = self.ideal("cbc")
        for key in (replace(self.key(), source_ms=-1), replace(self.key(), source_ms=True),
                    replace(self.key(), order_id=""), replace(self.key(), playthrough_id=None)):
            with self.assertRaises(ValueError):
                noise.measure(body, "cbc", patient.ACID_BASE_MODEL, key)
        for corruption in ("unit", "duplicate", "missing", "nan", "bool", "negative", "huge", "name"):
            changed = deepcopy(body)
            target = changed["measurements"][0]
            if corruption == "unit": target["unit"] = "wrong"
            elif corruption == "name": target["name"] = "unexpected"
            elif corruption == "duplicate": changed["measurements"].append(target)
            elif corruption == "missing": changed["measurements"].pop()
            elif corruption == "nan": target["value"] = float("nan")
            elif corruption == "bool": target["value"] = True
            elif corruption == "negative": target["value"] = -1
            elif corruption == "huge": target["value"] = 10**400
            with self.subTest(corruption=corruption), self.assertRaises(ValueError):
                noise.measure(changed, "cbc", patient.ACID_BASE_MODEL, self.key())
        with self.assertRaises(ValueError):
            noise.measure(body, "urinalysis", patient.VARIED_MODEL, self.key())
        with self.assertRaises(ValueError):
            noise.measure(body, "cbc", patient.MODEL, self.key())

    def test_full_supported_families_sweep(self):
        versions = (patient.VARIED_MODEL, patient.METABOLIC_MODEL, patient.MULTISYSTEM_MODEL,
                    patient.RESPIRATORY_MODEL, patient.ACID_BASE_MODEL, patient.RENAL_MODEL)
        panels = ("cbc", "chemistry", "abg", "ferritin", "iron_studies", "crp",
                  "soluble_transferrin_receptor", "lactate", "beta_hydroxybutyrate")
        count=0
        for version in versions:
            for seed in range(60):
                for panel in panels:
                    if not lab.managed(panel, version):
                        continue
                    v = self.measured(panel, version, seed)
                    self.assertTrue(all(math.isfinite(x) and (x>=0 or "gap" in name.lower())
                                        for name,x in v.items()))
                    if "Total protein" in v:
                        self.assertGreater(v["Total protein"], v["Albumin"])
                    count += 1
        self.assertGreater(count, 1000)


if __name__ == "__main__":
    unittest.main()
