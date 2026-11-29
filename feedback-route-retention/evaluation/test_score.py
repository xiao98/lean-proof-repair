import itertools
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import score


class ScorerTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.design_path = Path(directory.name) / "design.json"
        self.rows_path = Path(directory.name) / "attempts.jsonl"
        self.design_path.write_text(json.dumps({
            "theorems": [{"family": "test_family", "id": "example"}],
            "training_seeds": [1, 2],
            "decoding_seeds": [3, 4],
        }), encoding="utf-8")
        self.design = score.read_design(self.design_path)
        theorems, train_seeds, decode_seeds = self.design
        self.rows = {
            (theorem, train_seed, decode_seed, arm, mode):
            arm if mode == "free" and arm != "balanced"
            else "unknown" if mode == "free"
            else score.RESTRICTIONS[mode]
            for theorem, train_seed, decode_seed, arm, mode in itertools.product(
                theorems, train_seeds, decode_seeds, score.ARMS, score.MODES
            )
        }
        self.theorem = theorems[0]

    def attempt_records(self):
        for ((family, identifier), train_seed, decode_seed, arm, mode), outcome in self.rows.items():
            yield {
                "theorem_family": family,
                "theorem_id": identifier,
                "training_seed": train_seed,
                "decoding_seed": decode_seed,
                "train_arm": arm,
                "eval_mode": mode,
                "verified": outcome != "failure",
                "route_label": outcome if outcome != "failure" else "unknown",
            }

    def write_rows(self, records):
        self.rows_path.write_text(
            "".join(json.dumps(record) + "\n" for record in records), encoding="utf-8",
        )

    def report(self):
        self.write_rows(self.attempt_records())
        return score.score(score.read_rows(self.rows_path, self.design), self.design)

    def test_full_grid_detects_free_choice_without_forced_or_blocked_difference(self):
        self.write_rows(self.attempt_records())
        result = subprocess.run(
            [sys.executable, score.__file__, self.design_path, self.rows_path],
            check=True, capture_output=True, text=True,
        )
        report = json.loads(result.stdout)
        primary = report["overall_paired_contrasts"]
        self.assertEqual(report["design_counts"]["complete_theorem_run_decode_units"], 4)
        self.assertEqual(primary["free_route"]["estimate"], 1)
        self.assertEqual(primary["forced_route"]["estimate"], 0)
        self.assertEqual(primary["blocked_recovery"]["estimate"], 0)
        self.assertEqual(primary["free_given_both_forced"]["estimate"], 1)
        for control in report["overall_contrasts_vs_balanced"].values():
            self.assertEqual(control["free_route"]["estimate"], 0.5)
        blocked = report["overall_restriction_effects"]["A"]["block_A"]
        self.assertEqual(blocked["target_route"]["estimate"], 1)
        self.assertEqual(blocked["verified"]["estimate"], 0)

    def test_distinguishes_verified_unknown_failure_and_missing(self):
        self.rows[self.theorem, 1, 3, "A", "force_B"] = "failure"
        self.rows[self.theorem, 1, 4, "A", "force_B"] = "unknown"
        del self.rows[self.theorem, 2, 3, "A", "force_B"]
        report = self.report()
        cell = report["by_arm_and_eval_mode"]["A"]["force_B"]
        self.assertEqual(cell["attempts"], 3)
        self.assertEqual(cell["missing"], 1)
        self.assertEqual(cell["outcome_counts"]["failure"], 1)
        self.assertEqual(cell["outcome_counts"]["unknown"], 1)
        self.assertAlmostEqual(cell["verification_rate"], 2 / 3)
        self.assertAlmostEqual(cell["route_rates_per_attempt"]["B"], 1 / 3)
        self.assertAlmostEqual(cell["route_rates_among_verified"]["B"], 1 / 2)

        primary = report["overall_paired_contrasts"]
        self.assertEqual(primary["forced_route"]["eligible_decode_pairs"], 3)
        self.assertEqual(primary["free_route"]["eligible_decode_pairs"], 4)
        self.assertEqual(primary["free_given_both_forced"]["eligible_decode_pairs"], 1)
        self.assertEqual(primary["blocked_given_both_forced"]["eligible_decode_pairs"], 1)
        control = report["overall_contrasts_vs_balanced"]
        self.assertEqual(control["B_vs_balanced"]["free_given_both_forced"]["eligible_decode_pairs"], 4)

    def test_training_seed_pairs_have_equal_weight_with_uneven_decode_coverage(self):
        for decode in (3, 4):
            self.rows[self.theorem, 2, decode, "A", "free"] = "B"
            self.rows[self.theorem, 2, decode, "B", "free"] = "A"
        del self.rows[self.theorem, 2, 4, "A", "free"]
        summary = self.report()["overall_paired_contrasts"]["free_route"]
        self.assertEqual(summary["eligible_decode_pairs"], 3)
        self.assertEqual(summary["eligible_training_run_pairs"], 2)
        self.assertEqual(summary["estimate"], 0)
        self.assertAlmostEqual(summary["run_pair_sd"], 2 ** 0.5)

    def test_empty_grid_has_no_estimates(self):
        self.rows.clear()
        report = self.report()
        self.assertEqual(report["design_counts"]["missing"], 60)
        primary = report["overall_paired_contrasts"]["free_route"]
        self.assertIsNone(primary["estimate"])
        self.assertIsNone(primary["run_pair_sd"])

    def test_rejects_malformed_duplicate_and_unplanned_rows(self):
        record = next(self.attempt_records())
        for records, message in (
            ([record, record], "duplicate cell"),
            ([dict(record, training_seed=0)], "unexpected cell"),
            ([dict(record, verified=1)], "must be true or false"),
            ([dict(record, route_label="failure")], "route_label must be"),
        ):
            with self.subTest(message=message):
                self.write_rows(records)
                with self.assertRaisesRegex(ValueError, message):
                    score.read_rows(self.rows_path, self.design)


if __name__ == "__main__":
    unittest.main()
