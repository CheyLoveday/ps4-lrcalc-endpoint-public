# Mixed-Table OR Artifact

Lean theorem name: `mixed_table_or_eq_x`

File path: `formal/lean/CarfProofs/Projects/PS4LR/MixedValidation.lean`

Plain-English claim:

- the mixed table recovers the target `OR` only because the same observed
  `c, d` are used both to define the anchor and to evaluate the `OR`

Formal statement:

- the mixed-table `OR` simplifies to `x`

Assumptions:

- nonzero `n`, `c`, `d`
- nonzero mixed denominator

Why it matters:

- this is the tautological cancellation behind the rebuttal artefact

Dependent lemmas:

- none

Human proof sketch:

- substitute the mixed-table carrier counts and cancel the shared factors

Independent validation:

- direct cancellation in the manuscript supplement
- Lean theorem `mixed_table_or_eq_x`

Status: checked / cited in manuscript
