"""The published capability matrix cannot silently drift from the registry."""
import unittest
from clinical_capability_matrix import MATRIX, render
import clinical_cases as clinical
import patient_state as patient

class ClinicalCapabilityMatrixTest(unittest.TestCase):
    def test_matrix_matches_registry(self):
        self.assertEqual(MATRIX.read_text(encoding="utf-8"), render())

    def test_each_registry_identity_appears_exactly_once(self):
        rows = [line.split("|")[1].strip() for line in render().splitlines() if line.startswith("|")]
        for identity in (*patient.CASE_CAPABILITIES, *clinical.PRACTICE_VERSIONS):
            self.assertEqual(rows.count(identity), 1, identity)

    def test_scoped_practice_and_shared_menu_are_distinct(self):
        rows = [line.split("|") for line in render().splitlines() if line.startswith("|")]
        by_id = {row[1].strip(): [part.strip() for part in row[1:-1]] for row in rows}
        self.assertEqual(by_id["mixed-practice/9"][1:], ["13", "`new-practice-thirteen`", "Yes", "25/6", "Yes"])
        self.assertEqual(by_id["mixed-practice/10"][1:], ["7", "`new-practice-overlap`", "Yes", "25/6", "Yes"])
        self.assertEqual(by_id["focused-judgment/thyroid/1"][1:], ["1", "`new-judgment-thyroid`", "Yes", "No", "Yes"])
        self.assertEqual(by_id["adult-acute-v3"][1], "`new-clinical`")
