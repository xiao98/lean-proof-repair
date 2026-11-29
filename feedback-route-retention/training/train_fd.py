"""Single-device, single-rollout feedback distillation for causal Transformers."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import re
import shlex
import subprocess
import time
from pathlib import Path

try:
    from .protocol import (
        ARMS, build_schedule, completion_predictions, plan_dict, read_examples,
        save_json, teacher_prompt,
    )
except ImportError:
    from protocol import (
        ARMS, build_schedule, completion_predictions, plan_dict, read_examples,
        save_json, teacher_prompt,
    )


def score_completion(model, prefix, completion):
    import torch

    sequence = model(input_ids=torch.cat((prefix, completion), dim=-1), use_cache=False)
    points = completion_predictions(prefix.size(-1), completion.size(-1))
    return sequence.logits[0, points, :]


def distillation_loss(student, teacher, student_prefix, teacher_prefix, completion, top_k):
    """Compute the paper's forward-KL gradient surrogate on one sampled completion."""
    import torch

    if student is teacher:
        raise ValueError("student and teacher must have independent parameters")
    student_logp = score_completion(student, student_prefix, completion).float().log_softmax(-1)
    with torch.no_grad():
        teacher_logp = score_completion(teacher, teacher_prefix, completion).float().log_softmax(-1)
        vocab_size = teacher_logp.size(-1)
        if not 0 <= top_k <= vocab_size:
            raise ValueError("top_k must be between zero and vocabulary size")
        indices = None
        if 0 < top_k < vocab_size:
            # Truncate the vocabulary sum after normalization, keeping the original probability mass.
            teacher_logp, indices = teacher_logp.topk(top_k, dim=-1)
        teacher_probs = teacher_logp.exp()
        retained_mass = teacher_probs.sum(-1).mean()
    if indices is not None:
        student_logp = student_logp.gather(-1, indices)
    cross_entropy = -(teacher_probs * student_logp).sum()
    return cross_entropy, retained_mass


def sample_completion(student, student_prefix, generation_config, rollout_seed):
    """Isolate the student RNG used for this schedule slot."""
    import torch

    device = student_prefix.device
    cuda_devices = [device.index] if device.type == "cuda" else []
    with torch.no_grad(), torch.random.fork_rng(devices=cuda_devices):
        # Only seed generators whose state this context restores.
        torch.random.default_generator.manual_seed(rollout_seed)
        if device.type == "cuda":
            torch.cuda.default_generators[device.index].manual_seed(rollout_seed)
        result = student.generate(
            input_ids=student_prefix,
            attention_mask=torch.ones_like(student_prefix),
            generation_config=generation_config,
        )
    return result[:, student_prefix.size(-1):]


def update_teacher(teacher, student, weight):
    import torch

    with torch.no_grad():
        for teacher_parameter, student_parameter in zip(
            teacher.parameters(), student.parameters(), strict=True
        ):
            teacher_parameter.lerp_(student_parameter, 1 - weight)


def encode_prefix(tokenizer, theorem_id, variant, prompt, args, context_limit):
    if args.chat_template:
        ids = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=True,
            add_generation_prompt=True,
            return_tensors="pt",
        )
    else:
        ids = tokenizer(prompt, return_tensors="pt")["input_ids"]
    length = ids.size(-1)
    if length < 1 or (context_limit and length + args.max_new_tokens > context_limit):
        raise ValueError(
            f"{theorem_id!r} {variant} prefix has {length} tokens; "
            f"{args.max_new_tokens} additional tokens must fit within {context_limit}"
        )
    return ids


def configured_prefixes(tokenizer, examples, args, context_limit):
    result = {}
    for theorem_id, example in examples.items():
        variants = {"student": example.prompt}
        if not args.feedback_command:
            variants.update({label: teacher_prompt(example.prompt, example.feedback(label))
                             for label in ("A", "B")})
        result[theorem_id] = {
            variant: encode_prefix(tokenizer, theorem_id, variant, prompt, args, context_limit)
            for variant, prompt in variants.items()
        }
    return result


