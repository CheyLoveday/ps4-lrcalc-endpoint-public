# Fixed-Boundary Real-Field Composite

Lean theorem names:

- `OR_cast`
- `fixed_boundary_quadratic_real`
- `Q_eq_cell_form`
- `root_cells_pos`
- `root_expected_table_or`

File path: `formal/lean/CarfProofs/Projects/PS4LR/FixedBoundaryReal.lean`

Plain-English claim:

- the expected-table `OR = x` equation is equivalent to the fixed-boundary
  quadratic over the real field, the ℚ and ℝ odds-ratio definitions agree
  under the canonical embedding, and the expected table anchored at the
  admissible root has strictly positive noncarrier cells and odds ratio
  exactly `x`

Formal statement:

- `OR_cast`: the ℚ odds ratio coerces to the ℝ odds ratio
- `fixed_boundary_quadratic_real`: `OR = x ⟺ Q(p) = 0` over ℝ for nonzero
  denominator cells
- `Q_eq_cell_form`: `Q(p) = x(N₁ - np)(1 - p) - p(N₂ - n + np)`
- `root_cells_pos`: at any root of `Q` in `(0, 1)` with `x > 0` and
  `N₁ + N₂ - n > 0`, both noncarrier cells are strictly positive
- `root_expected_table_or`: the expected table anchored at the admissible
  root has odds ratio exactly `x`

Assumptions:

- `n ≠ 0` and nonzero denominator cells for the equivalence
- `x > 0`, `n > 0`, `N₁ + N₂ - n > 0` (at least one noncarrier), and a root
  in `(0, 1)` for cell positivity and the composite
- without `N₁ + N₂ - n > 0` the cell claim fails: `N₁ = N₂ = 100`,
  `n = 200`, `x = 2` has root `p = 1/2` with a zero noncarrier-case cell

Why it matters:

- joins the ℚ-side quadratic equivalence to the ℝ-side root theorems inside
  the kernel, so the sentence "the fixed target cutoff is the unique
  probability root of the expected-table odds-ratio equation" is compiled
  end to end rather than bridged by prose

Dependent lemmas:

- `Q` and the root theorems from `RootProperties.lean`
- `OR` from `Definitions.lean`

Human proof sketch:

- port the ℚ clearing-of-denominators argument to ℝ; factor `Q` through the
  noncarrier cells; if either cell were nonpositive at a root the factored
  identity forces both nonpositive, contradicting a positive noncarrier
  total; conclude `OR = x` at the root from the equivalence

Independent computational check:

- `scripts/validators/numeric_spot_checks.py`

Status: formalized, build-checked, and vendored into the publication-local proof home (`formal/lean/`)
