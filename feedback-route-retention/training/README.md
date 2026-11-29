# Feedback distillation training

The runner trains three matched arms from the same causal model checkpoint. It samples one attempt from the current student using the public theorem prompt. It then scores the same generated token IDs with two prefixes, the public prompt for the student and the feedback-augmented prompt for the teacher. The student learns only from the teacher's token probabilities. A feedback command can derive the teacher's feedback from the current attempt and the assigned route hint. Omitting the command uses the fixed route hint as a fixed-advice ablation.

Narozniak et al. derive the per-token forward KL, `KL(teacher || student)`, in section 3 and Appendix B. The runner optimizes the gradient-equivalent cross-entropy summed over generated positions, including a generated EOS. The teacher and the sampled trajectory are detached. By default the loss sum retains the 25 highest-probability teacher tokens at each position. Both distributions use full-vocabulary softmax before selection. The retained teacher probabilities keep their original mass, and the log records their mean retained mass per attempt. `--top-k 0` uses the full vocabulary. The EMA teacher starts as an independent copy of the student's initial checkpoint and moves 10% toward the student after every five optimizer steps. The runner uses a single device, one completion per step, steady learning rate, AdamW with zero weight decay, and gradient clipping at 1.0. These are pilot settings for single-shot Lean generations. [Paper v2](https://arxiv.org/html/2605.30861v2#S3)

## Inputs and assignment

Use a UTF-8 JSONL file with one unique theorem ID per line. Prepare the public prompt and distinct A/B advice before creating the plan. Exclude statements designated as held-out from the training file.

```json
{"id":"example","prompt":"Write a Lean proof of the statement …","feedback_a":"Introduce the hypotheses and use route A …","feedback_b":"Rewrite the goal using route B …"}
```

Each theorem appears once per epoch in each arm. A and B always use their respective advice. The balanced arm uses each type exactly once in each two-epoch block per theorem, with the first type assigned by seed. Each seed block shares the input bytes, theorem order, rollout seeds, model checkpoint, optimizer settings, and token budget. A matched seed supplies the same random state per slot and allows trajectories to diverge as the students learn. Run each arm independently, and evaluate the base checkpoint and final students with the same public instructions and sampling settings.

From the project root, export the fixture data and print a plan without importing model dependencies:

```bash
python experiment/prepare.py > train.jsonl
python -m training.train_fd --data train.jsonl --epochs 2 --seed 2026 --plan-only
```

## Attempt-conditioned feedback command

Use `--feedback-command 'python experiment/coach.py'` for the included Lean checker and advice policy. Use the same command and version in every arm of a seed block. The command receives one UTF-8 JSON line per sampled attempt on stdin:

```json
{"id":"example","prompt":"public theorem prompt","attempt":"decoded student completion","assigned_hint":"route advice for this exposure"}
```

Write exactly one JSON object to stdout with a nonblank `feedback` string. The process runs once per rollout, with no shell, and has a configurable timeout (`--feedback-timeout`, 30 seconds by default). A command error, timeout, or invalid response stops the run. The teacher sees that feedback and the same public prompt. The student never sees the command's response. The command can validate the attempt in Lean and use the verifier result to write advice. Keep responses free of reference proof bodies and use the same feedback policy across all arms within a comparison.

## Running a local checkpoint

Use Python 3.10 or newer and install the dependencies in `training/requirements.txt` in a compatible CPU or CUDA environment. Start with a small, immutable local Transformers checkpoint and use its exact path in each arm. Set `--chat-template` if the checkpoint expects chat formatting. Loading uses local files by default. Remote fetching requires `--allow-downloads --revision` with a full 40-character commit SHA.

```bash
for arm in A B balanced; do
  python -m training.train_fd \
    --data train.jsonl --model /path/to/local/snapshot \
    --arm "$arm" --epochs 2 --seed 2026 --output "runs/2026/$arm" \
    --device cuda:0 --dtype float32 --max-new-tokens 64 \
    --feedback-command 'python experiment/coach.py'
done
```

CPU with `float32` is the default and is suitable for small infrastructure checks. GPU `bfloat16` requires native support. Use `float32` on older devices and check available memory with a short run before committing to a full comparison. This implementation keeps full student and teacher weights, gradients, and AdamW state on one device. Use the same precision and generation budget within a seed block.

Every output directory includes `manifest.json` with configuration and completion status, `schedule.json` with the source hash and seeded assignments, and `rollouts.jsonl` with the applied feedback, completion IDs, prompt lengths, loss, retained teacher mass, gradient norm, and elapsed step time. CUDA runs also log peak allocated bytes so far. A completed run exports a `student/` checkpoint and tokenizer. Output directories are exclusive. To rerun an unfinished arm, supply a fresh directory.

## Offline checks

```bash
python -m unittest training.test_training -v
```

The standard-library checks validate the schedule, CLI, command interface, causal indexing, and the forward-KL surrogate with a finite-difference calculation. If PyTorch is installed, a separate test exercises the production loss and EMA using synthetic tensors on CPU. These checks use no checkpoints and do not measure Lean performance.
