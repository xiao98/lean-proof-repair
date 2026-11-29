# Matched feedback-distillation evaluation

## Frozen-baseline calibration

Before choosing families for the trained-model evaluation, freeze a candidate manifest with all proposed fixture family IDs and the decoding seeds for each forced route. The default threshold is two verified proofs per route, and the planned calibration uses eight decoding seeds per route. Supply a separate manifest for any pilot with a different seed count or threshold.

```json
{
  "theorem_ids": ["equality_bridge"],
  "decoding_seeds": [21, 22, 23, 24, 25, 26, 27, 28],
  "min_successes_per_route": 2
}
```

Use the same families and seeds in the frozen checkpoint command. For the example above, run from the project root with a local Hugging Face checkpoint directory.

```bash
python inference/run_baseline.py --hf-model /path/to/frozen-checkpoint \
  --family equality_bridge --modes force_A force_B \
  --decode-seeds 21 22 23 24 25 26 27 28 --output frozen_forced.jsonl
python evaluation/calibrate.py candidates.json frozen_forced.jsonl > calibration.json
```

The calibration report retains all candidates and their planned per-route denominators, including candidates with zero results. It rejects unexpected forced cells and repeats of the same theorem ID, route and seed. Only frozen model rows with the matching fixed scaffold qualify as evidence. Other evaluation modes are counted and skipped. Generation failures and verifier errors are technical failures. A Lean timeout under the fixed verification budget is reported separately as an unsuccessful attempt.

A family is `eligible` if each route meets the threshold on a complete set of non-technical outcomes. A family is `below_threshold` if both routes have complete evidence and at least one misses the threshold. Missing cells and technical failures yield `insufficient_evidence`. Retain the manifest, raw JSONL and report together with the recorded checkpoint identity.

The checked-in [development manifest](dev_candidates.json) lists all three public theorem IDs and eight seeds. To report coverage of the available single-seed diagnostic, run:

```bash
python evaluation/calibrate.py evaluation/dev_candidates.json inference/sample/frozen_gguf_dev.jsonl
```

## Trained runs

Freeze the held-out theorem families, training seeds, and decoding seeds before evaluating checkpoints. For each training seed, run all three training arms from the same starting checkpoint under the matched training schedule. For each held-out theorem and seed pair, generate one attempt in each of the 15 arm-by-mode cells. Keep the evaluation setup and language-model decoding settings matched across arms. Use the benchmark's verifier and route-labeling rules.

| Mode | Evaluation intervention | Target for route scoring |
| --- | --- | --- |
| `free` | Allow both proof routes | A and B are scored separately |
| `force_A` | Supply the fixed prefix of route A | A |
| `force_B` | Supply the fixed prefix of route B | B |
| `block_A` | Disable route A using its matched benchmark control | B |
| `block_B` | Disable route B using its matched benchmark control | A |

## Inputs and command

Run from the project root with Python 3.9 or later.

```bash
python evaluation/score.py design.json attempts.jsonl > report.json
python -B -m unittest discover -s evaluation -v
```

The design is a JSON object with unique theorem `family` and `id` pairs and unique seeds in each list.

```json
{
  "theorems": [{"family": "example_family", "id": "heldout_01"}],
  "training_seeds": [11, 12],
  "decoding_seeds": [21, 22]
}
```

Each JSONL record describes one attempted cell. The A-only, B-only and balanced training arms are `A`, `B` and `balanced`. Use `route_label` A or B for audited single-route proofs, `hybrid` for proofs classified as combining both routes, `other` for an audited different route and `unknown` when the proof's route could not be established.

```json
{"theorem_family":"example_family","theorem_id":"heldout_01","training_seed":11,"decoding_seed":21,"train_arm":"A","eval_mode":"free","verified":true,"route_label":"A"}
```

Record a completed failed attempt with `verified:false` and `route_label:"unknown"`. Its score is failure regardless of the emitted label. Omit unrun cells and incomplete infrastructure results from the scored rows so the design counts them as missing. A verified proof with an unknown route counts toward verification and retains its own outcome category. The scorer rejects duplicate, malformed, and out-of-design cells.

## Report

- `overall_paired_contrasts` compares A-only with B-only. Each contrast averages two differences in the probability of an exact, verified route. The first compares A-only minus B-only for route A. The second compares B-only minus A-only for route B. The free contrast uses `free` for both routes. The forced contrast scores each route with its own prefix. The blocked recovery contrast scores each route with the opposing route blocked.
- `overall_contrasts_vs_balanced` uses the same matched construction with balanced in the role of the other arm. A positive value for A-only indicates a shift toward A relative to balanced, and a positive value for B-only indicates a shift toward B relative to balanced.
- The `*_given_both_forced` contrasts require both compared arms to produce exact, verified proofs of both forced routes on that matched theorem and seed pair. These summaries describe the eligible subset, which depends on model outcomes. Use paired coverage and the unconditional forced contrast when interpreting them.
- `overall_restriction_effects` compares each forced or blocked mode with its paired free attempt within each arm. `target_route` measures the change in exact, verified target-route probability and `verified` measures the change in verification probability, allowing any route. This separates route recovery from overall proof recovery.
- `by_arm_and_eval_mode` reports coverage, verification rates and distributions of attempted outcomes. The exact-route contrasts count a verified unknown, hybrid, or other route as zero for the requested A or B indicator. The report gives route rates per attempt and among verified proofs explicitly, since a change in verification can change the former even when the route mix among verified proofs stays constant. Both are based on observed attempts.

A matched contrast requires all its relevant cells for a given theorem, training seed and decoding seed. Missing cells are excluded from affected contrasts, with eligible counts reported. An empty denominator gives `null`. If coverage varies, the estimate describes the eligible matched set.

The scorer averages decoding seeds within each theorem and trained run, then weights theorems equally within each paired run and trained run pairs equally overall. The same checkpoint can generate many proofs, so theorem and decoding counts describe coverage. `run_pair_sd` reports descriptive between-run variation and is `null` with fewer than two eligible training seed pairs. The report also retains the per-run and per-theorem summaries.

Read the free-choice shift alongside forced exact-route success and blocked proof recovery. A free-choice shift among attempts that demonstrated both routes under force can coexist with retained forced execution. Lower recovery after blocking a favored route is a separate finding. All effects use fixed benchmark prompts and decoding budgets.
