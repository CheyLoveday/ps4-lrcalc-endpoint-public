# F2: positive-integer beta/binomial identity

Scope: `PS4LR-TAIL-001`, the four frozen theorems in
`formal/spec/beta_binomial.lean.txt` (revision 1). Execution is local arm64 macOS
with Lean 4.29.0 and the unchanged Lake manifest. The selected assurance profile
is **development**, requiring A01–A07 and A13. A08–A12 are NOT_RUN, not waived.

## Mathematical mapping and semantic review

Codex reviewed the source, frozen appendix B2 argument and elaborated applications;
this is not independent human review. The six frozen definitions are unchanged:
the beta function really is the interval integral of the polynomial kernel,
divided by its integral at one. Both inclusive sums have size alpha+beta−1.
Natural subtraction is justified by the positive integer hypotheses. All casts
are from natural numbers to real numbers (or real polynomials); the integral is
with respect to real Lebesgue measure. No probability-model or floating-point
semantics are hidden in the definitions. The posterior conjunction is outside
both sums and explicitly uses size n+1, not n.

1. B2.1: `betaBernstein_derivative` instantiates the pinned Mathlib
   `bernsteinPolynomial.derivative_succ` at k−1, using k≥1. This compatibility
   theorem is proved before the telescope; it handles the terminal term without
   a negative exponent. No library upgrade or new axiom is used.
2. B2.2: `beta_sum_difference` telescopes a finite inclusive interval by induction.
   `betaTailPolynomial_derivative` applies it and discards the terminal Bernstein
   polynomial because its index exceeds its degree. `betaTail_hasDerivAt`
   evaluates this derivative with M−1−(alpha−1)=beta−1.
3. B2.3: `betaTailPolynomial_zero` and `betaTailPolynomial_one` prove the two
   endpoints. `betaDerivativeScale_pos` uses M≥1 and alpha−1≤M−1 with
   `Nat.choose_pos` to obtain K>0.
4. B2.4: `betaTail_integral` applies the fundamental theorem of calculus to the
   continuous polynomial derivative and H(0)=0, giving H(p)=K B(p).
   At p=1, `betaTail_one` gives 1=K B(1); positivity of K proves
   `incompleteBeta_one_pos`. Division by this nonzero normalizer proves
   `regularizedIncompleteBeta_eq_upperTail`. The helper argument works for
   every real p, so the locked 0≤p≤1 hypotheses are redundant, not weakened.
   Only this declaration suppresses the unused-variable linter for those two
   retained hypotheses; no proof or axiom check is suppressed.
5. B2.5: `betaBinomial_tails_sum` splits Mathlib's full Bernstein normalization
   at alpha. The lower interval ends at alpha−1 and the upper starts at alpha;
   their disjoint union is the complete range. This proves
   `one_sub_regularizedIncompleteBeta_eq_lowerTail`.
6. B2.6: `posterior_regularizedIncompleteBeta_tails` substitutes alpha=a+1 and
   beta=n−a+1 under a≤n. Arithmetic proves M=n+1 and alpha−1=a before
   instantiating both identities. The empty study n=a=0 is included.

The added support lemmas are algebraic/calculus infrastructure, not additional
statistical validity claims. The registry inventories every new named definition
and theorem; all new theorem closures are axiom-audited against propext,
Classical.choice and Quot.sound only. `F2Audit.lean` prints the six definitions,
checks the four types and applies all four exact locked propositions.

## Checks and evidence

`F2Fixtures.lean` checks general p=0 and p=1, alpha=beta=1, alpha=1,
beta=1, asymmetric interior rational examples, a=0, a=n and n=a=0.
Python controls independently expand and integrate the kernel using exact
rationals, including a deliberately wrong n versus n+1 comparison. These are
bounded encoding/error-detection controls, not a proof of a universal claim or
of SciPy conformance.

After committing the verification inputs, run:

```sh
uv run python -m scripts.formal.run_f2
uv run python -m scripts.formal.validate_f2
```

The runner builds the publication root, freshly elaborates the new proof source,
checks every new theorem's transitive axioms, executes the F2 and unchanged F1
and baseline certificate fixtures, runs focused regression tests, and runs
`make verify-integrity`. Each input is bound to the executed Git commit, each
log is hashed, the local dependency revisions and cleanliness are checked, and
pre/post input manifests must agree. Only compact reports are retained in
`runs/formal-assurance-f2-20261018/small-retained-reports/`; compiled caches remain
ignored and disposable. Existing F0/F1 receipts remain historical snapshots,
not receipts for the F2 tip. F1 proof bytes remain unchanged and its audit is
also rerun in the F2 environment. The historical manuscript statement “not Lean
proved” remains frozen; the additive F2 registry/evidence supersedes its formal
status, without editing paper text or the historical obligation record.

This does not establish arbitrary-real-parameter beta identities, near-integer
branch tolerances, SciPy/binary64 accuracy, underflow handling, implementation
verification, score calibration, null validity, coverage, clinical validity,
external checker qualification, independent review, or publication approval.
No empirical/sweep/notebook artifacts are regenerated. F3 remains separate.
