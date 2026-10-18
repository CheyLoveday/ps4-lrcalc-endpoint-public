---
status: active_controlled_vocabulary
purpose: Tracked glossary and controlled vocabulary lock for the PS4-LR refutation analytical package and future manuscript. Captures every term defined or relied on in the active analytical units. The four-axis discipline (association status, association direction, PS4 evidence direction, clinical interpretation) and the use/avoid lists are normative, not advisory. Always check this file before writing or editing analytical-package or manuscript prose. Update this file whenever a term is introduced, redefined, or retired.
last_updated: 2026-09-29
revision: final_closeout_2026-09-29
active_intro_path: manuscript/sections/01_intro.md
locks_in_force:
  - terminology_lockin_2026-04-27
  - cutpoint_precision_rule_2026-04-27
  - external_review_2026-04-27 (sign, scope, freshness)
  - exact_threshold_contract_2026-07-25
  - empirical_tier_change_contract_2026-07-25
---

# Glossary and Controlled Vocabulary

## Four semantic axes (do not collapse)

The analytical package treats these as four distinct axes. Sentences must be unambiguous about which axis they are speaking on, and the package speaks **primarily in axis 3 (PS4 evidence direction)**.

| Axis | Distinction | Use language |
|------|-------------|--------------|
| 1. Association status | `OR ≠ 1` versus `OR = 1` | "case-carrier enrichment / depletion" versus "neutral boundary" |
| 2. Association direction | `OR > 1` versus `OR < 1` | "positive-direction association" versus "opposite-direction association" |
| 3. PS4 evidence direction | pathogenic-enrichment direction (`OR > 1` for standard PS4) | "pathogenic-enrichment region", "positive-PS4 evidence direction" |
| 4. Clinical interpretation | pathogenic, benign, protective, artefactual, irrelevant | only at explicit handoff to the clinical layer |

The analytical package never uses "association" as a synonym for `OR > 1`. It never uses `OR ≤ 1` as a synonym for "no association".

## Controlled vocabulary (use)

Use these terms exactly. If a sentence requires a different framing, qualify it explicitly.

| Term | Meaning |
|------|---------|
| pathogenic-enrichment region | `H_path(x) = {OR ≥ x}`, `x > 1`. The numerator-side PS4 evidence region. |
| positive-PS4 evidence direction | The PS4 evidence direction (axis 3); `OR > 1` for standard PS4. |
| case-carrier enrichment | `a > n · pi`, observed enrichment of carriers among cases. |
| carrier enrichment among cases | Synonym of case-carrier enrichment. |
| case-carrier depletion | `a < n · pi`, observed depletion of carriers among cases. |
| lower-OR comparator | `H_low = {OR ≤ 1}`. Denominator-side region; includes both the neutral boundary and opposite-direction associations. |
| neutral boundary | `OR = 1` only. Corresponds to `p = pi` in the fully expected 2x2 table. |
| opposite-direction association | An association with `OR < 1`. Corresponds to case-carrier depletion. Not interpreted as benign, protective, causal, or clinically meaningful unless that interpretation is separately justified. |
| OR-threshold endpoint | The carrier-case probability cutoff, `p = P(case | carrier)`, that maps to a specified OR threshold under the carrier-conditional binomial. The two relevant ones are the upper endpoint of `H_low` and the lower endpoint of `H_path(x)`. |
| target OR threshold | `x`. The OR threshold that defines the lower limit of `H_path(x)`. |
| data-generating OR | The OR used to generate replicates in the simulation grid. |
| observed OR | The OR computed from the observed 2x2 table. |
| OR magnitude | Generic scalar for the size of an OR; used in axis-neutral phrasing. |
| association magnitude | Synonym for OR magnitude in axis-neutral contexts. |
| probability | A probability statement treats parameters and parameter regions as fixed and varies the possible data outcome. For discrete counts, probabilities over the count space sum to 1. |
| likelihood | A likelihood statement treats the observed data as fixed and varies the parameter or parameter region. Likelihood values are relative support values, not event probabilities, and are not required to sum or integrate to 1 over the parameter axis. |
| likelihood ratio | A ratio of likelihood support for the same observed data under two fixed hypotheses or parameter regions. Fixed data terms common to numerator and denominator cancel; the interpretation depends on the numerator and denominator regions being defined before observing the count. |
| tier discordance | A cell or replicate at which the implemented LR-shaped quantity assigns a different Tavtigian tier than the fixed-cutoff reference. |
| implemented-only tier upgrade | A tier upgrade that occurs under the implemented construction but not under the fixed-cutoff reference on the same count. |
| fixed-cutoff reference | The corrected cutoff definition `(pi, p_fixed(x))`, conditional on fixed study margins, total carrier count, and a prespecified target OR; the comparator against which the implemented construction is judged. |
| neutral-boundary-generated replicates | Replicates generated from a process at `OR = 1` (`p = pi`). Replaces "null-generated". |
| pathogenic-enrichment-generated replicates | Replicates generated from a process at `OR = x` for `x > 1` (`p = p_fixed(x)`). Replaces "alternative-generated". |
| structural non-equivalence | The plug-in endpoints are not the fixed-margin OR-threshold endpoints. Used as the name of claim layer 1. |
| evidence-tier discordance | The phenomenon quantified by the sweep. Used as the name of claim layer 2. |
| empirical relevance overlay | The role of disease-gene dyads and AZ PheWAS in the analytical package. Used as the name of claim layer 3. |

