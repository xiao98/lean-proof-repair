import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from collections import Counter

from training.protocol import (
    ARMS, Example, build_schedule, completion_predictions, read_examples, teacher_prompt,
)
from training.train_fd import collect_feedback, distillation_loss, update_teacher


def log_softmax(logits):
    largest = max(logits)
    normalizer = largest + math.log(sum(math.exp(value - largest) for value in logits))
    return [value - normalizer for value in logits]


class TrainingProtocolTests(unittest.TestCase):
    def test_schedule_matches_exposures_and_seeds(self):
        ids = ["lemma2", "lemma1", "lemma3"]
        schedule = build_schedule(ids, 4, 32)
        self.assertEqual(schedule, build_schedule(ids[::-1], 4, 32))
        self.assertNotEqual(schedule, build_schedule(ids, 4, 33))
        self.assertEqual(len({slot.rollout_seed for slot in schedule}), 12)
        for epoch in range(1, 5):
            self.assertCountEqual([slot.theorem_id for slot in schedule if slot.epoch == epoch], ids)
        for lemma in ids:
            for arm, expected in zip(ARMS, ({"A": 4}, {"B": 4}, {"A": 2, "B": 2})):
                counts = Counter(slot.label(arm) for slot in schedule if slot.theorem_id == lemma)
                self.assertEqual(counts, expected)
        with self.assertRaisesRegex(ValueError, "even"):
            build_schedule(ids, 3, 32)

    def test_student_and_teacher_completion_alignment(self):
        self.assertEqual(list(range(7))[completion_predictions(4, 3)], [3, 4, 5])
        self.assertEqual(list(range(11))[completion_predictions(8, 3)], [7, 8, 9])
        self.assertTrue(teacher_prompt("public", "hint").endswith("\n\npublic"))
        with self.assertRaises(ValueError):
            completion_predictions(4, 0)

    def test_input_validation(self):
        row = b'{"id":"lemma","prompt":"public","feedback_a":"left","feedback_b":"right"}'
        self.assertEqual(read_examples(row)["lemma"].feedback("A"), "left")
        for source in (b"", b"xyz", b"{}", row + b"\n" + row, row.replace(b"right", b"left")):
            with self.subTest(source=source), self.assertRaises(ValueError):
                read_examples(source)

    def test_plan_only_cli_uses_no_model(self):
        example = {"id": "lemma", "prompt": "public", "feedback_a": "left", "feedback_b": "right"}
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / "training.jsonl"
            data.write_text(json.dumps(example) + "\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "training.train_fd", "--data", str(data),
                 "--seed", "2", "--epochs", "2", "--plan-only"],
                check=True, capture_output=True, text=True,
            )
        plan = json.loads(result.stdout)
        self.assertEqual(plan["run_seed"], 2)
        self.assertCountEqual([slot["balanced_label"] for slot in plan["assignments"]], ["A", "B"])

    def test_feedback_command_contract(self):
        example = Example("lemma", "public", "left", "right π")
        command = [sys.executable, "-c", "import json, sys; print(json.dumps({'feedback': input()}))"]
        feedback = collect_feedback(command, 5, example, "B", "sampled completion")
        self.assertEqual(json.loads(feedback), {
            "id": "lemma", "prompt": "public", "assigned_hint": "right π", "attempt": "sampled completion",
        })
        invalid = [sys.executable, "-c", "print('{}')"]
        with self.assertRaisesRegex(ValueError, "invalid feedback"):
            collect_feedback(invalid, 5, example, "A", "sampled completion")

    def test_forward_kl_surrogate_and_top_k_finite_difference(self):
        logits = [0.2, -0.4, 0.7]
        teacher_probs = [0.7, 0.2, 0.1]
        for top_k in (0, 2):
            indices = sorted(range(3), key=teacher_probs.__getitem__, reverse=True)[:top_k or 3]

            def objectives(values):
                student_logp = log_softmax(values)
                ce = -sum(teacher_probs[i] * student_logp[i] for i in indices)
                constant = sum(teacher_probs[i] * math.log(teacher_probs[i]) for i in indices)
                return ce, ce + constant

            retained_mass = sum(teacher_probs[i] for i in indices)
            for index in range(3):
                student_probability = math.exp(log_softmax(logits)[index])
                target = teacher_probs[index] if index in indices else 0
                expected_gradient = retained_mass * student_probability - target
                plus, minus = logits.copy(), logits.copy()
                plus[index] += 1e-5
                minus[index] -= 1e-5
                for upper, lower in zip(objectives(plus), objectives(minus)):
                    self.assertAlmostEqual((upper - lower) / 2e-5, expected_gradient, places=8)

    @unittest.skipUnless(importlib.util.find_spec("torch"), "requires PyTorch, no model checkpoint")
    def test_tensor_loss_slices_feedback_detachment_and_ema(self):
        import torch

        class ConstantLogits(torch.nn.Module):
            def __init__(self, logits):
                super().__init__()
                self.token_logits = torch.nn.Parameter(torch.tensor(logits))

            def forward(self, input_ids, use_cache):
                self.input_ids = input_ids
                return type("Output", (), {"logits": self.token_logits.expand(1, input_ids.size(-1), -1)})

        student = ConstantLogits([0.1, -0.4, 0.7])
        teacher = ConstantLogits([math.log(0.7), math.log(0.2), math.log(0.1)])
        completion = torch.tensor([[1, 2, 0]])
        loss, mass = distillation_loss(
            student, teacher, torch.tensor([[0, 1]]), torch.tensor([[2, 2, 0, 1]]), completion, 2,
        )
        loss.backward()
        self.assertEqual(student.input_ids.tolist(), [[0, 1, 1, 2, 0]])
        self.assertEqual(teacher.input_ids.tolist(), [[2, 2, 0, 1, 1, 2, 0]])
        self.assertAlmostEqual(mass.item(), 0.9, places=6)
        self.assertIsNone(teacher.token_logits.grad)
        expected = 3 * (0.9 * student.token_logits.detach().softmax(-1) - torch.tensor([0.7, 0.2, 0]))
        torch.testing.assert_close(student.token_logits.grad, expected)
        teacher_before = teacher.token_logits.detach().clone()
        update_teacher(teacher, student, 0.9)
        torch.testing.assert_close(teacher.token_logits, 0.9 * teacher_before + 0.1 * student.token_logits)


if __name__ == "__main__":
    unittest.main()
