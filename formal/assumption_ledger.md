# Assumption Ledger

| Assumption | Role in paper | Where it appears in Lean | Notes |
| --- | --- | --- | --- |
| Shared carrier-conditional likelihood is accepted | Separates likelihood from boundary critique | Background setup only | Conceptual framing assumption; probability over counts and likelihood over `p` are kept distinct |
| `π = N₁ / (N₁ + N₂)` is the study-conditioned null anchor | Defines the fixed null object | `Definitions.lean` | Used across theorem packs |
| Nonzero study totals / denominators | Makes OR/boundary expressions well-defined | Explicit theorem assumptions | Machine-checking forces them into signatures |
| `x > 0` and positive denominator terms for monotonicity | Supports directional bias statement | `DirectionalBias.lean` | Needed for sign propagation |
| `x > 0`, `N₁ > 0`, and `N₂ > 0` | Gives a fixed-cutoff quadratic root in `(0, 1)` | `root_exists_in_unit_interval` | Strict endpoint signs exclude `0` and `1` |
| `x > 1` and `n > 0`, in addition to positive study totals | Gives uniqueness in `(0, 1)` and places every distinct second root above `1` | `root_unique_in_unit_interval`, `root_other_gt_one`, `root_in_unit_is_smaller` | Establishes that the in-interval root is the unique admissible probability root |

## F1/F2 assumptions consolidated by F4

| Assumption/convention | Formal home | Boundary |
| --- | --- | --- |
| Accepted exact rational bracket; unrestricted candidate c | `CandidateError.lean`; locked root-candidate specification | Closed/singleton brackets included; rejected certificates give no conclusion. |
| Positive integer alpha and beta; p in [0,1] for the integral identity | `BetaBinomial.lean`; locked beta-binomial specification | Integral normalization is proved positive; no arbitrary-real shape extension. |
| Inclusive upper tail alpha through alpha+beta-1; lower tail through alpha-1 | `BetaBinomial.lean` | Endpoint ties and empty-sum conventions remain fixed. |
| Posterior shapes a+1 and n-a+1 with a<=n | `posterior_regularizedIncompleteBeta_tails` | The finite-binomial size is n+1, not n. |

Exact per-declaration signatures and inherited domains are in the active F4
registry. No assumptions or statements are weakened. Standard permitted axioms
remain `propext`, `Classical.choice`, `Quot.sound`; used dependency closure is
audited. These are algebra/calculus results, not size, coverage or calibration
theorems and not proofs of the production floating-point evaluator.
