# Public Lean route-intervention fixtures

These three smoke-test families exercise a proof's first step under controlled changes to its hypotheses. Each `base` statement has two certified proof routes. Each `remove_A` or `remove_B` statement deletes one hypothesis and preserves the theorem goal and the other route.

| Family | Route A | Route B |
| --- | --- | --- |
| `equality_bridge` | Lift input equality through a function | Join output equalities at an intermediate value |
| `list_or_positive` | Prove the left disjunct from a list’s length | Prove the right disjunct from a successor bound |
| `existential_strengthening` | Establish both predicates at the given witness | Transport an existential witness to a stronger property |

A route is the fixed tactic scaffold in `fixtures.json`. The scaffold exposes one or more intermediate goals, which a generated completion must solve. Given an unrestricted proof, infer a route only when there is an explicit, checked scaffold witness. The `completion` and `refutations` fields are verification references. The `advice` fields are short, code-free descriptions available for teacher prompts.

For every blocked route, the validator checks a counterexample to universally completing one of its exposed goals under the masked theorem's hypotheses. This uses the exact goal reported by Lean after running the scaffold in that variant. The surviving route separately certifies the masked theorem.

## Run

Run these commands from the project root with Lean 4.19.0 on `PATH`.

```sh
python3 benchmark/validate.py
python3 -m unittest discover -s benchmark -p 'test_*.py'
```

Set `LEAN` to an executable path to select a binary explicitly, or pass `--lean` to the validator. The validator invokes Lean for all 18 scaffold states, 12 viable completions, 6 blocked reference completions and 6 countermodel certificates. It audits the viable proofs and certificates for axiom dependencies and treats warnings as errors, with the intentionally unused hypothesis linter disabled.

These fixtures and reference proofs are public. They support functional checks of route exposure, intervention handling and kernel verification.
