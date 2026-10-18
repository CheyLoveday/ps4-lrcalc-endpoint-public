# Public mathematical review record

This is the mathematical review text retained from private F6, not private
operational logs. Its source map records the exact original. References to
private phase inventories are historical provenance, not public replay inputs.

# F6 mathematical correspondence review

Result: PASS for the scoped A03 semantic-correspondence gate. Reviewer: main
Codex repository agent, 18 October 2026, local arm64 Mac. This is a separate
read-only activity by the construction agent, not independent mathematical or
human review. A12 remains NOT_RUN; Chey retains author/publication authority.

## Inspected identities and method

Source: `481c91369f498662da85080a7582b6070980ce3b`; preserved evidence:
`6d125e8abc8b0d3c43c241850fa8cdab8e7c20c1`. Exact per-declaration signatures,
roles, hypotheses, definition dependencies and source modules are retained in
the byte-identical `declaration-inventory.json` copied from `formal/`.
`review-inputs.json` hashes the paper sources, locks, mapping documents and proof
modules inspected. The F5 input/evidence validator establishes applicability of
the two existing clean builds, their elaborated `ExternalAudit` types, native
replay, protected comparison, axiom audit and Nanoda results. Those are historical
executions, not new F6 kernel invocations.

Read the medRxiv main source (especially Methods, equations and limitations),
supplement S1–S3/S8/Table S7, the human appendix A0–A11.5/B1/B2/C, both F0
locks and spec-lock, all canonical named proof/definition modules, active F4
inventory, F1/F2 proof mappings, assumption ledger and implementation contract.
Compared explicit binders and F5 elaborated types, not merely theorem names or
compilation success. All 51 theorems and 20 definitions are included below;
supporting lemmas/definitions are not additional independent scientific results.

## Per-group correspondence and proof mapping

The short group names below stand for `PS4LR-<name>-001`; fully qualified names
and every exact signature are in the inventory. Counts include support results.

