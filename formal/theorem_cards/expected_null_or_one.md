# Expected Null OR = 1

Lean theorem name: `expected_null_or_one`

File path: `formal/lean/CarfProofs/Projects/PS4LR/NullBoundary.lean`

Plain-English claim:

- the correct null check uses the fully expected table, and that object has
  standard `OR = 1`

Formal statement:

- the fully expected table under `π = N₁ / (N₁ + N₂)` yields `OR = 1`

Assumptions:

- nonzero study totals
- nonzero denominator terms

Why it matters:

- this is the correct null validation

Dependent lemmas:

- none inside the current PS4LR project

Human proof sketch:

- substitute the fully expected cells into the `OR` and simplify

Independent computational check:

- `scripts/validators/numeric_spot_checks.py`

Status: checked / cited in manuscript