## clinical empirical clinical-empirical terms (locked 2026-04-29)

These terms are introduced for the clinical empirical clinical-empirical analysis and
its companion strategy memo. Treat them as normative once any clinical empirical
prose refers to them. Do not use them in Stage 5/6/7 prose without
explicit qualification.

| Term | Meaning |
|------|---------|
| admissible row | A unique clinical comparison passing `filter_dyad_permissive ∧ filter_observed ∧ mask_meaningful_lr` and the target-validity gate for the stated target-OR selection rule. Native target-rule summaries use rule-specific admissible denominators; common-support summaries restrict all estimable rules to the same source rows. |
| Tavtigian-tier change | The primary empirical outcome: `mask_tier_flip`, defined by `tier(EP_p) ≠ tier(EP_f) ∧ scoreable`. Counts and percentages in manuscript-facing target-rule and decomposition tables refer to this outcome. |
| clipped evidence-point displacement | The secondary diagnostic `mask_clipped_disagree`: `\|clip(EP_p, ±8) − clip(EP_f, ±8)\| ≥ 1 ∧ scoreable`. It is not the primary empirical outcome and must not be described as a tier change. |
| target-validity gate | The predicate `filter_target_gt1_{P}`: `target_or_{P} > 1`. The validity criterion for scoring under policy P; applies to both MLE-family and anchor-family policies. Replaces "path-orhat gate" / "path-leaning row" naming. |
| anchor priority | The chained-anchor data-availability ordering: ClinVar P/LP → canonical pathogenic class → gene-pooled. Recorded per row as `anchor_priority_used ∈ {clinvar, canonical, gene_pooled, none}`. In the evaluated full panel, the estimable canonical-class and gene-pooled constructions produced the same dataset-derived gene/dyad target and are collapsed in manuscript-facing summaries. Do *not* call this target external: it is derived from the same source dataset. |
| anchor source rank | Synonym of anchor priority. Use whichever is clearer in context. |
| meaningful-LR gate | The predicate `mask_meaningful_lr ≡ gate_finite ∧ (a+b ≥ K_carrier) ∧ (width of conservative `CP_endpoint_lower`/`CP_endpoint_upper` OR bounds on log10(OR) scale ≤ W_max)`. The clinical empirical row-quality inclusion criterion. The bounds combine exact marginal Clopper-Pearson proportion interval endpoints; they are not a 95% odds-ratio confidence interval or conditional/profile exact OR intervals. Historical `CP_lower`/`CP_upper` names are compatibility aliases. |
| Tavtigian-tier flip | Synonym of Tavtigian-tier change. The predicate maps evidence points to the Tavtigian-rank scale at thresholds `±{1, 2, 4, 8}` before comparing the implemented and fixed-cutoff assignments. |
| dyad-permissive matching | Inclusion logic that accepts any phenotype whose ICD code or self-report code matches the disease–gene dyad's permitted set, regardless of source prefix (Union/41202/40006/20001/etc). Replaces the prior single-phenotype lock. |
| log10 LR ratio | `log10(LR_impl) − log10(LR_fixed)`. Decimal orders of magnitude in the implemented/fixed score comparison. Historical field `log10_LR_fold` is an alias for this log difference, not the unlogged LR ratio. Extreme values remain numerical diagnostics secondary to finite tier assignments. |
| LR ratio | `LR_impl / LR_fixed`. The unlogged ratio of the two scores for the same comparison at the same target OR. |

## Stage 6 validated terms (Stage 7 review and drafting integration)

These terms are active only for Stage 6 result review and downstream Stage 7
package/manuscript integration. Do not back-propagate them into frozen Stage 5 prose
unless the surrounding sentence explicitly distinguishes the Stage 5 baseline
from the completed Stage 6 atlas.

| Term | Meaning |
|------|---------|
| exact finite-sample atlas | A deterministic finite-sample map over declared cohort geometry, carrier-count, target-threshold, and truth-regime axes showing where the implemented construction changes Tavtigian tier assignment relative to the fixed-cutoff reference. The manuscript atlas uses exact finite sums at the exact computational cutpoints; Monte Carlo is retained only as a parity audit. |
| Monte Carlo parity audit | A validation layer that compares Monte Carlo estimates against exact finite-sum probabilities on a declared subset. It audits the stochastic engine; it is not the primary epistemic source for atlas probabilities. |
| V1 baseline demonstration | The frozen two-grid sweep retained as the Stage 5 public baseline and as a Stage 6 reproduction/parity target. |

## Context-specific wording controls

Apply these controls to the stated scientific context. Correctly qualified fixed margins, effect size, null hypothesis, confidence interval and boundary remain standard statistical language. The examples below document historical wording, not active definitions.

<!-- terminology:historical:start -->

