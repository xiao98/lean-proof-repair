"""Common inputs and frozen assignment for the three feedback-distillation arms."""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path


ARMS = ("A", "B", "balanced")


@dataclass(frozen=True)
class Example:
    id: str
    prompt: str
    feedback_a: str
    feedback_b: str

    def feedback(self, label: str) -> str:
        return {"A": self.feedback_a, "B": self.feedback_b}[label]


def read_examples(source: bytes) -> dict[str, Example]:
    examples = {}
    for line_number, line in enumerate(source.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError("expected an object")
            keys = ("id", "prompt", "feedback_a", "feedback_b")
            if any(not isinstance(row.get(key), str) or not row[key].strip() for key in keys):
                raise ValueError("id, prompt, feedback_a, and feedback_b must be nonempty strings")
            example = Example(**{key: row[key] for key in keys})
            if example.feedback_a.strip() == example.feedback_b.strip():
                raise ValueError("the two feedback strings must differ")
            if example.id in examples:
                raise ValueError(f"duplicate id {example.id!r}")
            examples[example.id] = example
        except (ValueError, UnicodeError) as exc:
            raise ValueError(f"input line {line_number}: {exc}") from exc
    if not examples:
        raise ValueError("no training examples")
    return examples


def derived_seed(run_seed: int, domain: str, *parts: str | int) -> int:
    message = json.dumps((run_seed, domain, *parts), ensure_ascii=False).encode()
    return int.from_bytes(hashlib.sha256(message).digest()[:8], "big") % (1 << 63)


@dataclass(frozen=True)
class Assignment:
    epoch: int
    theorem_id: str
    rollout_seed: int
    balanced_label: str

    def label(self, arm: str) -> str:
        if arm not in ARMS:
            raise ValueError(f"unknown arm {arm!r}")
        return self.balanced_label if arm == "balanced" else arm


def build_schedule(ids: list[str], epochs: int, run_seed: int) -> list[Assignment]:
    if epochs < 2 or epochs % 2:
        raise ValueError("epochs must be a positive even number for exact per-theorem balance")
    ordered_ids = sorted(ids)
    if not ordered_ids or len(ordered_ids) != len(set(ordered_ids)):
        raise ValueError("training ids must be unique and nonempty")
    assignments = []
    for epoch in range(epochs):
        shuffled = ordered_ids.copy()
        random.Random(derived_seed(run_seed, "order", epoch)).shuffle(shuffled)
        for theorem_id in shuffled:
            first = derived_seed(run_seed, "balanced", epoch // 2, theorem_id) % 2
            balanced_label = ("A", "B")[(first + epoch) % 2]
            assignments.append(Assignment(
                epoch + 1,
                theorem_id,
                derived_seed(run_seed, "rollout", epoch, theorem_id),
                balanced_label,
            ))
    return assignments


def teacher_prompt(public_prompt: str, feedback: str) -> str:
    return f"Proof-strategy feedback:\n{feedback}\n\n{public_prompt}"


def completion_predictions(prefix_length: int, completion_length: int) -> slice:
    """Select the causal logits predicting every completion token, including EOS."""
    if prefix_length < 1 or completion_length < 1:
        raise ValueError("prefix and completion both need at least one token")
    return slice(prefix_length - 1, prefix_length + completion_length - 1)


def plan_dict(data_sha256: str, run_seed: int, assignments: list[Assignment]) -> dict:
    return {
        "schema": 1,
        "data_sha256": data_sha256,
        "run_seed": run_seed,
        "assignments": [asdict(assignment) for assignment in assignments],
    }


def save_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
