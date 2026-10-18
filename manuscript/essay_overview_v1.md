# Essay Overview: Rowlands et al. (2024) PS4-LR Endpoint Analysis

A spoken-cadence narrative draft for the current analytical evidence package.
This is written for listening rather than scanning. It follows the review order:
structural fault line, exact finite-sum consequence, empirical relevance
overlay, and validation.

## Scope and status

This support document concerns the observed-noncarrier endpoint formulation
described in [Rowlands et al. (2024)](https://doi.org/10.1136/jmg-2024-110034).
It does not analyse the public updated-thresholds implementation documented by
[Allen et al. (2026)](https://doi.org/10.64898/2026.05.13.26353095), and it
does not make variant-specific clinical classifications. It is not the final
medRxiv manuscript or a substitute for the exact final PDF review.

## Abstract

This analysis examines one specific construction: the PS4-LR Calculator endpoint
rule used to turn case-control carrier counts into an LR-shaped evidence
quantity for ACMG PS4. The critique concerns this observed-count-dependent
cutoff definition within likelihood-ratio reasoning for PS4.

The method uses the carrier-conditional binomial likelihood. We keep that
likelihood. The problem is that the published construction defines the
lower-OR comparator endpoint and the pathogenic-enrichment endpoint using
quantities that depend on the observed table being scored. An evidential LR is
supposed to strip away fixed-data components and isolate relative support for
pre-specified parameter regions. If the lower-OR comparator endpoint is built
from the observed count, the baseline parameter region is wrong. Fixed data
terms can still cancel, and the expression can still have LR algebra, but it no
longer measures support for the intended fixed lower-OR comparator versus
pathogenic-enrichment comparison.

The analytical package therefore makes three linked claims. First, the endpoint
construction is structurally non-equivalent to the fixed-margin construction
under the same likelihood. Second, that structural non-equivalence changes
Tavtigian evidence-tier assignments in identifiable finite-sample regimes.
Third, the affected regimes overlap with the sparse-count, moderate-to-high
target-OR settings that real variant-curation workflows encounter.

The baseline package combines a Lean-validated algebra layer, an exact
finite-sum atlas, and a locked clinical-analysis overlay. Earlier candidate
audits recorded zero hard failures; final-release validation remains pending.
The atlas has 2,100 cells across the declared cohort geometries, carrier counts,
target OR thresholds, and two truth regimes. In it, 820 cells have nonzero
signed-tier-change probability, and the maximum probability is
0.2553083891904941.

## Orientation

PS4 is the ACMG evidence criterion for case-control enrichment. In ordinary
language, it asks whether carriers of a variant are more common among cases
than among controls in a way that supports positive PS4 evidence. PS4-LRCalc
tries to formalise that evidence as a likelihood-ratio-style quantity. It
integrates the carrier-conditional binomial likelihood over two OR-threshold
parameter regions: the pathogenic-enrichment region, `H_path(x) = {OR >= x}`,
and the lower-OR comparator, `H_low = {OR <= 1}`.

Those two regions must be kept conceptually separate from clinical
interpretation. The lower-OR comparator is broader than the neutral boundary:
it contains `OR = 1` and also opposite-direction association, `OR < 1`. The
pathogenic-enrichment region is the numerator-side PS4 evidence region. It is
not, by itself, a direct model of pathogenicity.

The probability-likelihood distinction matters here. A probability statement
fixes the model parameter and asks how mass is distributed over possible data
outcomes. A likelihood statement fixes the observed data and asks how much
relative support different parameters or parameter regions receive. The same
binomial formula can appear in both readings, but the interpretation changes.
In an LR comparing the same observed count under two fixed parameter regions,
the fixed-data terms cancel. That cancellation is useful only if the numerator
and denominator regions were actually fixed before observing the count.

The analysis target is the failure of that last condition.

## Structural Result

The first result is the correct neutral endpoint. Under the shared
carrier-conditional binomial likelihood, the carrier-case probability is
`p = P(case | carrier)` inside the analysed dataset. At the neutral boundary,
carriers fall into cases and controls according to the study sampling split.
That fixed neutral anchor is `pi = N1 / N`, where `N1` is the case sample size
and `N` is the total study size. The fully expected 2x2 table at this value
gives `OR = 1` exactly.

The published construction does not use that fixed anchor. Its lower-OR
comparator endpoint is computed from the observed non-carrier row of the same
table being scored. The result is the neutral-cutoff displacement identity: the plug-in lower-OR
comparator endpoint differs from `pi` by a constant multiple of the observed
case-carrier deviation from its neutral expectation. In short, as the observed
case-carrier count moves, the denominator-side endpoint moves with it.

That is the structural fault line. The endpoint is not merely noisy. It is the
wrong object except at the special anchor cell where the observed case-carrier
count equals its fixed-margin expectation.

The same pattern holds for the pathogenic-enrichment endpoint. The fixed-margin
pathogenic-enrichment endpoint is the admissible root of a quadratic that
depends only on `N1`, `N2`, `n`, and the target OR threshold `x`. It does not
depend on the observed case-carrier count. The published plug-in endpoint does
depend on that count. It agrees with the fixed-margin endpoint only at its own
separate anchor cell.

This gives the constructive fix. Keep the same carrier-conditional binomial
likelihood. Keep the same OR semantics. Replace the observed-data-dependent
endpoints with fixed-margin endpoints. Use `pi` for the neutral boundary, and
use the fixed-margin quadratic root for the pathogenic-enrichment threshold.

The Lean layer validates the load-bearing algebra. Lean is not presented as a
source of discovery. It is a formal validation layer for identities that were
derived independently.

## Validation Result

The published validation step is self-confirming. It builds a mixed table using
expected carrier counts at the plug-in endpoint while reusing the observed
non-carrier row. That construction recovers the target OR by algebraic
cancellation. The cancellation shows that the mixed table was built to satisfy
the target; it does not externally validate that the endpoint is the correct
fixed OR-threshold endpoint.

This matters because the analysis is not saying that the binomial likelihood is
wrong. It is saying that the validation checks the wrong object. The same
likelihood can support a valid fixed-margin endpoint and an invalid plug-in
endpoint. The distinction is entirely in how the hypothesis endpoints are
constructed.

The leak-residual audit confirms the implemented identity numerically. The
maximum absolute residual in the current baseline is about `1.22e-16`, which is
floating-point noise. That is the expected signature of an exact algebraic
identity implemented correctly.

## Not Profile Likelihood

A natural defence is to say that the endpoint is data-adaptive in the same way
profile likelihood is data-adaptive. The analysis rejects that defence.

In profile likelihood, nuisance parameters are optimised while the interest
parameter is held fixed. In PS4-LRCalc, the parameter region for the interest
parameter itself is made a function of the sufficient statistic for that
parameter. That is the opposite direction of adaptation. The endpoint rule moves
the hypothesis region being tested.

The same reasoning rules out the empirical-Bayes defence. Empirical Bayes can
estimate nuisance hyperparameters from data. It does not redefine the
hypothesis region for the tested parameter as a function of that parameter's own
sufficient statistic.

So the narrow diagnosis is this: PS4-LRCalc produces an LR-shaped ratio over
data-dependent parameter regions, not a fixed-region evidentiary LR.

## Exact finite-sum atlas

The algebra establishes the structural comparison. The exact finite-sum atlas
then quantifies finite-sample consequences conditional on fixed study margins,
total carrier count, and target odds ratio. It contains 2,100 cells across the
declared cohort geometries, carrier counts, target odds ratios, and two
data-generating regimes. Monte Carlo is retained only as a parity and
calibration check; it is not the source of the main reported probabilities.

The two formulations assign the same tier in 1,280 cells. The remaining 820
have nonzero signed-tier-change probability: 496 have an implemented-only
upgrade probability, 592 a downgrade probability, and 268 both directions.
Under fixed-target-cutoff generation, the maximum any-direction probability is
0.236263; under neutral-cutoff generation it is 0.255308. The largest upgrade
and downgrade probabilities are 0.218665 and 0.225648, respectively. These
results show structural displacement with regime-dependent consequences, not
uniform inflation.

## Empirical relevance overlay

The empirical layer is a relevance overlay, not a new theorem, a clinical-harm
estimate, or a variant-specific classification exercise. It uses the frozen
full-panel analysis of 28 GLR-compatible genes and 49 gene-disease dyads from
the cited aggregate source. Variant-level and class-burden results are reported
separately, with an actual Tavtigian-tier change as the primary outcome.

Seven target-selection rules are evaluated. On native eligible denominators,
the upper-bound observed-row rule produced 127/745 variant-level changes and
217/1,969 class-burden changes; the observed-row MLE produced 102/736 and
24/1,934; and the dataset-derived gene/dyad anchor produced 4/598 and
37/1,279, respectively. Common-support comparisons answer a distinct paired
question and do not preserve a single ordering across rules. The overlay shows
that the relevant parameter regimes are not merely abstract, while retaining
the boundary that final ACMG/AMP classification requires all evidence and
clinical context.

## What The Results License

The results license a narrow, constructive statement.

They license the statement that the published PS4-LRCalc cutoff definition
does not compare the intended fixed OR-threshold parameter regions. They license
the statement that this is not a defect in the binomial likelihood itself. They
license the statement that fixed-margin endpoints exist under the same
likelihood and preserve the intended OR semantics.

They also license a finite-sample consequence claim. In the exact atlas, 820
cells have nonzero signed-tier-change probability and the maximum any-direction
probability is about 25.5%. The strongest effects concentrate in sparse-count
regimes and near tier cutpoints, which is precisely why median LR ratios alone
understate the issue.

They do not license a blanket claim that all PS4-LR applications are invalid.
They do not license a claim that likelihood-ratio evidence is wrong. They do
not license a claim that the plug-in construction inflates every cell. They do
not license direct reclassification of any named variant without its full
clinical evidence context.

## Validation And Reproducibility

The intended rebuilt baseline is the `contract-check` run. Earlier stored
signoffs document a passing candidate build, but they are not final-release
evidence after the current scope correction. The final clean clone must rerun
the contract, regenerate the candidate documents, and validate the exact PDFs.
The canonical analytical-package numeric source is
`runs/contract-check/quantities/quantities.json`.

The Stage 6 exact finite-sample atlas has its own run root,
`runs/stage6-failure-atlas/`. Its signoff is `PASS`, with zero hard failures.
Its artifact manifest is `PASS` and covers the completed Stage 6 outputs. The
Stage 6 signoff also records Stage 5 non-regression hashes, so the atlas work
does not silently mutate the baseline it builds on.

The run produces the rendered HTML walkthrough, the analytical-package DOCX, the
analytical-package Pandoc markdown, the figure set, the audit files, the clinical
geometry table, the decision table, and the quantity bundle. The baseline is
therefore reproducible as a run-root artifact, not just as prose.

That validation stack matters because the refutation is making a layered argument.
The theorem-backed layer proves the structural non-equivalence. The
simulation-backed layer quantifies tier consequences. The empirical relevance
overlay places real scored rows against the same geometry. The audit layer
checks that the reported numbers come from the current run rather than from
hand-edited prose.

## Conclusion

The issue is not the carrier-conditional binomial likelihood. The issue is the
cutoff definition.

PS4-LRCalc uses observed-data-dependent endpoints for parameter regions that
must be fixed for the intended evidential LR interpretation. That destroys the
relative-support comparison even when the fixed-data components cancel in the
algebra. The fixed-margin construction gives a drop-in alternative under the
same likelihood.

The resulting analytical position is therefore not a broad attack on PS4, ACMG, or
likelihood-ratio reasoning. It is a bounded analysis of one endpoint rule, with
an exact structural diagnosis, a constructive replacement, finite-sum evidence
that the formulation can change Tavtigian tiers, and a scoped empirical overlay
showing that the relevant regimes are encountered in real variant-curation data.
