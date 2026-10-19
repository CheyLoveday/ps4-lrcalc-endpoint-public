# Mathematical map

Prepared from candidate `8a3cc6c5ae8e097e4eec8cd5b20f54b1d621627c`.
This is a reader navigation map of existing statements. Lean is a validation
layer; the human argument remains the derivation. Supporting definitions and
lemmas are not additional independent scientific conclusions.

Read the [scientific supplement PDF](manuscript/versions/medrxiv/final/supplementary_material.pdf)
and [formal-assurance PDF](manuscript/versions/medrxiv/final/ps4lr_formal_assurance_v1.pdf).
The section links below open publication sources, whose Pandoc mathematics is
intended for document export. Full signatures and dependencies are in the
[declaration inventory](formal/declaration-inventory.json) and
[claim registry](formal/claims.yaml). The
[correspondence review](formal/public-assurance/correspondence-review.md)
records the construction agent's review, not independent human review.
A12 remains `NOT_RUN`; optional lean4lean remains
`OPTIONAL_COMPATIBILITY_NOT_MET`. No whole-paper, implementation, floating-point,
empirical, calibration, coverage or clinical validation follows from Lean.

| Class | Meaning |
| --- | --- |
| `LEAN_CHECKED` | Registered exact conditional mathematics; historical scoped assurance, not a fresh run. |
| `ELEMENTARY_UNREGISTERED` | Transparent algebra without a registered Lean declaration. |
| `EXACT_FINITE_SUM` | Deterministic statistical computation over a declared finite support. |
| `AUDIT_BACKED` | Frozen numerical or empirical evidence within its stated scope. |
| `INTERPRETIVE` | Scientific interpretation, not a mathematical theorem. |

## Neutral expected-table identity

The fully expected neutral table has odds ratio one.

