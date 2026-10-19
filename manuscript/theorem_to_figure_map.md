# Mathematics and publication figures

This navigation uses final publication locations. Figures illustrate mechanisms
or evidence; a figure is not itself a Lean theorem. Read the
[mathematical map](../MATHEMATICAL_MAP.md) for exact domains, claim IDs and source
modules, and the [scientific supplement PDF](../manuscript/versions/medrxiv/final/supplementary_material.pdf)
for derivations and evidence.

| Mathematical element | Publication location | Formal claim and source | Assurance class |
| --- | --- | --- | --- |
| Neutral expected-table identity | Main Figure 1; S2; Figure S1 | `PS4LR-NULL-001`; `expected_null_or_one`; [NullBoundary.lean](../formal/lean/CarfProofs/Projects/PS4LR/NullBoundary.lean) | `LEAN_CHECKED` |
| Lower-OR cutoff displacement | Main Figure 1; S8 | `PS4LR-DISPLACEMENT-001`; `plug_minus_pi_identity`; [NullBoundary.lean](../formal/lean/CarfProofs/Projects/PS4LR/NullBoundary.lean) | `LEAN_CHECKED` |
| Target-cutoff difference and antitonicity | Main Figure 1; S8 | `PS4LR-MONOTONICITY-001`; `p_plug_x_strict_antitone`; [DirectionalBias.lean](../formal/lean/CarfProofs/Projects/PS4LR/DirectionalBias.lean) | `LEAN_CHECKED` |
| Mixed-table cancellation | Figure S1; S3 | `PS4LR-MIXED-001`; `mixed_table_or_eq_x`; [MixedValidation.lean](../formal/lean/CarfProofs/Projects/PS4LR/MixedValidation.lean) | `LEAN_CHECKED` |
| Fixed-cutoff quadratic equivalence | Main Figure 1; S2 | `PS4LR-QUADRATIC-001`; `fixed_boundary_quadratic`; [FixedBoundary.lean](../formal/lean/CarfProofs/Projects/PS4LR/FixedBoundary.lean) | `LEAN_CHECKED` |
| Admissible-root existence | S2; S8 | `PS4LR-ROOT-EXISTS-001`; `root_exists_in_unit_interval`; [RootProperties.lean](../formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean) | `LEAN_CHECKED` |
| Admissible-root uniqueness | S2; S8 | `PS4LR-ROOT-UNIQUE-001`; `root_unique_in_unit_interval`; [RootProperties.lean](../formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean) | `LEAN_CHECKED` |
| Second-root ordering | S2; S8 | `PS4LR-ROOT-ORDER-001`; `root_other_gt_one`; [RootProperties.lean](../formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean) | `LEAN_CHECKED` |
| Positive cells and OR recovery | S8; Table S7 | `PS4LR-CELLS-001`; `root_expected_table_or`; [FixedBoundaryReal.lean](../formal/lean/CarfProofs/Projects/PS4LR/FixedBoundaryReal.lean) | `LEAN_CHECKED` |
| Anchor recovery and equivalence | Main Figure 1; S8 | `PS4LR-ANCHOR-001`; `anchor_iff`; [AnchorRecovery.lean](../formal/lean/CarfProofs/Projects/PS4LR/AnchorRecovery.lean) | `LEAN_CHECKED` |
| Exact bracket soundness | Formal supplement A11; S8 | `PS4LR-ROOT-CERT-001`; `rootBracketCheck_sound`; [RootCertificate.lean](../formal/lean/CarfProofs/Projects/PS4LR/RootCertificate.lean) | `LEAN_CHECKED` |
| Candidate-error enclosure | Formal supplement A11.5; S8 | `PS4LR-ROOT-ERROR-001`; `rootBracketCheck_candidate_error_sound`; [CandidateError.lean](../formal/lean/CarfProofs/Projects/PS4LR/CandidateError.lean) | `LEAN_CHECKED` |
| Binomial normalisation | Formal supplement B1; S4 | `PS4LR-PROBABILITY-001`; `binomialMass_sum`; [FiniteBinomial.lean](../formal/lean/CarfProofs/Projects/PS4LR/FiniteBinomial.lean) | `LEAN_CHECKED` |
| Integer beta-binomial tails | Formal supplement B2; S1; S7; S8 | `PS4LR-TAIL-001`; `regularizedIncompleteBeta_eq_upperTail`; [BetaBinomial.lean](../formal/lean/CarfProofs/Projects/PS4LR/BetaBinomial.lean) | `LEAN_CHECKED` |
| Order-independent log-score decomposition | Main Figure 4; S6; Table S5 | No registered Lean theorem; elementary cancellation with retained numerical witness | `ELEMENTARY_UNREGISTERED` |
| Exact atlas | Main Figure 2; Figures S2-S4; S4; Tables S1-S3 | No Lean theorem for the computed atlas probabilities | `EXACT_FINITE_SUM` |
| Empirical sensitivity | Main Figures 3-5; Table 2; S5/S9; Tables S4/S8/S9 | No Lean theorem for empirical counts or inclusion decisions | `AUDIT_BACKED` |
| Numerical stability | S7; Table S6 | No Lean theorem for floating-point execution | `AUDIT_BACKED` |
| Clinical implications | Main Discussion; Supplementary Validation Scope | No theorem for classification changes or patient outcomes | `INTERPRETIVE` |

Supporting definitions are recorded under `PS4LR-DEFINITIONS-001`; field
adapters and support lemmas retain their inventory roles. They are not extra
scientific conclusions. A12 independent human mathematical review remains
`NOT_RUN`. Formal validation does not establish implementation correctness,
calibration, coverage or clinical validity.
