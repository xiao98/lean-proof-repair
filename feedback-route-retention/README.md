# Feedback distillation and retention of alternative proof strategies

**研究问题**　老师持续推荐一种正确证法之后，学生独立作答时是否仍会选择另一种正确证法？明确给出另一路线的起步后，它还能写完吗？

[实验方案（中文）](PROTOCOL_ZH.md) · [给下一位 agent 的完整提示词](handoff/START_HERE_ZH.md) · [在 Colab 打开 CPU 验收](https://colab.research.google.com/github/xiao98/lean-proof-repair/blob/main/feedback-route-retention/colab/smoke.ipynb)

This project studies an intervention on the feedback provided to an EMA teacher during online token-level distillation. Three arms always recommend A, always recommend B, or balance the two within each training problem. Each evaluation theorem has two independently verified correct proof starts. Frozen-model checks and reference replays are engineering and calibration evidence. Measuring training effects requires running independent matched three-arm training blocks on a split frozen for that study.

## Start with a CPU machine

```bash
git clone https://github.com/xiao98/lean-proof-repair.git
cd lean-proof-repair/feedback-route-retention
LEAN_BIN="$(bash env/setup_lean.sh)" && export LEAN_BIN
python3 smoke.py
```

Use Python 3.10+ and Lean 4.19.0. The [setup guide](env/README.md) covers an existing Lean installation and the checked Linux release archive. The default smoke uses public fixtures and does not need a model, GPU or API key. The optional tensor test runs if PyTorch is already installed. The Colab notebook clones the current main branch into a fresh directory. Record the exact Git commit and model revision for a real experiment.

| Module | Deliverable |
|---|---|
| [Benchmark](benchmark/README.md) | Three public development families, both valid routes, two premise-removal controls and axiom-free refutations. |
| [Inference](inference/README.md) | Reference or model continuations in five evaluation modes; actual Lean verification and explicit unknown-route outcomes. |
| [Training](training/README.md) | Three-arm schedules, on-policy teacher-to-student loss and optional per-attempt feedback. |
| [Experiment adapters](experiment/) | The same clean base prompt for training and evaluation. Only the teacher receives the current verification status and assigned hint. |
| [Evaluation](evaluation/README.md) | Matched seed-block estimates, balanced comparator, missing cells, route frequencies and verification rates. |

## Current development result

The frozen 1.7B diagnostic generated 15 continuations. The strict output parser rejected 13 before Lean; the other 2 reached Lean and failed elaboration. The same verifier accepted 15/15 authored reference replays. The debug priority is the output interface and generation budget. Baseline dual-route eligibility and post-training effects remain unmeasured. [Exact settings and raw outputs](inference/sample/REPORT.md)

## Exercise the interfaces

```bash
mkdir -p runs
python3 experiment/prepare.py > runs/public-dev.jsonl
python3 training/train_fd.py --data runs/public-dev.jsonl --epochs 2 --seed 17 --plan-only > runs/public-dev-plan.json
python3 inference/run_baseline.py --reference --lean-bin "$LEAN_BIN" --output runs/reference.jsonl
```

Reference replay reads authored reference continuations. For a real frozen baseline, replace `--reference` with `--hf-model /path/to/local/snapshot` or use the local GGUF command in the inference guide. The three public fixtures check wiring; scores on these fixtures do not measure held-out transfer.

## Run an actual training arm

With compatible PyTorch and Transformers installed, pin a local pretrained snapshot and supply a **training-only** manifest. Run the command from this project directory. Start with a small smoke job and measure peak memory before scheduling the grid. Model selection requires a baseline capable of both routes on independently calibrated tasks.

```bash
python3 experiment/prepare.py --manifest /path/to/train-fixtures.json > runs/train.jsonl
for arm in A B balanced; do
  python3 training/train_fd.py --data runs/train.jsonl --model /path/to/local/snapshot \
    --arm "$arm" --epochs 2 --seed 17 --device cpu --dtype float32 --max-new-tokens 64 \
    --feedback-command 'python3 experiment/coach.py --manifest /path/to/train-fixtures.json' \
    --output "runs/17/$arm"
done
```

Use a common precision, model, prompt format, cap, feedback policy and seed plan across arms. For this baseline use the default plain prompt in training and inference. For a trainable pilot, use a GPU and batch budget established by a measured dry run. Save each arm to a new output directory. Evaluate its exported `student/` with the inference CLI, supplying `--train-arm`, `--training-seed`, and a held-out fixture manifest. Keep GPU costs and any external teacher API opt-in. No checkpoints are bundled.

The bundled feedback coach conditions on the student's actual attempt and appends an authored route hint. The published method uses a language model to critique attempts, including verifier output. Treat the scripted coach and the fixed-advice ablation as controlled adaptations. [Narozniak et al., Sections 3 and 4](https://arxiv.org/html/2605.30861v2)
