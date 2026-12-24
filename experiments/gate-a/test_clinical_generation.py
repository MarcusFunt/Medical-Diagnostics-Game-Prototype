"""Route IDs and payloads are durable request identities."""
import unittest
from dataclasses import FrozenInstanceError

import clinical_generation as generation
import patient_state as patient
import clinical_cases as clinical


class GenerationRouteTests(unittest.TestCase):
    def test_existing_request_payloads_are_exact_and_public_catalog_is_closed(self):
        self.assertEqual(clinical.MODEL_VERSION,"adult-acute-v3") # legacy route omits version
        expected={
            "new-clinical":{"seed":123},
            "new-anaemia":{"seed":123,"model_version":"adult-pathology-v4"},
            "new-anaemia-varied":{"seed":123,"model_version":"adult-pathology-v5"},
            "new-metabolic":{"seed":123,"model_version":"adult-metabolic-v6"},
            "new-multisystem":{"seed":123,"model_version":"adult-multisystem-v7"},
            "new-respiratory":{"seed":123,"model_version":"adult-respiratory-v8"},
            "new-acid-base":{"seed":123,"model_version":"adult-acid-base-v9"},
            "new-renal":{"seed":123,"model_version":"adult-renal-v10"},
            "new-cardiac":{"seed":123,"model_version":"adult-cardiac-v11"},
            "new-hepatic":{"seed":123,"model_version":"adult-hepatic-v12"},
            "new-cardiorenal":{"seed":123,"model_version":"adult-cardiorenal-v13"},
            "new-water-balance":{"seed":123,"model_version":"adult-water-balance-v14"},
            "new-adrenal":{"seed":123,"model_version":"adult-adrenal-v15"},
            "new-thyroid":{"seed":123,"model_version":"adult-thyroid-v16"},
            "new-nutrition":{"seed":123,"model_version":"adult-nutrition-v17"},
            "new-practice":{"seed":123,"practice_version":"mixed-practice/1"},
            "new-practice-measured":{"seed":123,"practice_version":"mixed-practice/2"},
            "new-practice-expanded":{"seed":123,"practice_version":"mixed-practice/3"},
            "new-practice-comprehensive":{"seed":123,"practice_version":"mixed-practice/4"},
            "new-practice-ten-family":{"seed":123,"practice_version":"mixed-practice/5"},
            "new-practice-judgment":{"seed":123,"practice_version":"mixed-practice/6"},
            "new-practice-shared":{"seed":123,"practice_version":"mixed-practice/7"},
            "new-practice-eleven":{"seed":123,"practice_version":"mixed-practice/8"},
            "new-practice-thirteen":{"seed":123,"practice_version":"mixed-practice/9"},
            "new-practice-overlap":{"seed":123,"practice_version":"mixed-practice/10"},
        }
        actual={k:route.payload(123) for k,route in generation.ROUTES.items()}
        for k,v in expected.items():
            self.assertEqual(actual[k],v)
        entries=generation.catalog()
        self.assertEqual({e["id"] for e in entries},set(generation.ROUTES))
        self.assertEqual(len(entries),len(generation.ROUTES))
        for item in entries:
            self.assertEqual(set(item),{"id","label","group","description"})
        entries[0]["label"]="mutate"
        self.assertNotEqual(entries,generation.catalog())
        with self.assertRaises(TypeError):
            generation.ROUTES["x"]=generation.ROUTES["new-clinical"]
        with self.assertRaises(FrozenInstanceError):
            generation.ROUTES["new-clinical"].label="mutate"

    def test_invalid_route_configurations_rejected(self):
        for args in ({"group":"nonsense"},{"model_version":"future"},
                     {"practice_version":"future"},{"group":"practice"},
                     {"group":"practice","model_version":patient.MODEL,"practice_version":"mixed-practice/1"}):
            with self.assertRaises(ValueError):
                generation.GenerationRoute(**{"id":"new-test","label":"Test","group":"focused",
                                               "description":"test",**args})


if __name__=="__main__":
    unittest.main()
