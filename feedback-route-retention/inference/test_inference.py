"""Exercise the proof-checking boundary and matched-data export."""

import json
import os
import shutil
import unittest

from inference.prepare_scores import scoring_rows
from inference.prompts import render_prompt
from inference.run_baseline import (
    FIXTURES, MODES, classify_route, reference_completion, select_case,
)
from inference.verify import normalize_completion, verify_attempt

FIXTURE_DATA = json.loads(FIXTURES.read_text(encoding="utf-8"))
FAMILY = FIXTURE_DATA["families"][0]
LEAN_BIN = os.environ.get("LEAN_BIN") or shutil.which("lean")


class GrammarTests(unittest.TestCase):
    def test_plain_and_fenced_scripts_are_equivalent(self):
        raw = "\n```lean\nby\n  refine Eq.trans (b := k) ?_ ?_\n  · exact bridge.1\n  · exact bridge.2\n```\n"
        self.assertEqual(
            normalize_completion(raw),
            "refine Eq.trans (b := k) ?_ ?_\n· exact bridge.1\n· exact bridge.2",
        )

    def test_unsupported_scripts_fail_closed(self):
        for raw in (
            "sorry", "exact Lean.sorryAx", "exact (by sorry)", "rfl\naxiom bad : False",
            "rfl\n#eval 1", "rfl\nimport Lean", "rfl; exact rfl", "exact rfl -- comment",
            "exact /- comment -/ rfl", "clear he", "exact rfl\rfoo", "exact rfl\u2028",
            "```lean\nrfl\n```\nUnrelated prose", "rfl\x00", "rfl\n" * 60,
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                normalize_completion(raw)

    def test_mode_selection_and_plain_prompt(self):
        for mode, expected_variant, expected_force in (
            ("free", "base", None), ("force_A", "base", "A"), ("force_B", "base", "B"),
            ("block_A", "remove_A", None), ("block_B", "remove_B", None),
        ):
            variant, forced, scaffold = select_case(FAMILY, mode)
            self.assertEqual((variant["id"], forced), (expected_variant, expected_force))
            prompt = render_prompt(variant, scaffold)
            self.assertIn(variant["theorem"] + " := by\n", prompt)
            self.assertNotIn("exact he", prompt)
            if scaffold:
                self.assertIn(scaffold, prompt)

    def test_unknown_route_stays_unknown_without_exact_prefix(self):
        variant, *_ = select_case(FAMILY, "free")
        verdict = {"verified": True, "normalized_completion": "exact congrArg f he"}
        self.assertEqual(classify_route(FAMILY, variant, None, verdict), ("unknown", "needs_review"))


@unittest.skipUnless(LEAN_BIN, "set LEAN_BIN to run integration tests with Lean")
class LeanTests(unittest.TestCase):
    def test_reference_checks_every_family_and_mode(self):
        for family in FIXTURE_DATA["families"]:
            for mode in MODES:
                with self.subTest(family=family["id"], mode=mode):
                    variant, forced, scaffold = select_case(family, mode)
                    completion = reference_completion(family, variant, forced, 0)
                    verdict = verify_attempt(variant, scaffold, completion, LEAN_BIN)
                    self.assertEqual(verdict["lean_status"], "pass", verdict)
                    label, _ = classify_route(family, variant, forced, verdict)
                    self.assertIn(label, variant["active_routes"])

    def test_blocked_hypothesis_cannot_be_used(self):
        variant, _, _ = select_case(FAMILY, "block_A")
        route = FAMILY["routes"]["A"]
        verdict = verify_attempt(variant, route["scaffold"], route["completion"], LEAN_BIN)
        self.assertEqual(verdict["lean_status"], "fail")
        self.assertFalse(verdict["verified"])

    def test_empty_or_invalid_script_is_distinct_from_no_lean_executable(self):
        variant, _, _ = select_case(FAMILY, "free")
        self.assertEqual(verify_attempt(variant, None, "rfl", "/missing/lean")["lean_status"], "error")
        self.assertEqual(verify_attempt(variant, None, "sorry", "/missing/lean")["lean_status"], "rejected")


class ScoringExportTests(unittest.TestCase):
    row = {
        "theorem_family": "equality_bridge", "theorem_id": "equality_bridge",
        "training_seed": 11, "decoding_seed": 42, "train_arm": "A", "eval_mode": "free",
        "verified": True, "route_label": "unknown", "source_kind": "llm",
        "lean_status": "pass", "review_id": "id01",
    }

    def test_agreement_labels_verified_route_and_disagreement_stays_unknown(self):
        cases = (
            ([{"id01": "A"}, {"id01": "A"}], "A"),
            ([{"id01": "B"}, {"id01": "A"}], "unknown"),
            ([{}, {"id01": "A"}], "unknown"),
        )
        for reviewers, expected in cases:
            with self.subTest(reviewers=reviewers):
                self.assertEqual(scoring_rows([self.row], reviewers)[0]["route_label"], expected)
                self.assertEqual(self.row["route_label"], "unknown")

    def test_export_drops_infrastructure_failure_but_keeps_rejected_proof(self):
        failed = dict(self.row, verified=False, review_id=None)
        self.assertEqual(scoring_rows([dict(failed, lean_status="not_run")], []), [])
        self.assertFalse(scoring_rows([dict(failed, lean_status="rejected")], [])[0]["verified"])
        with self.assertRaisesRegex(ValueError, "trained arm model output"):
            scoring_rows([dict(self.row, source_kind="reference")], [])


if __name__ == "__main__":
    unittest.main()
