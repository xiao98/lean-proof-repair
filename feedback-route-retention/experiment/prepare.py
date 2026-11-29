"""Export public statements and paired teacher-only hints from a route manifest."""
import argparse
import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from inference.prompts import render_prompt

DEFAULT = PROJECT / "benchmark" / "fixtures.json"


def entries(manifest):
    seen = set()
    for family in json.loads(manifest.read_text())["families"]:
        key = family["id"]
        base = [v for v in family["variants"] if v["id"] == "base"]
        if len(base) != 1 or key in seen:
            raise ValueError(f"Duplicate ID or missing base for {key}")
        seen.add(key)
        row = dict(id=key, prompt=render_prompt(base[0], None),
                   feedback_a=family["routes"]["A"]["advice"],
                   feedback_b=family["routes"]["B"]["advice"])
        yield row, base[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT)
    args = parser.parse_args()
    for row, _ in entries(args.manifest):
        print(json.dumps(row, ensure_ascii=False))
