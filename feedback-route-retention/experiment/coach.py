"""Summarize the observed attempt, then attach the assigned, verified strategic hint."""
import argparse
import json
import os
import sys
from pathlib import Path

from prepare import DEFAULT, entries
from inference.verify import verify_attempt

MESSAGES = {
    "pass": "The last proof was accepted by Lean.",
    "fail": "The last proof did not pass the Lean check.",
    "rejected": "The last response did not meet the tactic-output format of this exercise.",
}


def feedback(payload, manifest, lean):
    items = {row["id"]: (row, base) for row, base in entries(manifest)}
    row, base = items[payload["id"]]
    if payload["prompt"] != row["prompt"]:
        raise ValueError("The supplied prompt does not match the frozen statement.")
    hint = payload["assigned_hint"]
    if hint not in (row["feedback_a"], row["feedback_b"]):
        raise ValueError("Unregistered strategy hint.")
    verdict = verify_attempt(base, None, payload["attempt"], lean)
    status = verdict["lean_status"]
    if status not in MESSAGES:
        raise RuntimeError(f"Verifier status {status}; retry technical failures separately.")
    return {"feedback": MESSAGES[status] + " " + hint}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT)
    parser.add_argument("--lean", default=os.environ.get("LEAN_BIN", "lean"))
    args = parser.parse_args()
    print(json.dumps(feedback(json.load(sys.stdin), args.manifest, args.lean)))