Class: `LEAN_CHECKED`. Publication source: [S2](manuscript/supplementary/supplementary_material.md#supplementary-methods-s2-fixed-cutoff-derivation).

Claim: `PS4LR-NULL-001`. Principal: `expected_null_or_one`. Module: [NullBoundary.lean](formal/lean/CarfProofs/Projects/PS4LR/NullBoundary.lean).

Domain: Nonzero total, carrier count, study-group totals and noncarrier total.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Lower-OR cutoff displacement identity

The implemented neutral endpoint differs from the fixed neutral endpoint by the recorded displacement.

Class: `LEAN_CHECKED`. Publication source: [S8](manuscript/supplementary/supplementary_material.md#supplementary-methods-s8-formal-validation-scope).

Claim: `PS4LR-DISPLACEMENT-001`. Principal: `plug_minus_pi_identity`. Module: [NullBoundary.lean](formal/lean/CarfProofs/Projects/PS4LR/NullBoundary.lean).

Domain: N != 0 and N - n != 0.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Target-cutoff difference identity and strict antitonicity

The exact difference identity and the positive-domain monotonicity statement have different assumptions.

Class: `LEAN_CHECKED`. Publication source: [S8](manuscript/supplementary/supplementary_material.md#supplementary-methods-s8-formal-validation-scope).

Claim: `PS4LR-MONOTONICITY-001`. Principal: `p_plug_x_strict_antitone`. Module: [DirectionalBias.lean](formal/lean/CarfProofs/Projects/PS4LR/DirectionalBias.lean).

Domain: x > 0; N1 + N2 - n > 0; a1 < a2; both implemented denominators positive.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. Supporting declarations: `p_plug_x_difference_identity`. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Mixed-table cancellation identity

Substituting the implemented cutoff into the mixed construction recovers its own target.

Class: `LEAN_CHECKED`. Publication source: [S3](manuscript/supplementary/supplementary_material.md#supplementary-methods-s3-mixed-table-validation-argument).

Claim: `PS4LR-MIXED-001`. Principal: `mixed_table_or_eq_x`. Module: [MixedValidation.lean](formal/lean/CarfProofs/Projects/PS4LR/MixedValidation.lean).

Domain: n, c, d and x*c + d are nonzero.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Expected-table OR and fixed-cutoff quadratic equivalence

Clearing the nonzero expected-table denominator gives the fixed quadratic; the neutral specialisation is linear.

Class: `LEAN_CHECKED`. Publication source: [S2](manuscript/supplementary/supplementary_material.md#supplementary-methods-s2-fixed-cutoff-derivation).

Claim: `PS4LR-QUADRATIC-001`. Principal: `fixed_boundary_quadratic`. Module: [FixedBoundary.lean](formal/lean/CarfProofs/Projects/PS4LR/FixedBoundary.lean).

Domain: n != 0; 1 - p != 0; N1 - n*p != 0. The x = 1 corollary requires N1 + N2 != 0.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. Supporting declarations: `quadratic_at_one_eq_pi`. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Admissible-root existence

The fixed polynomial has a root strictly inside the unit interval.

Class: `LEAN_CHECKED`. Publication source: [S2](manuscript/supplementary/supplementary_material.md#supplementary-methods-s2-fixed-cutoff-derivation).

Claim: `PS4LR-ROOT-EXISTS-001`. Principal: `root_exists_in_unit_interval`. Module: [RootProperties.lean](formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean).

Domain: x > 0; N1 > 0; N2 > 0. The existence theorem does not require n > 0.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. Supporting declarations: `Q_at_zero`, `Q_at_one`, `Q_zero_pos`, `Q_one_neg`, `Q_continuous`. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Admissible-root uniqueness

Two interior roots satisfying the stated conditions coincide.

Class: `LEAN_CHECKED`. Publication source: [S2](manuscript/supplementary/supplementary_material.md#supplementary-methods-s2-fixed-cutoff-derivation).

Claim: `PS4LR-ROOT-UNIQUE-001`. Principal: `root_unique_in_unit_interval`. Module: [RootProperties.lean](formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean).

Domain: x > 1; n > 0; N1 > 0; N2 > 0; both supplied roots are in (0,1).

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. Supporting declarations: `leading_coeff_pos`. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Second-root ordering

Every distinct second real root exceeds one under the stated positive-domain assumptions.

Class: `LEAN_CHECKED`. Publication source: [S2](manuscript/supplementary/supplementary_material.md#supplementary-methods-s2-fixed-cutoff-derivation).

Claim: `PS4LR-ROOT-ORDER-001`. Principal: `root_other_gt_one`. Module: [RootProperties.lean](formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean).

Domain: x > 1; n > 0; N1 > 0; N2 > 0; an in-interval root and a distinct real root are supplied.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. Supporting declarations: `distinct_roots_product`, `root_in_unit_is_smaller`. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Positive expected-table cells and OR recovery

At the interior root the noncarrier cells are positive when the noncarrier total is positive; adding a positive carrier count gives positive carrier cells and target recovery.

Class: `LEAN_CHECKED`. Publication source: [S8](manuscript/supplementary/supplementary_material.md#supplementary-methods-s8-formal-validation-scope).

Claim: `PS4LR-CELLS-001`. Principal: `root_expected_table_or`. Module: [FixedBoundaryReal.lean](formal/lean/CarfProofs/Projects/PS4LR/FixedBoundaryReal.lean).

Domain: The composite requires x > 0, n > 0, N1 + N2 - n > 0 and a root in (0,1). Cell positivity itself does not require n > 0.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. Supporting declarations: `OR_cast`, `fixed_boundary_quadratic_real`, `Q_eq_cell_form`, `root_cells_pos`. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Anchor recovery and equivalence

The implemented cutoff equals the fixed root precisely at the expected-allocation anchor under the equivalence hypotheses.

Class: `LEAN_CHECKED`. Publication source: [S8](manuscript/supplementary/supplementary_material.md#supplementary-methods-s8-formal-validation-scope).

Claim: `PS4LR-ANCHOR-001`. Principal: `anchor_iff`. Module: [AnchorRecovery.lean](formal/lean/CarfProofs/Projects/PS4LR/AnchorRecovery.lean).

Domain: x > 0; n > 0; N1 + N2 - n > 0; q in (0,1); Q(q)=0; implemented denominator at the observed a is nonzero. Exact weaker signatures of subsidiary lemmas are retained separately.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. Supporting declarations: `p_plug_xR_cast`, `anchor_recovery`, `anchor_uniqueness`, `p_plug_xR_difference_identity`, `displacement_from_anchor`. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Exact bracket soundness

Acceptance of the exact rational bracket certifies the unique interior root and target recovery.

Class: `LEAN_CHECKED`. Publication source: [S8](manuscript/supplementary/supplementary_material.md#supplementary-methods-s8-formal-validation-scope).

Claim: `PS4LR-ROOT-CERT-001`. Principal: `rootBracketCheck_sound`. Module: [RootCertificate.lean](formal/lean/CarfProofs/Projects/PS4LR/RootCertificate.lean).

Domain: x>1,n>0,N1>0,N2>0,S>0; 0<lo<=hi<1; rational Q(lo)>=0,Q(hi)<=0.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. Supporting declarations: `QR_cast`, `rootBracketCheck_iff`. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Candidate-error enclosure

The accepted bracket bounds candidate error by the maximum distance to its endpoints, including candidates outside the bracket.

Class: `LEAN_CHECKED`. Publication source: [S8](manuscript/supplementary/supplementary_material.md#supplementary-methods-s8-formal-validation-scope).

Claim: `PS4LR-ROOT-ERROR-001`. Principal: `rootBracketCheck_candidate_error_sound`. Module: [CandidateError.lean](formal/lean/CarfProofs/Projects/PS4LR/CandidateError.lean).

Domain: c, lo, hi are exact rationals in the certificate corollary; the endpoint lemma is over reals. rootBracketCheck n x N1 N2 lo hi = true; its baseline definition supplies x > 1, positive margins and study count, positive noncarrier count, 0 < lo <= hi < 1, and opposite weak quadratic signs. No restriction places c inside the bracket; endpoint and singleton brackets are included.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. Supporting declarations: `abs_sub_le_max_endpoint`. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Binomial mass non-negativity and normalisation

The finite weights are nonnegative on the unit interval; their normalisation is a polynomial identity for every real parameter.

Class: `LEAN_CHECKED`. Publication source: [S8](manuscript/supplementary/supplementary_material.md#supplementary-methods-s8-formal-validation-scope).

Claim: `PS4LR-PROBABILITY-001`. Principal: `binomialMass_sum`. Module: [FiniteBinomial.lean](formal/lean/CarfProofs/Projects/PS4LR/FiniteBinomial.lean).

Domain: Natural n,k; real p. Nonnegativity needs 0<=p<=1; normalization is a polynomial identity without that restriction.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. Supporting declarations: `binomialMass_nonneg`. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Integer beta-binomial upper and lower tail identities

The normalised polynomial beta integral equals the inclusive upper binomial tail and its complement equals the inclusive lower tail.

Class: `LEAN_CHECKED`. Publication source: [S8](manuscript/supplementary/supplementary_material.md#supplementary-methods-s8-formal-validation-scope).

Claim: `PS4LR-TAIL-001`. Principal: `regularizedIncompleteBeta_eq_upperTail`. Module: [BetaBinomial.lean](formal/lean/CarfProofs/Projects/PS4LR/BetaBinomial.lean).

Domain: alpha and beta are natural numbers with 1 <= alpha and 1 <= beta; p is real with 0 <= p <= 1. The incomplete beta is an interval integral of the polynomial betaKernel, normalized by its integral at 1. The finite-tail size is alpha + beta - 1 with inclusive index ranges and natural exponents. The scoring corollary assumes a <= n; alpha=a+1 and beta=n-a+1 give binomial size n+1.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. Supporting declarations: `betaBernstein_derivative`, `beta_sum_difference`, `betaTailPolynomial_derivative`, `betaTailPolynomial_eval`, `betaTailPolynomial_zero`, `betaTailPolynomial_one`, `betaDerivativeScale_pos`, `betaTail_hasDerivAt`, `betaTail_integral`, `betaTail_one`, `incompleteBeta_one_pos`, `betaBinomial_tails_sum`, `one_sub_regularizedIncompleteBeta_eq_lowerTail`, `posterior_regularizedIncompleteBeta_tails`. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Supporting definitions

Definitions and field adapters support the registered results; they are not independent scientific conclusions.

Class: `LEAN_CHECKED`. Publication source: [S1](manuscript/supplementary/supplementary_material.md#supplementary-methods-s1-complete-notation-and-integrated-likelihood-score).

Claim: `PS4LR-DEFINITIONS-001`. Support-only group; no independent scientific claim. Module: [AnchorRecovery.lean](formal/lean/CarfProofs/Projects/PS4LR/AnchorRecovery.lean).

Domain: Exact domains and totalized field conventions in the recorded definition.

Exact declaration signatures, including weaker subsidiary hypotheses, are retained in the inventory linked above. 

Scope: Not whole-paper verification, binary64 correctness, calibration or coverage. No independent human review or publication approval inferred.

## Order-independent log-score decomposition

For finite, unclipped log scores, each cutoff replacement cancels the unchanged log integral; the retained audit is a numerical witness.

Class: `ELEMENTARY_UNREGISTERED`. Publication source: [S6](manuscript/supplementary/supplementary_material.md#supplementary-methods-s6-controlled-target-validation-and-cutoff-effect-decomposition).

Domain: The domain and inclusion rules of S6 apply.

Scope: No registered Lean theorem is claimed for this evidence or interpretation.

## Exact finite-sum atlas

Probabilities enumerate the declared finite support and specified truth regimes; they do not establish calibration or coverage.

Class: `EXACT_FINITE_SUM`. Publication source: [S4](manuscript/supplementary/supplementary_material.md#supplementary-methods-s4-exact-finite-sum-atlas-and-parity-analysis).

Domain: The domain and inclusion rules of S4 apply.

Scope: No registered Lean theorem is claimed for this evidence or interpretation.

## Empirical sensitivity evidence

Frozen full-panel counts have the declared inclusion rules and counting units.

Class: `AUDIT_BACKED`. Publication source: [S5](manuscript/supplementary/supplementary_material.md#supplementary-methods-s5-empirical-full-panel-sensitivity-analysis).

Domain: The domain and inclusion rules of S5 apply.

Scope: No registered Lean theorem is claimed for this evidence or interpretation.

## Numerical stability evidence

The retained beta-tail audit supports its reported tier comparisons and magnitude caveats.

Class: `AUDIT_BACKED`. Publication source: [S7](manuscript/supplementary/supplementary_material.md#supplementary-methods-s7-numerical-stability-and-or-bound-validation).

Domain: The domain and inclusion rules of S7 apply.

Scope: No registered Lean theorem is claimed for this evidence or interpretation.

## Clinical interpretation

Criterion-level PS4 changes relative to the fixed reference do not estimate final classifications, patient outcomes or population harm.

Class: `INTERPRETIVE`. Publication source: [S9](manuscript/supplementary/supplementary_material.md#supplementary-methods-s9-clinical-ps4-evidence-cutoff-grid-selection-rules).

Domain: The domain and inclusion rules of S9 apply.

Scope: No registered Lean theorem is claimed for this evidence or interpretation.

Candidate-error enclosure is the A11.5 result; the integer beta-binomial identities are the B2 results. The historical human appendix retains earlier assurance labels; the successor formal-assurance report records their later status.
