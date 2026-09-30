# Root Properties

Lean theorem names:

- `Q_at_zero`
- `Q_at_one`
- `Q_zero_pos`
- `Q_one_neg`
- `Q_continuous`
- `root_exists_in_unit_interval`
- `leading_coeff_pos`
- `root_unique_in_unit_interval`
- `distinct_roots_product`
- `root_other_gt_one`
- `root_in_unit_is_smaller`

File path: `CarfProofs/Projects/PS4LR/RootProperties.lean`

Plain-English claim:

- positive study totals and `x > 0` give a root strictly inside `(0, 1)`
- for `x > 1` and `n > 0`, that root is unique in `(0, 1)`
- every distinct second real root is greater than `1`, so the root in `(0, 1)`
  is the smaller root and the only admissible probability root

Formal statement:

- existence in `(0, 1)` under `x > 0`, `N₁ > 0`, and `N₂ > 0`
- uniqueness in `(0, 1)` under the additional assumptions `x > 1` and `n > 0`
- a distinct-root product identity and the consequence that any distinct
  second root lies above `1`

Assumptions:

- `x > 0`, `N₁ > 0`, and `N₂ > 0` for existence
- `x > 1` and `n > 0` for uniqueness and second-root ordering

Why it matters:

- proves that the fixed-cutoff construction selects one admissible probability
  value and that the other quadratic root is inadmissible

Dependent lemmas:

- motivated by the ℚ-side `fixed_boundary_quadratic`; the compiled real-field
  bridge is `fixed_boundary_quadratic_real`
  (`formal/lean/CarfProofs/Projects/PS4LR/FixedBoundaryReal.lean`)

Human proof sketch:

- analyze the quadratic on the admissible interval

Independent computational check:

- `scripts/validators/numeric_spot_checks.py`

Status: formalized, build-checked, and vendored into the publication-local proof home (`formal/lean/`)
