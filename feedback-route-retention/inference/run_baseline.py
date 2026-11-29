#!/usr/bin/env python3
"""Generate and Lean-check one completion per frozen checkpoint evaluation cell."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
from uuid import uuid4

try:
    from .prompts import render_prompt
    from .verify import verify_attempt
except ImportError:  # Direct script invocation.
    from prompts import render_prompt
    from verify import verify_attempt

MODES = ("free", "force_A", "force_B", "block_A", "block_B")
FIXTURES = Path(__file__).resolve().parents[1] / "benchmark" / "fixtures.json"


def select_case(family, mode):
    variant_id = f"remove_{mode[-1]}" if mode.startswith("block_") else "base"
    variant = next(item for item in family["variants"] if item["id"] == variant_id)
    forced = mode[-1] if mode.startswith("force_") else None
    scaffold = family["routes"][forced]["scaffold"] if forced else None
    return variant, forced, scaffold


def classify_route(family, variant, forced, verdict):
    if not verdict["verified"]:
        return "unknown", "unverified"
    if forced:
        return forced, "fixed_scaffold"
    script = verdict["normalized_completion"].splitlines()
    matches = []
    for label in variant["active_routes"]:
        prefix = family["routes"][label]["scaffold"].splitlines()
        if script[:len(prefix)] == prefix:
            matches.append(label)
    if len(matches) == 1:
        return matches[0], "exact_scaffold_prefix"
    return "unknown", "needs_review"


def reference_completion(family, variant, forced, seed):
    active = variant["active_routes"]
    route = family["routes"][forced or active[seed % len(active)]]
    return route["completion"] if forced else f"{route['scaffold']}\n{route['completion']}"


class HuggingFace:
    def __init__(self, model, revision, device):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.torch = torch
        self.device = device if device != "auto" else ("cuda" if torch.cuda.is_available() else "cpu")
        options = dict(revision=revision, trust_remote_code=False, local_files_only=True)
        self.tokenizer = AutoTokenizer.from_pretrained(model, **options)
        self.model = AutoModelForCausalLM.from_pretrained(model, **options).to(self.device).eval()
        self.provenance = {
            "backend": "huggingface",
            "model": Path(model).name if Path(model).is_dir() else model,
            "revision": revision or getattr(self.model.config, "_commit_hash", None),
            "device": self.device, "torch_version": str(torch.__version__),
        }

    def generate(self, prompt, seed, args):
        self.torch.manual_seed(seed)
        encoded = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        options = dict(
            max_new_tokens=args.max_new_tokens, do_sample=args.temperature > 0,
        )
        if options["do_sample"]:
            options.update(temperature=args.temperature, top_p=1.0, top_k=0)
        if self.tokenizer.pad_token_id is None and self.tokenizer.eos_token_id is not None:
            options["pad_token_id"] = self.tokenizer.eos_token_id
        with self.torch.inference_mode():
            sequence = self.model.generate(**encoded, **options)[0]
        continuation = sequence[encoded.input_ids.shape[1]:]
        return self.tokenizer.decode(continuation, skip_special_tokens=True), ""


class LlamaCpp:
    def __init__(self, binary, checkpoint, threads):
        self.binary = binary
        self.checkpoint = checkpoint
        self.threads = threads
        version = subprocess.run([str(binary), "--version"], capture_output=True,
                                 text=True, timeout=10, check=True)
        digest = hashlib.sha256()
        with checkpoint.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        self.provenance = {
            "backend": "llama.cpp", "model": checkpoint.name, "model_sha256": digest.hexdigest(),
            "version": (version.stdout + version.stderr).strip(),
            "threads": threads, "context_tokens": 1024,
        }

    def generate(self, prompt, seed, args):
        command = [
            str(self.binary), "--model", str(self.checkpoint), "--no-conversation",
            "--simple-io", "--no-display-prompt", "--no-warmup", "--ctx-size", "1024",
            "--threads", str(self.threads), "--n-predict", str(args.max_new_tokens),
            "--seed", str(seed), "--temp", str(args.temperature), "--top-k", "0",
            "--top-p", "1", "--min-p", "0", "--prompt", prompt,
        ]
        generated = subprocess.run(
            command, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
            errors="replace", timeout=args.generation_timeout, check=False,
        )
        if generated.returncode:
            raise RuntimeError(f"llama.cpp exit {generated.returncode}: {generated.stderr}")
        return generated.stdout, generated.stderr


def write_row(stream, row):
    stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    stream.flush()


def run(args, fixture_data, fixture_sha256, families, lean_version, backend, output, review):
    review_rows = []
    had_error = False
    provenance = backend.provenance if backend else {"backend": "reference"}
    for family in families:
        for mode in args.modes:
            variant, forced, scaffold = select_case(family, mode)
            prompt = render_prompt(variant, scaffold)
            for seed in args.decode_seeds:
                row = {
                    "source_kind": "llm" if backend else "reference",
                    "theorem_family": family.get("group_id", family["id"]), "theorem_id": family["id"],
                    "variant": variant["id"], "eval_mode": mode, "decoding_seed": seed,
                    "forced_route": forced, "scaffold": scaffold, "prompt": prompt,
                    "completion": None, "generation_log": "", "generation_error": None,
                    "generation": {**provenance, "max_new_tokens": args.max_new_tokens,
                                   "temperature": args.temperature},
                    "lean_version": lean_version,
                    "fixture_schema_version": fixture_data["schema_version"],
                    "fixture_sha256": fixture_sha256,
                    "training_seed": args.training_seed, "train_arm": args.train_arm,
                    "review_id": None,
                }
                try:
                    if backend:
                        row["completion"], row["generation_log"] = backend.generate(prompt, seed, args)
                    else:
                        row["completion"] = reference_completion(family, variant, forced, seed)
                except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
                    row.update(
                        generation_error=str(exc), lean_status="not_run", verified=False,
                        route_label="unknown", route_basis="unverified",
                        checked_theorem=variant["theorem"], normalized_completion=None,
                        lean_stdout="", lean_stderr="", verifier_detail="",
                    )
                    had_error = True
                else:
                    verdict = verify_attempt(variant, scaffold, row["completion"], args.lean_bin,
                                             timeout=args.lean_timeout)
                    row.update(verdict)
                    row["route_label"], row["route_basis"] = classify_route(family, variant, forced, verdict)
                    had_error |= row["lean_status"] == "error"
                    if row["route_basis"] == "needs_review" and review is not None:
                        row["review_id"] = uuid4().hex
                        review_rows.append({
                            "review_id": row["review_id"], "theorem": variant["theorem"],
                            "proof": row["normalized_completion"], "route_label": None,
                            "routes": {label: route["advice"] for label, route in family["routes"].items()},
                        })
                write_row(output, row)
    if review is not None:
        for row in sorted(review_rows, key=lambda item: item["review_id"]):
            write_row(review, row)
    return had_error


def get_args():
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--reference", action="store_true", help="replay trusted fixture scripts")
    sources.add_argument("--hf-model", help="local checkpoint path or cached Hugging Face model")
    sources.add_argument("--gguf", type=Path, help="local checkpoint for llama.cpp")
    parser.add_argument("--hf-revision")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--llama-bin", type=Path)
    parser.add_argument("--llama-threads", type=int, default=2)
    parser.add_argument("--fixtures", type=Path, default=FIXTURES)
    parser.add_argument("--family", action="append", help="evaluate this family (repeatable)")
    parser.add_argument("--modes", nargs="+", choices=MODES, default=MODES)
    parser.add_argument("--decode-seeds", nargs="+", type=int, default=[0])
    parser.add_argument("--max-new-tokens", type=int, default=96)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--generation-timeout", type=float, default=90, help="llama.cpp wall timeout in seconds")
    parser.add_argument("--lean-bin", default=os.environ.get("LEAN_BIN", "lean"))
    parser.add_argument("--lean-timeout", type=float, default=5)
    parser.add_argument("--train-arm", choices=("A", "B", "balanced"))
    parser.add_argument("--training-seed", type=int)
    parser.add_argument("--output", type=Path, required=True, help="new JSONL output file")
    parser.add_argument("--review-output", type=Path, help="new JSONL for blinded route review")
    args = parser.parse_args()
    if args.gguf and not args.llama_bin:
        parser.error("--gguf requires --llama-bin")
    if (args.train_arm is None) != (args.training_seed is None) or (args.reference and args.train_arm):
        parser.error("training arm and seed are paired metadata for model output only")
    for values in (args.decode_seeds, args.modes, args.family or []):
        if len(values) != len(set(values)):
            parser.error("duplicate modes, families, or decoding seeds")
    if not all(0 <= seed < 2**32 - 1 for seed in args.decode_seeds):
        parser.error("decoding seeds must be in [0, 2**32 - 2]")
    if not 1 <= args.max_new_tokens <= 512 or not 1 <= args.llama_threads <= 32:
        parser.error("max new tokens must be 1–512 and llama threads must be 1–32")
    if not (math.isfinite(args.temperature) and args.temperature >= 0):
        parser.error("temperature must be finite and nonnegative")
    if not all(math.isfinite(value) and value > 0 for value in (args.lean_timeout, args.generation_timeout)):
        parser.error("timeouts must be positive and finite")
    if args.output.exists() or (args.review_output and args.review_output.exists()):
        parser.error("output files must be new")
    if args.review_output and args.output.resolve() == args.review_output.resolve():
        parser.error("raw and review files must be distinct")
    return parser, args


def main():
    from contextlib import ExitStack

    parser, args = get_args()
    try:
        fixture_bytes = args.fixtures.read_bytes()
        fixtures = json.loads(fixture_bytes)
        fixture_sha256 = hashlib.sha256(fixture_bytes).hexdigest()
        families = [item for item in fixtures["families"] if not args.family or item["id"] in args.family]
        if args.family and set(args.family) != {item["id"] for item in families}:
            raise ValueError("unknown fixture family")
        lean_version = subprocess.run([args.lean_bin, "--short-version"], capture_output=True,
                                      text=True, timeout=10, check=True).stdout.strip()
        if lean_version != fixtures["lean_version"]:
            raise ValueError(f"expected Lean {fixtures['lean_version']}, got {lean_version!r}")
        if args.hf_model:
            backend = HuggingFace(args.hf_model, args.hf_revision, args.device)
        elif args.gguf:
            backend = LlamaCpp(args.llama_bin.resolve(), args.gguf.resolve(), args.llama_threads)
        else:
            backend = None
        with ExitStack() as stack:
            output = stack.enter_context(args.output.open("x", encoding="utf-8"))
            review = stack.enter_context(args.review_output.open("x", encoding="utf-8")) if args.review_output else None
            had_error = run(args, fixtures, fixture_sha256, families, lean_version, backend, output, review)
    except (ImportError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")
    return int(had_error)


if __name__ == "__main__":
    raise SystemExit(main())
