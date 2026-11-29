# Choosing where to backtrack in Lean proof repair

This repository contains two experiments on how a language model recovers from a failed Lean tactic. The 4B crossover compares a pretrained Lean repair checkpoint and its directly self-distilled descendant. The earlier 1.7B pilot supplies the original failure traces used in the textbook panel. Both experiments include the actual model outputs, Lean verification records and scripts for reproducing the analyses.

| Study | English report | 中文报告 | Code, data and instructions |
|---|---|---|---|
| Matched Qwen3 4B crossover | [Working note](Lean_Repair_Crossover/paper/Lean_Research_Note.pdf) | [实验报告](Lean_Repair_Crossover/paper/Lean_Research_Note_ZH.pdf) | [Crossover README](Lean_Repair_Crossover/README.md) |
| Kimina 1.7B pilot | [Working note](Lean_Feedback_Pilot/paper/Lean_Feedback_Working_Note.pdf) | [实验报告](Lean_Feedback_Pilot/paper/Lean_Feedback_Pilot_Report_ZH.pdf) | [Pilot README](Lean_Feedback_Pilot/README.md) |

## Follow-up experiment: feedback and alternative proof strategies

A separate study tests whether repeatedly recommending one correct proof route changes selection or execution of another. It includes independently checkable Lean fixtures, an online feedback-distillation runner, and a three-arm evaluation protocol. [Protocol and CPU environment](feedback-route-retention/README.md) · [Agent handoff in Chinese](feedback-route-retention/handoff/START_HERE_ZH.md)

## Main result

After a tactic fails, a selector chooses a saved proof state and an executor tries to complete the proof from there. Swapping the two roles independently across the parent and descendant checkpoints gives four comparisons. On the authored panel, the descendant succeeded in 16 of 48 attempts when choosing its own start and in 34 of 48 when restarting from the theorem root. On 12 textbook failures the corresponding scores were 5 and 4. The authored panel consists of 12 theorems with two traces and two seeds each. The crossover used frozen checkpoints with a 192-token continuation limit.

## Reproduce the four comparisons

From the repository root, using Python 3.11 or newer:

```sh
cd Lean_Repair_Crossover
python score_cross.py
python -m unittest discover -s checks
```

See the [frozen protocol](Lean_Repair_Crossover/PROTOCOL.md), [paired observations](Lean_Repair_Crossover/results/analysis/paired_results.csv), [verified Lean proofs](Lean_Repair_Crossover/results/audit/VerifiedProofs.lean), and [model sources](Lean_Repair_Crossover/MODEL_SOURCES.md). Model weights and toolchain binaries can be fetched using the instructions in each study. Textbook exercise attribution and third-party notices are included with each study.