def collect_feedback(command, timeout, example, label, attempt):
    request = {
        "id": example.id,
        "prompt": example.prompt,
        "attempt": attempt,
        "assigned_hint": example.feedback(label),
    }
    try:
        result = subprocess.run(
            command, input=json.dumps(request, ensure_ascii=False) + "\n",
            capture_output=True, encoding="utf-8", check=True, timeout=timeout,
        )
        response = json.loads(result.stdout)
        feedback = response.get("feedback") if isinstance(response, dict) else None
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise RuntimeError(f"feedback command failed for {example.id!r}: {exc}") from exc
    if not isinstance(feedback, str) or not feedback.strip():
        raise ValueError(f"feedback command returned empty or invalid feedback for {example.id!r}")
    return feedback


def run(args, examples, plan, assignments):
    import transformers
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig

    if args.output.exists():
        raise ValueError(f"output directory already exists: {args.output}")
    device = torch.device(args.device)
    if device.type not in ("cpu", "cuda"):
        raise ValueError("use cpu or a single cuda device")
    if device.type == "cuda":
        if not torch.cuda.is_available():
            raise ValueError("CUDA is unavailable")
        if device.index is None:
            device = torch.device("cuda", torch.cuda.current_device())
        with torch.cuda.device(device):
            if args.dtype == "bfloat16" and not torch.cuda.is_bf16_supported(including_emulation=False):
                raise ValueError("this CUDA device lacks native bfloat16 support; use float32")
    torch.manual_seed(args.seed)
    tokenizer = AutoTokenizer.from_pretrained(
        args.model, revision=args.revision, local_files_only=not args.allow_downloads,
    )
    student = AutoModelForCausalLM.from_pretrained(
        args.model, revision=args.revision, local_files_only=not args.allow_downloads,
        torch_dtype=getattr(torch, args.dtype),
    ).eval()
    if args.top_k > student.config.vocab_size:
        raise ValueError("top-k cannot exceed model vocabulary size")
    context_limits = [
        limit for limit in (
            getattr(student.config, "max_position_embeddings", None),
            tokenizer.model_max_length,
        ) if isinstance(limit, int) and 0 < limit < 10**12
    ]
    context_limit = min(context_limits, default=None)
    encodings = configured_prefixes(tokenizer, examples, args, context_limit)
    eos = student.generation_config.eos_token_id
    if eos is None:
        eos = tokenizer.eos_token_id
    pad = tokenizer.pad_token_id
    if pad is None:
        pad = eos[0] if isinstance(eos, (list, tuple)) else eos
    generation_config = GenerationConfig(
        do_sample=True,
        temperature=1.0,
        top_k=0,
        top_p=1.0,
        max_new_tokens=args.max_new_tokens,
        eos_token_id=eos,
        pad_token_id=pad,
    )

    teacher = copy.deepcopy(student).to(device).eval().requires_grad_(False)
    student.to(device)
    optimizer = torch.optim.AdamW(student.parameters(), lr=args.lr, weight_decay=0)
    args.output.mkdir(parents=True, exist_ok=False)
    save_json(args.output / "schedule.json", plan)
    manifest = {
        **vars(args), "output": str(args.output), "data": str(args.data),
        "protocol": ("attempt-conditioned feedback distillation" if args.feedback_command
                     else "fixed-advice feedback distillation"),
        "loss": "teacher-weighted student cross-entropy sum",
        "data_sha256": plan["data_sha256"],
        "expected_steps": len(assignments),
        "actual_device": str(device),
        "resolved_model_revision": getattr(student.config, "_commit_hash", None),
        "torch_version": torch.__version__,
        "transformers_version": transformers.__version__,
        "status": "running",
    }
    save_json(args.output / "manifest.json", manifest)
    with (args.output / "rollouts.jsonl").open("x", encoding="utf-8") as log:
        for step, assignment in enumerate(assignments, 1):
            started = time.perf_counter()
            label = assignment.label(args.arm)
            prefixes = encodings[assignment.theorem_id]
            student_prefix = prefixes["student"].to(device)
            completion = sample_completion(
                student, student_prefix, generation_config, assignment.rollout_seed,
            )
            example = examples[assignment.theorem_id]
            completion_ids = completion[0].tolist()
            if args.feedback_command:
                attempt = tokenizer.decode(completion_ids, skip_special_tokens=True)
                feedback = collect_feedback(
                    args.feedback_command, args.feedback_timeout, example, label, attempt,
                )
                teacher_prefix = encode_prefix(
                    tokenizer, example.id, "teacher", teacher_prompt(example.prompt, feedback),
                    args, context_limit,
                )
            else:
                feedback = example.feedback(label)
                teacher_prefix = prefixes[label]
            teacher_prefix = teacher_prefix.to(device)
            optimizer.zero_grad(set_to_none=True)
            loss, retained_mass = distillation_loss(
                student, teacher, student_prefix, teacher_prefix, completion, args.top_k,
            )
            if not torch.isfinite(loss):
                raise RuntimeError(f"non-finite loss at step {step}")
            loss.backward()
            grad_norm = torch.nn.utils.clip_grad_norm_(
                student.parameters(), max_norm=1.0, error_if_nonfinite=True,
            )
            optimizer.step()
            if step % args.ema_interval == 0:
                update_teacher(teacher, student, args.ema)
            record = {
                "step": step, "epoch": assignment.epoch, "id": assignment.theorem_id,
                "feedback": label, "teacher_feedback": feedback,
                "rollout_seed": assignment.rollout_seed, "completion_ids": completion_ids,
                "student_prefix_tokens": student_prefix.size(-1),
                "teacher_prefix_tokens": teacher_prefix.size(-1),
                "loss_sum": loss.item(), "teacher_retained_mass": retained_mass.item(),
                "grad_norm": grad_norm.item(),
                "step_seconds": time.perf_counter() - started,
            }
            if device.type == "cuda":
                record["cuda_peak_allocated_bytes"] = torch.cuda.max_memory_allocated(device)
            log.write(json.dumps(record, allow_nan=False) + "\n")
            log.flush()

    student.save_pretrained(args.output / "student")
    tokenizer.save_pretrained(args.output / "student")
    save_json(args.output / "manifest.json", {**manifest, "status": "complete"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True, help="same seed across one arm block")
    parser.add_argument("--epochs", type=int, required=True, help="positive even number")
    parser.add_argument("--plan-only", action="store_true", help="print frozen schedule to stdout")
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--model", help="local Transformers checkpoint or Hugging Face model id")
    parser.add_argument("--revision", help="pin a remote model to its commit")
    parser.add_argument("--allow-downloads", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--dtype", choices=("float32", "bfloat16"), default="float32")
    parser.add_argument("--chat-template", action="store_true")
    parser.add_argument("--feedback-command", help="argv for an attempt-conditioned JSON feedback command")
    parser.add_argument("--feedback-timeout", default=30.0, type=float, help="per-attempt timeout in seconds")
    parser.add_argument("--top-k", type=int, default=25, help="0 uses the full vocabulary")
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--ema", type=float, default=0.9, help="1 freezes the initial teacher")
    parser.add_argument("--ema-interval", type=int, default=5)
    parser.add_argument("--lr", type=float, default=1e-5)
    args = parser.parse_args()
    if not (0 <= args.seed < 2 ** 63):
        parser.error("--seed must be between zero and 2**63 - 1")
    try:
        source = args.data.read_bytes()
        examples = read_examples(source)
        assignments = build_schedule(list(examples), args.epochs, args.seed)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    plan = plan_dict(hashlib.sha256(source).hexdigest(), args.seed, assignments)
    if args.plan_only:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return
    if not (args.arm and args.model and args.output):
        parser.error("training requires --arm, --model, and --output")
    if not (math.isfinite(args.lr) and args.lr > 0 and 0 <= args.ema <= 1):
        parser.error("--lr must be positive and finite, and --ema must be in [0, 1]")
    if args.max_new_tokens < 1 or args.top_k < 0 or args.ema_interval < 1:
        parser.error("token budget and EMA interval must be positive and top-k must be nonnegative")
    if args.allow_downloads and not re.fullmatch(r"[0-9a-fA-F]{40}", args.revision or ""):
        parser.error("--allow-downloads requires a full model commit SHA in --revision")
    if not math.isfinite(args.feedback_timeout) or args.feedback_timeout <= 0:
        parser.error("--feedback-timeout must be positive and finite")
    if args.feedback_command is not None:
        try:
            args.feedback_command = shlex.split(args.feedback_command)
        except ValueError as exc:
            parser.error(str(exc))
        if not args.feedback_command:
            parser.error("--feedback-command must contain a program name")
    run(args, examples, plan, assignments)


if __name__ == "__main__":
    main()
