# Fixed-Boundary Quadratic Equivalence

Lean theorem names:

- `fixed_boundary_quadratic`
- `quadratic_at_one_eq_pi`

File path: `formal/lean/CarfProofs/Projects/PS4LR/FixedBoundary.lean`

Plain-English claim:

- the fixed-boundary replacement is characterized by a quadratic in `p`, and
  the null case recovers `π`

Formal statement:

- the expected-table `OR = x` equation is equivalent to the quadratic
  `n(x - 1)p^2 - [x(N₁ + n) + N₂ - n]p + xN₁ = 0`

Assumptions:

- nonzero denominator terms in the expected-table OR
- nonzero study total for the `x = 1` corollary

Why it matters:

- the critique is constructive

Dependent lemmas:

- the `x = 1` corollary is currently proved directly

Human proof sketch:

- substitute expected-table cells into `OR = x`, clear denominators, collect
  terms

Independent computational check:

- `scripts/validators/numeric_spot_checks.py`

Status: checked / cited in manuscript