| Banned | Replace with |
|--------|--------------|
| non-association | lower-OR comparator (for the region) or neutral boundary (for `OR = 1` only) |
| no association | lower-OR comparator (for the region) or neutral boundary (for `OR = 1` only) |
| no-association | (same) |
| absence of association | (same) |
| null of no association | neutral boundary `OR = 1`, or lower-OR comparator `OR ≤ 1`, depending on which is meant |
| benign comparator | lower-OR comparator (with note that `OR < 1` is not interpreted as benign without separate justification) |
| protective null | lower-OR comparator (with same note) |
| effect size | target OR threshold, data-generating OR, OR magnitude, association-strength parameter, or pathogenic-enrichment threshold |
| effect sizes | target OR thresholds, data-generating ORs, OR magnitudes, association-strength parameters, or pathogenic-enrichment thresholds |
| observed effect | observed OR or case-carrier enrichment magnitude |
| true effect | data-generating OR |
| pathogenic effect | pathogenic-enrichment magnitude or pathogenic-enrichment direction |
| association = OR > 1 (as identity) | distinguish axis 1, 2, 3 explicitly |
| alternative = association | pathogenic-enrichment region `H_path(x)` versus lower-OR comparator `H_low` |
| null = no association | neutral boundary or lower-OR comparator, as appropriate |
| null-generated | neutral-boundary-generated |
| alternative-generated | pathogenic-enrichment-generated |
| plug-in null (generic) | plug-in comparator |
| plug-in null-boundary | plug-in lower-OR comparator endpoint or plug-in neutral endpoint, depending on context |
| plug-in null boundary | plug-in lower-OR comparator endpoint or plug-in neutral endpoint, depending on context |
| plug-in boundary | plug-in endpoint |
| alt-side | pathogenic-enrichment-side |
| alternative-side | pathogenic-enrichment-side |
| null-side | lower-OR-comparator-side or neutral-boundary-side, depending on context |
| fully expected null | fully expected neutral-boundary table or fixed-margin neutral anchor |
| external null check | fixed-margin neutral-boundary check |
| valid null check | fixed-margin neutral-boundary check |
| null expectation | neutral-boundary expectation |
| null-validation | neutral-boundary validation |
| boundary | endpoint (when discussing `p_plug(1)`, `p_plug(x)`, `pi`, `p_fixed(x)`); reserve "boundary" for the neutral boundary `OR = 1` and the OR-threshold boundaries `OR = x` |
| biology / underlying biology (in the validation step) | "whether the fixed OR-threshold model is externally satisfied" |
| not a likelihood ratio in the orthodox sense | "an LR-shaped ratio over data-dependent parameter regions, not a fixed-region evidentiary LR" |
| effect direction | PS4 evidence direction (axis 3) or association direction (axis 2) explicitly |

<!-- terminology:historical:end -->

## Hypothesis notation

Use this notation consistently in equations and prose:

- `H_path(x) = {OR ≥ x}`, with `x > 1`. Pathogenic-enrichment region. Numerator-side PS4 evidence region.
- `H_low = {OR ≤ 1}`. Lower-OR comparator. Denominator-side region. **Not** a non-association model; contains the neutral boundary and opposite-direction associations.
- Neutral boundary: `OR = 1` (the boundary of `H_low`, not `H_low` itself).
- Anchor cells: `a = n · pi` (neutral anchor), `a = n · q_x` (pathogenic-enrichment anchor) with `q_x = p_fixed(x)`.

## Target object and scope

**PS4-LRCalc / PS4-LR Calculator.** For this manuscript, the specific observed-noncarrier endpoint formulation described in Rowlands et al. (2024), Journal of Medical Genetics, that operationalises ACMG criterion PS4 by integrating the carrier-conditional binomial likelihood over OR-threshold-defined `p` intervals corresponding to `H_path(x)` and `H_low`. This is the target of the paper. It does not refer to the public updated-thresholds implementation documented by Allen et al. (2026), nor is it synonymous with "PS4" or "PS4 as a likelihood ratio".

**Construction.** The full set of choices that define the Rowlands et al. (2024) observed-noncarrier formulation's two integration endpoints (`p_plug(1)`, `p_plug(x)`), self-validation step, and tier mapping. The paper's claim attaches to this construction, not to likelihood-ratio reasoning for PS4 in general.

**Scope of refutation.** Constructive critique of the calculator's cutoff construction, with a drop-in fixed-cutoff reference under the same likelihood. Out of scope: broader ACMG / Bayesian polemics, population-scale clinical-harm claims, redesign of PS4 as a criterion.

**Integrated-LR framing.** The Rowlands et al. (2024) observed-noncarrier formulation's reported quantity is an LR-shaped ratio of integrated likelihood areas over the OR-threshold parameter regions `H_path(x)` and `H_low`, not a ratio of point likelihoods at `p = pi` versus `p = p_fixed(x)`. The target of the refutation is the construction of those two endpoints, not a point-null caricature.

## Likelihood and parameter conventions

**Probability-vs-likelihood guard [VOCAB-LOCK 2026-04-28].** Do not use
"probability" and "likelihood" interchangeably. A probability statement fixes
the model parameters and asks how mass is distributed over possible data
outcomes; a likelihood statement fixes the observed data and compares support
across parameter values or parameter regions. The same binomial formula can be
read both ways, but the normalization is different: binomial probabilities over
all possible counts sum to 1 for fixed `p`, while likelihood values as a
function of `p` do not form a probability distribution over `p` unless a prior
and posterior model are explicitly introduced.

**Binomial probability.** With `n` and `p` fixed, the binomial mass
`Pr(A = a | n, p) = choose(n, a) p^a (1 - p)^(n - a)` is a probability over
possible case-carrier counts `a`. The mass over `a = 0..n` sums to 1.

