---
title: "PS4-LR: structured mathematical appendix and implementation assurance"
author: "Chey Loveday"
date: "30 September 2026 — separate integration candidate"
lang: en-GB
---

# Scope and assurance boundary

This appendix supplies structured human proofs of the conditional mathematics
used by the PS4-LR endpoint analysis. Lean validates stated propositions; it is
not the source of the derivations. This separate artifact does not replace the
reviewed main paper or supplement. Its integration and author approval remain
pending. Empirical provenance, interpretation and release qualification are
separate from these mathematical results.

The proof presentation follows [Lamport's structured-proof approach](https://lamport.azurewebsites.net/pubs/proof.pdf).
Each numbered step states a fact and gives its justification. ASSUME lists the
hypotheses of that result; PROVE states its conclusion; QED identifies the
closing steps. Stable claim IDs link this text to `formal/claims.yaml` and the
exact Lean signatures. Rational identities are stated over the rationals;
ordered root arguments are over the reals. A rational-to-real cast preserves
field operations, but says nothing about binary64 rounding.

The separate implementation contract and synthetic tests record correspondence
with production source. They do not establish a global floating-point error
bound, calibration, exact coverage, or correctness of the empirical data.

# A0. Definitions and dependency ledger

Let $N_1,N_2$ be study-group totals, $N=N_1+N_2$, $n$ the carrier total,
and $a$ the carrier-case allocation. In a realized table, the cells are
$(a,n-a,N_1-a,N_2-n+a)$. A physically feasible allocation additionally requires
$\max(0,n-N_2)\le a\le\min(n,N_1)$. Algebraic identities below do not silently
assume that restriction or integer counts.

For a probability parameter $p$, define the expected cells

$$a_p=np,\quad b_p=n(1-p),\quad c_p=N_1-np,\quad d_p=N_2-n+np.$$

Define

$$\operatorname{OR}(a,b,c,d)=\frac{ad}{bc},\qquad
\pi=\frac{N_1}{N},\qquad P(a)=\frac{N_1-a}{N-n},$$

$$D(a)=x(N_1-a)+N_2-n+a,\qquad U_x(a)=\frac{x(N_1-a)}{D(a)},\qquad S=N_1+N_2-n.$$

Lean's fields have total division, including division by zero. The nonzero
hypotheses in each equivalence are therefore essential: they recover the
ordinary interpretation of a ratio and permit denominator cancellation.

Write

$$A=n(x-1),\quad B=x(N_1+n)+N_2-n,\quad C=xN_1,$$

$$Q(p)=Ap^2-Bp+C.$$

Dependencies: A1–A5 are field algebra; A6 uses continuity and the intermediate
value theorem; A7–A8 use endpoint signs and polynomial factorization; A9 uses
the cell identity; A10 uses A9 and field algebra; A11 combines A6, A7 and A9
with exact rational sign checks. B1 gives finite probability weights; B2 is a
human calculus proof of a tail identity, not a Lean theorem. C records the
implementation boundary. Exact subsidiary hypotheses are given with each
result, rather than inherited from a stronger headline statement.

# A1. Neutral expected-table recovery

**Claim `PS4LR-NULL-001`.** ASSUME $N,n,N_1,N_2,N-n\ne0$ over $\mathbb Q$.
PROVE $\operatorname{OR}(a_\pi,b_\pi,c_\pi,d_\pi)=1$.

**A1.1.** $a_\pi=nN_1/N$ and $b_\pi=nN_2/N$.
BY the definition of $\pi$ and $1-N_1/N=N_2/N$, using $N\ne0$.

**A1.2.** $c_\pi=N_1(N-n)/N$ and $d_\pi=N_2(N-n)/N$.
BY substitution and distributivity.

**A1.3.** $b_\pi c_\pi\ne0$ and
$a_\pi d_\pi=b_\pi c_\pi=nN_1N_2(N-n)/N^2$.
BY A1.1–A1.2 and the five nonzero hypotheses.

**A1.4. QED.** Divide the equality in A1.3 by its nonzero right side.
Lean: `expected_null_or_one`. The statement permits signed rationals; calling
these cells positive probabilities requires additional physical hypotheses.

# A2. Neutral displacement

**Claim `PS4LR-DISPLACEMENT-001`.** ASSUME $N\ne0$ and $N-n\ne0$ over
$\mathbb Q$. PROVE

$$P(a)-\pi=-\frac{a-n\pi}{N-n}.$$

**A2.1.** Combining fractions gives
$P(a)-\pi=[N(N_1-a)-N_1(N-n)]/[N(N-n)]$.
BY the two nonzero denominators.

**A2.2.** The numerator is $nN_1-Na=-N(a-nN_1/N)$.
BY expansion, and $N\ne0$ for the second expression.

**A2.3. QED.** Cancel $N$ and substitute $\pi=N_1/N$.
Lean: `plug_minus_pi_identity`. Thus, when $N-n>0$, displacement reverses the
sign of $a-n\pi$. This sign conclusion adds a positivity hypothesis; the
identity itself does not require one.

# A3. Mixed-table cancellation

**Claim `PS4LR-MIXED-001`.** ASSUME $n,c,d,xc+d\ne0$ over $\mathbb Q$.
Set $a=nxc/(xc+d)$ and $b=nd/(xc+d)$. PROVE
$\operatorname{OR}(a,b,c,d)=x$.

**A3.1.** $bc=ndc/(xc+d)\ne0$.
BY the four nonzero assumptions.

**A3.2.** $ad=nxcd/(xc+d)=xbc$.
BY multiplication and A3.1's expression.

**A3.3. QED.** Divide A3.2 by $bc$.
Lean: `mixed_table_or_eq_x`. This is cancellation in a deliberately constructed
mixed table. It is not a theorem of score validity or coverage.

# A4. Implemented cutoff differences and monotonicity

**Claim `PS4LR-MONOTONICITY-001`.** First ASSUME only
$D(a_1),D(a_2)\ne0$ over $\mathbb Q$. PROVE

$$U_x(a_2)-U_x(a_1)=\frac{xS(a_1-a_2)}{D(a_2)D(a_1)}.$$

**A4.1.** The combined numerator is
$x[(N_1-a_2)D(a_1)-(N_1-a_1)D(a_2)]$.
BY combining fractions under the two nonzero hypotheses.

**A4.2.** Substitute $D(a)=xN_1+N_2-n+(1-x)a$. The bracket in A4.1 becomes
$[xN_1+N_2-n+(1-x)N_1](a_1-a_2)=S(a_1-a_2)$.
BY expansion; the terms in $a_1a_2$ cancel.

**A4.3. QED (identity).** A4.1–A4.2 establish the stated difference.
Lean: `p_plug_x_difference_identity`. The same derivation over $\mathbb R$
proves `p_plug_xR_difference_identity`; no order assumptions are needed.

**A4.4.** Now ASSUME $x>0$, $S>0$, $a_1<a_2$, and
$D(a_1),D(a_2)>0$. The numerator in A4.3 is strictly negative and its
denominator strictly positive. Hence $U_x(a_2)<U_x(a_1)$.
BY the signs of the four factors. QED (monotonicity).
Lean: `p_plug_x_strict_antitone`. Nonzero denominators alone do not establish
this direction of monotonicity.

# A5. Fixed expected-table equation

**Claim `PS4LR-QUADRATIC-001`.** ASSUME $n\ne0$, $1-p\ne0$ and
$N_1-np\ne0$ over $\mathbb Q$. PROVE
$\operatorname{OR}(a_p,b_p,c_p,d_p)=x$ if and only if $Q(p)=0$.

**A5.1.** $b_pc_p=n(1-p)(N_1-np)\ne0$.
BY the three assumptions. Thus ratio equality is equivalent to
$np(N_2-n+np)=xn(1-p)(N_1-np)$.

**A5.2.** Since $n\ne0$, cancellation in A5.1 gives

$$x(N_1-np)(1-p)-p(N_2-n+np)=0.$$

**A5.3.** Expansion gives $Q(p)$ by distributivity. Its coefficients are

$$n(x-1),\quad -[x(N_1+n)+N_2-n],\quad xN_1.$$

Every preceding step is reversible.

**A5.4. QED.** A5.1–A5.3 prove both directions.
Lean: `fixed_boundary_quadratic`. Identical real-field cancellation proves
`fixed_boundary_quadratic_real` under the same three hypotheses. Rational
casting commutes with each addition, multiplication and division, proving
`OR_cast`; this adapter adds no statistical result.

**A5.5.** At $x=1$, $Q(p)=N_1-(N_1+N_2)p$.
If $N_1+N_2\ne0$, this vanishes if and only if $p=N_1/(N_1+N_2)$.
BY collecting terms, then dividing by the nonzero total. QED (null corollary).
Lean: `quadratic_at_one_eq_pi`. No quadratic root formula is needed at $x=1$.

# A6. Existence in the open unit interval

**Claim `PS4LR-ROOT-EXISTS-001`.** Work over $\mathbb R$.

**A6.1.** For arbitrary $n,x,N_1,N_2$, $Q(0)=xN_1$ and $Q(1)=-N_2$.
BY substitution and cancellation. Lean: `Q_at_zero`, `Q_at_one`.

**A6.2.** $Q$ is continuous on $\mathbb R$.
BY continuity of constants, the identity function, products, sums and squares.
Lean: `Q_continuous`.

**A6.3.** ASSUME $x>0$, $N_1>0$, $N_2>0$. Then $Q(0)>0$ and $Q(1)<0$.
BY A6.1. Lean: `Q_zero_pos`, `Q_one_neg`.

**A6.4.** The intermediate value theorem on $[0,1]$ supplies $q$ in that
closed interval with $Q(q)=0$. Neither endpoint can equal $q$, by A6.3.
Therefore $0<q<1$. QED.
Lean: `root_exists_in_unit_interval`. Existence does not require $n>0$ or
$S>0$; those are separate assumptions in later conclusions.

# A7. Uniqueness

**Claim `PS4LR-ROOT-UNIQUE-001`.** ASSUME $x>1$, $n>0$, $N_1,N_2>0$.
PROVE any two roots $r,s\in(0,1)$ of $Q$ are equal.

**A7.1.** $A=n(x-1)>0$.
BY the first two hypotheses. Lean: `leading_coeff_pos`.

**A7.2.** Suppose instead $r\ne s$. Subtracting $Q(r)=Q(s)=0$ gives
$(r-s)[A(r+s)-B]=0$. Since $r-s\ne0$, $B=A(r+s)$.
Substitution in $Q(r)=0$ gives $C=Ars$.
BY factorization and cancellation of $r-s$.

**A7.3.** Therefore $Q(t)=A(t-r)(t-s)$ for every real $t$.
BY A7.2 and expansion.

**A7.4.** At $t=1$, A7.3 is strictly positive because $A>0$, $r<1$, $s<1$.
But A6.1 and $N_2>0$ make $Q(1)<0$. Contradiction. QED.
Lean: `root_unique_in_unit_interval`. This proof does not authorize the same
claim for all $0<x<1$ or a study group with zero total.

# A8. Distinct-root product and ordering

**Claim `PS4LR-ROOT-ORDER-001`.** First ASSUME only $Q(r)=Q(s)=0$ and
$r\ne s$, with arbitrary real parameters.

**A8.1.** A7.2's subtraction is valid even when $A=0$; it gives $B=A(r+s)$
and $C=Ars$. Therefore $n(x-1)rs=xN_1$. QED (product).
Lean: `distinct_roots_product`. Neither positivity nor division by $A$ is
used in this subsidiary result.

**A8.2.** Now ASSUME $x>1$, $n>0$, $N_1,N_2>0$, $r\in(0,1)$,
$Q(r)=Q(s)=0$, $r\ne s$. Then $A>0$, $C>0$, and $r>0$.
A8.1 implies $s=C/(Ar)>0$.
BY A7.1 and division by $Ar>0$.

**A8.3.** If $s<1$, A7 contradicts distinctness. If $s=1$, A6.1 contradicts
$Q(s)=0$. Thus $s>1$.
BY A8.2 and trichotomy. QED (second-root exclusion).
Lean: `root_other_gt_one`.

**A8.4.** Since $r<1<s$, $r<s$. QED (smaller-root corollary).
Lean: `root_in_unit_is_smaller`. These are exact root statements; selecting a
computed approximate root requires additional implementation evidence.

# A9. Positive noncarrier cells and target recovery

**Claim `PS4LR-CELLS-001`.** Work over $\mathbb R$.

**A9.1.** For all parameters and all $p$,
$Q(p)=xc_p(1-p)-pd_p$.
BY the expansion in A5.3, with no hypotheses. Lean: `Q_eq_cell_form`.

**A9.2.** ASSUME $x>0$, $S>0$, $p\in(0,1)$ and $Q(p)=0$.
Then $xc_p(1-p)=pd_p$ and $c_p+d_p=S>0$.
BY A9.1 and the definitions of the cells.

**A9.3.** If $c_p\le0$, the left side of A9.2 is nonpositive, so $d_p\le0$
because $p>0$. This contradicts $c_p+d_p>0$. Hence $c_p>0$.
Then the left side is strictly positive, so $d_p>0$ too.
BY A9.2 and $x>0$, $1-p>0$. QED (cell positivity).
Lean: `root_cells_pos`. This result does not require $n>0$.

**A9.4.** If also $n>0$, then $a_p,b_p,c_p,d_p>0$.
The denominator $b_pc_p$ is nonzero and A5 applies. Thus the expected-table
odds ratio is exactly $x$. QED (ratio recovery).
Lean: `root_expected_table_or`.

**A9.5. Boundary control.** The assumption $S>0$ cannot be discarded:
$N_1=N_2=100$, $n=200$, $x=2$, $p=1/2$ gives $Q(p)=0$ but $c_p=d_p=0$.
This is a degenerate expected table, not a positive-cell recovery.

# A10. Anchor recovery, converse and displacement

**Claim `PS4LR-ANCHOR-001`.** Let $q\in(0,1)$ and $Q(q)=0$.

**A10.1.** For all real $a$, define $H=x(1-q)+q$. Then

$$x(N_1-a)-qD(a)=(nq-a)H.$$

BY expanding the left side, subtracting the zero cell expression
$x(N_1-nq)(1-q)-q(N_2-n+nq)=Q(q)$, and collecting the remaining terms.
If $x>0$, then $H>0$ because $1-q>0$ and $q>0$.

**A10.2.** ASSUME $x>0$, $n>0$, $S>0$.
A9 gives $c_q,d_q>0$, hence $D(nq)=xc_q+d_q>0$.
Put $a=nq$ in A10.1. It gives $x(N_1-nq)=qD(nq)$, and division gives
$U_x(nq)=q$. QED (anchor recovery).
Lean: `anchor_recovery`.

**A10.3.** For the converse, ASSUME only $x>0$, $q\in(0,1)$,
$Q(q)=0$, $D(a)\ne0$, and $U_x(a)=q$.
Multiplication by $D(a)$ gives zero on the left of A10.1.
Since $H>0$, A10.1 forces $a=nq$. QED (anchor uniqueness).
Lean: `anchor_uniqueness`. This converse does not require $n>0$ or $S>0$;
using the stronger recovery assumptions here would conceal its actual scope.

**A10.4.** Under A10.2's assumptions and $D(a)\ne0$, use the real version
of A4 with allocations $nq$ and $a$, and replace $U_x(nq)$ by $q$:

$$U_x(a)-q=\frac{xS(nq-a)}{D(a)D(nq)}.$$

BY A4.3 and A10.2. QED (displacement).
Lean: `displacement_from_anchor`. If $D(a)>0$, its sign is the sign of $nq-a$.
The identity itself needs only the specified nonzero $D(a)$.

**A10.5.** Combining A10.2–A10.3 proves $U_x(a)=q$ if and only if $a=nq$
under the recovery hypotheses and $D(a)\ne0$. QED.
Lean: `anchor_iff`. Rational-to-real casting preserves the formula for $U_x$,
proving `p_plug_xR_cast`; this has no binary64 consequence.

# A11. Sound exact root brackets

**Claim `PS4LR-ROOT-CERT-001`.** A certificate supplies six rationals
$(n,x,N_1,N_2,l,h)$. Its predicate is

$$x>1,\ n>0,\ N_1>0,\ N_2>0,\ S>0,\quad
0<l\le h<1,\quad Q_{\mathbb Q}(l)\ge0,\ Q_{\mathbb Q}(h)\le0.$$

The canonical JSON encoding and resource bounds are an implementation contract,
not hypotheses of the mathematical predicate.

**A11.1.** Rational evaluation of this polynomial followed by embedding in
$\mathbb R$ equals real evaluation of the embedded arguments.
BY preservation of addition, multiplication, subtraction and powers.
Lean: `QR_cast`.

**A11.2.** Lean's decidable boolean checker returns true exactly when the
conjunction above holds. BY the definition of `decide` on this decidable
rational proposition. Lean: `rootBracketCheck_iff`.

**A11.3.** On acceptance, A11.1 transports the signs and order to the reals.
Continuity and the intermediate value theorem on $[l,h]$ give a root $q$
in that interval. If $l=h$, the two signs force $Q(l)=0$ and the conclusion
still holds. Since $0<l\le q\le h<1$, $q\in(0,1)$.
BY A6.2, A11.1 and the accepted conjunction.

**A11.4.** Every other root in $(0,1)$ equals $q$ by A7.
Its expected table has odds ratio $x$ by A9.4. QED (checker soundness).
Lean: `rootBracketCheck_sound`.

**A11.5.** For any finite computed candidate $c$, interpret its binary64 value
as its exact rational representation. Since $q\in[l,h]$,
$|c-q|\le\max(|c-l|,|c-h|)$.
BY the order of $l,q,h$ (split into $c\le l$, $l<c<h$, and $h\le c$).
This elementary enclosure justifies a per-certificate error bound after an
accepted bracket. It is a human result, not an additional Lean declaration.
The Python checker and bounded bisection producer are separately conformance
tested against finite Lean fixtures. That is not a proof of all Python or JSON
execution. The producer alone grants no assurance; a rejected bracket grants
none. This route covers $x>1$ and the strict domain above, not the whole solver API.

# B1. A concrete finite probability model

**Claim `PS4LR-PROBABILITY-001`.** Let $n\in\mathbb N$, $p\in[0,1]$,
and $\Omega=\{0,\ldots,n\}$. Set

$$w_p(k)=\binom nk p^k(1-p)^{n-k},\qquad
\mathbb P_p(E)=\sum_{k\in E}w_p(k),\quad E\subseteq\Omega.$$

At endpoints, integer exponent zero has value one, including $0^0$ in this
polynomial convention. Thus $p=0$ and $p=1$ give unit mass at $0$ and $n$;
when $n=0$, both describe the same single support point.

**B1.1.** Each weight is nonnegative because the binomial coefficient and
both powers have nonnegative factors. Lean: `binomialMass_nonneg`.

**B1.2.** The binomial theorem gives
$\sum_{k=0}^n w_p(k)=(p+(1-p))^n=1$.
Lean: `binomialMass_sum`. The polynomial identity holds for every real $p$;
its interpretation as a probability distribution requires B1.1's interval.

**B1.3.** Therefore $\mathbb P_p(\Omega)=1$ and
$0\le\mathbb P_p(E)\le1$. For disjoint subsets $E,F$,
$\mathbb P_p(E\cup F)=\mathbb P_p(E)+\mathbb P_p(F)$, by splitting the finite
sum. This defines a probability measure on the finite support. QED.
The measure construction in B1.3 is written here; the two named Lean theorems
certify nonnegative weights and normalization, not every measure interface.

**B1.4. Event conventions.** For an inclusive lower count tail, use
$E=\{k:k\le t\}$. Its complement is $\{k:k\ge t+1\}$, not
$\{k:k\ge t\}$. A score threshold event must declare its own strict or
inclusive comparison and treatment of nonfinite scores. Enumerating a chosen
event under this model does not establish that an observation-dependent score
is calibrated, or that this model represents the empirical acquisition process.

# B2. Integer beta tails and finite sums

**Human result `PS4LR-TAIL-001`; not Lean proved.** ASSUME positive integers
$\alpha,\beta$, let $M=\alpha+\beta-1$, and let $p\in[0,1]$.
Define the normalized incomplete-beta function

$$I_p(\alpha,\beta)=\frac{\int_0^p t^{\alpha-1}(1-t)^{\beta-1}\,dt}
{\int_0^1 t^{\alpha-1}(1-t)^{\beta-1}\,dt}.$$

PROVE

$$I_p(\alpha,\beta)=\sum_{k=\alpha}^M\binom Mk p^k(1-p)^{M-k},$$

$$1-I_p(\alpha,\beta)=\sum_{k=0}^{\alpha-1}\binom Mk p^k(1-p)^{M-k}.$$

This identity is also recorded in [DLMF equation 8.17.5](https://dlmf.nist.gov/8.17.E5).
The following derivation states the index conventions explicitly.

**B2.1.** Let $H(p)$ be the first finite sum. Differentiate its polynomial
terms for $0<p<1$. Use
$k\binom Mk=M\binom{M-1}{k-1}$ and
$(M-k)\binom Mk=M\binom{M-1}{k}$.
BY the factorial formula and the product rule. The zero coefficient at $k=M$
is omitted before differentiation, avoiding a fictitious negative exponent.

**B2.2.** The two derivative sums cancel term by term after shifting the
first index from $k$ to $k-1$. Their only surviving term is

$$H'(p)=M\binom{M-1}{\alpha-1}p^{\alpha-1}(1-p)^{M-\alpha}
=Kp^{\alpha-1}(1-p)^{\beta-1},$$

where $K=M!/[(\alpha-1)!(\beta-1)!]>0$.
BY B2.1 and $M-\alpha=\beta-1$.

**B2.3.** $H(0)=0$ since $\alpha\ge1$, and $H(1)=1$ since only $k=M$
can survive. The integrand is a continuous nonnegative polynomial, strictly
positive on $(0,1)$, so its integral over $[0,1]$ is positive.
BY the endpoint polynomial convention and $\alpha,\beta\ge1$.

**B2.4.** Integrate B2.2 from $0$ to $p$. The fundamental theorem of calculus
and B2.3 give $H(p)=K\int_0^p t^{\alpha-1}(1-t)^{\beta-1}dt$.
Taking $p=1$ shows the normalizing integral is $1/K$. Therefore
$H(p)=I_p(\alpha,\beta)$, including endpoints by continuity.

**B2.5.** B1.2 applied to $M$ makes the complete finite sum one.
Subtract the upper-index sum from one to obtain the sum with $k\le\alpha-1$.
QED (both tail identities).

**B2.6. Scoring instantiation.** With $\alpha=a+1$ and $\beta=n-a+1$
for integer $0\le a\le n$, the binomial size in this identity is $M=n+1$.
Thus the lower beta tail uses $k\ge a+1$ and the upper complementary tail uses
$k\le a$. This identity concerns the normalized integral representation;
the carrier sampling model in B1 may instead have size $n$. Confusing these
sizes creates an off-by-one error. Neither representation yields a coverage
theorem for the integrated score by itself.

# C. Implementation assurance and remaining boundaries

The source contract in `formal/implementation_contract.json` records file hashes,
function identities, supported domains and exact synthetic tests. The fixtures
contain no record-level inputs. Frozen sweep source is preserved. The current
shared solver is tested separately from that historical producer.

**C1. Root solver.** `scripts/pipeline/fixed_boundary.py` uses exact binary64
`x == 1.0` for the neutral branch. Inputs adjacent to one take the quadratic
branch. That branch evaluates coefficients of A0 with a stable paired-root
formula. It repairs a negative discriminant only within $64\epsilon$ of its
specified scale, admits endpoint excursions within $64\epsilon$, and clips
those admitted excursions to $[0,1]$. Invalid vector elements become NaN;
the scalar wrapper raises. Nonnegative study totals and carrier count are a
broader API domain than the strict positive domain of A7–A11. The certificates
provide exact, per-case enclosures on their own declared domain. No global
IEEE-754 proof or uniform error bound is claimed.

**C2. Historical distinction.** The retained sweep uses NumPy's approximate
`isclose` branch at one and a direct quadratic formula. It must not be described
as the current stable solver. The exact-atlas wrapper delegates to the current
shared solver; the word “exact” in a filename does not turn binary64 into exact
rational arithmetic.

**C3. Tail recovery.** Well-resolved tails use SciPy. Near underflow, the
implementation uses the integer binomial representation in log space. Its
integer-parameter recognizer accepts rounding within $10^{-10}$, so the
mathematical identity is exact for the resulting integer parameters, not for
arbitrary real inputs within that tolerance. Unsupported fallback parameters
are unresolved. Genuine zero tails remain negative infinity; a zero/zero ratio
is NaN with a diagnostic flag. Exponentiation may legitimately overflow to
positive infinity. These conventions are tested, not formally proved.

**C4. Finite probabilities.** The atlas computes logarithms with `gammaln`,
exponentiates and normalizes floating weights. B1 proves the exact mathematical
model; finite comparisons corroborate the implementation at declared
parameters. They do not establish exact floating equality, calibrated evidence,
or validity of all empirical inputs. Threshold ties and event masks remain
producer-specific contracts and require separate review for a new claim.

**C5. Review and integration.** The numbered proofs were re-derived and checked
against exact Lean signatures and synthetic boundary cases by the repository
agent. This is not independent author or peer review. All named Lean
propositions undergo a focused compilation and axiom audit with the pinned
dependency cache. A clean dependency rebuild and clean release-root verification
remain separate. The final main and supplementary documents and their branch
heads are held fixed. Integrating this appendix later requires a new document
candidate and review of its exact rendered pages.
