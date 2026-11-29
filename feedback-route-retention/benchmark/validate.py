#!/usr/bin/env python3
"""Verify the public fixture interventions with the pinned Lean executable."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from textwrap import indent


FIXTURES = Path(__file__).with_name("fixtures.json")
HEADER = "import Lean\nset_option linter.unusedVariables false\nset_option warningAsError true\n"
ACTIVE = {"base": ["A", "B"], "remove_A": ["B"], "remove_B": ["A"]}


def require(condition, description):
    if not condition:
        raise ValueError(description)


def source(theorem, tactics):
    return f"{HEADER}\n{theorem} := by\n{indent(tactics, '  ')}\n"


def run_lean(lean, path, text):
    path.write_text(text, encoding="utf-8")
    result = subprocess.run([lean, "--json", str(path)], capture_output=True, text=True, timeout=30)
    messages = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    require(result.returncode in (0, 1), f"Lean exited {result.returncode}: {result.stderr}")
    return result.returncode == 0, messages


def check_acceptance(accepted, messages, name, declaration):
    explanations = "\n".join(message["data"] for message in messages)
    require(accepted, f"{name} failed Lean verification:\n{explanations}")
    audit = f"'{declaration}' does not depend on any axioms"
    require(any(message["data"].strip() == audit for message in messages),
            f"{name} did not pass the axiom audit:\n{explanations}")


def validate(manifest, lean):
    require(manifest["schema_version"] == 1, "Unknown fixture schema version")
    version_run = subprocess.run([lean, "--version"], check=True, capture_output=True, text=True, timeout=30)
    version = manifest["lean_version"]
    require(re.search(rf"\bversion {re.escape(version)}(?:[, (]|$)", version_run.stdout),
            f"Expected Lean {version} but got {version_run.stdout.strip()}")

    counts = {
        "families": len(manifest["families"]),
        "variants": 0,
        "scaffold_checks": 0,
        "accepted_routes": 0,
        "blocked_route_rejections": 0,
        "countermodel_certificates": 0,
    }
    require(counts["families"] >= 3, "Expected at least three families")
    names = set()
    with tempfile.TemporaryDirectory(prefix="lean-fixtures-") as directory:
        path = Path(directory) / "Fixture.lean"
        for family in manifest["families"]:
            family_id = family["id"]
            require(family_id not in names, f"Duplicate fixture family {family_id}")
            names.add(family_id)
            variants = {variant["id"]: variant for variant in family["variants"]}
            require(len(family["variants"]) == len(ACTIVE) and variants.keys() == ACTIVE.keys(),
                    f"{family_id} must contain one variant of each kind")
            routes = family["routes"]
            require(routes.keys() == {"A", "B"} and family["refutations"].keys() == routes.keys(),
                    f"{family_id} must contain two routes and two refutations")
            require(routes["A"]["expected_goals"] != routes["B"]["expected_goals"],
                    f"{family_id} route goals must differ")
            require(routes["A"]["scaffold"] != routes["B"]["scaffold"],
                    f"{family_id} route scaffolds must differ")
            require(len({variant["target"] for variant in variants.values()}) == 1,
                    f"{family_id} must preserve the theorem goal across all variants")
            removals = family["removed_binders"]
            require(removals.keys() == routes.keys() and removals["A"] != removals["B"],
                    f"{family_id} must identify a distinct removed binder for each route")
            base_binders = variants["base"]["binders"]
            for route_id, binder in removals.items():
                require(base_binders.count(f" {binder}") == 1,
                        f"{family_id} must have exactly one occurrence of the binder {binder}")
                masked_binders = base_binders.replace(f" {binder}", "", 1)
                require(variants[f"remove_{route_id}"]["binders"] == masked_binders,
                        f"{family_id}/remove_{route_id} must remove only {binder}")

            for variant_id, active_routes in ACTIVE.items():
                variant = variants[variant_id]
                theorem = f"theorem target {variant['binders']} : {variant['target']}"
                name = f"{family_id}/{variant_id}"
                require(variant["theorem"] == theorem, f"{name} theorem disagrees with its binders or target")
                require(variant["active_routes"] == active_routes, f"{name} has unexpected active routes")
                counts["variants"] += 1

                for route_id, route in routes.items():
                    name = f"{family_id}/{variant_id}/{route_id}"
                    goals = route["expected_goals"]
                    require(goals, f"{name} must expose at least one route goal")
                    probe = source(theorem, f"{route['scaffold']}\ntrace_state")
                    _, messages = run_lean(lean, path, probe)
                    state = [message["data"] for message in messages if message["kind"] == "trace"]
                    observed = [line.removeprefix("⊢ ") for trace in state
                                for line in trace.splitlines() if line.startswith("⊢ ")]
                    errors = [message["kind"] for message in messages if message["severity"] == "error"]
                    require(observed == goals and errors == ["Tactic.unsolvedGoals"],
                            f"{name} expected goals {goals}, got {observed} with errors {errors}")
                    counts["scaffold_checks"] += 1

                    body = f"{route['scaffold']}\n{route['completion']}"
                    accepted, messages = run_lean(lean, path, source(theorem, body) + "#print axioms target\n")
                    if route_id in active_routes:
                        check_acceptance(accepted, messages, name, "target")
                        counts["accepted_routes"] += 1
                        continue

                    require(not accepted, f"{name} blocked reference completion unexpectedly accepted")
                    counts["blocked_route_rejections"] += 1
                    refutation = family["refutations"][route_id]
                    goal_index = refutation["goal_index"]
                    require(type(goal_index) is int and 0 <= goal_index < len(goals),
                            f"{name} countermodel references an invalid goal")
                    obligation = goals[goal_index]
                    statement = f"theorem countermodel : ¬ (∀ {variant['binders']}, {obligation})"
                    countermodel = source(statement, refutation["proof"]) + "#print axioms countermodel\n"
                    accepted, messages = run_lean(lean, path, countermodel)
                    check_acceptance(accepted, messages, f"{name} countermodel", "countermodel")
                    counts["countermodel_certificates"] += 1
    return {"lean_version": version, **counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=FIXTURES)
    parser.add_argument("--lean", default=os.environ.get("LEAN", "lean"))
    args = parser.parse_args()
    manifest = json.loads(args.fixtures.read_text(encoding="utf-8"))
    print(json.dumps(validate(manifest, args.lean), indent=2))


if __name__ == "__main__":
    main()
