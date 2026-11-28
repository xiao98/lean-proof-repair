# Choosing where to backtrack and completing a Lean proof

This package contains a matched comparison of two public frozen Qwen3 4B theorem provers. P is the parent of D, which received one additional supervised self-distillation stage. A selector chooses among the theorem root, an intermediate saved state and the latest accepted state. An executor tries one continuation from that state. The four crossed outcomes use real sampled continuations and actual Lean verification.

[Chinese report](paper/Lean_Repair_Crossover_ZH.pdf) · [English working note](paper/Lean_Repair_Crossover_Note.pdf) · [Frozen protocol](PROTOCOL.md) · [Model lineage and sources](MODEL_SOURCES.md)

<!-- recorded-results -->
## Recorded single-attempt outcomes

| Selector | Executor | Authored | Textbook |
|---|---|---:|---:|
| P | P | 10/48 | 4/12 |
| D | P | 12/48 | 4/12 |
| P | D | 12/48 | 5/12 |
| D | D | 16/48 | 5/12 |

The selector swap had 2 gains and 0 losses on the 48 authored units. The executor swap had 2 gains and 0 losses. The two selectors changed choices on 4/24 distinct authored traces.

<!-- end-recorded-results -->

## Read the experiment

| File | Contents |
|---|---|
| results/analysis/summary.json | Four one-attempt cells, paired gains/losses, cluster intervals, fixed-state baselines and token costs |
| results/analysis/paired_results.csv | Every episode and seed, both decisions, all forced outcomes and the job key used for each crossed cell |
| results/analysis/router_scores.csv | Semantic scores after averaging all six A/B/C assignments |
| results/{parent,child}/calls.jsonl | Raw output, seed, token counts, prompt/token hashes and the result of checking each actual suffix |
| results/audit/accepted_index.jsonl | Recompiled proof source, SHA-256, axiom list and owning model calls for every distinct strict success |
| results/analysis/verified_stopping.json | Supplementary acceptance when checking earlier complete lines of the same output |
| results/analysis/replay_cost.json | Exact number of generation queries needed to reconstruct the observed contrasts |
| data/holdout_certificates.json | Constructive solutions and explicit counterexamples on the authored statements |
| ARCHIVE_STATUS.json | Whether sampling and reports have finished, recorded job counts and individual file digests |

The primary panel has twelve new elementary statements and 24 paired traces, with two suffix seeds per trace. The secondary panel reuses twelve actual failures from an earlier Kimina run on public Lean textbook exercises. The cohorts are scored separately. A certificate for a dead branch supplies a counterexample to its universally quantified goal. The branch can still be true for particular parameter values.

## Recompute the statistics and verify the proofs

Python 3.11+ suffices for scoring. The independent proof checks also need Lean 4.19.0. setup_linux.sh fetches pinned Linux x86_64 builds of Lean and llama.cpp b12782. The following commands are issued from this package directory.

```bash
python score_cross.py
python replay_cost.py
bash setup_linux.sh .tools
export LEAN_BIN="$PWD/.tools/lean-4.19.0-linux/bin/lean"
python audit_inputs.py --lean "$LEAN_BIN"
python audit_cross.py --lean "$LEAN_BIN"
python diagnostics.py --lean "$LEAN_BIN"
python verified_stopping.py --lean "$LEAN_BIN"
"$LEAN_BIN" results/audit/VerifiedProofs.lean
"$LEAN_BIN" results/audit/Certificates.lean
"$LEAN_BIN" checks/TwoRoutes.lean
python -m unittest discover -s checks
```

These replays never invoke a language model. Each sampled continuation is keyed by its generator stage and job ID. To recover an exact prompt, use `design.schedule()[0][job_id]['prompt']`. The scoreboard's PP, DP, PD and DD list the selector first. Both selections at the same stage use the same already-recorded forced continuation and verification result when they choose the same state.

## Collect new model outputs