| Group / entries | Paper / human argument | Definitions, hypotheses and formal deduction reviewed |
| --- | --- | --- |
| DEFINITIONS / 11 definitions | A0; S1–S3 | Rational `π`, `p_plug`, `p_plug_x`, `OR`, `QR`, bracket predicate/boolean; real `Q`, `ORR`, `p_plug_xR`, `binomialMass`. Cell order is `(a,b,c,d)` and OR is `ad/(bc)`. Parameter order is checked at each application, not inferred from notation. Total field division is not ordinary division at zero. |
| NULL / 1 theorem | A1; S2; S7 row 1 | `expected_null_or_one` specializes N to N1+N2. Cancellation uses all five nonzero hypotheses; no hidden positivity or feasibility claim over signed rationals. |
| DISPLACEMENT / 1 theorem | A2; main displacement equation; S7 row 2 | `plug_minus_pi_identity` combines fractions with N and N−n nonzero. Sign reversal additionally requires N−n>0 in the statistical interpretation; the rational identity alone does not assert it. |
| MIXED / 1 theorem | A3; S3; S7 row 4 | `mixed_table_or_eq_x` cancels n,c,d,xc+d, all nonzero. The stronger positive manuscript domain supplies these. Target recovery in the mixed table is deliberately tautological cancellation, not score calibration. |
| MONOTONICITY / 2 theorems | A4; S7 row 3 | Rational difference numerator is xS(a1−a2); each denominator is nonzero for the identity. `p_plug_x_strict_antitone` adds x>0,S>0,a1<a2 and both positive denominators. Signed/nonzero denominators alone would not establish the direction. |
| QUADRATIC / 2 theorems | A5; main fixed-cutoff equation; S2/S7 row 5 | `fixed_boundary_quadratic` requires n,1−p,N1−np nonzero. Reversible ratio cancellation gives Q=0 with coefficients n(x−1), −[x(N1+n)+N2−n], xN1. `quadratic_at_one_eq_pi` is the linear x=1 specialization with nonzero total. The paper's Np−N1=0 is the negative of Q=0 at one, with the same zero set. |
| ROOT-EXISTS / 6 theorems | A6; S2/S7 row 6 | Endpoint equalities Q(0)=xN1, Q(1)=−N2 and continuity imply an interior root by IVT when x,N1,N2>0. n>0 and S>0 are not needed for this polynomial existence result; positive cells require their separate theorem. |
| ROOT-UNIQUE / 2 theorems | A7; S2/S7 row 7 | `leading_coeff_pos` uses x>1,n>0. For distinct interior roots, subtraction/factorization gives Q(1)=n(x−1)(1−r)(1−s)>0, contradicting −N2<0. N1 positivity is retained though unused in the uniqueness proof. Actual statement uses open Ioo, not closed Icc. |
| ROOT-ORDER / 3 theorems | A8; S2/S7 row 7 | `distinct_roots_product` needs only two distinct roots; it does not divide by the leading coefficient. With x>1,n,N1,N2>0, positivity gives the other root>0, uniqueness excludes (0,1), Q(1)<0 excludes 1; hence it exceeds 1 and is larger. No conclusion about a numerically selected binary64 candidate follows. |
| CELLS / 5 theorems | A5/A9; S8 item 9/S7 row 8 | `OR_cast` is an exact field adapter. `fixed_boundary_quadratic_real` retains the three nonzero factors. `Q_eq_cell_form` has no hypotheses. At a root with x>0,S>0,p∈(0,1), both noncarrier cells are positive since their sum is S and their signed ratio equation excludes nonpositivity. Adding n>0 gives target OR recovery. |
| ANCHOR / 6 theorems | A4/A10; main anchor statement; S8 item 10/S7 row 9 | `p_plug_xR_cast` preserves rational field operations. Recovery uses root cell positivity; converse factors (nq−a)[x(1−q)+q]=0 and requires observed denominator nonzero. The converse does not require n>0 or S>0. Real difference identity plus recovery gives displacement; `anchor_iff` packages both directions. n>0 is retained though redundant in recovery. Real expected allocation nq is not claimed to be a realizable integer count. |
| ROOT-CERT / 3 theorems | A11.1–A11.4 | `QR_cast`, `rootBracketCheck_iff`, `rootBracketCheck_sound`: `decide` returns true iff the exact rational conjunction holds. Order/sign coercions feed IVT on [lo,hi], then open-unit uniqueness and target recovery. x>1,n,N1,N2,S>0 and 0<lo≤hi<1 are inherited from acceptance, not omitted assumptions. |
| ROOT-ERROR / 1 definition, 2 theorems | A11.5; F0 candidate lock; F1 mapping | `candidateErrorBound=max(abs(c−lo),abs(c−hi))` over rationals. Real endpoint lemma splits c≤q versus q≤c, covering c outside or inside the bracket. The principal theorem retains the accepted bracket's witness, equation, uniqueness and target OR, appending its error inequality. Rat.cast_sub/abs/max preserve the exact rational bound. c has no interval constraint. |
| PROBABILITY / 2 theorems | B1 | `binomialMass_nonneg` uses 0≤p≤1. `binomialMass_sum` is the full finite binomial expansion and holds for every real p. Polynomial 0^0=1 includes p=0,1 and n=0. Only nonnegative normalized weights are formalized, not the full measure interface in B1.3 or arbitrary event/calibration claims. |
| TAIL / 8 definitions, 15 theorems | B2.1–B2.6; F0 beta lock; F2 mapping | Six locked definitions really use the real interval integral of t^(α−1)(1−t)^(β−1), normalized by its integral at one; this is not a finite sum disguised as an integral. Two support definitions are the Bernstein tail polynomial and positive derivative scale. The derivative lemma, finite difference telescope, evaluation and endpoint lemmas map to B2.1–B2.3; HasDerivAt, integral and scale positivity map to B2.2–B2.4. FTC plus H(1)=1 gives positive normalization, upper identity; full Bernstein normalization gives lower complement. Posterior substitution α=a+1,β=n−a+1 under a≤n gives size n+1, upper indices a+1..n+1 and lower 0..a. Both sums are inclusive. |

## Domains, elaboration, vacuity and boundary reasoning

1. The endpoint lemma's c,lo,q,hi are implicit real arguments; hloq and hqhi
   supply interval membership. If lo>hi they cannot both hold, but no conclusion
   for such an interval is advertised. Accepted certificate fixtures exhibit a
   nonempty domain. Singleton brackets force an exact root; the candidate need
   not equal it. An unaccepted certificate supplies no theorem conclusion.
2. Rational and real operators resolve to their standard ordered field instances;
   casts are exact embeddings, not float conversions. Nonzero denominator
   hypotheses are necessary where cancellation is used. Statistical feasible
   counts are stronger than many algebraic signatures; no implicit `Nat` count
   restriction is added to rational/real statements.