**Binomial likelihood.** With observed `a` and `n` fixed, the same algebraic
kernel read as a function of `p` is a likelihood for `p`. Its value measures
relative support for different `p` values or regions; it is not the probability
that `p` is true and it is not normalized over the parameter axis.

**Binomial coefficient in an LR.** In a likelihood ratio comparing the same
observed count under two fixed parameter values or two fixed parameter regions,
the combinatorial factor `choose(n, a)` is common to the numerator and
denominator and cancels. The LR therefore isolates relative support for the
parameter hypotheses. This cancellation does not rescue an LR-shaped ratio whose
parameter-region endpoints are themselves functions of the observed count; the
problem in PS4-LRCalc is the data-dependent cutoff definition, not the
binomial likelihood kernel.

**Evidential LR cancellation principle [VOCAB-LOCK 2026-04-28].** The
methodological point is not merely that a coefficient cancels algebraically. An
evidential LR strips away fixed-data components to isolate the relative support
for the stated, pre-specified hypotheses or parameter regions. If the
lower-OR comparator endpoint is incorrectly built from a plug-in value, the
baseline parameter region is wrong. The ratio may still cancel fixed-data terms,
but it no longer measures support for the intended fixed lower-OR comparator
versus pathogenic-enrichment comparison.

**Carrier-conditional binomial likelihood.** The likelihood used both by the Rowlands et al. (2024) observed-noncarrier formulation and by this paper: `a ~ Binomial(n, p)` with `p = P(case | carrier)` inside the analysed dataset. All claims in the refutation are made under this same likelihood; the critique is not about choice of likelihood.

**`p`.** Carrier-case probability, `P(case | carrier)`. The interest parameter of the construction.

**`x`.** Target OR threshold defining the pathogenic-enrichment region `H_path(x) = {OR ≥ x}`, with `x > 1`. **Not** a biological effect size and **not** the observed OR.

**OR.** Odds ratio computed from the 2x2 table `(a, b, c, d)` as `(a · d) / (b · c)`. In this analytical package, `OR > 1` denotes case-carrier enrichment, `OR = 1` denotes the neutral boundary, and `OR < 1` denotes opposite-direction association or case-carrier depletion. "Association" is **not** used as a synonym for `OR > 1`.

**Pathogenic-enrichment region.** `H_path(x) = {OR ≥ x}`, `x > 1`. The numerator-side PS4 evidence region. The one-sided association region that the calculator treats as supporting positive PS4 evidence. **Not** a direct model of pathogenicity itself.

**Lower-OR comparator.** `H_low = {OR ≤ 1}`. The denominator-side comparator region. Includes both the neutral boundary `OR = 1` and opposite-direction associations `OR < 1`; therefore **not** a non-association region.

**Neutral boundary.** The boundary `OR = 1`. Under fixed study margins, corresponds to `p = pi = N1 / N` in the fully expected 2x2 table. **Not** the same object as the full lower-OR comparator `H_low`.

**Opposite-direction association.** An association with `OR < 1`, corresponding to case-carrier depletion. Not interpreted as benign, protective, causal, or clinically meaningful unless that interpretation is separately justified.

**`pi` / `π` (fixed neutral anchor).** `pi = N1 / N`. The value of `p` at which the fully expected 2x2 table gives `OR = 1`. The fixed-margin neutral anchor under the carrier-conditional binomial.

**`p_fixed(x)`.** Fixed-cutoff OR-threshold endpoint: the carrier-case probability at which the fully expected 2x2 table gives `OR = x`. Defined as the unique root in `(0, 1)` of `n(x − 1) p² − [x(N1 + n) + N2 − n] p + x · N1 = 0` under the stated admissibility assumptions; the distinct second real root is greater than `1`. Reduces to `pi` at `x = 1`. Conditional on `(N1, N2, n, x)`, it contains neither observed allocation `a` nor `b`. When `x` is itself estimated from the scored row, this conditional property does not make the complete target-selection procedure prospective or data-independent. Often abbreviated `q_x` in the displacement identity.

**`p_plug(x)`.** Published plug-in OR-threshold endpoint, `p_plug(x) = x · c / (x · c + d)`, where `c = N1 − a` and `d = N2 − b`. Unlike `p_fixed(x)`, this endpoint depends on the observed case-carrier count `a`. Equals `p_fixed(x)` only at the special anchor cell `a = n · p_fixed(x)`.

**`p_plug(1)`.** Published plug-in endpoint for the upper limit of the lower-OR comparator: `p_plug(1) = (N1 − a) / (N − n)`. Equals the fixed neutral anchor `pi` only at the special anchor cell `a = n · pi`.

**`q_x`.** Shorthand for `p_fixed(x)` used in the general endpoint-displacement identity.

**`D_x(a)`.** Denominator of the general endpoint-displacement identity, `D_x(a) = x(N1 − a) + N2 − n + a`. Positive under admissible-table assumptions.

## 2x2 table cells and totals

**`a`.** Observed case-carrier count for the tested variant. The sufficient statistic for `p` under the carrier-conditional binomial, and the load-bearing input that drives both cutoff displacements.

**`b`.** Observed control-carrier count. `b = n − a`.

**`c`.** Observed case-non-carrier count. `c = N1 − a`.

**`d`.** Observed control-non-carrier count. `d = N2 − b`.

**`n`.** Total carrier count for the tested variant. `n = a + b`.

**`N1`.** Case sample size.

