import json
import os
import unittest

from validate import FIXTURES, validate


class FixtureVerification(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads(FIXTURES.read_text(encoding="utf-8"))
        self.lean = os.environ.get("LEAN", "lean")

    def test_public_manifest_is_kernel_verified(self):
        self.assertEqual(validate(self.manifest, self.lean), {
            "lean_version": "4.19.0",
            "families": 3,
            "variants": 9,
            "scaffold_checks": 18,
            "accepted_routes": 12,
            "blocked_route_rejections": 6,
            "countermodel_certificates": 6,
        })

    def test_variant_cannot_change_an_additional_hypothesis(self):
        family = self.manifest["families"][0]
        remove_a = family["variants"][1]
        remove_a["binders"] = remove_a["binders"].replace("m n k", "m n")
        with self.assertRaisesRegex(ValueError, "must remove only"):
            validate(self.manifest, self.lean)

    def test_claimed_goal_must_match_observed_lean_state(self):
        route_a = self.manifest["families"][0]["routes"]["A"]
        route_a["expected_goals"] = ["f m = f n"]
        with self.assertRaisesRegex(ValueError, "expected goals"):
            validate(self.manifest, self.lean)

    def test_countermodel_cannot_use_sorry(self):
        self.manifest["families"][0]["refutations"]["A"]["proof"] = "sorry"
        with self.assertRaisesRegex(ValueError, "countermodel failed Lean verification"):
            validate(self.manifest, self.lean)


if __name__ == "__main__":
    unittest.main()