3. α,β,a,n in B2 are naturals; exponent and support subtraction are truncated
   natural subtraction. hα,hβ≥1 and a≤n justify all identifications with the
   intended nonnegative indices. Positivity of the normalizer is proved, so
   totalized division does not make the main identity vacuous. The internal
   polynomial/FTC identity holds for all real endpoints, but the locked public
   p∈[0,1] assumptions remain verbatim; their local unused-variable suppression
   does not suppress typechecking or axiom auditing.
4. B2 at α=β=1 is I_p=p with size 1. At n=a=0, posterior shapes are (1,1)
   and size 1, whereas B1's sampling support at n=0 has one point. These are
   different constructions, not a contradiction. Endpoints yield 0/1 tails,
   and the complementary split has no shared threshold index. F5 reruns the
   F1/F2 fixtures and exact-rational controls, including wrong-size rejection.
5. Existence may use arbitrary n; uniqueness/order are asserted only at x>1,
   n>0 with positive margins. x=1 uses the linear corollary. No unproved
   extension to 0<x<1 is inferred. For S=0, N1=N2=100,n=200,x=2,p=1/2 gives
   Q=0 and both noncarrier cells zero; this explains the essential S>0 boundary.
   F5's finite fixtures are error-detection controls, not universal proofs.

## Theorem / implementation / scientific boundary

Inspected the frozen implementation map/hashed contract and actual shared
`fixed_boundary.py`, `beta_tails.py`, root certificate checker and historical
sweep branch. The current solver uses exact x==1.0, a stable paired-root
formula, scaled 64*eps discriminant repair and endpoint clipping; the historical
sweep uses `np.isclose`, direct roots and closed-unit filtering. Neither API's
broader nonnegative-input domain is wholly covered by the strict root theorem.
Finite certificate encoding/conformance tests do not prove Python, JSON, IEEE-754
execution or arbitrary numerical-library correctness.

SciPy supplies well-resolved beta tails; the fallback recognizes positive
integers within 1e-10 and uses inclusive binomial sums in log space. The identity
is exact for the recognized integers, not all nearby real parameters. In
production naming, `upper` means the complementary beta tail and therefore the
lower count tail; the formal `betaBinomialUpperTail` means the upper COUNT tail
representing I_p. Checked the direction explicitly rather than matching names.
Genuine zero tails, unresolved fallbacks, zero/zero scores, NaN and infinity
retain their implementation policies, not new formal guarantees.

Theorems validate conditional mathematics and exact certificate acceptance.
They do not establish exact test size, super-uniformity, confidence coverage,
integrated-score calibration, data provenance, clinical validity, simulation
results, whole-paper correctness or a released software artifact. Multiple
kernels do not supply multiple independent mathematical derivations. Lean is a
validation layer; the human appendix remains the derivation crosswalk.

## Findings and disposition

- No unresolved mathematical statement mismatch was found within the registered
  scope. The stronger physical manuscript assumptions imply the required local
  algebraic hypotheses; exact weaker subsidiary statements remain visible.
- Frozen appendix A11.5 and B2 call the added results human-only/not Lean proved;
  this is preserved historical status, superseded by F1/F2/F5/F6 evidence in the
  separate formal-assurance surface. Do not silently replace or regenerate the
  paper. P1 must present the current formal status in the separate report and
  P2 must review the resulting document package.
- `RootProperties.lean` has a narrative comment mentioning roots in [0,1]; the
  checked theorem, locked inventory and human argument use (0,1). Actual open
  hypotheses govern this assessment. No statement is changed or widened.
- Table S7 summarizes stronger composite assumptions; use exact per-declaration
  signatures (including n>0 for target recovery/packaged anchor) when reusing a
  result. Condensed table text is not the full formal contract.
- Historical F3 remains NOT_MET. A2's unsuccessful optional lean4lean fresh
  attempt is neither a passing checker nor an observed invalid proof. Nanoda's
  optional `Unable to print axioms` diagnostic remains visible alongside its
  37,202 declarations checked with no typechecker errors and the separate used
  axiom guard. These do not prevent required-core release assurance under A2.
- This review is not independent. A12 and author/peer approval remain NOT_RUN;
  critical-profile assurance is not claimed. P0–P4, historical Issue #2 findings
  and publication decisions are outside the F6 completion decision.
