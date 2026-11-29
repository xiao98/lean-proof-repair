# Frozen checkpoint inference

Run from the project root with Python 3.9 or later and Lean 4.19.0. The runner uses one plain proof prompt per planned attempt and checks the generated suffix against the fixture. Its standard-library verification can also be used by other tools through `inference.verify.verify_attempt`. Use `inference.prompts.render_prompt` to reproduce the prompt.

| Mode | Declaration | Proof prefix supplied |
| --- | --- | --- |
| `free` | Base with both routes available | None |
| `force_A` | Base | Route A scaffold |
| `force_B` | Base | Route B scaffold |
| `block_A` | Fixture with the A-specific premise removed | None |
| `block_B` | Fixture with the B-specific premise removed | None |

For the blocked controls, the fixture certificates establish an unavailable scaffold obligation and a surviving proof on the altered declaration. A successful alternate proof can still need route review.

## Reference smoke and tests

```bash
export LEAN_BIN=/absolute/path/to/lean
python -B -m unittest discover -s inference -v
python -B inference/run_baseline.py --reference --output reference.jsonl
```

Reference replay uses trusted fixture proofs and records `source_kind: reference`. The default exercises every mode in every fixture. To exercise both available free-choice reference scripts, add `--decode-seeds 0 1`. Replay checks fixture and verifier behavior. Use a checkpoint for model performance measurements.

## Checkpoints

With PyTorch and Transformers installed, use a local causal language model directory or an already cached Hugging Face model ID. Record an immutable `--hf-revision` for a cached model, or preserve the exact local checkpoint files in the experiment manifest. The runner loads models in evaluation mode and disables remote model code. It reads local or cached weights and tokenizers without downloading them.

```bash
python -B inference/run_baseline.py \
  --hf-model /path/to/local-checkpoint --device auto \
  --decode-seeds 21 22 --max-new-tokens 96 --temperature 0.2 \
  --output frozen.jsonl --review-output review.jsonl
```

A local llama.cpp completion binary can generate from an existing GGUF.

```bash
python -B inference/run_baseline.py \
  --gguf /path/to/checkpoint.gguf --llama-bin /path/to/llama-completion \
  --family equality_bridge --decode-seeds 42 --max-new-tokens 48 \
  --output frozen_gguf.jsonl
```

Each JSONL row stores the fixture and mode, generation provenance, decoding seed, prompt and decoded output, checked declaration, normalized completion, Lean status and logs, and route basis. For GGUF, the model SHA-256 and llama.cpp build are recorded. A run requires new output paths. Use `--family ID` repeatedly to select fixture instances. `theorem_family` identifies their group when supplied and `theorem_id` identifies the instance. `--modes` can restrict the mode subset.

## Proof verification and route review

The checker accepts a fixed, line-oriented subset of Lean tactic scripts. It handles one optional Markdown code fence around the entire output and one optional leading `by`. A forced scaffold belongs to the checker and is prepended to the parsed suffix. Lean elaborates the original declaration with that body, under a heartbeat limit and a wall timeout, and the checker requires an axiom-free audit of `target`.

The grammar includes basic tactics such as `intro`, `refine`, `apply`, `exact`, `cases`, and `rfl`. For example, `exact congrArg f he` may check, while `have h := by ...`, `rw [h]`, `omega`, comments, trailing explanation, nested `by` blocks, and top-level Lean commands are excluded. Rejected outputs are logged as `rejected`. A Lean elaboration or audit failure is `fail`, a Lean deadline is `timeout`, and infrastructure errors use `error` or `not_run`. Record the parser rejection rate separately from verification performance on development fixtures before freezing the prompt and parser for checkpoint comparisons. Review representative development rejections to see which omissions are driving that rate.

Verified attempts receive A or B automatically when they used the fixed forced scaffold or start with an exact, unambiguous active scaffold. Other verified proofs have `route_label: unknown`; for example, `exact congrArg f he` on the equality fixture uses the A mechanism even though it skips the literal scaffold. Decide its route through blind review. Unverified attempts carry `verified: false` and retain their distinct failure status.

With `--review-output`, verified unknowns get randomly ordered review IDs and a separate file containing the checked declaration, proof and descriptions of A/B. Give that file to two independent reviewers while withholding the raw logs. The theorem declaration itself can reveal which premises are present. Reviewers each return JSONL with `review_id` and `route_label` only. They use `A` or `B` for a clearly used specified mechanism, `hybrid` for genuine use of both, `other` for a clearly distinct mechanism, and `unknown` for ambiguous attribution. A label applies only when the two reviewers agree.

For trained checkpoint evaluation use the same runner and settings with `--train-arm A`, `B`, or `balanced` and the corresponding `--training-seed`. Export the combined raw logs to the scorer's schema, optionally adding independent reviewer files.

```bash
python -B inference/prepare_scores.py raw_train_*.jsonl \
  --reviewers reviewer1.jsonl reviewer2.jsonl --output scored_attempts.jsonl
python -B evaluation/score.py design.json scored_attempts.jsonl
```

The exporter copies verified conclusions and includes completed failed attempts. Infrastructure errors and unrun cells remain missing in the matched report. Keep frozen baseline and reference files separate from trained arm scoring. The retained local checkpoint smoke is described in [sample/REPORT.md](sample/REPORT.md).
