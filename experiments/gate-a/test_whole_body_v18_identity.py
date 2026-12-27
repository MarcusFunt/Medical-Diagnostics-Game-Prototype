"""Pin v18 patient selection and numerical trajectories across future graph edits."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import whole_body_population as population


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


class V18IdentityTests(unittest.TestCase):
    def test_recorded_profiles_and_trajectories(self):
        fixture = json.loads((Path(__file__).parent / "fixtures" /
                              "whole-body-v18-identity.json").read_text(encoding="utf-8"))
        self.assertEqual(len(fixture), 52)
        for key, expected in fixture.items():
            seed = int(key)
            with self.subTest(seed=seed):
                profile = population.profile(seed)
                model = {**profile, "seed": seed}
                self.assertEqual(digest(model), expected["profile"])
                for time_ms, name in ((0, "values_0"), (21600000, "values_6h")):
                    self.assertEqual(digest(dict(population.values(model, time_ms))), expected[name])

    def test_live_graph_and_evidence_cannot_change_v18_selection(self):
        before = population.profile(0)
        model = {**before, "seed": 0}
        values = dict(population.values(model))
        with patch("body_model.evaluate", side_effect=AssertionError("live graph used")), \
             patch("body_spec.baselines_for", side_effect=AssertionError("live spec used")), \
             patch("whole_body_evidence.unmet_pathways", side_effect=AssertionError("live evidence used")):
            self.assertEqual(population.profile(0), before)
            self.assertEqual(dict(population.values(model)), values)


if __name__ == "__main__":
    unittest.main()
