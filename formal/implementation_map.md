# PS4-LR implementation correspondence map

This mapping now accompanies the separate structured appendix, hashed source
contract and synthetic conformance execution. The Lean extension proves exact
bracket soundness and nonnegative normalized finite weights. It does not prove
binary64 correctness, score calibration or a verified release artifact.
The exact Lean signatures in `claims.yaml` are authoritative
for theorem hypotheses; the descriptions below summarize rather than widen
their domains. `implementation_contract.json` binds production functions and
`tests/test_formal_implementation_conformance.py`; its comparisons cover selected
synthetic cases, not every possible input. A1–A11/B1 of the appendix provide the
human proof crosswalk; B2 proves the integer tail identity without Lean assurance.

## Production and corroboration paths

| Stable claim | Lean / production bridge | Existing checks | Remaining obligation |
| --- | --- | --- | --- |
| `PS4LR-NULL-001` | Expected-table `OR` identity; `pi_boundary` in `artifacts/source/sweeps/clare_refute_sweep_v1/run_sweep.py`; same neutral anchor in `scripts/heavy/failure_atlas_exact.py` | `expected_table_or_is_one` in `scripts/validators/numeric_spot_checks.py` | Bind production study totals and nonzero cells to the theorem's exact domain; the scalar function alone does not construct a probability model. |
| `PS4LR-DISPLACEMENT-001` | Lean `p_plug`, `π`; production `plug_boundary_null` in the two source paths above | `scripts/validators/numeric_spot_checks.py` | Map count validity, noncarrier total and binary64 division separately. |
| `PS4LR-MIXED-001` | Lean cancellation for carrier cells `n*x*c/(x*c+d)`, `n*d/(x*c+d)` and supplied noncarrier cells | Supplement derivation and `formal/theorem_cards/mixed_table_or_artifact.md` | Conceptual construction rather than a separately verified production API; do not treat cancellation as evidence calibration. |
| `PS4LR-MONOTONICITY-001` | Lean rational `p_plug_x`; production vectorized `plug_boundary_x` in the sweep and exact-atlas source | `scripts/validators/property_checks.py` uses `Fraction` for a separate finite-difference check | Exact arithmetic in a corroboration script does not verify vectorized binary64. Record positive denominator and allocation domains for each caller. |
| `PS4LR-QUADRATIC-001` | Lean expected-table polynomial and null corollary; current coefficients in `scripts/pipeline/fixed_boundary.py::fixed_boundary_p_vector`; separately frozen sweep `fixed_boundary_x` | `tests/test_fixed_boundary_root_properties.py`; `scripts/validators/numeric_spot_checks.py` | Current production uses exact `x == 1.0`; the historical sweep uses `np.isclose`. Keep these distinct, and audit finite precision separately. |
| `PS4LR-ROOT-EXISTS-001` | Real polynomial endpoint signs / IVT; production quadratic root selection | Same root-property test | Existence over ℝ does not verify computed discriminants, cancellation or binary64 endpoints. |
| `PS4LR-ROOT-UNIQUE-001` | Lean assumes `x > 1`, `n > 0` and positive study totals | Same root-property test on its declared valid cases | Do not extend this theorem to `0 < x < 1` or degenerate study tables through an API description. |
| `PS4LR-ROOT-ORDER-001` | Lean distinct second-root exclusion; current stable solver selects its historical minus-root candidate first, with a second-candidate fallback; the frozen sweep uses `min` | Same root-property test compares root ordering and a scaled polynomial residual | Match the open `(0,1)` theorem to the current endpoint tolerance/clipping and separately document the legacy closed `[0,1]` filter. |
| `PS4LR-CELLS-001` | Rational-to-real odds-ratio cast, real quadratic equivalence and positive noncarrier cells at a root | `scripts/validators/numeric_spot_checks.py` | Keep `N1 + N2 - n > 0`; positive expected real cells are not a theorem about realized integer counts. |
| `PS4LR-ANCHOR-001` | Lean rational-to-real cutoff cast, `a = n*q` iff equality, exact displacement identity; production `plug_boundary_x` | Anchor/displacement cases in `scripts/validators/numeric_spot_checks.py` | Distinguish real expected allocation `n*q` from observed integer allocation; casts between exact fields do not validate binary64. |

