#!/usr/bin/env python3
"""Score matched proof-route evaluations using only the standard library."""

import argparse
import itertools
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

ARMS = ("A", "B", "balanced")
MODES = ("free", "force_A", "force_B", "block_A", "block_B")
ROUTES = ("A", "B", "hybrid", "other", "unknown")
OUTCOMES = (*ROUTES, "failure")
MISSING = "missing"
RESTRICTIONS = {"force_A": "A", "force_B": "B", "block_A": "B", "block_B": "A"}

ENDPOINTS = {
    "free_route": ("free", "free"),
    "forced_route": ("force_A", "force_B"),
    "blocked_recovery": ("block_B", "block_A"),
    "free_given_both_forced": ("free", "free"),
    "blocked_given_both_forced": ("block_B", "block_A"),
}
CONDITIONAL = {"free_given_both_forced", "blocked_given_both_forced"}
COMPARISONS = {
    "A_vs_B": (("A", "B"), ("B", "A")),
    "A_vs_balanced": (("A", "balanced"), ("balanced", "A")),
    "B_vs_balanced": (("balanced", "B"), ("B", "balanced")),
}
CONTRASTS = tuple(
    (comparison, endpoint) for comparison, endpoint in itertools.product(COMPARISONS, ENDPOINTS)
)
WITHIN_ARM = tuple(itertools.product(ARMS, RESTRICTIONS, ("target_route", "verified")))


def unique_list(values, label, valid):
    if not isinstance(values, list) or not values or not all(map(valid, values)):
        raise ValueError(f"{label} must be a nonempty list of valid values")
    if len(set(values)) != len(values):
        raise ValueError(f"{label} contains duplicates")
    return values


def names(value):
    return isinstance(value, str) and bool(value.strip())


