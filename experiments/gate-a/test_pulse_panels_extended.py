"""Unit conversion and optional native checks for additional Pulse panels."""
import math
import os
import unittest

import pulse_laboratory as lab
from pulse_adapter import NativePulseRuntime, PhysiologyError


class ExtendedPanelUnits(unittest.TestCase):
    def test_decode_uses_selected_panel_length_and_vital_binding(self):
        vitals = [72, 120, 78, 14]
        for panel in ("pulse-chemistry-v1", "pulse-gas-v1"):
            with self.subTest(panel=panel):
                row = [1, *vitals, *([1] * len(lab.PANELS[panel][1]))]
                self.assertEqual(len(lab.decode_row(row, 1000, vitals, panel)), len(lab.PANELS[panel][1]))
                with self.assertRaises(PhysiologyError):
                    lab.decode_row(row[:-1], 1000, vitals, panel)
                with self.assertRaises(PhysiologyError):
                    lab.decode_row(row, 1000, [73, 120, 78, 14], panel)

    def test_chemistry_mass_to_molar_conversions(self):
        raw = [329.69203, 15.639682, 362.68531, 159.74662, 3691.2967, 5.9060748, 94.414513, 1.5799111, 13.677229]
        result = {x["code"]: x for x in lab.convert(raw, "pulse-chemistry-v1")}
        self.assertAlmostEqual(result["sodium"]["value"], 143.4, delta=.2)
        self.assertAlmostEqual(result["potassium"]["value"], 4, delta=.02)
        self.assertAlmostEqual(result["chloride"]["value"], 102.3, delta=.2)
        self.assertAlmostEqual(result["bicarbonate"]["value"], 26.18, delta=.03)
        self.assertAlmostEqual(result["albumin"]["value"], 3.6912967)
        self.assertEqual(result["total-protein"]["unit"], "g/dL")
        self.assertEqual(result["sodium"]["unit"], "mmol/L")

    def test_gas_missing_and_out_of_bounds_remain_unavailable(self):
        result = lab.convert([7.4, math.nan, 40, .9755, 159.74662], "pulse-gas-v1")
        self.assertIsNone(result[1]["value"])
        self.assertEqual(result[1]["status"], "unavailable")
        self.assertAlmostEqual(result[3]["value"], 97.55)
        with self.assertRaises(PhysiologyError):
            lab.convert([1], "pulse-gas-v1")
        with self.assertRaises(PhysiologyError):
            lab.convert([], "unknown")


@unittest.skipUnless(os.environ.get("GAME_PULSE_INSTALL"), "set GAME_PULSE_INSTALL for pinned native tests")
class NativeExtendedPanels(unittest.TestCase):
    def test_native_panels_initial_and_restored(self):
        runtime = NativePulseRuntime(os.environ["GAME_PULSE_INSTALL"])
        session = runtime.open()
        for source in (0, 1000):
            if source:
                session.advance(source)
            for panel in ("pulse-chemistry-v1", "pulse-gas-v1"):
                results = lab.read_native(runtime, session.snapshot(), source, session.values, panel)
                self.assertEqual(len(results), len(lab.PANELS[panel][1]))
                self.assertTrue(all(x["status"] == "available" for x in results), (panel, results))
                if panel == "pulse-chemistry-v1":
                    self.assertAlmostEqual(results[0]["value"], 143.4, delta=.2)
                    self.assertAlmostEqual(results[1]["value"], 4, delta=.02)
                else:
                    self.assertAlmostEqual(results[1]["value"], 91.35, delta=.1)