**`N2`.** Control sample size.

**`N`.** Total study size, `N = N1 + N2`.

## Plug-in cutoff definition and the mechanism

**Plug-in comparator (general).** A comparator whose parameter endpoint is computed using the same observed count that the statistic is evaluating. The problem is not data adaptation in general; the problem is data adaptation along the same dimension that the LR magnitude maps onto the PS4 evidence direction.

**Plug-in lower-OR comparator (this construction).** In PS4-LRCalc, the upper endpoint of the lower-OR comparator is `p_plug(1) = (N1 − a) / (N − n)`. Because this endpoint depends on `a`, the lower-OR comparator is not fixed before observing the case-carrier count.

**Plug-in pathogenic-enrichment endpoint (this construction).** In PS4-LRCalc, the lower endpoint of the pathogenic-enrichment region is `p_plug(x) = x · c / (x · c + d)`. Because this endpoint depends on `a`, the pathogenic-enrichment region is not fixed before observing the case-carrier count.

**Pseudo-count framing.** Under the Rowlands et al. (2024) observed-noncarrier construction, the carrier counts of the tested variant function as pseudo-counts on the endpoint side while the non-carrier row is reused at its observed values. Verbal restatement of the plug-in mechanism, not a separate claim.

**Neutral-cutoff displacement identity.** `p_plug(1) − pi = −(a − n · pi) / (N − n)`. The closed-form displacement of the published upper endpoint of `H_low` from the fixed neutral anchor. Linear in `(a − n · pi)`, exact, and the load-bearing identity of the refutation. Lean-checked in `NullBoundary.lean` as `plug_minus_pi_identity`.

**General endpoint-displacement identity.** `p_plug(x) − q_x = −[x(1 − q_x) + q_x] · (a − n · q_x) / D_x(a)`, with `q_x = p_fixed(x)` and `D_x(a) = x(N1 − a) + N2 − n + a`. The closed-form displacement of the published lower endpoint of `H_path(x)` from its fixed-cutoff pathogenic-enrichment anchor. Anchored at `a = n · q_x`, not at `a = n · pi`. Together with the neutral-cutoff displacement identity, characterises the published cutoff definition completely.

**Anchor cells.** Two distinct cells in `a`-space at which the published endpoints coincide with their fixed-margin counterparts: the neutral anchor cell `a = n · pi` (where `p_plug(1) = pi`) and the pathogenic-enrichment anchor cell `a = n · q_x` (where `p_plug(x) = q_x`). For `x > 1`, `q_x > pi`, so `n · q_x > n · pi`.

**Three regimes on `a`.** Case-carrier-depleted relative to neutral (`a < n · pi`), case-carrier-enriched relative to neutral but below pathogenic-enrichment expectation (`n · pi < a < n · q_x`), and above pathogenic-enrichment expectation (`a > n · q_x`). In each regime the two endpoints `p_plug(1)` and `p_plug(x)` move differently and the net effect on the integrated LR is not assured to be unidirectional.

**Score-like deviation.** `(a − n · pi)` for the neutral endpoint; `(a − n · q_x)` for the pathogenic-enrichment endpoint. Each is the deviation of the observed case-carrier count from the corresponding anchor expectation.

**Directionality / strict antitonicity.** As `a` increases, `p_plug(x)` strictly decreases for any fixed `x > 0`. Lean-checked in `DirectionalBias.lean` as `p_plug_x_strict_antitone`. The endpoint itself is unidirectional in `p`-space; the consequence for the integrated LR depends on both endpoints simultaneously and is reported only through the simulation grid.

**Directional rule on the endpoint [REVIEW-FIXED 2026-04-27, VOCAB-LOCK 2026-04-27].** As `a` increases, the plug-in endpoint decreases. For case-carrier-enriched observations, the upper endpoint of `H_low` is pulled below the fixed neutral anchor `pi`; for case-carrier-depleted observations, it is pushed above `pi`. Earlier wording ("enriched variants get null boundaries shifted toward the alternative") was sign-wrong and is retired.

**Structural non-equivalence (vs. wrong-on-average) [REVIEW-FIXED 2026-04-27].** The displacement is structural: the published endpoint equals the fixed-margin endpoint only at the anchor cells, and is displaced by a closed-form amount at every other cell. Distinct from a stochastic bias that would average out across cells. The paper claims structural non-equivalence; earlier wording about "zero density on the fixed-margin anchor" was retired because it conflated discrete and continuous regimes.

## Validation diagnostics

**Self-confirming validation.** The published self-validation step forms a "mixed table" using expected carriers at `p_plug(x)` together with the observed non-carrier row `(c, d)`, and recovers the target OR by algebraic cancellation regardless of whether the fixed OR-threshold model is externally satisfied. Diagnostic symptom of the plug-in mechanism, not an independent critique. Lean-checked in `MixedValidation.lean` as `mixed_table_or_eq_x`.

**Mixed table.** The 2x2 table used by the published validation step: expected carriers `(a_mixed, b_mixed)` at `p_plug(x)` plus observed non-carriers `(c, d)`. Distinct from the fully expected 2x2 table at `p`.

**Double use of data.** The same observed `(c, d)` appear in both the endpoint definition (`p_plug` depends on `c, d`) and the validation check (mixed-table OR uses `c, d`), which is what produces the algebraic cancellation in the self-confirming validation.

