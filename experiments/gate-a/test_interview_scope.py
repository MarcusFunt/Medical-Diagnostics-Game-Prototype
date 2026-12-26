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

    def test_explicit_contact_or_third_person_history_has_no_patient_referent(self):
        for query in ('Has anyone in your household had fever','Has anyone around you been coughing',
                      'Does your roommate have nausea','Has your coworker had fever',
                      'Has he had diarrhoea','Did they have a cough','Is somebody else feeling sick'):
            with self.subTest(query=query):
                self.assertEqual(partition([query,'chest pain']),([],[query,'chest pain']))
        self.assertEqual(partition(['Has your roommate had fever','have you had chest pain']),(['have you had chest pain'],['Has your roommate had fever']))

    def test_nearby_other_person_does_not_override_explicit_patient_exposure(self):
        from interview_scope import patient_contact
        for q in ('Have you been around your roommate with a cough','Were you exposed to your coworker who had fever'):
            self.assertTrue(patient_contact(q));self.assertEqual(partition([q]),([q],[]))
        for q in ('Has heaviness in your chest started','Have you had fever around anyone'):
            self.assertFalse(patient_contact(q));self.assertEqual(partition([q]),([q],[]))
    def test_all_authored_versions_keep_unmodeled_contact_symptoms_from_evidence(self):
        import clinical_cases as clinical
        import patient_state as patient
        for version in sorted(patient.SUPPORTED_MODELS):
            model=clinical.make_case(1,version,replay=True)["clinical_model"]
            for question in ('Does your roommate have nausea?', 'Has your coworker had fever?',
                             'Did they have a cough?', 'Has anyone in your household had fever?',
                             'Has your friend had confusion?'):
                with self.subTest(version=version,question=question):
                    topics=clinical.classify_many(question,version)
                    self.assertEqual(topics,["unknown"])
                    refs,text,supports,roles=clinical.answer_many(model,question,topics)
                    self.assertEqual((refs,supports,roles),([],[],[]))
                    self.assertNotEqual(text,"")
            for question in ('Were you exposed to someone who had fever?', 'Have you been around your roommate with a cough?'):
                with self.subTest(version=version,question=question):
                    topics=clinical.classify_many(question,version)
                    self.assertEqual(topics,["exposure"])
                    refs,text,supports,roles=clinical.answer_many(model,question,topics)
                    self.assertTrue(set(refs)<={"exposure"})
                    self.assertNotIn("fever",refs);self.assertNotIn("cough",refs)
    def test_self_report_and_ordinary_care_context_remain_intact(self):
        queries=['Have you eaten anything else','Have you had contact with someone who was sick',
                 'Did you have chest pain when walking','Do you live with a roommate']
        for query in queries:
            with self.subTest(query=query):
                self.assertEqual(partition([query]),([query],[]))
if __name__=='__main__':unittest.main()