Install requirements-inference.txt. Expect roughly 18 GB of public source downloads across both models, about 10 GB of memory and about 22 GB of available disk with sequential quantization. The converter checks the pinned source digests, quantizes matrices at Q8_0 with the reference GGML kernel, and checks sampled rows of every serialized matrix. It retains one-dimensional tensors in F32. Data directory reports give the full GGUF hashes. Downloaded weights are excluded from this package.

For an independent rerun, first move the two shipped model-stage result directories outside results/ so their existing IDs are not resumed. The code below generates the same blocks as the recorded experiment. Other hardware, batching and numerical kernels may give slightly different samples even with the same seeds.

```bash
python -m pip install -r requirements-inference.txt
python make_holdout.py
mkdir -p .weights
for stage in parent child; do
  python convert_qwen.py "$stage" --root .source --out ".weights/$stage.gguf" \
    --report "data/${stage}_weights.json" --libdir .tools/llama --discard-source-cache
done
for block in 0 1 2 3 4 5; do
  for stage in parent child; do
    python run_cross.py "$stage" --block "$block" --server .tools/llama/llama-server \
      --gguf ".weights/$stage.gguf" --tokenizer ".source/$stage/tokenizer.json" --lean "$LEAN_BIN"
  done
done
```

Two consecutive authored and two textbook theorems form each acquisition block. Running them all gives 216 selector calls and 132 distinct continuations per checkpoint. Both stages use four inference slots and a 128 MiB inactive-prefix cache. Of a previous interrupted collection, 103 parent selector probability vectors could be recovered. The primary run remeasures these and uses none of the partial run's scores. The earlier vectors, protocol/runner fingerprints and the resulting repeatability check are included. A completed call is appended once. Resuming checks the job IDs and manifest against the current model, source and protocol.

## Interpret the secondary checks

- [Finite-bank identification](paper/identification.md) derives the exact sharp interval for a partially observed contrast and the optimal equal-query-cost ordering under explicitly stated assumptions. The query counts exclude shared selector overhead.
- [Verification at line boundaries](paper/verification_stopping.md) describes the separate offline stopping replay and its chronology. Recompiling the actual earlier suffix can reveal a correct proof emitted before the model stops. results/audit/early_proofs.jsonl contains independently rechecked witnesses for additional successes.
- results/analysis/paired_diagnostics.json lists every primary paired gain and loss with its source and verdict. results/analysis/trailing_comment_sensitivity.json separately checks the effect of closing only an unfinished trailing comment at the cap.
- Parent job `4edcefa2d89ab0e03a3c68f6c16bbe63880e9d403f24f23b8a794cb4e28b9a3e` solves commutativity of conjunction on its first emitted line. The next generated comment says that goals are unsolved. Every qualifying error-tagged verified prefix is listed in results/analysis/post_success_error_comments.jsonl. Run `python feedback_version_check.py --lean415 /path/to/lean-4.15.0-linux/bin/lean` to recheck those prefixes under the older core Lean release. Its archive digest and exact scope are in results/analysis/feedback_version_check.json.
- [TwoRoutes.lean](checks/TwoRoutes.lean) implements a different instrument with two initially correct strategies and controls disabling either route. Its six statements are certified. The crossover measures repair of the supplied failures and includes no model evaluations on this extra example.

The Chinese report and English working note can be regenerated after the analysis scripts using `python paper/cluster_figure.py` and `python paper/build_notes.py`. Compile paper/zh.tex with XeLaTeX and paper/en.tex with pdfLaTeX from the paper directory. Figure generation uses Matplotlib 3.10. The Chinese report uses the Noto Sans and Noto Serif CJK SC fonts.

The paired comparison between each fixed starting state and the scored selector uses the same executor and its same forced-output bank. Reproduce results/analysis/fixed_vs_selected.json with `python baseline_comparison.py` after scoring. Authored trace pairs share the root prompt and seed, so each model's 48 root outcomes reuse 24 distinct root continuations. Reported intervals cluster both branches and both seeds at theorem level. The learned selector was prompted at inference time; the checkpoints were not trained specifically for this multiple-choice routing interface.