## Tavtigian framework

**Tavtigian (2018) framework.** Bayesian odds construction (Tavtigian et al. 2018) that maps an LR magnitude onto a posterior-odds multiplier for a specified evidence model, providing the calibration that licenses the ACMG evidence-strength tiers and their LR cutpoints. PS4-LRCalc explicitly maps its LR onto evidence points under this framework.

**Tavtigian cutpoints.** The computational thresholds are the exact powers `2.08^1`, `2.08^2`, `2.08^4`, and `2.08^8`, whose decimal forms are `2.08`, `4.3264`, `18.71773696`, and approximately `350.3536769`. Manuscript displays use `2.08, 4.3, 18.7, 350`. Code, exact finite-sum calculations, and tier assignment use the exact powers; display rounding never defines the computational classification rule.

**Evidence-strength tier.** ACMG categorical levels at which evidence is summed in the combinatorial classification framework: supporting, moderate, strong, very strong. PS4 can be applied at any of these tiers depending on LR magnitude.

**Tavtigian assumption (for this paper).** Tavtigian-style evidence calibration treats an LR magnitude as a posterior-odds multiplier for a specified evidence model. That interpretation requires the numerator and denominator evidence models to be **fixed before observing the count**. A plug-in cutoff definition violates this necessary condition because the OR-threshold parameter regions co-move with the data. Fixed regions alone are not sufficient to establish calibrated posterior odds, a Bayes factor or clinical validity.

**Fixed-cutoff comparison scope.** Removing the scored allocation from cutoff definitions repairs the declared conditional comparison. This does not by itself establish a calibrated Bayes factor, calibrated posterior odds or clinical validity. Differences in signed analytical tiers measure PS4 evidence-strength assignments relative to this reference; negative ranks are not independent benign evidence criteria or final variant classifications. Overcall and undercall refer to that reference, not independently established clinical truth.

## LR object: stated vs. constructed

**Evidentiary LR (stated object).** A likelihood-ratio-style evidence quantity comparing the observed count under pre-specified OR-threshold parameter regions, with the regions fixed before observing `a`. In this analytical package, the relevant fixed regions are `H_path(x) = {OR ≥ x}` and `H_low = {OR ≤ 1}`.

**LR-shaped quantity (constructed object) [VOCAB-LOCK 2026-04-27].** The ratio produced by the Rowlands et al. (2024) observed-noncarrier construction after the OR-threshold endpoints have been made functions of the observed table. It has the algebraic shape of an LR but not the fixed-region evidentiary interpretation required for Tavtigian-style evidence calibration. Earlier framing "not a likelihood ratio in the orthodox statistical sense" has been retired.

**Semantic gap.** The gap between the stated evidence object and the constructed evidence object. The stated object is a likelihood-ratio-style comparison between fixed OR-threshold regions: pathogenic-enrichment region `H_path(x)` versus lower-OR comparator `H_low`. The constructed object uses endpoints that depend on the observed case-carrier count `a`, so the OR-threshold regions are data-shaped rather than fixed. The problem is the parameter-region definition, **not** the sample space; earlier "not defined over the same fixed sample space" wording has been retired.

## Three claim layers (renamed in v4)

**Layer 1: structural non-equivalence.** The plug-in endpoints are not the fixed-margin OR-threshold endpoints under the same carrier-conditional binomial likelihood. Established algebraically and machine-checked for the load-bearing identities. Status: proven. Earlier name "mathematical invalidity" retired.

**Layer 2: evidence-tier discordance.** The exact finite-sum atlas quantifies when the implemented LR-shaped quantity assigns a different Tavtigian evidence tier than the fixed-cutoff reference on the same count. Upgrades and downgrades are reported separately. Status: exact over the declared 2,100-cell atlas. The paper does not claim global LR inflation. Earlier Monte Carlo/Wilson language is retained only for the historical parity layer.

**Layer 3: empirical relevance overlay.** Disease-gene dyads (KCNQ1/LQTS, MYH7/HCM) and the AZ PheWAS demonstration locate practitioner-relevant regimes in the carrier-count-by-OR-magnitude plane. They are not used as a clinical-harm estimate or a panel-level frequency claim. Earlier name "empirical frequency / empirical relevance" retired in favour of "empirical relevance overlay" to emphasise scope.

## Sweep and quantitative summaries

**Historical Monte Carlo sweep.** Frozen simulation grid over 28,416 cells with two grids (balanced and imbalanced), 74 carrier counts, 96 data-generating OR values, two truth conditions, and 10,000 binomial replicates per cell. Retained for reproduction and parity only; it is not the manuscript's primary threshold-discordance source because it predates the exact-power cutpoint contract.

**`LR_plug`.** LR-shaped ratio computed using the published plug-in endpoints `p_plug(1)` and `p_plug(x)`. Used as the comparator under test in the sweep.

**`LR_fixed`.** LR-shaped ratio computed using the fixed-margin endpoints `pi` and `p_fixed(x)`. Used as the corrected reference in the sweep.

**Tier-discordance indicators.** `1{tier_impl ≠ tier_fixed}` is the primary any-direction indicator. `1{tier_impl > tier_fixed}` and `1{tier_impl < tier_fixed}` distinguish implemented-only upgrades and downgrades.

**`U_alt`.** Historical parity-layer name for `P(tier_impl > tier_fixed | pathogenic-enrichment-generated data)`. Do not use its historical maximum as a primary manuscript result.

