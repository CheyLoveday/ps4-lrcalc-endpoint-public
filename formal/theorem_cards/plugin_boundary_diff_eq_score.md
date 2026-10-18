# Plug-In Endpoint Difference Equals Score Term

Lean theorem name: `plug_minus_pi_identity`

File path: `formal/lean/CarfProofs/Projects/PS4LR/NullBoundary.lean`

Plain-English claim:

- the published plug-in lower-OR comparator endpoint leaks the observed signal exactly

Formal statement:

- `p_plug(1) - π = -(a - nπ)/(N - n)`

Assumptions:

- `N ≠ 0`
- `N - n ≠ 0`

Why it matters:

- this is the load-bearing identity of the refutation

Dependent lemmas:

- none

Human proof sketch:

- rewrite `p_plug(1)` as `(N₁ - a)/(N - n)`, subtract `π`, and simplify

Independent computational check:

- `scripts/validators/numeric_spot_checks.py`

Status: checked / cited in manuscript
