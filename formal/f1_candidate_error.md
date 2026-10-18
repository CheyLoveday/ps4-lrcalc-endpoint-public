# F1: candidate-distance enclosure

Claim `PS4LR-ROOT-ERROR-001` is implemented in
`formal/lean/CarfProofs/Projects/PS4LR/CandidateError.lean`. Its two theorem
statements and rational bound definition match the F0 specification exactly.
The reviewed manuscript appendix remains byte-identical to the paper baseline.

## Proof and semantic mapping

1. Let `c, lo, q, hi` be real numbers with `lo <= q <= hi`. When `c <= q`,
   the distance is `q-c`, which is at most `hi-c`, then at most `abs(c-hi)`.
   Otherwise it is `c-q`, at most `c-lo`, then at most `abs(c-lo)`.
   Each endpoint distance is at most their maximum. These two order cases prove
   `abs_sub_le_max_endpoint` without using PS4-specific definitions. No condition
   requires the candidate to lie in the interval. Equality and singleton cases
   are included.
2. Apply the unchanged `rootBracketCheck_sound` to the accepted rational bracket.
   Keep its witness, interval membership, quadratic equation, uniqueness in
   `(0,1)` and target odds ratio. Apply the endpoint lemma to that witness and
   the real coercion of the rational candidate. Rational coercion preserves
   subtraction, absolute value and maximum, giving the exact rational
   `candidateErrorBound` in `rootBracketCheck_candidate_error_sound`.

Semantic review by Codex checks the source statements against the F0 lock,
the inherited bracket conditions against the baseline definition, the printed
elaborated types, and two Lean `example` applications of the frozen propositions.
This is source and elaboration review, not independent human review or a
protected external Comparator run. The definition uses rational arithmetic;
there is no additional probability, calibration or coverage hypothesis.

## Local checks

```sh
uv run python -m scripts.formal.validate_f1 --repo . --source-only
uv run python -m scripts.formal.run_f1 --repo .
uv run python -m scripts.formal.validate_f1 --repo .
```

The execution runner requires all verification inputs to be committed. It
builds the publication root, re-elaborates the new proof directly, checks the
elaborated types and transitive axioms, checks the F1 boundary examples and the
original exact-bracket fixtures, then runs finite Python encoding/conformance
and phase-validator tests. It writes compact logs and a receipt bound to those
source bytes and the executed commit. Dependencies must already be restored at
the committed Lean/Mathlib pins; the runner never upgrades or downloads them.

The examples cover candidates below, inside and above an interval, candidates
and roots at endpoints, singleton intervals, accepted exact brackets and rejected
brackets. Python tests use canonical numerator/positive-denominator pairs for
selected finite binary64 candidates, including subnormal and extreme values;
nonfinite candidates and malformed encodings are rejected. These finite tests
check implementation correspondence and are not a universal proof of Python
execution, JSON parsing or binary64 arithmetic.

## Phase-aware evidence

The `claims` and `f0_staged_claims` collections remain historical baseline/F0
records. `f1_claims` registers the new definition and two theorems and requires
the current F1 receipt before accepting its proof/axiom statuses. Total current
publication theorems: 36, of which two are added in F1. Definitions and fixture
examples are not additional scientific results.

`validate_f1` checks every original Lean source against its baseline bytes,
permitting only the additive publication-root import. It validates the older
34-declaration registry in a minimal temporary baseline data snapshot, rather
than treating old receipts as evidence for new sources. The current fingerprint
includes all F1 sources. The legacy F0 and registry gates remain snapshot-specific:
run them on their frozen commits; use `validate_f1` for the current branch.

The local result supports the development profile for these two declarations.
Protected Comparator checks, alternative kernels and clean release reproduction
remain F3-F6 work. Existing whole-repository release findings remain in Issue #2.
