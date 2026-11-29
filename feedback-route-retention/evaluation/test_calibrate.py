import itertools
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import calibrate


def attempt(theorem, mode, seed, status):
    return {
        "source_kind": "llm",
        "theorem_id": theorem,
        "theorem_family": "shared_fixture_family",
        "variant": "base",
        "eval_mode": mode,
        "decoding_seed": seed,
        "forced_route": mode[-1],
        "lean_status": status,
        "verified": status == "pass",
        "route_label": mode[-1] if status == "pass" else "unknown",
        "route_basis": "fixed_scaffold" if status == "pass" else "unverified",
        "generation": {"model": "synthetic-fixture", "max_new_tokens": 16},
        "lean_version": "4.19.0",
        "fixture_schema_version": 1,
        "train_arm": None,
        "training_seed": None,
    }


class CalibrationTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.manifest_path = Path(directory.name) / "candidates.json"
        self.rows_path = Path(directory.name) / "attempts.jsonl"
        self.manifest = {
            "theorem_ids": ["eligible", "below", "incomplete", "unrun"],
            "decoding_seeds": [5, 6],
        }
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")

    def write_rows(self, rows):
        self.rows_path.write_text(
            "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8",
        )

    def test_cli_covers_eligible_excluded_technical_missing_and_unrun(self):
        rows = [attempt(family, mode, seed, "pass") for family, mode, seed in itertools.product(
            ["eligible", "below"], calibrate.ROUTES, [5, 6]
        ) if (family, mode) != ("below", "force_B")]
        rows.extend([
            attempt("below", "force_B", 5, "rejected"),
            attempt("below", "force_B", 6, "timeout"),
            attempt("incomplete", "force_A", 5, "not_run"),
            attempt("incomplete", "force_A", 6, "error"),
            {"eval_mode": "free"},
        ])
        self.write_rows(rows)
        completed = subprocess.run(
            [sys.executable, calibrate.__file__, self.manifest_path, self.rows_path],
            check=True, capture_output=True, text=True,
        )
        report = json.loads(completed.stdout)
        self.assertEqual(report["candidate_counts"], {
            "eligible": 1, "below_threshold": 1, "insufficient_evidence": 2,
        })
        self.assertEqual(report["min_successes_per_route"], 2)
        self.assertEqual(report["ignored_non_forced_rows"], 1)
        eligible, below, incomplete, unrun = report["candidates"]
        self.assertEqual(eligible["theorem_family"], below["theorem_family"])
        self.assertNotEqual(eligible["theorem_id"], below["theorem_id"])
        self.assertIsNone(unrun["theorem_family"])
        self.assertEqual(eligible["by_route"]["A"]["verified"], 2)
        self.assertEqual(below["by_route"]["B"]["lean_status_counts"]["timeout"], 1)
        self.assertEqual(below["by_route"]["B"]["technical_failures"], 0)
        self.assertEqual(incomplete["by_route"]["A"]["technical_failures"], 2)
        self.assertEqual(incomplete["by_route"]["B"]["missing"], 2)
        self.assertEqual(unrun["by_route"]["A"]["planned"], 2)
        self.assertEqual(unrun["by_route"]["A"]["rows"], 0)

    def test_inconsistent_rows_are_rejected(self):
        first = attempt("eligible", "force_A", 5, "pass")
        second = attempt("eligible", "force_B", 5, "pass")
        for rows, message in (
            ([first, first], "duplicate cell"),
            ([dict(first, decoding_seed=7)], "unplanned candidate"),
            ([dict(first, theorem_id="unknown")], "unplanned candidate"),
            ([first, dict(second, theorem_family="other_group")], "inconsistent theorem family"),
            ([dict(first, source_kind="reference")], "frozen baseline"),
            ([dict(first, train_arm="A", training_seed=1)], "frozen baseline"),
            ([dict(first, verified=1)], "inconsistent Lean status"),
            ([dict(first, route_label="B")], "fixed scaffold"),
            ([first, dict(second, generation={"model": "different"})], "share generation"),
        ):
            with self.subTest(message=message):
                self.write_rows(rows)
                with self.assertRaisesRegex(ValueError, message):
                    calibrate.read_results(self.rows_path, *calibrate.read_manifest(self.manifest_path)[:2])

    def test_manifest_rejects_duplicate_candidates_and_seeds(self):
        for key, value in (("theorem_ids", ["x", "x"]), ("decoding_seeds", [1, 1])):
            with self.subTest(key=key):
                manifest = {**self.manifest, key: value}
                self.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "unique"):
                    calibrate.read_manifest(self.manifest_path)


if __name__ == "__main__":
    unittest.main()
