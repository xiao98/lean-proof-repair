#!/usr/bin/env python3
"""Report frozen-baseline coverage and dual-route calibration eligibility."""

import argparse
import itertools
import json
from collections import Counter
from pathlib import Path

ROUTES = {"force_A": "A", "force_B": "B"}
NON_FORCED = ("free", "block_A", "block_B")
LEAN_STATUSES = ("pass", "fail", "rejected", "timeout", "error", "not_run")
TECHNICAL = ("error", "not_run")


def valid_seed(seed):
    return type(seed) is int and 0 <= seed < 2**32 - 1


def read_manifest(path):
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("expected a candidate manifest object")
    theorem_ids = manifest["theorem_ids"]
    if not isinstance(theorem_ids, list) or not theorem_ids or not all(
        isinstance(theorem, str) and theorem.strip() for theorem in theorem_ids
    ):
        raise ValueError("theorem_ids must list nonempty fixture IDs")
    seeds = manifest["decoding_seeds"]
    if not isinstance(seeds, list) or not seeds or not all(map(valid_seed, seeds)):
        raise ValueError("decoding_seeds must list valid inference seeds")
    if len(set(theorem_ids)) != len(theorem_ids) or len(set(seeds)) != len(seeds):
        raise ValueError("theorem_ids and decoding_seeds must each be unique")
    threshold = manifest.get("min_successes_per_route", 2)
    if type(threshold) is not int or not 1 <= threshold <= len(seeds):
        raise ValueError("min_successes_per_route must be between 1 and the planned route denominator")
    return theorem_ids, seeds, threshold


def read_results(path, theorem_ids, seeds):
    expected = set(itertools.product(theorem_ids, ROUTES, seeds))
    outcomes = {}
    groups = {}
    provenance = None
    ignored = 0
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("expected a JSON object")
                mode = row["eval_mode"]
                if mode in NON_FORCED:
                    ignored += 1
                    continue
                if not isinstance(mode, str) or mode not in ROUTES:
                    raise ValueError("invalid eval_mode")
                route = ROUTES[mode]
                theorem, group = row["theorem_id"], row["theorem_family"]
                seed = row["decoding_seed"]
                if not all(isinstance(value, str) and value.strip() for value in (theorem, group)):
                    raise ValueError("invalid theorem ID or theorem family")
                if not valid_seed(seed):
                    raise ValueError("invalid decoding seed")
                key = theorem, mode, seed
                if key not in expected:
                    raise ValueError(f"unplanned candidate, mode or seed {key!r}")
                if key in outcomes:
                    raise ValueError(f"duplicate cell {key!r}")
                if groups.setdefault(theorem, group) != group:
                    raise ValueError(f"inconsistent theorem family for {theorem!r}")
                if row["source_kind"] != "llm" or any(
                    row[field] is not None for field in ("train_arm", "training_seed")
                ):
                    raise ValueError("calibration requires frozen baseline model rows")
                if row["variant"] != "base" or row["forced_route"] != route:
                    raise ValueError("forced mode requires its matching route and base variant")
                status = row["lean_status"]
                if status not in LEAN_STATUSES or row["verified"] is not (status == "pass"):
                    raise ValueError("inconsistent Lean status and verified flag")
                if status == "pass" and (
                    row["route_label"] != route or row["route_basis"] != "fixed_scaffold"
                ):
                    raise ValueError("verified result requires its matching fixed scaffold label")
                settings = {field: row[field] for field in
                            ("generation", "lean_version", "fixture_schema_version")}
                if provenance is None:
                    provenance = settings
                elif settings != provenance:
                    raise ValueError("forced rows must share generation and verification provenance")
                outcomes[key] = status
            except (KeyError, ValueError) as error:
                raise ValueError(f"{path}:{number}: {error}") from error
    return outcomes, groups, provenance, ignored


def summarize_route(outcomes, theorem, mode, seeds):
    per_seed = {seed: outcomes.get((theorem, mode, seed), "missing") for seed in seeds}
    counts = Counter(per_seed.values())
    technical = sum(counts[status] for status in TECHNICAL)
    return {
        "planned": len(seeds),
        "rows": len(seeds) - counts["missing"],
        "verified": counts["pass"],
        "technical_failures": technical,
        "missing": counts["missing"],
        "lean_status_counts": {status: counts[status] for status in LEAN_STATUSES},
        "outcome_by_decoding_seed": per_seed,
    }


def calibrate(manifest, results):
    theorem_ids, seeds, threshold = manifest
    outcomes, groups, provenance, ignored = results
    candidates = []
    for theorem in theorem_ids:
        by_route = {
            route: summarize_route(outcomes, theorem, mode, seeds)
            for mode, route in ROUTES.items()
        }
        incomplete = [
            route for route, summary in by_route.items()
            if summary["missing"] or summary["technical_failures"]
        ]
        below = [route for route, summary in by_route.items() if summary["verified"] < threshold]
        if incomplete:
            status = "insufficient_evidence"
            reason = "missing or technical results on route(s): " + ", ".join(incomplete)
        elif below:
            status = "below_threshold"
            reason = "too few verified proofs on route(s): " + ", ".join(below)
        else:
            status, reason = "eligible", "both routes met the prespecified threshold"
        candidates.append({
            "theorem_id": theorem,
            "theorem_family": groups.get(theorem),
            "status": status,
            "reason": reason,
            "by_route": by_route,
        })
    totals = Counter(candidate["status"] for candidate in candidates)
    return {
        "decoding_seeds": seeds,
        "min_successes_per_route": threshold,
        "forced_rows": len(outcomes),
        "ignored_non_forced_rows": ignored,
        "provenance": provenance,
        "candidate_counts": {status: totals[status] for status in (
            "eligible", "insufficient_evidence", "below_threshold"
        )},
        "candidates": candidates,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="frozen candidate manifest JSON")
    parser.add_argument("rows", type=Path, help="raw frozen-model JSONL from run_baseline.py")
    args = parser.parse_args()
    try:
        manifest = read_manifest(args.manifest)
        results = read_results(args.rows, *manifest[:2])
        report = calibrate(manifest, results)
        print(json.dumps(report, indent=2, allow_nan=False))
    except (KeyError, OSError, ValueError) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
