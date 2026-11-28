# What the crossover identifies

Let an episode e specify an immutable theorem, its accepted prefixes, the rejected tactic and the current goals. For checkpoint stage s, let r_s(e) be its calibrated choice among the three saved states. For an execution stage t and a paired index u = (episode, repetition), let Y_{t,u}(a) be the zero-or-one outcome of checking its actual continuation at state a. Equal state prompts and seeds share a stored output. The observed four cells are the averages of Y_{t,u}(r_s(e)). Execution receives only the chosen state and the common episode information. No internal activations or selector messages cross this interface.

## An identification example
Suppose both models choose different states, P chooses a, D chooses b, and the final endpoints are P fails and D succeeds. Even logging the chosen states leaves two explanations. The entries below specify proof success for each forced execution. These are mathematical examples.

| Possible world | P at a | P at b | D at a | D at b |
|---|---:|---:|---:|---:|
| Switching the chosen state explains the gain | 0 | 1 | 0 | 1 |
| Changing the executor explains the gain | 0 | 0 | 1 | 1 |

The recorded endpoint observations are identical. Running P at D's chosen state or D at P's chosen state separates the worlds. This reasoning also applies when measured success goes down.

## Exact paired accounting
Write PP, DP, PD, DD for the four success indicators, selector first. For each unit, DD−PP = (DP−PP) + (PD−PP) + (DD−DP−PD+PP). The last term records how the effect of changing one component differs with the other component.

For a fixed execution bank, a change in success due to selection requires both a different selected state and at least one successful and one failed candidate. Hence the absolute value of the average selector effect is bounded above by the fraction of units satisfying both conditions. This follows by applying the triangle inequality to the sum of the signed paired differences. Across a finite bank, a selector's measured headroom relative to sample hindsight equals the fraction of units where some candidate passes and its selected candidate fails. This hindsight quantity uses all forced outcomes at the same repetition, so it is optimistic for a deployable policy.

The identities compare these particular model files, prompt interface and paired draws. Formal verification decides correctness of generated proofs. Attributing changes across many training runs or measuring abandonment of a second valid strategy requires a different experiment.

## Sharp bounds when some forced continuations are missing
This proposition concerns a finite table of frozen, paired random draws. Treat an unobserved verifier outcome as an arbitrary binary variable unless the branch has a formal impossibility certificate. When two cells refer to the same generated continuation, they share one binary variable. After both selectors have run, the identity of every potentially needed continuation is known.

Index the distinct (executor model, prompt, seed) tuples by j. For any scalar linear contrast of the four empirical success rates on N units, collect all occurrences of the same tuple and let w_j be its signed multiplicity. The numerator is exactly the sum of w_j times the binary outcome Y_j. Some weights may cancel even for tuples used by a cell. Let S be the observed or certified tuples and d the weighted sum of their known values. With only this information the sharp identified interval for the contrast is

    [d + sum_{j outside S} min(w_j,0), d + sum_{j outside S} max(w_j,0)] / N.

**Proof.** The sum separates over missing binary variables. Assign 1 to every positive unobserved coefficient and 0 to every negative one for the upper endpoint; reverse those choices for the lower endpoint. These assignments agree with every observed or certified value. The interval is the smallest interval containing all feasible values. Discrete intermediate points need not all be attainable. Removing a tuple with zero net coefficient changes neither endpoint.

Querying tuple j contracts the interval width by exactly |w_j|/N regardless of the observed bit. It follows by exchanging a lower-weight query for a higher-weight one that, with equal query costs, taking the k largest remaining absolute coefficients minimizes the worst-case width after k queries. Adaptation to the observed bit cannot improve this width under this uncertainty model. To determine the scalar contrast exactly for every binary completion, every unobserved nonzero-coefficient tuple must be queried. For exact recovery of all four absolute counts, take the union of their nonzero supports. A formal certificate that all continuations from a dead branch fail supplies a zero at no model-sampling cost. Other structural information could tighten the bounds.

This elementary finite-table result addresses audit cost conditional on obtaining the two routing policies. It does not establish a sample complexity bound for an unknown model's expected success. Real inference costs vary with sequence length. The empirical audit reports realized input/output tokens separately, and assumes equal cost only for the optimal ordering statement. The artifact gives the full width trajectory and the exact replay cost for each contrast.
