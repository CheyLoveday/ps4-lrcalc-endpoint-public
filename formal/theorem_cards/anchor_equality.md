# Anchor Equality and General Displacement

Lean theorem names:

- `p_plug_xR_cast`
- `anchor_recovery`
- `anchor_uniqueness`
- `anchor_iff`
- `p_plug_xR_difference_identity`
- `displacement_from_anchor`

File path: `formal/lean/CarfProofs/Projects/PS4LR/AnchorRecovery.lean`

Plain-English claim:

- the implemented target cutoff equals its fixed counterpart exactly when
  the observed case-carrier count sits at the expected-allocation anchor
  `a = n·q_x`, and the general-`x` displacement of the implemented cutoff
  from the fixed root is the exact scaled distance of `a` from that anchor

Formal statement:

- `p_plug_xR_cast`: the ℚ implemented-cutoff definition coerces to the ℝ one
- `anchor_recovery`: substituting `a = n·q` at a root `q` of `Q` recovers
  `p_impl(x) = q`
- `anchor_uniqueness`: `p_impl(x) = q` forces `a = n·q`, via the
  factorisation `(n·q - a)(x(1 - q) + q) = 0` with the second factor
  strictly positive
- `anchor_iff`: the packaged biconditional
- `displacement_from_anchor`:
  `p_impl(x) - q_x = x(N₁ + N₂ - n)(n·q_x - a) / (D_x(a) · D_x(n·q_x))`;
  at `x = 1` this reduces to the lower-OR displacement identity

Assumptions:

- `x > 0`, a root `q ∈ (0, 1)` of `Q`, and a nonzero implemented-cutoff
  denominator throughout
- `N₁ + N₂ - n > 0` (at least one noncarrier) for recovery and the general
  displacement form

Why it matters:

- machine-checks the manuscript sentence that the target cutoff "contains
  `a`, with equality to its fixed counterpart only at its own
  expected-allocation anchor", and closes the previously planned general
  endpoint-displacement identity

Dependent lemmas:

- `root_cells_pos` and `Q_eq_cell_form` from `FixedBoundaryReal.lean`
- `p_plug_x` from `Definitions.lean` for the cast

Human proof sketch:

- factor `Q` through the expected-table cells to obtain the anchor
  equation; recovery is the same equation divided by the implemented
  denominator; uniqueness subtracts the two cutoff equations and factors
  out `(n·q - a)`; the displacement form composes recovery with the
  finite-difference identity

Independent computational check:

- `scripts/validators/numeric_spot_checks.py`

Status: formalized, build-checked, and vendored into the publication-local proof home (`formal/lean/`)
