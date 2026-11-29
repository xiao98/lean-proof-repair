"""Run the route-retention CPU checks without downloading any model weights."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def main():
    lean = os.environ.get("LEAN_BIN") or shutil.which("lean")
    if not lean:
        raise SystemExit('First run: export LEAN_BIN="$(bash env/setup_lean.sh)"')
    env = dict(os.environ, LEAN_BIN=lean, LEAN=lean, PYTHONDONTWRITEBYTECODE="1")

    def call(*args, input_text=None, capture=False):
        return subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, env=env,
                              input=input_text, text=True, stdout=subprocess.PIPE if capture else None,
                              check=True).stdout

    call("benchmark/validate.py", "--lean", lean)
    for component in ("benchmark", "training", "evaluation", "inference"):
        call("-m", "unittest", "discover", "-s", component, "-p", "test_*.py")
    data = call("experiment/prepare.py", capture=True)
    rows = [json.loads(line) for line in data.splitlines()]
    fixtures = json.loads((ROOT / "benchmark/fixtures.json").read_text())["families"]
    assert len(rows) == len(fixtures) > 0
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "public-dev.jsonl"
        path.write_text(data)
        schedule = json.loads(call("training/train_fd.py", "--plan-only", "--data", path,
                                   "--seed", "17", "--epochs", "2", capture=True))
        assert len(schedule["assignments"]) == len(rows) * 2
    for row, fixture in zip(rows, fixtures, strict=True):
        route = fixture["routes"]["B"]
        for attempt, prefix in ((route["scaffold"] + "\n" + route["completion"], "The last proof was accepted"),
                                ("sorry", "The last response did not meet")):
            message = dict(id=row["id"], prompt=row["prompt"], attempt=attempt, assigned_hint=row["feedback_a"])
            response = json.loads(call("experiment/coach.py", input_text=json.dumps(message), capture=True))
            assert response["feedback"].startswith(prefix) and response["feedback"].endswith(row["feedback_a"])
    print(f"CPU smoke passed for {len(rows)} public fixtures. Teacher and schedule interfaces connected.")


if __name__ == "__main__":
    main()
