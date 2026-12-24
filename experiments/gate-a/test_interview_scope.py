import unittest
from interview_scope import partition

class SubjectScopeTests(unittest.TestCase):
    def test_family_subject_carries_across_compound_fragments(self):
        self.assertEqual(partition(['Does your mother have nausea','confusion','salt cravings']),([],['Does your mother have nausea','confusion','salt cravings']))
        self.assertEqual(partition(['Has your father had skin darkening','have you yourself been dizzy','nausea']),(['have you yourself been dizzy','nausea'],['Has your father had skin darkening']))
    def test_a_patient_clause_before_family_is_kept(self):
        self.assertEqual(partition(['Have you had nausea','does your family have a diagnosed disease']),(['Have you had nausea'],['does your family have a diagnosed disease']))
        self.assertEqual(partition(['Do you have a family history of cough']),([],['Do you have a family history of cough']))
    def test_third_party_or_ambiguous_scope_is_never_patient_symptom(self):
        self.assertEqual(partition(['Has your brother had itching','his urine darkened','what about you personally']),(['what about you personally'],['Has your brother had itching','his urine darkened']))
        self.assertEqual(partition(['Has your family had a cough','fever']),([],['Has your family had a cough','fever']))
    def test_ordinary_compound_questions_preserved(self):
        q=['Have you had a cough','fever','chest pain']
        self.assertEqual(partition(q),(q,[]))
        q=['Do you have weight loss','skin darkening','salt cravings']
        self.assertEqual(partition(q),(q,[]))

if __name__=='__main__':unittest.main()
