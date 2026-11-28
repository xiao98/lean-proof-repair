# Models and prior work
Both models are frozen public full-parameter Qwen3 4B checkpoints, converted locally from original BF16 shards to the same GGML Q8_0 row quantizer for 2D matrices. One-dimensional scales use F32. Only a pinned download recipe and hashes are distributed.

| Code | Source | Commit |
|---|---|---|
| P | [Pre-self-distillation model card](https://huggingface.co/VladShash/qwen3-4b-feedback-with-repair/blob/deabeb602936476d1fb8c96ec8f4c8d953754e39/README.md) | deabeb602936476d1fb8c96ec8f4c8d953754e39 |
| D | [Post-self-distillation model card](https://huggingface.co/VladShash/qwen3-4b-feedback-with-repair-distilled/blob/a5767ddda995723e5b9d34226977018827af2efd/README.md) | a5767ddda995723e5b9d34226977018827af2efd |

The child card names the P repository as its direct parent, dataset lean_selfdistill_r1_train, full-parameter training for one epoch at learning rate 2e−6. P is already fine-tuned. Readers can inspect data/parent_weights.json and child_weights.json for both original shard hashes, tokenizers and converted weights. Both stages share the exact configuration and tokenizer file in this run.

Milikic and colleagues describe using verified self-generated solutions with Lean annotations in their world-model self-distillation stage (Table 7). The checkpoint lineage above is documented by the model cards. The present report does not equate any original paper's aggregate scores with our samples. [Formal Theorem Proving with Lean World Models](https://etiennebamas.github.io/Articles/WorldModels.pdf)

Narozniak and colleagues examine a different procedure in which a model matches its own token distributions conditioned on privileged external feedback. Our experiment tests the public P/D pair above, inspired by a mechanism question raised by this paper. [Distilling LLM Feedback for Lean Theorem Proving](https://arxiv.org/abs/2605.30861)

The second test cohort consists of proof failures selected from a previous fixed discovery run on §3.7 of Theorem Proving in Lean 4. See third_party/Textbook_source.md for attribution and original-statement adaptations. The textbook is public and easy; training overlap is possible. [Textbook](https://lean-lang.org/theorem_proving_in_lean4/Propositions-and-Proofs/#exercises)

Rögnvaldsson, Sun, Dekoninck and Vechev evaluate choosing whether to continue a lemma decomposition or restart in a cost-sensitive theorem-proving system. That paper motivates the control decision; the present experiment exchanges the selector checkpoint and suffix generator while replaying the same saved proof states. [ETH SRI project](https://eth-sri.github.io/publications/rognvaldsson2026optimizingcostqualitytradeoffagentic)

Milikic et al. already evaluate predicted versus real feedback on generated proofs (Section 5.5 and Appendix E.3--E.4). They evaluate their own provers in Lean 4.15.0 with Mathlib, checking the final candidate in a response. Our main finite replay uses Lean 4.19.0 core, no Mathlib, immutable accepted prefixes and a much shorter suffix budget. The supplementary stopping analysis specifically asks whether a verified complete theorem existed at an earlier line of the same continuation. A separate compatibility check tests error-tagged valid prefixes in Lean 4.15.0 core as well. Neither our rates nor those prefixes reproduce the original Mathlib evaluation. [World Models, Appendix E](https://etiennebamas.github.io/Articles/WorldModels.pdf)

Li and Li hold the failed predecessor fixed and vary the retry information in one-step theorem repair. Deng et al. analyze a bounded number of compiler-guided tactic repairs. These are close comparisons for the use of frozen failures. The present intervention instead swaps the selector and suffix executor across a directly related pair of checkpoints and verifies the actual proof for each chosen state. [Li and Li](https://arxiv.org/abs/2610.22698) · [Deng et al.](https://arxiv.org/abs/2610.26942)