**`U_null`.** Historical parity-layer name for `P(tier_impl > tier_fixed | neutral-boundary-generated data)`. Symbol retained for code compatibility; do not use its historical maximum as a primary manuscript result.

**Wilson 95% CI.** Pointwise uncertainty interval used only for Monte Carlo parity summaries. Exact finite-sum atlas probabilities do not require Monte Carlo confidence intervals.

**Dense rescan.** Targeted re-simulation at strong and very-strong cutpoints with refined parameter ranges. Reports per-cell delta plug-in-only tier-upgrade rates between fixed and plug-in. Up to +0.101 (strong) and +0.133 (very strong) deltas reported in the AU08-aligned planning layer.

**Carrier-count-by-OR-magnitude plane.** The two-dimensional regime space used in figures and overlays (`n` on one axis, OR magnitude on the other). Replaces the earlier "carrier-count-by-effect-size plane".

## Constructive fix

**Fixed-cutoff formulation.** The corrected endpoints under the same carrier-conditional binomial likelihood: `p_fixed(x)` defined by the quadratic `n(x − 1) p² − [x(N1 + n) + N2 − n] p + x · N1 = 0`, with `p_fixed(1) = pi`. Conditional on fixed `(N1, N2,n)` and a prespecified `x`, the resulting parameter regions are fixed while `a` is scored. The endpoints are a drop-in substitute for `p_plug(1)` and `p_plug(x)` inside the published pipeline. See AU06.

**Drop-in replacement.** A substitution that requires no change to the rest of the published pipeline (sampling, likelihood, tier mapping). The fixed-margin endpoints qualify; the paper does not propose any other re-engineering.

## Empirical anchors

**KCNQ1 / LQTS dyad.** Long-QT-syndrome anchor used as a parameter-space dyad locating where in the carrier-count-by-OR-magnitude plane the structural problem lands in a regime practitioners use. Empirical relevance overlay only; not a clinical panel claim.

**MYH7 / HCM dyad.** Hypertrophic-cardiomyopathy anchor used in the same role.

**AZ PheWAS demonstration.** Empirical anchor using the AstraZeneca PheWAS portal data; concentrates in the same low-`n` / moderate-to-high-OR-magnitude regime as the worst sweep cells. Used as relevance overlay, not as a clinical-harm estimate.

**Anchor scope (firewall).** The paper does not use Ambry raw counts directly in Tier 1 and does not use cardiology VCEPs as core measurement; cardiology dyads are parameter-space anchors only. (Internal scope rule, recorded in working memory.)

## Things deliberately not invoked

**Profile likelihood (negative invocation).** Standard data-adaptive cutoff definition in which nuisance parameters are profiled out while the interest parameter is held fixed. The Rowlands et al. (2024) observed-noncarrier construction does the opposite: the OR-threshold parameter regions for the interest parameter are themselves functions of that parameter's own sufficient statistic. Therefore not a profile likelihood. See AU07.

**Empirical Bayes (negative invocation).** Construction that estimates nuisance hyperparameters from the data. Does not redefine the parameter regions for the interest parameter as functions of that parameter's own sufficient statistic. Therefore does not licence the Rowlands et al. (2024) observed-noncarrier construction. See AU07.

**"Orthodox LR" framing (retired) [REVIEW-FIXED 2026-04-27].** Earlier framing "not a likelihood ratio in the orthodox statistical sense" has been retired because it invites a side debate about generalised, profile, and data-adaptive LR statistics. Replaced with the fixed-region versus data-dependent-region framing.

**"Sample-space" framing (retired) [VOCAB-LOCK 2026-04-27].** Earlier framing "not defined over the same fixed sample space" has been retired because the sample space is still the count space; the problem is the parameter-region definition. Replaced with "not defined over fixed parameter regions".

## Validation infrastructure

**Lean 4 validation layer.** The machine-checked formal validation home for load-bearing algebraic identities. Located at `formal/lean/`. Treated as a validation layer only, not as a derivation source. Status flags per identity: verified, planned, numerical-spot-check.

**Lean files referenced in the intro.** `NullBoundary.lean` (`expected_null_or_one`, `plug_minus_pi_identity`), `DirectionalBias.lean` (`p_plug_x_difference_identity`, `p_plug_x_strict_antitone`), `FixedBoundary.lean` (`fixed_boundary_quadratic`, `quadratic_at_one_eq_pi`), `MixedValidation.lean` (`mixed_table_or_eq_x`), `FixedBoundaryReal.lean` (`fixed_boundary_quadratic_real`, `root_cells_pos`, `root_expected_table_or`), `AnchorRecovery.lean` (`anchor_iff`, `displacement_from_anchor`). The general endpoint-displacement identity (Step 6 of the v4 intro) is machine-checked as `displacement_from_anchor`; status: verified 2026-08-17.

**Reporting contract.** `config/reporting_contract.yaml`. Specifies which figures, legends, quantities, and theorem refs must exist in the build. Every numeric assertion in the rendered analytical package must trace to an entry here and to `quantities.json` for the current run.

**`quantities.json`.** Single source of truth for numeric values referenced in rendered text. No rendered sentence containing a number may exist unless that number traces to a current-run quantity object here.

## Direction-of-travel framing (stakes only)

