# Directional Monotonicity

Lean theorem names:

- `p_plug_x_difference_identity`
- `p_plug_x_strict_antitone`

File path: `formal/lean/CarfProofs/Projects/PS4LR/DirectionalBias.lean`

Plain-English claim:

- as observed case-carrier burden increases, the plug-in endpoint moves
  downward

Formal statement:

- under the positivity assumptions, `a₁ < a₂` implies
  `p_plug_x(..., a₂) < p_plug_x(..., a₁)`

Assumptions:

- `x > 0`
- `N₁ + N₂ - n > 0`
- positive denominator terms

Why it matters:

- the leak is directional, not just data-dependent

Dependent lemmas:

- the antitone theorem depends on the finite-difference identity

Human proof sketch:

- derive the exact difference formula, then propagate signs

Independent computational check:

- `scripts/validators/property_checks.py`

Status: checked / cited in manuscript