The frozen sweep `fixed_boundary_x` uses `np.isclose(x, 1.0)` for its neutral
branch. This is an approximate comparison with NumPy defaults, not exact
equality. Its quadratic branch computes a discriminant, raises for a negative
value, filters roots using `0.0 <= r <= 1.0` and selects the smaller filtered
root. This is the retained historical sweep, not the current shared solver.

`scripts/heavy/failure_atlas_exact.py::fixed_boundary_x` delegates to
`scripts/pipeline/fixed_boundary.py::fixed_boundary_x`. The shared vector
solver uses exact `x == 1.0`, a stable quadratic evaluation, and permits
negative discriminants only within `64*eps` times its declared scale, replacing
those by zero. It admits root excursions within `64*eps` of `[0,1]`, then clips
to that interval. Invalid vector elements become `nan`; the scalar wrapper
raises for a nonfinite result. Its base domain allows nonnegative group/count
inputs with positive total, broader than the strict hypotheses of some Lean
results. These numerical policies need an explicit conformance or enclosure
argument; the current fixes and regression tests alone do not provide it.

## Statistical and numerical targets without Lean assurance

| Target | Production surface | Existing checks | Status / boundary |
| --- | --- | --- | --- |
| `PS4LR-TAIL-001` | `scripts/pipeline/beta_tails.py::beta_tail_logs`, integer tail recovery and `beta_log_lr` | Exact Fraction finite sums, forced underflow and endpoint checks | B2 supplies a human proof. Inclusive tail indices and the posterior n+1 support are tested. The calculus identity is not Lean proved; near-integer rounding is an implementation policy. |
| `PS4LR-PROBABILITY-001` | `FiniteBinomial.lean`; atlas `binomial_pmf`, `probability` | Exact weights versus selected production weights and inclusive event sums | Lean proves nonnegativity and normalization. The full measure interface and floating weights are not formally verified. |
| `PS4LR-ROOT-CERT-001` | `RootCertificate.lean`; `scripts/validators/root_certificates.py` | 26 Lean/Python fixtures, rejected encodings, exact enclosures of current roots | Lean acceptance soundness is proved. Finite checker conformance does not prove all Python/JSON execution. Producer is untrusted. |
| `PS4LR-IMPLEMENTATION-001` | Root branches, NumPy/SciPy evaluation, finite tails and underflow recovery | Hashed synthetic conformance and retained root/tail tests | Selected conformance is passing. No formal IEEE-754 semantics or proved global error enclosure is recorded. |
| `PS4LR-CALIBRATION-001` | Observation-dependent integrated scores | Empirical and simulation evidence remain separate | No exact-size, super-uniformity or coverage theorem is claimed. |

Threshold ties, strict/inclusive events and zero/infinite or censored score
handling belong to the later finite-model and implementation contracts. These
conventions must be read from each actual producer, not inferred from the
algebraic root theorems. Data provenance, scientific interpretation and the
private candidate's failed root qualification remain separate evidence.

## F4 successor registry (18 October 2026)

The earlier table is historical. The active inventory is now the `f4_registry`
in `formal/claims.yaml`, generated into `formal/declaration-inventory.json`.
F1's exact candidate-distance enclosure is mapped in `formal/f1_candidate_error.md`;
F2's integral beta/finite-binomial identities and posterior n+1 convention are
mapped in `formal/f2_beta_binomial.md`. The formerly human-only B2 identity is
Lean-proved at the recorded F2 source; its full-project checker status comes only
from the new source-bound F4 receipt, not these mapping notes.

No production function, branch, numerical contract or test semantics is changed.
Exact real/rational theorems and finite synthetic implementation conformance
remain separate from global binary64 correctness, SciPy behavior, calibration,
coverage, empirical provenance and released-artifact verification.