**Discrete-tier mapping.** The operationalisation of evidence strength via exact powers of the Tavtigian evidence-point base: `2.08^1`, `2.08^2`, `2.08^4`, and `2.08^8`; displayed as `2.08, 4.3, 18.7, 350`. The regime under which the bounded scope of claim layer 2 holds. Tavtigian (2018) is the canonical Bayesian-calibration reference.

**Continuous / points-based scoring.** Direction of travel in which evidence accumulates as a graded function of LR magnitude rather than only through tier cutpoint crossings. Anchors used for later manuscript drafting: Brnich (2019) for criterion-level recommendations under the SVI framework, Pejaver (2022) for LR-calibrated PP3/BP4 thresholds, the ClinGen Variant Classification Guidance framework and ClinGen-endorsed point-system / calibration literature as direction-of-travel signal. Under this regime the structural displacement matters at every cell, not only at cutpoint crossings.

**Ancestry-stratified PS4 [REVIEW-FIXED 2026-04-27].** Application of PS4 within ancestry-defined strata. Stratification moves the method into lower-count, coarser-discrete regimes. The neutral-cutoff displacement identity does not by itself imply monotone amplification of cutoff displacement with smaller `n`: for fixed excess `a − n · pi`, reducing `n` usually increases `N − n` (which decreases the displacement), and for fixed observed enrichment rate `a/n − pi`, the numerator scales with `n` (which also tends to reduce the absolute cutoff displacement). Any relevance claim under stratification must be argued through the sweep geometry or through explicit stratified simulations rather than read off the identity.

**ClinGen Variant Classification Guidance framework [REVIEW-FIXED 2026-04-27].** The ClinGen-endorsed successor framing for SVI recommendations. The Sequence Variant Interpretation Working Group was retired in April 2025 and its recommendations list was replaced by the Variant Classification Guidance page in July 2025. The future manuscript should not cite "ongoing ClinGen SVI work" as a current activity; the correct phrasing is "the ClinGen Variant Classification Guidance framework and ClinGen-endorsed point-system / calibration literature".

**Stakes block.** The intro Discussion bullet block that framed the structural critique against the field's direction of travel in earlier working drafts. Distinct from the three claim layers and not a quantitative claim. Status: not present in the current active intro or the medRxiv manuscript; the definitions in this section are retained for any future reintroduction.

## Working-draft tags

**`[NEEDS SCRUTINY]` tag.** Working-draft marker for sentences provisionally included but flagged for later editorial pass. Status: no longer applied anywhere in the active manuscript prose; the formerly tagged stakes bullets left the draft when the stakes block was dropped.

**`[REVIEW-FIXED 2026-04-27]` tag.** Marker for sentences corrected in v3 in response to the external review of 2026-04-27 (sign, scope, freshness). No inline instances remain in the active prose; glossary entry titles that cite the tag record the provenance of the correction.

**`[VOCAB-LOCK 2026-04-27]` tag.** Marker for sentences whose wording was changed in v4 in response to the controlled-vocabulary review of 2026-04-27. No inline instances remain in the active prose.

## Internal style and framing rules used in the intro

**Bounded refutation frame.** The paper shows how and where the method fails, not that it fails everywhere consequentially. Non-failure regimes confine rather than invalidate the refutation.

**Three-layer separation rule.** Structural non-equivalence, evidence-tier discordance, and empirical relevance overlay are reported at three different evidential strengths and never collapsed into a single combined claim.

**Constructive-critique rule.** The paper provides corrected cutoffs under the same likelihood, so every critique is paired with a drop-in fixed-cutoff reference.

**No clinical-harm overclaim.** The paper does not estimate population-scale clinical harm; the empirical anchors are relevance overlays, not panel-study results.

**No global-LR-inflation overclaim [REVIEW-FIXED 2026-04-27].** The paper does not claim that the displacement inflates the integrated LR at every case-carrier-enriched cell. The neutral-cutoff displacement is unidirectional but its effect on the integrated LR depends on both integration limits moving together; the consequence is reported only through the simulation grid.

**Cutpoint precision rule [UPDATED 2026-07-25].** Use exact powers of `2.08` in computation and tier assignment: `2.08^1`, `2.08^2`, `2.08^4`, `2.08^8`. Their decimal forms are `2.08`, `4.3264`, `18.71773696`, and approximately `350.3536769`. Use `2.08, 4.3, 18.7, 350` in manuscript displays. The rounded display values are labels, not alternative computational thresholds.

**Four-axis discipline [VOCAB-LOCK 2026-04-27].** Every sentence about OR, association, or evidence direction must be unambiguous about which of the four axes (association status, association direction, PS4 evidence direction, clinical interpretation) it is speaking on. Default axis is 3 (PS4 evidence direction). "Association" is never a synonym for `OR > 1`. "Lower-OR comparator" is never a synonym for "no association".

## Historical/internal aliases (non-normative)

<!-- terminology:historical:start -->
“Boundary leak” and “leak identity” are historical aliases for the neutral-cutoff displacement and its identity. “Failure-space atlas” is the old internal label for the exact finite-sample atlas. “Decalibration” formerly implied posterior-odds calibration; the active fixed-cutoff comparison scope above supersedes that claim. `log10_LR_fold` and the prose label “LR-fold” historically denote the log10 LR ratio. Exact computational identifiers and cited titles remain unchanged.
<!-- terminology:historical:end -->
