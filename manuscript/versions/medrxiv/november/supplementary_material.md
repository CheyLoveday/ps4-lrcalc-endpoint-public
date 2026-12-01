# Supplementary Material

**Associated manuscript:** *Observed-count-dependent cutoffs in PS4-LRCalc can misassign ACMG/AMP PS4 evidence strength*

**Author:** Dr Chey Loveday ([ORCID 0000-0002-2291-372X](https://orcid.org/0000-0002-2291-372X))

**Affiliation:** Overdog.AI LTD

## Overview

This supplement provides the derivations, exhaustive tabulations, diagnostics, and validation scope supporting the main manuscript. It concerns the observed-noncarrier endpoint formulation described in Rowlands et al. (2024), not the public updated-thresholds implementation documented by Allen et al. (2026) [@Rowlands2024; @Allen2026]. The main text carries the clinical question, algebraic result, fixed-cutoff repair, and compact criterion-level PS4 evidence findings. Supplementary Methods S1-S3 define and derive the compared scores, S4 gives the exact finite-sum atlas, S5-S7 document the empirical and numerical analyses, S8 defines formal scope, and S9 records the clinical grid selection. The supplement documents how each claim was obtained, which rows or cells it covers, and which conclusions remain outside its evidential scope.

## Supplementary Methods S1. Complete notation and integrated-likelihood score

For each analysed comparison, the observed \(2\times2\) table is

| Group | Carrier | Non-carrier |
| --- | ---: | ---: |
| Case | \(a\) | \(c\) |
| Control | \(b\) | \(d\) |

with

\[
c=N_1-a,\qquad
d=N_2-b,\qquad
n=a+b,\qquad
N=N_1+N_2.
\]

Conditional on the total number of carriers \(n\), the carrier-case count follows

\[
A\mid n,p\sim\operatorname{Binomial}(n,p),
\]

where \(p=P(\mathrm{case}\mid\mathrm{carrier})\) within the analysed study. For fixed observed \(a\) and \(n\), the likelihood kernel is

\[
L(p\mid a,n)\propto p^a(1-p)^{n-a}.
\]

The integrated score compared in the manuscript [@Rowlands2024] is

\[
S(a;n,p_x,p_0)
=
\frac{
\int_{p_x}^{1}p^a(1-p)^{n-a}\,dp
}{
\int_{0}^{p_0}p^a(1-p)^{n-a}\,dp
}.
\]

Here \(p_x\) is the lower cutoff of the pathogenic-enrichment region \(OR\ge x\), and \(p_0\) is the upper cutoff of the lower-OR comparator \(OR\le1\). The denominator region includes both the neutral boundary and opposite-direction association. The comparison holds the likelihood, observed counts, target OR, and evidence-point mapping fixed and changes only the cutoff construction.

## Supplementary Methods S2. Fixed-cutoff derivation

<!-- BEGIN PRESENTATION S2:neutral-name -->
**Neutral expected-table identity** (`LEAN_CHECKED`; `PS4LR-NULL-001`).
**ASSUME** the total, carrier count, both study-group totals and noncarrier
total are nonzero for the rational identity; the statistical table domain
below is stronger. **PROVE** that the neutral expected table recovers the
neutral odds ratio.

1. Substitute the neutral expected cells.

<!-- END PRESENTATION S2:neutral-name -->
At the neutral boundary, the carrier-case probability in a fully expected table is

\[
\pi=\frac{N_1}{N_1+N_2}.
\]

The corresponding expected cells are

\[
a_0=n\pi,\quad
b_0=n(1-\pi),\quad
c_0=N_1-n\pi,\quad
d_0=N_2-n(1-\pi).
\]

Substitution into \(OR=a_0d_0/(b_0c_0)\) gives \(OR=1\). The fixed lower-OR cutoff is therefore \(p_0^\ast=\pi\).

<!-- BEGIN PRESENTATION S2:quadratic-name -->
**QED** for the neutral identity (`expected_null_or_one` in
[NullBoundary.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/NullBoundary.lean)).

**Fixed-cutoff quadratic equivalence** (`LEAN_CHECKED`;
`PS4LR-QUADRATIC-001`). **ASSUME** the expected-table denominator factors
are nonzero. This algebraic equivalence needs no ordering conclusion.
**PROVE** the displayed equivalence by clearing that denominator; the following
paragraph retains the stronger valid-table domain used for score comparison.

2. Construct the expected table and clear its denominator.

<!-- END PRESENTATION S2:quadratic-name -->
For the score comparison, assume a valid nondegenerate table: \(N_1,N_2>0\), \(0<n<N=N_1+N_2\), \(0\leq a\leq N_1\), and \(0\leq b\leq N_2\). For target odds ratio \(x>1\), the fully expected table at carrier-case probability \(p\) is

\[
a^\ast=np,\quad
b^\ast=n(1-p),\quad
c^\ast=N_1-np,\quad
d^\ast=N_2-n+np.
\]

Imposing \(a^\ast d^\ast/(b^\ast c^\ast)=x\) gives

\[
\frac{np(N_2-n+np)}
{n(1-p)(N_1-np)}
=x
\]

and hence

\[
n(x-1)p^2-
[x(N_1+n)+N_2-n]p+
xN_1=0.
\]

<!-- BEGIN PRESENTATION S2:root-name -->
**QED** for the equivalence (`fixed_boundary_quadratic` in
[FixedBoundary.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/FixedBoundary.lean)).

**Admissible-root result** (`LEAN_CHECKED`). **ASSUME** the separate domains
stated in the next paragraph: positive study totals and positive target for
polynomial existence; the stated stronger conditions for uniqueness and
second-root ordering. **PROVE** the respective root conclusions.

3. Separate the neutral linear specialisation from polynomial existence,
uniqueness and ordering.

<!-- END PRESENTATION S2:root-name -->
At \(x=1\), the equation reduces to \(Np-N_1=0\), so \(p=\pi\). For the quadratic itself, positive study totals and \(x>0\) give a root strictly inside \((0,1)\). Under the stated valid-table conditions and \(x>1\), that root is unique in \((0,1)\). A distinct second real root is greater than 1, making the interior root the smaller root and the only admissible probability cutoff.

<!-- BEGIN PRESENTATION S2:root-qed -->
**QED.** The neutral specialisation is `quadratic_at_one_eq_pi`;
`root_exists_in_unit_interval`, `root_unique_in_unit_interval` and
`root_other_gt_one` are in
[RootProperties.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean)
(`PS4LR-ROOT-EXISTS-001`, `PS4LR-ROOT-UNIQUE-001`, `PS4LR-ROOT-ORDER-001`).
Polynomial existence does not itself require a positive carrier count or a
positive noncarrier total. Positive cells and target recovery have their own
conditions, retained in S8. These are exact algebraic results, not a guarantee
for floating-point root selection or an independent target-selection rule.

<!-- END PRESENTATION S2:root-qed -->
The fixed-cutoff property is conditional. For fixed \((N_1,N_2,n,x)\), the cutoff contains neither \(a\) nor \(b\), although the scored allocation varies in the carrier-conditional likelihood. If \(x\) is estimated from the same row, target selection remains data-derived even though the cutoff equation no longer contains the scored allocation once \(x\) is held fixed. An observation-dependent region therefore requires a separately specified selection and calibration rule; this analysis does not reinterpret the published integrated score as a simple-hypothesis likelihood ratio or as a Bayes factor with normalized regional priors.

## Supplementary Methods S3. Mixed-table validation argument

<!-- BEGIN PRESENTATION S3:mixed-name -->
**Mixed-table cancellation identity** (`LEAN_CHECKED`; `PS4LR-MIXED-001`).
**ASSUME** the local positive domain in the next paragraph; the rational
theorem itself needs only the stated cancellation factors to be nonzero.
**PROVE** recovery of the target inside the mixed construction.

1. Construct the carrier cells from the implemented cutoff and retain the
observed noncarrier cells.

<!-- END PRESENTATION S3:mixed-name -->
For the cancellation below, assume \(n>0\), \(c>0\), \(d>0\), and \(x>0\). These local conditions ensure that the implemented cutoff lies in \((0,1)\) and the mixed-table odds-ratio denominator is nonzero. The Rowlands et al. (2024) validation check constructs expected carrier cells from the implemented target cutoff while retaining the observed non-carrier cells:

\[
a_{\mathrm{mix}}=np_{\mathrm{impl}}(x),\qquad
b_{\mathrm{mix}}=n[1-p_{\mathrm{impl}}(x)],\qquad
c_{\mathrm{mix}}=c,\qquad
d_{\mathrm{mix}}=d.
\]

<!-- BEGIN PRESENTATION S3:mixed-substitute -->
2. Substitute the same cutoff in the mixed odds ratio and cancel the
nonzero factors.

<!-- END PRESENTATION S3:mixed-substitute -->
Because

\[
p_{\mathrm{impl}}(x)=\frac{xc}{xc+d},
\]

the mixed-table odds ratio simplifies to

\[
\frac{a_{\mathrm{mix}}d}
{b_{\mathrm{mix}}c}
=x.
\]

<!-- BEGIN PRESENTATION S3:mixed-qed -->
**QED** (`mixed_table_or_eq_x` in
[MixedValidation.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/MixedValidation.lean)).
This establishes algebraic recovery within the mixed construction only. It
does not establish independent cutoff specification, calibration or coverage.

<!-- END PRESENTATION S3:mixed-qed -->
The recovery follows by algebraic cancellation because the same observed \(c,d\) values define the cutoff and appear in the validation table. It confirms internal consistency of that mixed construction but cannot establish that the cutoff represents a parameter region fixed independently of the observed table. Supplementary Figure S1 contrasts the fully expected table with the mixed construction in its neutral-anchored form.

## Supplementary Methods S4. Exact finite-sum atlas and parity analysis

The manuscript atlas evaluates five cohort geometries:

| Geometry ID | Cases \(N_1\) | Controls \(N_2\) |
| --- | ---: | ---: |
| `balanced_10k` | 5,000 | 5,000 |
| `imbalance_1_4_10k` | 2,000 | 8,000 |
| `imbalance_1_9_10k` | 1,000 | 9,000 |
| `imbalance_1_19_20k` | 1,000 | 19,000 |
| `imbalance_1_49_50k` | 1,000 | 49,000 |

The carrier totals are \(n\in\{5,7,10,15,22,33,50,75,110,160,240,360,540,800,1000\}\), and the target odds ratios are \(x\in\{1.01,1.025,1.05,1.075,1.1,1.2,1.5,2,3,4.3,8,18.7,50,350\}\). The Cartesian product contains 15 carrier totals, 14 target odds ratios, two data-generating regimes, and five cohort geometries, for 2,100 cells. The regimes are the neutral cutoff \(p=\pi\) and the fixed target cutoff \(p=p_{\mathrm{fixed}}(x)\).

For each cell, the analysis enumerates \(a=0,\ldots,n\), computes the exact binomial mass under the stated regime, evaluates both scores, maps each score to a Tavtigian tier, and sums mass for:

\[
\Pr(T_{\mathrm{impl}}\ne T_{\mathrm{fixed}}),
\quad
\Pr(T_{\mathrm{impl}}>T_{\mathrm{fixed}}),
\quad
\Pr(T_{\mathrm{impl}}<T_{\mathrm{fixed}}).
\]

The primary result uses the signed tier contract. The positive-evidence-only
sensitivity sums a discordance only where at least one of
\(T_{\mathrm{impl}}\) and \(T_{\mathrm{fixed}}\) is positive. It therefore
does not treat a change wholly among negative tiers as pathogenic evidence.
In the corrected 2,100-cell atlas, signed discordance is at least 5% in 247
cells and at least 10% in 116; the positive-evidence-only sensitivity has
nonzero discordance in 700 cells.

Computational cutpoints are exact powers of the evidence-point base:

\[
2.08^1,\quad
2.08^2,\quad
2.08^4,\quad
2.08^8.
\]

Their decimal forms are \(2.08\), \(4.3264\), \(18.71773696\), and approximately \(350.3536769037501\). They are displayed as \(2.08,4.3,18.7,350\). Supplementary Tables S1-S3 are generated directly from the exact atlas.

Both scores are mapped under the Tavtigian evidence framework [@Tavtigian2018] and the signed tier contract
`signed_tavtigian_ep_base_2p08_v1`. The ranks are \(-4,-3,\ldots,3,4\),
with inclusive boundaries at evidence points
\(-8,-4,-2,-1,1,2,4,8\). Equivalently, the LR boundaries are
\(2.08^{-8}\), \(2.08^{-4}\), \(2.08^{-2}\), \(2.08^{-1}\),
\(2.08^1\), \(2.08^2\), \(2.08^4\), and \(2.08^8\).
\(LR=1\) maps to rank zero; it is neutral evidence, not benign evidence.

A frozen Monte Carlo sweep and a sampled parity run remain available as implementation checks. Their selected-cell pointwise Wilson intervals summarize Monte Carlo uncertainty only. They do not replace the exact finite-sum probabilities, and historical rounded-threshold maxima are excluded from the manuscript result spine. Supplementary Figures S2-S4 are regenerated from the exact-power atlas.

## Supplementary Methods S5. Empirical full-panel sensitivity analysis

### Source and scope

The empirical source is the frozen AstraZeneca Centre for Genomics Research PheWAS portal dataset `6319c068-fd59-46d8-85ee-82d82482eb14`, labelled UK Biobank WGS 500k binary traits [@Wang2021; @UKBWGSConsortium2025; @AstraZenecaPheWAS2026]. AstraZeneca UK Ltd is acknowledged as producer of the AZ PheWAS results. The summary statistics are governed by the AZ PheWAS Data License Agreement version 1.2, including Research Use Only restrictions and CC BY 4.0 terms for non-restricted uses. Per-gene source files and SHA-256 checksums are recorded in the repository freeze. The analysed panel contains 28 GLR-compatible genes and 49 gene-disease dyads after exclusion of GLA, NF1, JUP and PKD1, which did not satisfy the scoring-interface requirements.

The manuscript uses the `full_panel_stage8` run. Results are reported separately for variant and class-burden analysis levels. The counting unit for Tables 2 and S4 is a unique clinical comparison in the native source table, after phenotype, observed-row, row-quality, and target-validity gates.

The primary duplicate-resolution rule applies the dyad, observed-row, and
meaningful-LR quality gates first; selects the highest-priority eligible
ascertainment source for each clinical comparison; and then applies the
target-validity gate for the selected rule. The retained sensitivity audit
also evaluates static pre-gate selection and selection after the
target-validity gate. Across those alternatives, the largest changes occur for rules whose
target-validity gate removes a higher-priority source row. Supplementary Table
S4 therefore reports the prespecified post-quality result, while the repository
retains all three deduplication summaries.

### Eligibility gates and observed-row bounds

For each observed table, separate two-sided 95% marginal Clopper–Pearson intervals (\(\alpha=0.05\) for each) are constructed for the case-carrier proportion \(a/N_1\) and control-carrier proportion \(b/N_2\). Write their endpoints as \((r_{1,L},r_{1,U})\) and \((r_{2,L},r_{2,U})\), respectively, and let \(\operatorname{odds}(r)=r/(1-r)\). The endpoint-combined lower and upper bounds are

\[
L_{\mathrm{CP}}
=\frac{\operatorname{odds}(r_{1,L})}{\operatorname{odds}(r_{2,U})},
\qquad
U_{\mathrm{CP}}
=\frac{\operatorname{odds}(r_{1,U})}{\operatorname{odds}(r_{2,L})}.
\]

The meaningful-LR row-quality gate requires \(a,b,c,d\geq1\), \(a+b\geq3\), and \(\log_{10}(U_{\mathrm{CP}})-\log_{10}(L_{\mathrm{CP}})\leq4.0\). Dyad-permissive matching accepts any phenotype code within the disease–gene dyad's declared permitted set. The rule-specific target-validity gate then requires \(x>1\). The upper- and lower-bound target rules use \(U_{\mathrm{CP}}\) and \(L_{\mathrm{CP}}\), respectively. These endpoint combinations are screening bounds, not a 95% odds-ratio confidence interval (Supplementary Methods S7).

### Primary and secondary outcomes

The primary empirical outcome is

\[
\mathbf{1}
\left\{
T_{\mathrm{impl}}\ne T_{\mathrm{fixed}}
\right\},
\]

where both tiers use exact-power Tavtigian cutpoints. A secondary diagnostic asks whether the implemented and fixed evidence points differ by at least one after clipping both values to \(\pm8\). This clipped diagnostic is retained for continuity with earlier development audits but does not supply the manuscript tier-change counts.

### Target-OR selection rules

Seven rules are retained in manuscript-facing output:

1. observed-row MLE;
2. upper observed-row bound;
3. lower observed-row bound;
4. half the observed-row MLE;
5. double the observed-row MLE;
6. dataset-derived gene/dyad anchor;
7. ClinVar external anchor.

The first five are same-row sensitivity constructions. For the observed-row MLE, the fixed target cutoff is \(a/n\); this makes the rule a sharp controlled stress test of cutoff construction conditional on the chosen \(x\), rather than a prospective target definition.

The dataset-derived anchor uses gene/dyad information from the same frozen source dataset. Canonical-class and gene-pooled implementations produced identical targets in the evaluated panel and are collapsed into one row to avoid duplicate evidence. The label "external" is reserved for ClinVar. That rule is non-estimable because a compatible full-panel ClinVar carrier table was unavailable.

### Native and common support

Each rule has its own target-validity gate \(x>1\), so its native eligible denominator can differ. Native fractions answer the operational question within each rule's eligible rows. Common support restricts the six estimable rules to source comparisons eligible under every rule, yielding 317 variant-level and 603 class-burden comparisons. Common-support counts answer a paired comparison question. Neither summary is substituted for the other.

Supplementary Table S4 is generated from the full-panel publication audit and reports both forms.

## Supplementary Methods S6. Controlled-target validation and cutoff-effect decomposition

Controlled-target replay supplied the same selected \(x\) to implemented and fixed-cutoff scoring. It recomputed 49,023 evaluations across four empirical source tables. Stored fixed and implemented values matched, and no method-specific target-OR column was used.

<!-- BEGIN PRESENTATION S6:score-name -->
**Order-independent log-score decomposition** (`ELEMENTARY_UNREGISTERED`).
**ASSUME** finite, unclipped evidence-point scores. **PROVE** that each
cutoff component is unchanged by replacement order. In words, each score is
the log numerator for its first index minus the log denominator for its
second index, with both terms scaled by the same evidence-point base.
This is elementary algebra with a retained numerical witness, not a registered
Lean theorem.

1. Express each score using its numerator and denominator terms.

<!-- END PRESENTATION S6:score-name -->
For decomposition, the four integrated scores from Supplementary Methods S1 are calculated:

\[
S_{II},\quad S_{IF},\quad S_{FI},\quad S_{FF},
\]

where the first subscript identifies the target cutoff and the second the lower-OR comparator cutoff; \(I\) denotes implemented and \(F\) fixed. Each is converted to evidence points,

\[
EP_{ij}=\frac{\log(S_{ij})}{\log(2.08)},
\qquad i,j\in\{I,F\}.
\]

<!-- BEGIN PRESENTATION S6:score-cancel -->
2. Holding the comparator cutoff fixed cancels the denominator terms;
holding the target cutoff fixed cancels the numerator terms.

<!-- END PRESENTATION S6:score-cancel -->
On the finite, unclipped evidence-point scale, the score is a difference of log integrals: the numerator depends only on the pathogenic-enrichment cutoff and the denominator only on the lower-OR cutoff. Thus

\[
EP_{IF}-EP_{FF}=EP_{II}-EP_{FI},
\qquad
EP_{II}-EP_{IF}=EP_{FI}-EP_{FF},
\]

and

\[
EP_{II}-EP_{FF}
=(EP_{IF}-EP_{FF})+(EP_{II}-EP_{IF}).
\]

<!-- BEGIN PRESENTATION S6:score-qed -->
3. Add the two cutoff differences to recover the total difference.

**QED** on the stated finite, unclipped scale. The following retained audit
and attribution rules supply the numerical witness and its limits.

<!-- END PRESENTATION S6:score-qed -->
The first component changes the pathogenic-enrichment cutoff and the second changes the lower-OR cutoff. Each is the same difference in either replacement order; order independence is an algebraic identity of the log score. The retained audit evaluates both orders and the total identity with zero failures, providing the numerical witness. Component attribution compares absolute **unclipped** evidence-point differences only among comparisons with an actual Tavtigian-tier change. Clipping to \(\pm8\) would not preserve this identity and is used only for the separate secondary diagnostic. Non-finite rows are unassigned; tolerance ties form a separate category. The upper-bound variant-level counts, 69 and 58, sum to all 127 changes, leaving no ties for that rule. Supplementary Table S5 reports all seven manuscript-facing rules at both analysis levels.

## Supplementary Methods S7. Numerical stability and OR-bound validation

The integrated score uses incomplete beta tails. In extreme rows, one floating-point tail can underflow even when the finite tier assignment remains recoverable. The numerical audit recomputed at-risk tails in log space and compared:

1. fixed and implemented tiers;
2. the primary tier-change indicator;
3. the secondary clipped evidence-point diagnostic;
4. log10 LR ratio magnitudes.

The audit covered 2,954 records. Single-tail underflow occurred in 786 records;
those same 786 records had a censored or numerically mismatched raw log10 LR ratio
magnitude. No Tavtigian-tier, tier-change, or clipped-diagnostic mismatch
occurred. Raw log10 LR ratio extrema remain caveated because the ratio of a finite
tail to an underflowed tail is not a stable magnitude estimate.

The empirical row-quality gate uses conservative odds-ratio bounds derived by combining exact marginal Clopper-Pearson interval endpoints. Combining those two marginal endpoints does not produce a 95% odds-ratio confidence interval. Public-facing fields are labelled `CP_endpoint_lower` and `CP_endpoint_upper`; historical `CP_lower` and `CP_upper` names are documented compatibility aliases. These are screening bounds for the declared workflow, not conditional exact or profile-likelihood confidence intervals for the odds ratio. Supplementary Table S6 gives the numerical audit counts.

## Supplementary Methods S8. Formal validation scope

Lean 4 is used as a formal validation layer for algebraic statements. It is not a source of derivation and does not establish empirical, simulation, numerical, or clinical claims.

<!-- BEGIN PRESENTATION S8:navigation -->
**Navigation to registered mathematics.** The table links the existing
statement families and the additional assurance-report results A11.5 and B2.
The original statement details and domain qualifications follow unchanged.
Module links refer to repository source; the fully qualified theorem names are recorded in the declaration inventory. Read the separate
[formal-assurance supplement](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/manuscript/versions/medrxiv/final/ps4lr_formal_assurance_v1.pdf)
for the proof exposition and assurance boundary.

| Result | Location | Claim ID | Principal theorem | Module | Class |
| --- | --- | --- | --- | --- | --- |
| Neutral identity | S2 | `PS4LR-NULL-001` | `expected_null_or_one` | [NullBoundary.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/NullBoundary.lean) | `LEAN_CHECKED` |
| Lower-OR displacement | S8 | `PS4LR-DISPLACEMENT-001` | `plug_minus_pi_identity` | [NullBoundary.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/NullBoundary.lean) | `LEAN_CHECKED` |
| Difference and antitonicity | S8 | `PS4LR-MONOTONICITY-001` | `p_plug_x_strict_antitone` | [DirectionalBias.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/DirectionalBias.lean) | `LEAN_CHECKED` |
| Mixed cancellation | S3 | `PS4LR-MIXED-001` | `mixed_table_or_eq_x` | [MixedValidation.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/MixedValidation.lean) | `LEAN_CHECKED` |
| Quadratic equivalence | S2 | `PS4LR-QUADRATIC-001` | `fixed_boundary_quadratic` | [FixedBoundary.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/FixedBoundary.lean) | `LEAN_CHECKED` |
| Root existence | S2 | `PS4LR-ROOT-EXISTS-001` | `root_exists_in_unit_interval` | [RootProperties.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean) | `LEAN_CHECKED` |
| Root uniqueness | S2 | `PS4LR-ROOT-UNIQUE-001` | `root_unique_in_unit_interval` | [RootProperties.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean) | `LEAN_CHECKED` |
| Second-root ordering | S2 | `PS4LR-ROOT-ORDER-001` | `root_other_gt_one` | [RootProperties.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/RootProperties.lean) | `LEAN_CHECKED` |
| Positive cells and OR recovery | S8 | `PS4LR-CELLS-001` | `root_expected_table_or` | [FixedBoundaryReal.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/FixedBoundaryReal.lean) | `LEAN_CHECKED` |
| Anchor equivalence | S8 | `PS4LR-ANCHOR-001` | `anchor_iff` | [AnchorRecovery.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/AnchorRecovery.lean) | `LEAN_CHECKED` |
| Exact bracket soundness | A11 | `PS4LR-ROOT-CERT-001` | `rootBracketCheck_sound` | [RootCertificate.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/RootCertificate.lean) | `LEAN_CHECKED` |
| Candidate-error enclosure | A11.5 | `PS4LR-ROOT-ERROR-001` | `rootBracketCheck_candidate_error_sound` | [CandidateError.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/CandidateError.lean) | `LEAN_CHECKED` |
| Binomial weights | B1 | `PS4LR-PROBABILITY-001` | `binomialMass_sum` | [FiniteBinomial.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/FiniteBinomial.lean) | `LEAN_CHECKED` |
| Integer beta-binomial tails | B2 | `PS4LR-TAIL-001` | `regularizedIncompleteBeta_eq_upperTail` | [BetaBinomial.lean](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public/blob/653951ad597944a09ec02fb5c8e3d96df50068f0/formal/lean/CarfProofs/Projects/PS4LR/BetaBinomial.lean) | `LEAN_CHECKED` |

The difference identity supporting antitonicity is
`p_plug_x_difference_identity`; the lower-tail complement is
`one_sub_regularizedIncompleteBeta_eq_lowerTail`. S6 remains
`ELEMENTARY_UNREGISTERED`; the atlas is `EXACT_FINITE_SUM`, empirical and
numerical evidence is `AUDIT_BACKED`, and clinical interpretation is
`INTERPRETIVE`. None is promoted into a formal theorem by this table.

Formal validation does not verify simulation, empirical or numerical execution,
floating-point behaviour, implementation correctness, calibration, coverage or
clinical claims. A12 independent human mathematical review remains `NOT_RUN`;
the construction agent's correspondence review is not independent human review.

<!-- END PRESENTATION S8:navigation -->
The checked statements include:

1. the fully expected neutral table has \(OR=1\);
2. the exact lower-OR cutoff displacement identity;
3. strict antitonicity of the implemented target cutoff in \(a\);
4. algebraic target recovery in the mixed table;
5. equivalence between the expected-table OR equation and the fixed-cutoff quadratic;
6. existence of a root in \((0,1)\);
7. uniqueness of that root for \(x>1,n>0\);
8. every distinct second real root exceeds 1;
9. the real-field composite: the ℚ definitions embed into ℝ by compiled cast lemmas, the expected-table equivalence holds over ℝ, and the expected table anchored at the admissible root has strictly positive noncarrier cells and odds ratio exactly \(x\) whenever the study contains at least one noncarrier (\(N_1+N_2-n>0\));
10. anchor equality: the implemented target cutoff equals the fixed root exactly when the observed count sits at the expected-allocation anchor \(a=n q_x\), together with the general-\(x\) closed-form displacement of the implemented cutoff from the fixed root.

The compiled proof audit records nonempty `.olean` artifacts for the publication-local proof home. An independent numerical regression checks the root location, second-root ordering, and scaled polynomial residual over hand-selected and seeded valid cases. The root theorems together with the cell-positivity result establish strictly positive expected-table cells at the admissible root whenever the study contains at least one noncarrier; realized integer tables remain a modelling matter outside the formal layer. Supplementary Table S7 maps manuscript claims to theorem names and assumptions.

## Supplementary Methods S9. Clinical PS4 evidence-cutoff grid selection rules

Figure 5 is a filtered subgroup of Table 2. From 13,726 native-rule evaluations with 725 tier changes, restriction to the six clinical source classes retains 9,391 evaluations with 393 changes; the class filter excludes 4,335 evaluations and 332 changes. A subsequent gate requires a finite target gap and finite log scores and evidence points under both formulations and excludes no further evaluations or changes. Cell fractions are conditional on this subgroup (Supplementary Methods S9; Supplementary Table S9).

The source class field is `scored_variant_class`. Retained labels are `ptv`, `missense_or_damaging_proxy`, `raredmg`, `raredmg_mtr`, `flexdmg`, and `flexnonsynmtr`. Excluded labels are `UR` (1,426 evaluations, 56 changes), `URmtr` (1,451, 25), `synonymous` (1,038, 221), `syn` (405, 29), and `other` (15, 1). The finite gate requires finite log2 target/observed OR, both log10 LRs and both unclipped evidence-point scores. Exclusions are applied sequentially and are not counted twice.

Figure 5 uses a \(3\times3\) grid. Rows represent the nearest log-LR distance of either score to a Tavtigian cutpoint: near, intermediate, and far. With \(\mathcal{C}=\{2.08^k:k\in\{-8,-4,-2,-1,1,2,4,8\}\}\), define

\[
\delta_{\mathrm{cut}}
=\min_{m\in\{\mathrm{fixed},\mathrm{impl}\},\,c\in\mathcal{C}}
\left|\log_{10}(LR_m)-\log_{10}(c)\right|.
\]

The near bin has \(\delta_{\mathrm{cut}}\leq0.15\), the intermediate bin has \(0.15<\delta_{\mathrm{cut}}\leq0.45\), and the far bin has \(\delta_{\mathrm{cut}}>0.45\).

Columns represent target placement relative to the observed row OR: below or at, just above, and far above. For the numeric target gap \(D_{\mathrm{obs}}=\log_2(x/OR_{\mathrm{obs}})\), the column boundaries are 0 and 1. An absolute tolerance \(\varepsilon=10^{-12}\) handles floating-point equality: \(D_{\mathrm{obs}}\leq\varepsilon\) is below or at, \(\varepsilon<D_{\mathrm{obs}}\leq1+\varepsilon\) is just above, and \(D_{\mathrm{obs}}>1+\varepsilon\) is far above. The same numeric rule applies to every target rule; internally derived anchors are not automatically forced into the far-above column.

Each cell summary counts all eligible target-rule evaluations in that bin. Because one source comparison can be evaluated under several rules, the table also reports unique source-comparison counts. Cell totals therefore describe the evaluated sensitivity design rather than independent people, variants, or population rates.

Displayed trajectories are deliberately selected high-contrast examples to demonstrate the PS4 evidence-cutoff mechanism. They are illustrative rather than representative and are not used to estimate rates. Selection seeks threshold-crossing overcalls, threshold-crossing undercalls, and cutoff shifts that leave assigned PS4 evidence strength unchanged where each role is available.

With \(T_{\mathrm{impl}}\) and \(T_{\mathrm{fixed}}\) denoting the signed tiers defined in Supplementary Methods S4, a score-tier overcall is

\[
T_{\mathrm{impl}}>T_{\mathrm{fixed}},
\]

and a score-tier undercall is \(T_{\mathrm{impl}}<T_{\mathrm{fixed}}\). The displayed roles "PS4 overcall" and "PS4 undercall" refer to these signed-score tier changes. A change wholly within nonpositive tiers does not imply gain or loss of positive PS4 evidence strength. Changes involving positive tiers concern criterion-level PS4 evidence assignment relative to the fixed-cutoff reference, not final ACMG/AMP false-positive or false-negative variant classifications. Biological row labels are anonymized in Supplementary Table S9. The table is an illustrative readback of saved scores and signed-tier changes, rather than a self-contained score-recomputation table: study totals, non-carrier margins and unrounded scoring inputs are not provided here. The frozen-source and numerical-audit scope is stated in Supplementary Methods S5–S7.

\newpage

## Supplementary Figures

### Supplementary Figure S1. Mixed-table validation argument

![Supplementary Figure S1. Mixed-table validation argument.](figures/supplementary_figure_s1_mixed_table_validation.png)

The figure contrasts the fully expected-table OR construction with the Rowlands et al. (2024) mixed expected/observed validation table. The displayed mixed table departs from \(OR=1\) despite its neutral-anchored carrier row; exact target recovery by algebraic cancellation arises when the carrier row is instead anchored at the target-derived allocation (Supplementary Methods S3).

\newpage

### Supplementary Figure S2. Exact median likelihood-ratio geometry

![Supplementary Figure S2. Exact median likelihood-ratio geometry.](figures/supplementary_figure_s2_median_lr_geometry.png)

The figure shows the median implemented/fixed LR displacement for every exact-atlas cell. Colour is \(\log_{10}(LR_{\mathrm{impl}}/LR_{\mathrm{fixed}})\), clipped at \(\pm2\) so censored extremes cannot dominate the scale. It is a score-displacement view; discrete claims use exact tier-change probabilities.

\newpage

### Supplementary Figure S3. Exact support-level exemplars

![Supplementary Figure S3. Exact support-level exemplars.](figures/supplementary_figure_s3_replicate_exemplars.png)

The figure evaluates every displayed case-carrier allocation within the central 99.99% binomial support of three exact-atlas cells: the largest fixed-target-generated tier-change probability, the largest neutral-generated probability, and the largest downgrade probability. Marker area tracks exact binomial mass; orange outlines identify allocations with different Tavtigian tiers.

\newpage

### Supplementary Figure S4. Exact truth-regime tier-change contrast

![Supplementary Figure S4. Exact truth-regime tier-change contrast.](figures/supplementary_figure_s4_net_distortion.png)

The figure pairs cells with the same cohort geometry, carrier total, and target OR, then subtracts the neutral-generated tier-change probability from the fixed-target-generated probability. Positive values identify settings where tier changes are more probable under fixed-target generation; negative values identify the reverse. The diverging colour scale is symmetric and capped at the 99th percentile of the absolute paired contrast so isolated extrema do not flatten the remaining geometry.

\newpage

### Supplementary Figure S5. Cutoff-identity residual validation

![Supplementary Figure S5. Cutoff-identity residual validation.](figures/supplementary_figure_s5_leak_identity_residual.png)

The figure shows numerical residuals for the exact lower-OR cutoff displacement identity across the validation grid. Residuals remain at floating-point precision scale.

\newpage

## Supplementary Tables

### Supplementary Table S1. Exact signed-tier fixed-target-generated top cells

<!-- BEGIN GENERATED supplementary_table_1 -->
**Panel A. Cell design.**

| Cell | Cohort geometry | N1 | N2 | Carriers n | Target OR x |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | imbalance 1 9 10k | 1,000 | 9,000 | 800 | 1.075 |
| 2 | imbalance 1 4 10k | 2,000 | 8,000 | 1,000 | 1.2 |
| 3 | imbalance 1 4 10k | 2,000 | 8,000 | 10 | 4.3 |
| 4 | balanced 10k | 5,000 | 5,000 | 22 | 4.3 |
| 5 | balanced 10k | 5,000 | 5,000 | 15 | 2 |
| 6 | imbalance 1 9 10k | 1,000 | 9,000 | 1,000 | 1.2 |
| 7 | imbalance 1 9 10k | 1,000 | 9,000 | 160 | 1.025 |
| 8 | imbalance 1 9 10k | 1,000 | 9,000 | 1,000 | 1.01 |
| 9 | imbalance 1 4 10k | 2,000 | 8,000 | 1,000 | 1.075 |
| 10 | balanced 10k | 5,000 | 5,000 | 1,000 | 1.1 |
| 11 | balanced 10k | 5,000 | 5,000 | 1,000 | 1.075 |
| 12 | balanced 10k | 5,000 | 5,000 | 1,000 | 1.2 |

**Panel B. Exact tier-change results.**

| Cell | Truth regime | Median implemented/fixed LR | Any tier change | Upgrade | Downgrade |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | fixed target | 1.0688 | 0.2363 | 0.1551 | 0.0812 |
| 2 | fixed target | 1.8704 | 0.2310 | 0.2079 | 0.0231 |
| 3 | fixed target | 1.0074 | 0.2187 | 0.2187 | 0.0000 |
| 4 | fixed target | 1.0220 | 0.2150 | 0.2150 | 0.0000 |
| 5 | fixed target | 1.0035 | 0.2143 | 0.2143 | 0.0000 |
| 6 | fixed target | 1.5331 | 0.2032 | 0.1447 | 0.0585 |
| 7 | fixed target | 0.9988 | 0.2022 | 0.1111 | 0.0911 |
| 8 | fixed target | 1.0124 | 0.1974 | 0.1047 | 0.0927 |
| 9 | fixed target | 1.1287 | 0.1933 | 0.1323 | 0.0610 |
| 10 | fixed target | 1.3119 | 0.1811 | 0.1494 | 0.0317 |
| 11 | fixed target | 1.1927 | 0.1804 | 0.1443 | 0.0361 |
| 12 | fixed target | 2.4024 | 0.1799 | 0.1594 | 0.0205 |
<!-- END GENERATED supplementary_table_1 -->

Probabilities are exact finite sums over the complete case-carrier support for each listed cell.

### Supplementary Table S2. Exact signed-tier neutral-generated top cells

<!-- BEGIN GENERATED supplementary_table_2 -->
**Panel A. Cell design.**

| Cell | Cohort geometry | N1 | N2 | Carriers n | Target OR x |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | imbalance 1 9 10k | 1,000 | 9,000 | 1,000 | 1.2 |
| 2 | imbalance 1 19 20k | 1,000 | 19,000 | 240 | 1.5 |
| 3 | imbalance 1 9 10k | 1,000 | 9,000 | 800 | 1.075 |
| 4 | imbalance 1 4 10k | 2,000 | 8,000 | 1,000 | 1.2 |
| 5 | imbalance 1 9 10k | 1,000 | 9,000 | 160 | 1.025 |
| 6 | imbalance 1 9 10k | 1,000 | 9,000 | 1,000 | 1.01 |
| 7 | imbalance 1 4 10k | 2,000 | 8,000 | 1,000 | 1.075 |
| 8 | balanced 10k | 5,000 | 5,000 | 1,000 | 1.2 |
| 9 | imbalance 1 9 10k | 1,000 | 9,000 | 1,000 | 1.05 |
| 10 | balanced 10k | 5,000 | 5,000 | 1,000 | 1.1 |
| 11 | imbalance 1 4 10k | 2,000 | 8,000 | 1,000 | 1.1 |
| 12 | imbalance 1 4 10k | 2,000 | 8,000 | 1,000 | 1.05 |

**Panel B. Exact tier-change results.**

| Cell | Truth regime | Median implemented/fixed LR | Any tier change | Upgrade | Downgrade |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | neutral | 0.6733 | 0.2553 | 0.0304 | 0.2249 |
| 2 | neutral | 0.9612 | 0.2256 | 0.0000 | 0.2256 |
| 3 | neutral | 0.9418 | 0.2256 | 0.0974 | 0.1283 |
| 4 | neutral | 0.5285 | 0.2027 | 0.0373 | 0.1654 |
| 5 | neutral | 0.9988 | 0.1976 | 0.1015 | 0.0960 |
| 6 | neutral | 0.9922 | 0.1975 | 0.0969 | 0.1006 |
| 7 | neutral | 0.8758 | 0.1892 | 0.0636 | 0.1257 |
| 8 | neutral | 0.4172 | 0.1890 | 0.0139 | 0.1750 |
| 9 | neutral | 0.9507 | 0.1830 | 0.0523 | 0.1306 |
| 10 | neutral | 0.7532 | 0.1823 | 0.0433 | 0.1390 |
| 11 | neutral | 0.8148 | 0.1788 | 0.0359 | 0.1429 |
| 12 | neutral | 0.9280 | 0.1778 | 0.0409 | 0.1369 |
<!-- END GENERATED supplementary_table_2 -->

Probabilities are exact finite sums. Upgrade and downgrade refer to the implemented tier relative to the fixed-cutoff tier.

### Supplementary Table S3. Exact signed-tier worst-regime ranked cells

<!-- BEGIN GENERATED supplementary_table_3 -->
**Panel A. Cell design.**

| Cell | Cohort geometry | N1 | N2 | Carriers n | Target OR x |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | imbalance 1 9 10k | 1,000 | 9,000 | 1,000 | 1.2 |
| 2 | imbalance 1 9 10k | 1,000 | 9,000 | 800 | 1.075 |
| 3 | imbalance 1 4 10k | 2,000 | 8,000 | 1,000 | 1.2 |
| 4 | imbalance 1 19 20k | 1,000 | 19,000 | 240 | 1.5 |
| 5 | imbalance 1 9 10k | 1,000 | 9,000 | 800 | 1.075 |
| 6 | imbalance 1 4 10k | 2,000 | 8,000 | 10 | 4.3 |
| 7 | balanced 10k | 5,000 | 5,000 | 22 | 4.3 |
| 8 | balanced 10k | 5,000 | 5,000 | 15 | 2 |
| 9 | imbalance 1 9 10k | 1,000 | 9,000 | 1,000 | 1.2 |
| 10 | imbalance 1 4 10k | 2,000 | 8,000 | 1,000 | 1.2 |
| 11 | imbalance 1 9 10k | 1,000 | 9,000 | 160 | 1.025 |
| 12 | imbalance 1 9 10k | 1,000 | 9,000 | 160 | 1.025 |
| 13 | imbalance 1 9 10k | 1,000 | 9,000 | 1,000 | 1.01 |
| 14 | imbalance 1 9 10k | 1,000 | 9,000 | 1,000 | 1.01 |
| 15 | imbalance 1 4 10k | 2,000 | 8,000 | 1,000 | 1.075 |
| 16 | imbalance 1 4 10k | 2,000 | 8,000 | 1,000 | 1.075 |

**Panel B. Exact tier-change results.**

| Cell | Truth regime | Median implemented/fixed LR | Any tier change | Upgrade | Downgrade |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | neutral | 0.6733 | 0.2553 | 0.0304 | 0.2249 |
| 2 | fixed target | 1.0688 | 0.2363 | 0.1551 | 0.0812 |
| 3 | fixed target | 1.8704 | 0.2310 | 0.2079 | 0.0231 |
| 4 | neutral | 0.9612 | 0.2256 | 0.0000 | 0.2256 |
| 5 | neutral | 0.9418 | 0.2256 | 0.0974 | 0.1283 |
| 6 | fixed target | 1.0074 | 0.2187 | 0.2187 | 0.0000 |
| 7 | fixed target | 1.0220 | 0.2150 | 0.2150 | 0.0000 |
| 8 | fixed target | 1.0035 | 0.2143 | 0.2143 | 0.0000 |
| 9 | fixed target | 1.5331 | 0.2032 | 0.1447 | 0.0585 |
| 10 | neutral | 0.5285 | 0.2027 | 0.0373 | 0.1654 |
| 11 | fixed target | 0.9988 | 0.2022 | 0.1111 | 0.0911 |
| 12 | neutral | 0.9988 | 0.1976 | 0.1015 | 0.0960 |
| 13 | neutral | 0.9922 | 0.1975 | 0.0969 | 0.1006 |
| 14 | fixed target | 1.0124 | 0.1974 | 0.1047 | 0.0927 |
| 15 | fixed target | 1.1287 | 0.1933 | 0.1323 | 0.0610 |
| 16 | neutral | 0.8758 | 0.1892 | 0.0636 | 0.1257 |
<!-- END GENERATED supplementary_table_3 -->

Rows are ranked by any-direction tier-change probability. The table reports cell-level probabilities, not Monte Carlo estimates.

### Supplementary Table S4. Full target-rule sensitivity matrix

<!-- BEGIN GENERATED supplementary_table_4 -->
| Analysis level | Target-OR selection rule | Tier changes / eligible | Fraction | Tier changes on common support |
| --- | --- | ---: | ---: | ---: |
| variant level | Upper-bound observed-row target | 127 / 745 | 17.0% | 11 / 317 |
| variant level | Observed-row MLE target | 102 / 736 | 13.9% | 2 / 317 |
| variant level | Lower-bound observed-row target | 83 / 669 | 12.4% | 1 / 317 |
| variant level | Doubled-MLE target | 49 / 860 | 5.7% | 1 / 317 |
| variant level | Half-MLE target | 19 / 560 | 3.4% | 1 / 317 |
| variant level | Dataset-derived gene/dyad anchor | 4 / 598 | 0.67% | 2 / 317 |
| variant level | ClinVar external-anchor target | non-estimable | non-estimable | non-estimable |
| class-burden level | Upper-bound observed-row target | 217 / 1,969 | 11.0% | 13 / 603 |
| class-burden level | Observed-row MLE target | 24 / 1,934 | 1.2% | 4 / 603 |
| class-burden level | Lower-bound observed-row target | 6 / 959 | 0.63% | 2 / 603 |
| class-burden level | Doubled-MLE target | 51 / 1,954 | 2.6% | 22 / 603 |
| class-burden level | Half-MLE target | 6 / 1,463 | 0.41% | 2 / 603 |
| class-burden level | Dataset-derived gene/dyad anchor | 37 / 1,279 | 2.9% | 14 / 603 |
| class-burden level | ClinVar external-anchor target | non-estimable | non-estimable | non-estimable |
<!-- END GENERATED supplementary_table_4 -->

Native denominators are rule-specific. Common-support denominators are fixed within each analysis level and include the six estimable rules.

### Supplementary Table S5. Full cutoff-effect decomposition

<!-- BEGIN GENERATED supplementary_table_5 -->
**Panel A. Tier-change attribution counts.**

| Analysis level | Target-OR selection rule | Tier changes | Pathogenic-enrichment cutoff | Lower-OR comparator cutoff |
| --- | --- | ---: | ---: | ---: |
| variant level | Upper-bound observed-row target | 127 | 69 | 58 |
| variant level | Observed-row MLE target | 102 | 0 | 102 |
| variant level | Lower-bound observed-row target | 83 | 0 | 83 |
| variant level | Doubled-MLE target | 49 | 48 | 1 |
| variant level | Half-MLE target | 19 | 0 | 19 |
| variant level | Dataset-derived gene/dyad anchor | 4 | 4 | 0 |
| variant level | ClinVar external-anchor target | 0 | 0 | 0 |
| class-burden level | Upper-bound observed-row target | 217 | 216 | 1 |
| class-burden level | Observed-row MLE target | 24 | 0 | 24 |
| class-burden level | Lower-bound observed-row target | 6 | 0 | 6 |
| class-burden level | Doubled-MLE target | 51 | 51 | 0 |
| class-burden level | Half-MLE target | 6 | 0 | 6 |
| class-burden level | Dataset-derived gene/dyad anchor | 37 | 32 | 5 |
| class-burden level | ClinVar external-anchor target | 0 | 0 | 0 |

**Panel B. Component balance and replay validation.**

| Analysis level | Target-OR selection rule | Component balance | Identity failures | Stored-value mismatches |
| --- | --- | --- | ---: | ---: |
| variant level | Upper-bound observed-row target | mixed | 0 | 0 |
| variant level | Observed-row MLE target | lower-OR comparator cutoff | 0 | 0 |
| variant level | Lower-bound observed-row target | lower-OR comparator cutoff | 0 | 0 |
| variant level | Doubled-MLE target | mixed | 0 | 0 |
| variant level | Half-MLE target | lower-OR comparator cutoff | 0 | 0 |
| variant level | Dataset-derived gene/dyad anchor | pathogenic-enrichment cutoff | 0 | 0 |
| variant level | ClinVar external-anchor target | none | 0 | 0 |
| class-burden level | Upper-bound observed-row target | mixed | 0 | 0 |
| class-burden level | Observed-row MLE target | lower-OR comparator cutoff | 0 | 0 |
| class-burden level | Lower-bound observed-row target | lower-OR comparator cutoff | 0 | 0 |
| class-burden level | Doubled-MLE target | pathogenic-enrichment cutoff | 0 | 0 |
| class-burden level | Half-MLE target | lower-OR comparator cutoff | 0 | 0 |
| class-burden level | Dataset-derived gene/dyad anchor | mixed | 0 | 0 |
| class-burden level | ClinVar external-anchor target | none | 0 | 0 |
<!-- END GENERATED supplementary_table_5 -->

ClinVar rows contain zero evaluated tier changes because the external target is non-estimable; they must not be interpreted as evidence of agreement.

### Supplementary Table S6. Numerical stability validation summary

<!-- BEGIN GENERATED supplementary_table_6 -->
| Numerical validation metric | Count |
| --- | ---: |
| Audited records | 2,954 |
| Single-tail underflow records | 786 |
| Raw LR-fold records censored or numerically mismatched | 786 |
| Tavtigian tier or tier-change mismatches | 0 |
| Clipped evidence-point diagnostic mismatches | 0 |
| Hard failures | 0 |
<!-- END GENERATED supplementary_table_6 -->

Tier and tier-change mismatches are the primary failure criteria. Fold censoring remains a magnitude caveat rather than a tier failure.

### Supplementary Table S7. Formal theorem crosswalk

| Manuscript claim | Lean theorem names | Principal assumptions | Formal scope |
| --- | --- | --- | --- |
| Fully expected neutral table gives \(OR=1\) | `expected_null_or_one` | nonzero totals and denominators | algebraic identity |
| Implemented lower-OR cutoff displacement | `plug_minus_pi_identity` | \(N\ne0\), \(N-n\ne0\) | algebraic identity |
| Implemented target cutoff decreases with \(a\) | `p_plug_x_difference_identity`; `p_plug_x_strict_antitone` | \(x>0\), \(N_1+N_2-n>0\), positive denominator terms | cutoff-shift direction |
| Mixed table recovers target \(x\) | `mixed_table_or_eq_x` | nonzero \(n,c,d\) and mixed denominator | algebraic cancellation |
| Expected-table target equation is quadratic | `fixed_boundary_quadratic`; `quadratic_at_one_eq_pi` | nonzero expected-table denominator; nonzero total for \(x=1\) | constructive equivalence |
| One admissible root lies in \((0,1)\) | `Q_zero_pos`; `Q_one_neg`; `Q_continuous`; `root_exists_in_unit_interval` | \(x>0,N_1>0,N_2>0\) | existence |
| Admissible root is unique and smaller | `root_unique_in_unit_interval`; `distinct_roots_product`; `root_other_gt_one`; `root_in_unit_is_smaller` | additionally \(x>1,n>0\) | uniqueness and second-root exclusion |
| Real-field equivalence and cell positivity at the root | `OR_cast`; `fixed_boundary_quadratic_real`; `Q_eq_cell_form`; `root_cells_pos`; `root_expected_table_or` | \(x>0\), \(n>0\), \(N_1+N_2-n>0\), root in \((0,1)\) | real-field composite |
| Implemented cutoff equals fixed cutoff only at the expected anchor | `p_plug_xR_cast`; `anchor_recovery`; `anchor_uniqueness`; `anchor_iff`; `displacement_from_anchor` | \(x>0\), root in \((0,1)\), nonzero implemented denominator; \(N_1+N_2-n>0\) for recovery and displacement | anchor equality and general displacement |

All rows were build-checked in the publication-local Lean proof home. The root
results prove polynomial existence, uniqueness, and ordering under the listed
assumptions; feasibility of every degenerate expected table is not a separate
conclusion of those theorems. Simulation probabilities, empirical counts,
source-data mappings, and clinical interpretation are outside this formal
scope.

### Supplementary Table S8. Clinical-regime overlap and analysis-unit details

| Analytical layer | Source and unit | Declared scope | Interpretation |
| --- | --- | --- | --- |
| Exact finite-sum atlas | one cohort-\(n\)-\(x\)-truth cell | 2,100 cells across five geometries | probability over every possible \(a\) within each cell |
| Empirical native-rule analysis | one unique clinical comparison per source table and rule | 28 genes; 49 gene-disease dyads | rule-specific eligible denominator |
| Empirical common support | one source comparison eligible under all six estimable rules | 317 variant-level; 603 class-burden | paired target-rule sensitivity |
| Figure 5 cell summaries | one eligible target-rule evaluation, with unique source comparisons also counted | nine target-gap-by-threshold-distance cells | sensitivity-design counts, not population rates |
| Figure 5 displayed rows | selected anonymized trajectories | up to five examples per cell | mechanism illustration only |

This separation prevents a target-rule evaluation count from being interpreted as an independent variant or patient count.

### Supplementary Table S9. Clinical PS4 evidence-cutoff shift grid rows

<!-- BEGIN GENERATED supplementary_table_9 -->
Displayed trajectories are deliberately selected, high-contrast examples; they are illustrative rather than representative and are not used to estimate rates.

**Selection from Table 2 to Figure 5.**

| Selection step | Evaluations retained | Tier changes retained | Evaluations excluded at step | Tier changes excluded at step |
| --- | ---: | ---: | ---: | ---: |
| Table 2 native-rule evaluations | 13,726 | 725 | 0 | 0 |
| Retain the six clinical source classes | 9,391 | 393 | 4,335 | 332 |
| Require finite target gap and both log scores/evidence points | 9,391 | 393 | 0 | 0 |

Exclusions are sequential: the finite-score gate is applied after the class filter, so rows are counted once. These are target-rule evaluations; the same source comparison may occur under several rules.

#### Full cell summaries

**Panel A. Grid definitions.**

| Panel | Threshold proximity | Target placement |
| --- | --- | --- |
| A | near Tavtigian cutpoint | target below / at observed OR |
| B | near Tavtigian cutpoint | target just above observed OR |
| C | near Tavtigian cutpoint | target far above observed OR |
| D | intermediate cutpoint distance | target below / at observed OR |
| E | intermediate cutpoint distance | target just above observed OR |
| F | intermediate cutpoint distance | target far above observed OR |
| G | far from cutpoint | target below / at observed OR |
| H | far from cutpoint | target just above observed OR |
| I | far from cutpoint | target far above observed OR |

**Panel B. Complete cell counts.**

| Panel | Target-rule evaluations | Unique source rows | Tier shifts | Overcalls | Undercalls | Assigned strength unchanged |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 641 | 454 | 74 | 74 | 0 | 567 |
| B | 840 | 727 | 93 | 12 | 81 | 747 |
| C | 637 | 616 | 161 | 0 | 161 | 476 |
| D | 1,078 | 761 | 28 | 28 | 0 | 1,050 |
| E | 703 | 647 | 10 | 3 | 7 | 693 |
| F | 414 | 405 | 11 | 0 | 11 | 403 |
| G | 3,170 | 1,179 | 12 | 12 | 0 | 3,158 |
| H | 1,333 | 996 | 3 | 1 | 2 | 1,330 |
| I | 575 | 563 | 1 | 0 | 1 | 574 |

#### Selected displayed rows

**Panel C. Source identity and target rule.**

| Selected row | Analysis level | Target-OR selection rule |
| --- | --- | --- |
| Figure 5 A.1 | Variant | Observed-row MLE target |
| Figure 5 A.2 | Variant | Observed-row MLE target |
| Figure 5 A.3 | Variant | Observed-row MLE target |
| Figure 5 A.4 | Variant | Observed-row MLE target |
| Figure 5 A.5 | Variant | Observed-row MLE target |
| Figure 5 B.1 | Variant | Upper-bound observed-row target |
| Figure 5 B.2 | Variant | Doubled-MLE target |
| Figure 5 B.3 | Variant | Doubled-MLE target |
| Figure 5 B.4 | Variant | Upper-bound observed-row target |
| Figure 5 B.5 | Variant | Doubled-MLE target |
| Figure 5 C.1 | Variant | Dataset-derived gene/dyad anchor |
| Figure 5 C.2 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 C.3 | Variant | Dataset-derived gene/dyad anchor |
| Figure 5 C.4 | Variant | Upper-bound observed-row target |
| Figure 5 C.5 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 D.1 | Variant | Lower-bound observed-row target |
| Figure 5 D.2 | Variant | Lower-bound observed-row target |
| Figure 5 D.3 | Variant | Lower-bound observed-row target |
| Figure 5 D.4 | Variant | Lower-bound observed-row target |
| Figure 5 D.5 | Variant | Observed-row MLE target |
| Figure 5 E.1 | Variant | Upper-bound observed-row target |
| Figure 5 E.2 | Variant | Doubled-MLE target |
| Figure 5 E.3 | Variant | Doubled-MLE target |
| Figure 5 E.4 | Variant | Doubled-MLE target |
| Figure 5 E.5 | Variant | Doubled-MLE target |
| Figure 5 F.1 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 F.2 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 F.3 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 F.4 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 F.5 | Variant | Upper-bound observed-row target |
| Figure 5 G.1 | Variant | Observed-row MLE target |
| Figure 5 G.2 | Class burden | Lower-bound observed-row target |
| Figure 5 G.3 | Class burden | Half-MLE target |
| Figure 5 G.4 | Variant | Lower-bound observed-row target |
| Figure 5 G.5 | Variant | Observed-row MLE target |
| Figure 5 H.1 | Variant | Upper-bound observed-row target |
| Figure 5 H.2 | Variant | Doubled-MLE target |
| Figure 5 H.3 | Variant | Doubled-MLE target |
| Figure 5 H.4 | Variant | Doubled-MLE target |
| Figure 5 H.5 | Variant | Doubled-MLE target |
| Figure 5 I.1 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 I.2 | Variant | Dataset-derived gene/dyad anchor |
| Figure 5 I.3 | Variant | Dataset-derived gene/dyad anchor |
| Figure 5 I.4 | Variant | Dataset-derived gene/dyad anchor |
| Figure 5 I.5 | Variant | Dataset-derived gene/dyad anchor |

**Panel D. Source counts and target placement.**

| Selected row | Case carriers | Control carriers | Observed OR | Target OR | Target gap log2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Figure 5 A.1 | 21,029 | 98,596 | 1.05 | 1.05 | 0.00 |
| Figure 5 A.2 | 21,225 | 97,960 | 1.05 | 1.05 | 0.00 |
| Figure 5 A.3 | 439 | 28,018 | 1.23 | 1.23 | 0.00 |
| Figure 5 A.4 | 19,597 | 98,154 | 1.05 | 1.05 | 0.00 |
| Figure 5 A.5 | 168 | 113,454 | 1.36 | 1.36 | 0.00 |
| Figure 5 B.1 | 21,029 | 98,596 | 1.05 | 1.08 | 0.04 |
| Figure 5 B.2 | 1,172 | 244,078 | 0.606 | 1.21 | 1.00 |
| Figure 5 B.3 | 31 | 7,135 | 1.67 | 3.34 | 1.00 |
| Figure 5 B.4 | 385 | 2,442 | 1.25 | 1.5 | 0.26 |
| Figure 5 B.5 | 216 | 671 | 0.994 | 1.99 | 1.00 |
| Figure 5 C.1 | 9 | 366 | 3.01 | 11.9 | 1.99 |
| Figure 5 C.2 | 3 | 138 | 3.2 | 17.3 | 2.43 |
| Figure 5 C.3 | 24 | 5,522 | 1.78 | 4.08 | 1.20 |
| Figure 5 C.4 | 9 | 52 | 3.09 | 9.24 | 1.58 |
| Figure 5 C.5 | 3 | 4,237 | 4.89 | 22.4 | 2.19 |
| Figure 5 D.1 | 11,646 | 139,688 | 1.06 | 1.02 | -0.05 |
| Figure 5 D.2 | 21,225 | 97,960 | 1.05 | 1.02 | -0.04 |
| Figure 5 D.3 | 21,029 | 98,596 | 1.05 | 1.02 | -0.04 |
| Figure 5 D.4 | 19,654 | 91,007 | 1.04 | 1.01 | -0.04 |
| Figure 5 D.5 | 18,127 | 91,139 | 1.04 | 1.04 | 0.00 |
| Figure 5 E.1 | 21,225 | 97,960 | 1.05 | 1.08 | 0.04 |
| Figure 5 E.2 | 211 | 668 | 1.1 | 2.19 | 1.00 |
| Figure 5 E.3 | 46 | 774 | 0.618 | 1.24 | 1.00 |
| Figure 5 E.4 | 46 | 588 | 0.611 | 1.22 | 1.00 |
| Figure 5 E.5 | 97 | 100,972 | 1.48 | 2.95 | 1.00 |
| Figure 5 F.1 | 2 | 1,645 | 10.7 | 136 | 3.67 |
| Figure 5 F.2 | 10 | 2,345 | 7.16 | 51.2 | 2.84 |
| Figure 5 F.3 | 16 | 2,899 | 2.28 | 5.89 | 1.37 |
| Figure 5 F.4 | 3 | 3,470 | 4.27 | 27.5 | 2.69 |
| Figure 5 F.5 | 22 | 2,217 | 2.51 | 5.73 | 1.19 |
| Figure 5 G.1 | 11,646 | 139,688 | 1.06 | 1.06 | 0.00 |
| Figure 5 G.2 | 38 | 6,203 | 26.6 | 17 | -0.65 |
| Figure 5 G.3 | 38 | 6,203 | 26.6 | 13.3 | -1.00 |
| Figure 5 G.4 | 11,954 | 168,144 | 1.05 | 1.02 | -0.05 |
| Figure 5 G.5 | 11,954 | 168,144 | 1.05 | 1.05 | 0.00 |
| Figure 5 H.1 | 996 | 31,324 | 1.16 | 1.27 | 0.12 |
| Figure 5 H.2 | 168 | 113,454 | 1.36 | 2.73 | 1.00 |
| Figure 5 H.3 | 21,225 | 97,960 | 1.05 | 2.1 | 1.00 |
| Figure 5 H.4 | 21,029 | 98,596 | 1.05 | 2.1 | 1.00 |
| Figure 5 H.5 | 61 | 507 | 1.59 | 3.18 | 1.00 |
| Figure 5 I.1 | 3 | 3,379 | 2.93 | 19.1 | 2.70 |
| Figure 5 I.2 | 18,330 | 96,883 | 0.937 | 43.6 | 5.54 |
| Figure 5 I.3 | 19,597 | 98,154 | 1.05 | 43.6 | 5.37 |
| Figure 5 I.4 | 18,127 | 91,139 | 1.04 | 43.6 | 5.39 |
| Figure 5 I.5 | 12,353 | 65,773 | 0.942 | 43.6 | 5.53 |

**Panel E. Score movement and clinical role.**

| Selected row | Fixed LR | Implemented LR | Threshold proximity | Tier delta | Role |
| --- | ---: | ---: | ---: | ---: | --- |
| Figure 5 A.1 | 294 | 10^9.36 | 0.0761 | 1 | PS4 overcall |
| Figure 5 A.2 | 389 | 10^9.90 | 0.0453 | 0 | PS4 evidence strength unchanged |
| Figure 5 A.3 | 421 | 2.77e+04 | 0.0799 | 0 | PS4 evidence strength unchanged |
| Figure 5 A.4 | 273 | 10^9.26 | 0.109 | 1 | PS4 overcall |
| Figure 5 A.5 | 18.8 | 9.43e+03 | 0.00304 | 1 | PS4 overcall |
| Figure 5 B.1 | 22.9 | 2.95e+05 | 0.0871 | 1 | PS4 overcall |
| Figure 5 B.2 | 0.488 | 10^-156.61 | 0.00655 | -4 | PS4 undercall |
| Figure 5 B.3 | 0.023 | 0.00382 | 0.126 | 0 | PS4 evidence strength unchanged |
| Figure 5 B.4 | 4.61 | 13.5 | 0.0272 | 0 | PS4 evidence strength unchanged |
| Figure 5 B.5 | 0.0682 | 10^-19.95 | 0.106 | -2 | PS4 undercall |
| Figure 5 C.1 | 0.476 | 0.000224 | 0.00414 | -3 | PS4 undercall |
| Figure 5 C.2 | 0.0434 | 0.00814 | 0.0903 | 0 | PS4 evidence strength unchanged |
| Figure 5 C.3 | 0.00255 | 0.00072 | 0.0486 | 0 | PS4 evidence strength unchanged |
| Figure 5 C.4 | 3.01 | 0.301 | 0.115 | -2 | PS4 undercall |
| Figure 5 C.5 | 1.16 | 0.164 | 0.148 | -2 | PS4 undercall |
| Figure 5 D.1 | 218 | 10^7.98 | 0.207 | 1 | PS4 overcall |
| Figure 5 D.2 | 747 | 10^10.20 | 0.329 | 0 | PS4 evidence strength unchanged |
| Figure 5 D.3 | 565 | 10^9.66 | 0.207 | 0 | PS4 evidence strength unchanged |
| Figure 5 D.4 | 133 | 10^6.22 | 0.42 | 1 | PS4 overcall |
| Figure 5 D.5 | 46.4 | 1.99e+05 | 0.394 | 1 | PS4 overcall |
| Figure 5 E.1 | 30.2 | 9.83e+05 | 0.208 | 1 | PS4 overcall |
| Figure 5 E.2 | 0.11 | 10^-18.99 | 0.314 | -2 | PS4 undercall |
| Figure 5 E.3 | 0.00138 | 10^-6.54 | 0.314 | 0 | PS4 evidence strength unchanged |
| Figure 5 E.4 | 0.00146 | 10^-6.39 | 0.29 | 0 | PS4 evidence strength unchanged |
| Figure 5 E.5 | 0.0926 | 10^-10.09 | 0.239 | -2 | PS4 undercall |
| Figure 5 F.1 | 0.0284 | 3.68e-06 | 0.274 | -1 | PS4 undercall |
| Figure 5 F.2 | 0.00193 | 10^-12.13 | 0.17 | 0 | PS4 evidence strength unchanged |
| Figure 5 F.3 | 0.0251 | 0.00663 | 0.328 | 0 | PS4 evidence strength unchanged |
| Figure 5 F.4 | 0.0978 | 0.00104 | 0.262 | -2 | PS4 undercall |
| Figure 5 F.5 | 8.58 | 0.161 | 0.157 | -4 | PS4 undercall |
| Figure 5 G.1 | 115 | 10^7.68 | 0.484 | 1 | PS4 overcall |
| Figure 5 G.2 | 10^33.98 | 10^40.84 | 31.4 | 0 | PS4 evidence strength unchanged |
| Figure 5 G.3 | 10^33.99 | 10^40.84 | 31.4 | 0 | PS4 evidence strength unchanged |
| Figure 5 G.4 | 119 | 10^6.90 | 0.47 | 1 | PS4 overcall |
| Figure 5 G.5 | 62.8 | 10^6.61 | 0.525 | 1 | PS4 overcall |
| Figure 5 H.1 | 82.6 | 1.63e+03 | 0.627 | 1 | PS4 overcall |
| Figure 5 H.2 | 0.0179 | 10^-19.29 | 0.475 | -1 | PS4 undercall |
| Figure 5 H.3 | unstable | unstable | 317 | 0 | PS4 evidence strength unchanged |
| Figure 5 H.4 | unstable | unstable | 316 | 0 | PS4 evidence strength unchanged |
| Figure 5 H.5 | 0.0121 | 3.1e-05 | 0.627 | -1 | PS4 undercall |
| Figure 5 I.1 | 0.00946 | 0.000237 | 0.52 | -1 | PS4 undercall |
| Figure 5 I.2 | unstable | unstable | 2.86e+03 | 0 | PS4 evidence strength unchanged |
| Figure 5 I.3 | unstable | unstable | 2.42e+03 | 0 | PS4 evidence strength unchanged |
| Figure 5 I.4 | unstable | unstable | 2.88e+03 | 0 | PS4 evidence strength unchanged |
| Figure 5 I.5 | unstable | unstable | 5.91e+03 | 0 | PS4 evidence strength unchanged |

LR cells marked 'unstable' are censored under the retained numerical audit's single-tail underflow or magnitude-mismatch flags. This applies consistently to every flagged displayed tail; source values remain in the audit. Unflagged magnitudes are retained, including very small LRs. Tier assignments and the displayed Figure 5 trajectories are unchanged.
<!-- END GENERATED supplementary_table_9 -->

For rows H.3, H.4 and I.2–I.5, both LR magnitudes are censored. Their printed proximity values are distances computed from retained log scores; their precise magnitudes are not validated by the numerical audit. The historical plotting geometry retains a separate distance representation, but both representations place these rows in the far bin. Interpretation therefore uses the far-bin assignment and audited tier results, rather than the printed distance magnitudes.

\newpage

## Supplementary Validation Scope

The algebraic cutoff identities and fixed-root properties are theorem-backed. Atlas probabilities are exact over the declared finite cell set. Empirical counts are audit-backed for the frozen full-panel source and stated inclusion rules. Numerical conclusions are limited to the audited beta-tail records. Overcall and undercall labels describe signed-score tier changes relative to the fixed-cutoff reference; changes wholly within nonpositive tiers do not imply gain or loss of positive PS4 evidence strength.

The analysis does not estimate final ACMG/AMP classification changes, patient outcomes, or population harm [@Richards2015]. Dataset-derived targets are internal sensitivity constructions. ClinVar external anchoring remains non-estimable because a compatible full-panel carrier source was unavailable. Extreme log10 LR ratio magnitudes remain caveated where individual tails are censored, even though audited tier assignments were stable.
