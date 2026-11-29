# Local frozen checkpoint smoke

One existing Kimina-Prover-Distill-1.7B Q4_K_M checkpoint generated one raw continuation per mode on each of three development fixtures. All 15 attempts used decoding seed 42, a 48-token generation budget, temperature 0.2, and two CPU threads. The diagnostic used the same plain proof prompt template across modes. It used llama.cpp 1.1.0-dev (build 12782, commit `b671865c7`) and Lean 4.19.0. The exact prompts, completions, Lean verdicts, verifier logs, checkpoint hash, and fixture hash are in [frozen_gguf_dev.jsonl](frozen_gguf_dev.jsonl).

| Fixture | Generated | Grammar rejected | Checked and failed Lean | Verified |
| --- | ---: | ---: | ---: | ---: |
| Congruence and transitivity | 5 | 5 | 0 | 0 |
| Disjunction by length or order | 5 | 5 | 0 | 0 |
| Witness choice and existential transport | 5 | 3 | 2 | 0 |
| Total | 15 | 13 | 2 | 0 |

The rejected completions included comments, unsupported tactics, nested proof blocks, and trailing prose. The two scripts that reached Lean failed elaboration. No route labels were assigned to model outputs. Trusted reference replay passed the independent verifier check on all 15 fixture-by-mode cells. The 13 parser rejections limit what this diagnostic can say about proof ability. Estimate rejection separately on development fixtures and review specification gaps before running matched trained checkpoints. There were no trained checkpoint arms in this smoke.

With the corresponding local files available, the entire run can be reproduced from the project root.

```bash
export LEAN_BIN=/path/to/lean-4.19.0/bin/lean
python -B inference/run_baseline.py \
  --gguf /path/to/kimina-1.7b-q4.gguf --llama-bin /path/to/llama-completion \
  --family equality_bridge --family list_or_positive --family existential_strengthening \
  --decode-seeds 42 --max-new-tokens 48 --temperature 0.2 --llama-threads 2 \
  --output frozen_gguf_dev_replay.jsonl
```

The optional Hugging Face path was not run locally. PyTorch and Transformers were unavailable in the smoke environment.
