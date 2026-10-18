# Lean Module Map

Reference proof home:

- `formal/lean/`

| Manuscript item | Human-readable claim | Explicit assumptions | Lean theorem name | File/module | Notes |
| --- | --- | --- | --- | --- | --- |
| Result 1 / Thm A1 | Fully expected table at `p = π` gives `OR = 1` | Nonzero study totals and denominator terms | `expected_null_or_one` | `formal/lean/CarfProofs/Projects/PS4LR/NullBoundary.lean` | Normalized Lean form |
| Result 1 / Thm A2 | Mixed-table construction recovers the target `OR` by cancellation | Nonzero `n`, `c`, `d`, and mixed denominator | `mixed_table_or_eq_x` | `formal/lean/CarfProofs/Projects/PS4LR/MixedValidation.lean` | Supports the wrong-object claim |
| Result 2 / Thm B1 | Plug-in lower-OR comparator neutral-cutoff displacement identity | `N ≠ 0`, `N - n ≠ 0` | `plug_minus_pi_identity` | `formal/lean/CarfProofs/Projects/PS4LR/NullBoundary.lean` | Textually close to manuscript |
| Result 2 / Thm B2 | Directional monotonicity of the plug-in endpoint | `x > 0`, `N₁ + N₂ - n > 0`, positive denominator terms | `p_plug_x_difference_identity`, `p_plug_x_strict_antitone` | `formal/lean/CarfProofs/Projects/PS4LR/DirectionalBias.lean` | Finite-difference form |
| Result 3 / Thm C1 | OR equation is equivalent to the fixed-boundary quadratic | Nonzero expected-table OR denominators | `fixed_boundary_quadratic` | `formal/lean/CarfProofs/Projects/PS4LR/FixedBoundary.lean` | Constructive replacement |
| Result 3 / Cor C2 | `x = 1` reduces to `π` | Nonzero study total | `quadratic_at_one_eq_pi` | `formal/lean/CarfProofs/Projects/PS4LR/FixedBoundary.lean` | Proved directly |

| Result 3 / Thm C3 | Root existence in `(0, 1)` via IVT and strict endpoint signs | `x > 0`, `N₁ > 0`, `N₂ > 0` | `root_exists_in_unit_interval` | `formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean` | Uses Q_zero_pos, Q_one_neg, Q_continuous |
| Result 3 / Thm C4 | Root uniqueness in `(0, 1)` | `x > 1`, `n > 0`, `N₁ > 0`, `N₂ > 0` | `root_unique_in_unit_interval` | `formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean` | Contradiction via upward parabola + Q(1) < 0 |
| Result 3 / Thm C5 | Every distinct second real root lies above `1` | `x > 1`, `n > 0`, `N₁ > 0`, `N₂ > 0` | `distinct_roots_product`, `root_other_gt_one` | `formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean` | Vieta product identity gives positivity; interval uniqueness and Q(1) < 0 exclude `p₂ ≤ 1` |
| Result 3 / Thm C6 | Root in `(0, 1)` is the smaller and only admissible probability root | `x > 1`, `n > 0`, `N₁ > 0`, `N₂ > 0`; roots distinct | `root_in_unit_is_smaller` | `formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean` | Follows from `p₁ < 1 < p₂` |

The table records the historical algebraic subset, not end-to-end assurance.
The real-field and anchor modules are additionally included in supplement S8.
Use `claims.yaml` for the complete ten-group / 29-declaration inventory and
separate statuses; `claim_status_table.md` reports remaining assurance gaps.
