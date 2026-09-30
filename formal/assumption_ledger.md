# Assumption Ledger

| Assumption | Role in paper | Where it appears in Lean | Notes |
| --- | --- | --- | --- |
| Shared carrier-conditional likelihood is accepted | Separates likelihood from boundary critique | Background setup only | Conceptual framing assumption; probability over counts and likelihood over `p` are kept distinct |
| `π = N₁ / (N₁ + N₂)` is the study-conditioned null anchor | Defines the fixed null object | `Definitions.lean` | Used across theorem packs |
| Nonzero study totals / denominators | Makes OR/boundary expressions well-defined | Explicit theorem assumptions | Machine-checking forces them into signatures |
| `x > 0` and positive denominator terms for monotonicity | Supports directional bias statement | `DirectionalBias.lean` | Needed for sign propagation |
| `x > 0`, `N₁ > 0`, and `N₂ > 0` | Gives a fixed-cutoff quadratic root in `(0, 1)` | `root_exists_in_unit_interval` | Strict endpoint signs exclude `0` and `1` |
| `x > 1` and `n > 0`, in addition to positive study totals | Gives uniqueness in `(0, 1)` and places every distinct second root above `1` | `root_unique_in_unit_interval`, `root_other_gt_one`, `root_in_unit_is_smaller` | Establishes that the in-interval root is the unique admissible probability root |
