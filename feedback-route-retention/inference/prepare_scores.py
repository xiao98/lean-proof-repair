#!/usr/bin/env python3
"""Prepare matched scoring rows from model logs and optional blind reviews."""

import argparse
import json
from pathlib import Path

LABELS = {"A", "B", "hybrid", "other", "unknown"}
SCORE_FIELDS = (
    "theorem_family", "theorem_id", "training_seed", "decoding_seed", "train_arm",
    "eval_mode", "verified", "route_label",
)


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("expected a JSON object")
                yield row
            except ValueError as exc:
                raise ValueError(f"{path}:{number}: {exc}") from exc


def read_review(path):
    votes = {}
    for row in read_jsonl(path):
        review_id, label = row["review_id"], row["route_label"]
        if review_id in votes or not isinstance(review_id, str) or label not in LABELS:
            raise ValueError(f"{path}: duplicate review ID or invalid review label")
        votes[review_id] = label
    return votes


def scoring_rows(raw_rows, reviewers):
    rows, review_ids = [], set()
    for raw in raw_rows:
        if raw["source_kind"] != "llm" or raw["train_arm"] is None or raw["training_seed"] is None:
            raise ValueError("scoring input must contain only trained arm model output")
        if raw["lean_status"] not in {"pass", "fail", "rejected", "timeout", "error", "not_run"}:
            raise ValueError(f"invalid Lean status: {raw['lean_status']!r}")
        if raw["verified"] is not (raw["lean_status"] == "pass") or raw["route_label"] not in LABELS:
            raise ValueError("inconsistent verifier result or invalid route label")
        if raw["lean_status"] in {"error", "not_run"}:
            continue
        row = {key: raw[key] for key in SCORE_FIELDS}
        review_id = raw.get("review_id")
        if review_id is not None:
            if review_id in review_ids or not (row["verified"] and row["route_label"] == "unknown"):
                raise ValueError("review ID must uniquely identify a verified, unlabeled proof")
            review_ids.add(review_id)
            if reviewers:
                first, second = (votes.get(review_id) for votes in reviewers)
                if first == second and first is not None:
                    row["route_label"] = first
        rows.append(row)
    if any(votes.keys() - review_ids for votes in reviewers):
        raise ValueError("review file contains an ID absent from the supplied logs")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", nargs="+", type=Path)
    parser.add_argument("--reviewers", nargs=2, type=Path, metavar=("FIRST", "SECOND"))
    parser.add_argument("--output", required=True, type=Path, help="new scoring JSONL")
    args = parser.parse_args()
    try:
        if args.reviewers and args.reviewers[0].resolve() == args.reviewers[1].resolve():
            raise ValueError("reviewers must provide separate files")
        reviewers = [read_review(path) for path in args.reviewers or []]
        rows = scoring_rows((row for path in args.raw for row in read_jsonl(path)), reviewers)
        with args.output.open("x", encoding="utf-8") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