def read_design(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("design must be a JSON object")
    theorems = data.get("theorems")
    if not isinstance(theorems, list) or not all(
        isinstance(item, dict) for item in theorems
    ):
        raise ValueError("theorems must contain objects with family and id")
    theorems = unique_list(
        [(item.get("family"), item.get("id")) for item in theorems],
        "theorems",
        lambda pair: all(map(names, pair)),
    )
    train_seeds = unique_list(
        data.get("training_seeds"), "training_seeds", lambda n: type(n) is int
    )
    decode_seeds = unique_list(
        data.get("decoding_seeds"), "decoding_seeds", lambda n: type(n) is int
    )
    return theorems, train_seeds, decode_seeds


def read_rows(path, design):
    theorems, train_seeds, decode_seeds = design
    expected = set(itertools.product(theorems, train_seeds, decode_seeds, ARMS, MODES))
    rows = {}
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                data = json.loads(line)
                if not isinstance(data, dict):
                    raise ValueError("expected a JSON object")
                theorem = data["theorem_family"], data["theorem_id"]
                train_seed, decode_seed = data["training_seed"], data["decoding_seed"]
                arm, mode = data["train_arm"], data["eval_mode"]
                verified, route = data["verified"], data["route_label"]
                if not all(map(names, theorem)):
                    raise ValueError("theorem identifiers must be nonempty strings")
                if type(train_seed) is not int or type(decode_seed) is not int:
                    raise ValueError("training_seed and decoding_seed must be integers")
                if arm not in ARMS or mode not in MODES:
                    raise ValueError("invalid train_arm or eval_mode")
                if type(verified) is not bool:
                    raise ValueError("verified must be true or false")
                if route not in ROUTES:
                    raise ValueError("route_label must be A, B, hybrid, other, or unknown")
                key = theorem, train_seed, decode_seed, arm, mode
                if key in rows:
                    raise ValueError(f"duplicate cell {key!r}")
                if key not in expected:
                    raise ValueError(f"unexpected cell {key!r}")
                rows[key] = route if verified else "failure"
            except (KeyError, ValueError) as error:
                raise ValueError(f"{path}:{number}: {error}") from error
    return rows


def aligned_contrast(outcomes, comparison, endpoint):
    (positive_a, negative_a), (positive_b, negative_b) = COMPARISONS[comparison]
    if endpoint in CONDITIONAL:
        arms = positive_a, negative_a
        if any(
            outcomes[arm, f"force_{route}"] != route
            for arm, route in itertools.product(arms, ("A", "B"))
        ):
            return None
    mode_a, mode_b = ENDPOINTS[endpoint]
    a_positive, a_negative = outcomes[positive_a, mode_a], outcomes[negative_a, mode_a]
    b_positive, b_negative = outcomes[positive_b, mode_b], outcomes[negative_b, mode_b]
    if MISSING in (a_positive, a_negative, b_positive, b_negative):
        return None
    difference_a = (a_positive == "A") - (a_negative == "A")
    difference_b = (b_positive == "B") - (b_negative == "B")
    return (difference_a + difference_b) / 2


def restriction_effect(outcomes, arm, mode, endpoint):
    restricted, free = outcomes[arm, mode], outcomes[arm, "free"]
    if MISSING in (restricted, free):
        return None
    if endpoint == "verified":
        return (restricted != "failure") - (free != "failure")
    target = RESTRICTIONS[mode]
    return (restricted == target) - (free == target)


def block_metrics(rows, theorem, train_seed, decode_seeds):
    values = {metric: [] for metric in (*CONTRASTS, *WITHIN_ARM)}
    for decode_seed in decode_seeds:
        outcomes = {
            (arm, mode): rows.get((theorem, train_seed, decode_seed, arm, mode), MISSING)
            for arm, mode in itertools.product(ARMS, MODES)
        }
        for metric in CONTRASTS:
            contrast = aligned_contrast(outcomes, *metric)
            if contrast is not None:
                values[metric].append(contrast)
        for metric in WITHIN_ARM:
            effect = restriction_effect(outcomes, *metric)
            if effect is not None:
                values[metric].append(effect)
    return {
        metric: (mean(scores), len(scores)) for metric, scores in values.items()
    }


def mean(estimates):
    defined = [estimate for estimate in estimates if estimate is not None]
    return statistics.fmean(defined) if defined else None


def summarize(blocks):
    result = {}
    for metric in (*CONTRASTS, *WITHIN_ARM):
        estimates, counts = zip(*(block[metric] for block in blocks))
        result[metric] = {
            "estimate": mean(estimates),
            "eligible_theorem_run_blocks": sum(count > 0 for count in counts),
            "eligible_decode_pairs": sum(counts),
        }
    return result


def rate(count, total):
    return count / total if total else None


def distributions(rows, planned_per_arm_mode):
    counts = defaultdict(Counter)
    for (*_, arm, mode), outcome in rows.items():
        counts[arm, mode][outcome] += 1
    results = {arm: {} for arm in ARMS}
    for arm, mode in itertools.product(ARMS, MODES):
        outcomes = counts[arm, mode]
        attempted = sum(outcomes.values())
        verified = attempted - outcomes["failure"]
        results[arm][mode] = {
            "expected": planned_per_arm_mode,
            "attempts": attempted,
            "missing": planned_per_arm_mode - attempted,
            "verified": verified,
            "verification_rate": rate(verified, attempted),
            "outcome_counts": {outcome: outcomes[outcome] for outcome in OUTCOMES},
            "route_rates_per_attempt": {
                route: rate(outcomes[route], attempted) for route in ROUTES
            },
            "route_rates_among_verified": {
                route: rate(outcomes[route], verified) for route in ROUTES
            },
        }
    return results


def format_metrics(summary):
    comparisons = {comparison: {} for comparison in COMPARISONS}
    restrictions = {arm: {mode: {} for mode in RESTRICTIONS} for arm in ARMS}
    for comparison, endpoint in CONTRASTS:
        comparisons[comparison][endpoint] = summary[comparison, endpoint]
    for arm, mode, endpoint in WITHIN_ARM:
        restrictions[arm][mode][endpoint] = summary[arm, mode, endpoint]
    return {
        "contrasts": comparisons["A_vs_B"],
        "contrasts_vs_balanced": {
            comparison: comparisons[comparison]
            for comparison in ("A_vs_balanced", "B_vs_balanced")
        },
        "restriction_effects": restrictions,
    }


def score(rows, design):
    theorems, train_seeds, decode_seeds = design
    blocks = {
        (theorem, train_seed): block_metrics(rows, theorem, train_seed, decode_seeds)
        for theorem, train_seed in itertools.product(theorems, train_seeds)
    }
    run_summaries = {
        run: summarize([blocks[theorem, run] for theorem in theorems])
        for run in train_seeds
    }
    by_theorem = [
        {
            "theorem_family": family,
            "theorem_id": identifier,
            **format_metrics(summarize([blocks[(family, identifier), run] for run in train_seeds])),
        }
        for family, identifier in theorems
    ]
    by_run = [
        {
            "training_seed": run,
            **format_metrics(run_summaries[run]),
        }
        for run in train_seeds
    ]
    overall = summarize(list(blocks.values()))
    for metric, summary in overall.items():
        run_means = [
            run[metric]["estimate"]
            for run in run_summaries.values()
            if run[metric]["estimate"] is not None
        ]
        summary.update(
            estimate=mean(run_means),
            eligible_training_run_pairs=len(run_means),
            run_pair_sd=statistics.stdev(run_means) if len(run_means) > 1 else None,
        )
    primary = format_metrics(overall)
    planned_per_arm_mode = len(theorems) * len(train_seeds) * len(decode_seeds)
    expected = planned_per_arm_mode * len(ARMS) * len(MODES)
    cells_per_match = Counter(key[:3] for key in rows)
    return {
        "design_counts": {
            "theorems": len(theorems),
            "training_run_pairs": len(train_seeds),
            "decoding_seeds_per_cell": len(decode_seeds),
            "expected_attempts": expected,
            "attempts": len(rows),
            "missing": expected - len(rows),
            "complete_theorem_run_decode_units": sum(
                count == len(ARMS) * len(MODES) for count in cells_per_match.values()
            ),
        },
        "overall_paired_contrasts": primary["contrasts"],
        "overall_contrasts_vs_balanced": primary["contrasts_vs_balanced"],
        "overall_restriction_effects": primary["restriction_effects"],
        "per_trained_run_pair": by_run,
        "per_theorem": by_theorem,
        "by_arm_and_eval_mode": distributions(rows, planned_per_arm_mode),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path, help="planned evaluation design JSON")
    parser.add_argument("rows", type=Path, help="one scored attempt per line in JSONL")
    args = parser.parse_args()
    try:
        design = read_design(args.design)
        rows = read_rows(args.rows, design)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")
    print(json.dumps(score(rows, design), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
