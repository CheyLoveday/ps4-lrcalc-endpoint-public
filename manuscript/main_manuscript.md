# Observed-count-dependent cutoffs in PS4-LRCalc can misassign ACMG/AMP PS4 evidence strength

*A fixed-cutoff likelihood-ratio repair for case/control variant-frequency evidence*

**Author:** Dr Chey Loveday ([ORCID 0000-0002-2291-372X](https://orcid.org/0000-0002-2291-372X))

**Affiliation:** Overdog.AI LTD

**Corresponding author:** Dr Chey Loveday; [chey@overdog.ai](mailto:chey@overdog.ai)

**Running title:** Observed-count-dependent PS4 evidence cutoffs

## Abstract

### Background

ACMG/AMP criterion PS4 assigns evidence from variant frequencies in affected and unaffected individuals. PS4-LRCalc extends PS4 by converting case/control carrier counts into continuous likelihood-ratio evidence weights. This interpretation requires the pathogenic-enrichment and lower-OR comparator regions to be defined before the observed carrier allocation is scored.

### Methods

We compared the Rowlands et al. (2024) observed-noncarrier endpoint formulation with a fixed-cutoff formulation under the same carrier-conditional binomial likelihood. Conditional on fixed study margins, total carrier count, and a prespecified target odds ratio, the fixed formulation defines both integration cutoffs without the observed case-carrier allocation. We evaluated the consequence with a 2,100-cell exact finite-sum atlas and with variant-level and class-burden rows from a frozen UK Biobank whole-genome sequencing PheWAS source.

### Results

Both implemented cutoffs depend on the observed case-carrier count. For the lower-OR comparator, the displacement from its fixed value is exactly the negative centred carrier count divided by the non-carrier total. The fixed target cutoff is the unique probability root of the expected-table odds-ratio equation; any distinct second root exceeds one. In the exact signed-tier atlas, 820 of 2,100 cells had nonzero probability of a Tavtigian tier change, with a maximum of 0.2553. Empirical tier changes depended on the target-OR selection rule, analysis level, and eligible denominator. Native-rule counts ranged from 4/598 to 127/745 at variant level and from 6/1,463 to 217/1,969 at class-burden level; paired common-support results did not preserve a single ordering across rules.

### Conclusion

The Rowlands et al. (2024) observed-noncarrier formulation can change assigned PS4 evidence strength because the observed allocation helps define the models used to score it. The fixed-cutoff formulation preserves the likelihood and evidence scale while keeping the scored allocation out of the cutoff definitions, conditional on a prespecified target odds ratio. These are PS4 evidence-assignment events; final ACMG/AMP classification requires all evidence criteria and clinical context.

## Key Messages

### What Is Already Known

ACMG/AMP PS4 uses case/control variant-frequency evidence to support variant pathogenicity. Continuous likelihood-ratio scoring offers a graded PS4 evidence scale beyond the original binary odds-ratio rule.

### What This Study Adds

The Rowlands et al. (2024) observed-noncarrier endpoint formulation allows the observed carrier allocation being scored to help define both evidence cutoffs. A fixed-cutoff formulation removes that allocation from the cutoff definitions under the same likelihood, and exact finite-sum and empirical analyses identify where the difference changes Tavtigian evidence strength.

### How This Might Affect Research, Practice, Or Policy

Cutoff construction matters most for criterion-level interpretation when PS4 is load-bearing and the score lies near a Tavtigian cutpoint. Implementations can preserve continuous PS4 scoring by defining the compared regions before evaluating the observed allocation and by reporting how the target odds ratio was selected.

## Introduction

ACMG/AMP variant interpretation combines evidence from population frequency, case/control enrichment, segregation, functional studies, computational prediction, and other sources. Criterion PS4 addresses whether a variant is enriched in affected individuals relative to controls. The original guideline assigns strong PS4 evidence when the odds ratio is greater than 5 and its lower confidence bound exceeds 1 [@Richards2015]. This rule is clinically legible but converts a continuous case/control signal into one thresholded decision.

The Tavtigian framework represents ACMG/AMP evidence strengths as approximate likelihood-ratio weights [@Tavtigian2018]. PS4-LRCalc applies this framework to case/control carrier counts, comparing integrated likelihood support for a pathogenic-enrichment region with support for a lower-OR comparator [@Rowlands2024]. The intended evidence logic is direct: observed counts determine a likelihood ratio, and the likelihood ratio determines the PS4 evidence weight. The compared parameter regions must therefore retain the same meaning while the possible observed allocations are scored.

Rowlands et al. (2024) described the observed-noncarrier endpoint formulation examined here. A later related application documents a public updated-thresholds implementation [@Allen2026]. Accordingly, this manuscript concerns the observed-noncarrier endpoint formulation described in Rowlands et al. (2024), not the public updated-thresholds implementation documented by Allen et al. (2026). We do not reanalyse the Allen et al. data or make variant-specific clinical classifications.

In the Rowlands et al. (2024) observed-noncarrier endpoint formulation, the observed case-carrier count also enters the formulas that define both integration cutoffs. For the lower-OR comparator,

\[
p_{\mathrm{impl}}(1)-\pi=-\frac{a-n\pi}{N-n},
\]

where \(a\) is the case-carrier count, \(n=a+b\), \(N=N_1+N_2\), and \(\pi=N_1/N\). The implemented cutoff consequently moves in the opposite direction to the centred carrier allocation. The pathogenic-enrichment cutoff has an analogous dependence. The resulting score retains the algebraic form of a likelihood ratio, but its compared regions change with the data being evaluated.

We retain the carrier-conditional binomial likelihood used by PS4-LRCalc and replace only its cutoff construction. Conditional on the study margins, total carrier count, and a prespecified target odds ratio, the fixed-cutoff formulation defines both regions without \(a\). The analysis separates three questions: whether the implemented and intended regions are mathematically the same; where their scores assign different Tavtigian tiers; and how target selection and threshold proximity shape empirical relevance. Formal results support the algebra, exact finite sums support the simulation claims, and the empirical relevance and stress-test analysis supports only the evaluated case/control rows; the algebra identifies the cutoff dependence itself.

## Methods

### Likelihood-ratio score

For each analysed comparison, \(a\) and \(b\) denote case and control carrier counts, \(N_1\) and \(N_2\) denote case and control sample sizes, \(n=a+b\), and \(N=N_1+N_2\). The original formulation uses the following carrier-conditional binomial model [@Rowlands2024]:

\[
A\mid n,p\sim\operatorname{Binomial}(n,p),
\qquad p=P(\mathrm{case}\mid\mathrm{carrier}),
\]

with likelihood kernel \(p^a(1-p)^{n-a}\). The integrated score is

\[
S(a;n,p_{\mathrm{path}},p_{\mathrm{low}})
=
\frac{\int_{p_{\mathrm{path}}}^{1}p^a(1-p)^{n-a}\,dp}
{\int_{0}^{p_{\mathrm{low}}}p^a(1-p)^{n-a}\,dp}.
\]

The numerator represents the pathogenic-enrichment region and the denominator the lower-OR comparator. The latter includes the neutral boundary and opposite-direction association; it is not interpreted as a clinical benignity model without additional evidence. Supplementary Methods S1 gives the complete notation and score definition.

### Implemented and fixed-cutoff formulations

Throughout the score comparison, we restrict attention to valid nondegenerate tables: \(N_1,N_2>0\), \(0<n<N=N_1+N_2\), \(0\leq a\leq N_1\), and \(0\leq b\leq N_2\).

The Rowlands et al. (2024) observed-noncarrier endpoint formulation defines

\[
p_{\mathrm{impl}}(1)=\frac{N_1-a}{N-n}
\]

and, for target odds ratio \(x>1\),

\[
p_{\mathrm{impl}}(x)=
\frac{x(N_1-a)}
{x(N_1-a)+N_2-n+a}.
\]

Both include \(a\). The fixed lower-OR cutoff is \(\pi=N_1/N\). The fixed target cutoff is the probability root of

\[
n(x-1)p^2-[x(N_1+n)+N_2-n]p+xN_1=0.
\]

For the quadratic itself, positive study totals and \(x>0\) give a root in \((0,1)\). Under the stated valid-table conditions and \(x>1\), that root is unique in \((0,1)\), and every distinct second real root is greater than 1. At \(x=1\), the equation reduces to \(p=\pi\). Thus, conditional on fixed \((N_1,N_2,n,x)\), neither cutoff contains the observed allocation \(a\). When \(x\) is estimated from the same row, this conditional statement isolates the cutoff construction but does not make the complete target-selection procedure prospective. Supplementary Methods S2 gives the derivation.

The Rowlands et al. (2024) mixed-table validation combines carrier counts expected at \(p_{\mathrm{impl}}(x)\) with the observed non-carrier row. Because those observed non-carrier counts also define \(p_{\mathrm{impl}}(x)\), the target OR is recovered by cancellation. The mixed-table validation argument is self-confirming and cannot test whether the cutoffs were defined before scoring (Supplementary Methods S3; Supplementary Figure S1).

### Exact finite-sum analysis

Evidence points were mapped to likelihood-ratio cutpoints using the exact powers from the Tavtigian evidence framework [@Tavtigian2018]:

\[
2.08^1,\qquad 2.08^2,\qquad 2.08^4,\qquad 2.08^8.
\]

In decimal form these are \(2.08\), \(4.3264\), \(18.71773696\), and approximately \(350.3536769\), and are displayed as \(2.08\), \(4.3\), \(18.7\), and \(350\). We assigned signed ranks from \(-4\) to \(+4\) using inclusive evidence-point boundaries \(\pm1,\pm2,\pm4,\pm8\); LR \(=1\) mapped to rank zero. All tier assignments used the exact powers and their reciprocals on the LR scale.

The primary finite-sample atlas evaluated five case/control geometries, 15 carrier totals, 14 target odds ratios, and two data-generating regimes, giving 2,100 cells. For each cell, binomial probability mass was summed over every possible case-carrier count. We recorded any implemented-versus-fixed tier change, implemented-only upgrade, implemented-only downgrade, and the median implemented/fixed LR ratio. A frozen Monte Carlo sweep was retained as a reproduction and parity layer rather than as the primary threshold result. The selected-cell pointwise Wilson intervals apply only to that Monte Carlo parity layer, not to the exact atlas probabilities. Supplementary Methods S4 gives the full design. Supplementary Figure S2 shows exact median LR geometry, Supplementary Figure S3 shows examples over the central 99.99% of binomial support, and Supplementary Figure S4 contrasts exact tier-change probabilities between the two data-generating regimes. Supplementary Table S1 lists fixed-target-generated top cells, Supplementary Table S2 lists neutral-generated top cells, and Supplementary Table S3 gives the combined exact ranking.

### Empirical target-rule sensitivity

The empirical source was a frozen panel extraction from the AstraZeneca Centre for Genomics Research PheWAS portal, dataset `6319c068-fd59-46d8-85ee-82d82482eb14`, containing UK Biobank 500k whole-genome sequencing binary-trait results [@Wang2021; @UKBWGSConsortium2025; @AstraZenecaPheWAS2026]. The eligible analysis panel comprised 28 GLR-compatible genes and 49 gene-disease dyads after four prespecified incompatibility exclusions. The full-panel run `full_panel_stage8` is the manuscript source.

The variant and class-burden analysis levels were evaluated separately. The primary counting unit was a unique clinical comparison in its native source table. The primary outcome was an actual Tavtigian-tier change between implemented and fixed-cutoff scores. A one-point-or-greater displacement after clipping evidence points to \(\pm8\) was retained as a secondary diagnostic and was not used for the primary empirical tables.

Seven manuscript-facing target-OR selection rules were evaluated: the observed-row MLE, upper and lower observed-row bounds, half and double the observed-row MLE, a dataset-derived gene/dyad anchor, and a ClinVar external anchor. The upper and lower bounds combine the endpoints of 95% marginal Clopper–Pearson carrier-proportion intervals; they are screening bounds, not a 95% odds-ratio confidence interval (Supplementary Methods S5 and S7). The observed-row MLE target rule remains part of the target-rule sensitivity analysis as a same-row stress test. In that rule, the fixed target cutoff equals \(a/n\), so the comparison isolates the cutoff construction conditional on the selected target; it does not represent independent prospective target specification. The canonical-class and gene-pooled anchor calculations were identical in this dataset and are represented once as the dataset-derived gene/dyad anchor. This target remains internally derived from the same source dataset. ClinVar external-anchor target selection is non-estimable because no compatible full-panel ClinVar carrier table was available.

Each native-rule fraction uses its own target-validity and quality-gated denominator. We therefore also evaluated six estimable rules on common support: the same source comparisons eligible under every included rule. The native fractions describe each operational rule within its eligible set; common-support counts permit paired comparison and may have a different ordering. Target placement was summarized by

\[
D_{\mathrm{obs}}
=
\log_2\left(
\frac{x}{\widehat{OR}_{\mathrm{row}}}
\right).
\]

Supplementary Methods S5 and Supplementary Table S4 give the full definitions and results.

### Cutoff-component, numerical, and formal validation

On the finite, unclipped evidence-point scale, the log score separates into a numerator term determined by the pathogenic-enrichment cutoff and a denominator term determined by the lower-OR cutoff. The two cutoff components are therefore independent of the order of replacement. The retained audit checks both replacement orders with zero identity failures; component comparisons use absolute unclipped magnitudes and leave non-finite rows unassigned (Supplementary Methods S6).

Controlled-target replay recalculated stored scores while supplying the same selected target OR to both methods. The decomposition then recomputed scores with implemented or fixed target and comparator cutoffs in all four combinations. Attribution was restricted to comparisons with an actual tier change. Supplementary Methods S6 and Supplementary Table S5 give the full decomposition.

Log-space beta-tail calculations audited rows vulnerable to floating-point underflow. Tier assignments, tier-change masks, and the secondary clipped evidence-point diagnostic were compared with stored values. Raw log10 LR ratio extrema remain caveated because a censored tail can make the fold magnitude unstable even when the tier remains unchanged. Supplementary Methods S7 and Supplementary Table S6 report this audit.

The formal validation layer verifies algebraic identities, existence and uniqueness of the admissible fixed-cutoff root, and exclusion of a distinct second root from the probability interval. Its formal scope excludes simulation frequencies, empirical phenotype mappings, numerical tail behaviour, and clinical interpretation. Supplementary Methods S8, Supplementary Table S7, and Supplementary Figure S5 define this scope.

### Clinical PS4 evidence-cutoff shift grid

The clinical grid is a filtered subgroup of the native-rule sensitivity analysis. From 13,726 native-rule evaluations with 725 tier changes, restriction to the six clinical source classes retains 9,391 evaluations with 393 changes; the class filter excludes 4,335 evaluations and 332 changes. A subsequent gate requires a finite target gap and finite log scores and evidence points under both formulations and excludes no further evaluations or changes. Cell fractions are conditional on this subgroup (Supplementary Methods S9; Supplementary Table S9).

The clinical PS4 evidence-cutoff shift grid crosses three levels of the nearest log-LR distance of either score to a Tavtigian cutpoint with three bins of target placement relative to the observed OR. The distance is minimized over both fixed and implemented scores and all signed LR cutpoints; near, intermediate, and far bins use boundaries of 0.15 and 0.45 on the log10 scale (Supplementary Methods S9). Cell totals count target-rule evaluations; unique source-comparison counts are also reported because one source comparison can contribute under more than one rule. Overcalls and undercalls are signed-score tier changes relative to the fixed-cutoff reference; changes wholly within nonpositive tiers do not imply gain or loss of positive PS4 evidence strength.

Displayed trajectories are deliberately selected, high-contrast examples chosen to show available mechanisms within each cell. They are illustrative rather than representative and are not used to estimate rates. Supplementary Methods S9 and Supplementary Table S9 give the selection rules, full cell summaries, and displayed rows. Supplementary Table S8 records the empirical analysis layers and interpretation boundaries, and Supplementary Validation Scope defines the claim limits.

## Results

### The 2024 observed-noncarrier cutoffs move with the carrier allocation being scored

Subtracting the fixed lower-OR cutoff \(\pi=N_1/N\) from the implemented cutoff gives

\[
p_{\mathrm{impl}}(1)-\pi
=
-\frac{a-n\pi}{N-n}.
\]

This exact identity establishes the direction and magnitude of the lower-OR cutoff displacement. Case-carrier enrichment relative to \(n\pi\) moves the implemented cutoff downward; depletion moves it upward. The target cutoff also contains \(a\), with equality to its fixed counterpart only at its own expected-allocation anchor. Figure 1 shows both identities and the fixed expected-table construction.

**Table 1. Intended versus implemented PS4 evidence models.**

| Object | Rowlands et al. (2024) formulation | Fixed-cutoff formulation | Evidence implication |
| --- | --- | --- | --- |
| Lower-OR cutoff | \((N_1-a)/(N-n)\) | \(N_1/N\) | implemented cutoff depends on the scored allocation |
| Pathogenic-enrichment cutoff | \(\frac{x(N_1-a)}{x(N_1-a)+N_2-n+a}\) | unique root in \((0,1)\) of the expected-table OR equation | implemented cutoff depends on the scored allocation |
| Validation check | mixed expected/observed table | fully expected-table OR equation | mixed-table target recovery is self-confirming |
| Evidence comparison | regions move with \(a\) | regions fixed conditional on \((N_1,N_2,n,x)\) | fixed regions preserve the intended comparison when \(x\) is prespecified |

![Figure 1. Observed-count-dependent shift in PS4 evidence cutoffs.](figures/main/figure1_endpoint_identity_displacement.png)

### Exact finite sums locate tier changes near evidence cutpoints

The implemented and fixed-cutoff formulations assigned the same tier throughout 1,280 of 2,100 atlas cells. The remaining 820 cells had nonzero tier-change probability on the signed rank scale. Implemented-only upgrades occurred with nonzero probability in 496 cells, downgrades in 592, and both directions in 268.

Under fixed target-cutoff data generation, the maximum any-direction tier-change probability was 0.236263 at \(N_1=1{,}000\), \(N_2=9{,}000\), \(n=800\), and \(x=1.075\); the median implemented/fixed LR ratio was 1.06885. Under neutral-cutoff data generation, the maximum was 0.255308 at \(N_1=1{,}000\), \(N_2=9{,}000\), \(n=1{,}000\), and \(x=1.2\), with median ratio 0.67326. The largest upgrade probability remained 0.218665, whereas the largest downgrade probability was 0.225648. Figure 2 displays upward tier disagreement in the balanced and 1:4 cohorts; the 0.255308 maximum above concerns any-direction disagreement in the neutral-generated 1:9 cohort; Supplementary Tables S1-S3 report any-direction, upgrade, and downgrade probabilities and show that tier changes arise from probability mass crossing a cutpoint, not from a uniformly large LR ratio.

![Figure 2. Finite-sample conditions where cutoff shifts change PS4 evidence strength.](figures/main/figure2_simulation_failure_space_geometry.png)

### Empirical sensitivity depends on target selection, analysis level, and support

Table 2 reports actual tier changes in the full-panel run. On native eligible denominators, the upper-bound observed-row rule produced 127/745 variant-level changes (17.0%) and 217/1,969 class-burden changes (11.0%). The observed-row MLE produced 102/736 (13.9%) and 24/1,934 (1.2%), respectively. The dataset-derived gene/dyad anchor produced 4/598 (0.67%) at variant level and 37/1,279 (2.9%) at class-burden level.

These percentages cannot be read as a simple ranking because target validity changes the eligible rows. On common support, the variant-level upper-bound rule had 11 changes among 317 comparisons, while the other estimable rules each had one or two. At class-burden level, the doubled-MLE rule had 22 changes among 603 comparisons, followed by the dataset-derived anchor with 14 and the upper-bound rule with 13. Figure 3 locates these events by target gap and distance from a cutpoint.

**Table 2. PS4 evidence-strength disagreement by target OR selection rule.**

<!-- BEGIN GENERATED main_table_2 -->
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
<!-- END GENERATED main_table_2 -->

![Figure 3. PS4 evidence disagreement by target OR placement and Tavtigian cutpoint proximity.](figures/main/figure3_empirical_vulnerability_landscape.png)

### Cutoff-component attribution changes with the target rule

Controlled-target replay covered 49,023 evaluations across four source tables and found no stored-value mismatch. At both analysis levels, the lower-OR comparator component was larger in every tier-changing comparison for the observed-row MLE, lower-bound and half-MLE rules: respectively 102, 83 and 19 variant-level changes, and 24, 6 and 6 class-burden changes. Variant-level upper-bound changes were mixed: 69 pathogenic-enrichment and 58 lower-OR-comparator components. The doubled-MLE and dataset-derived anchor splits were 48 versus 1 and 4 versus 0 at variant level, and 51 versus 0 and 32 versus 5 at class-burden level. Class-burden upper-bound changes split 216 versus 1 (Table 3; Figure 4).

**Table 3. Lower-OR-comparator versus pathogenic-enrichment cutoff drivers of disagreement.**

<!-- BEGIN GENERATED main_table_3 -->
| Analysis level | Target-OR selection rule | Tier changes | Pathogenic-enrichment cutoff | Lower-OR comparator cutoff |
| --- | --- | ---: | ---: | ---: |
| variant level | Upper-bound observed-row target | 127 | 69 | 58 |
| variant level | Observed-row MLE target | 102 | 0 | 102 |
| variant level | Lower-bound observed-row target | 83 | 0 | 83 |
| variant level | Doubled-MLE target | 49 | 48 | 1 |
| variant level | Half-MLE target | 19 | 0 | 19 |
| variant level | Dataset-derived gene/dyad anchor | 4 | 4 | 0 |
| class-burden level | Upper-bound observed-row target | 217 | 216 | 1 |
| class-burden level | Observed-row MLE target | 24 | 0 | 24 |
| class-burden level | Lower-bound observed-row target | 6 | 0 | 6 |
| class-burden level | Doubled-MLE target | 51 | 51 | 0 |
| class-burden level | Half-MLE target | 6 | 0 | 6 |
| class-burden level | Dataset-derived gene/dyad anchor | 37 | 32 | 5 |
<!-- END GENERATED main_table_3 -->

Counts identify the larger absolute unclipped cutoff component in each tier-changing comparison. The components are order-independent log-score differences. There are no tolerance ties among the reported tier changes; the ClinVar external-anchor rule remains non-estimable.

![Figure 4. Lower-OR-comparator versus pathogenic-enrichment cutoff drivers of PS4 evidence disagreement.](figures/main/figure4_endpoint_decomposition_phase_plane.png)

The log-space numerical audit covered 2,954 records. It identified 786 records with a single-tail underflow or censored fold magnitude, but no Tavtigian tier or tier-change mismatch and no secondary clipped-diagnostic mismatch. Raw log10 LR ratio extrema remain caveated; the primary tier assignments were stable in the audited records.

### Threshold proximity determines whether a cutoff shift changes PS4 evidence strength

Figure 5 places empirical score movement on one shared LR scale. Across its nine cells, evaluation totals range from 414 to 3,170 and tier-change counts from 1 to 161. Near-cutpoint cells contain both overcalls and undercalls where the target lies just above the observed OR; in far-from-cutpoint cells, most cutoff-induced LR shifts leave assigned PS4 evidence strength unchanged. These are summaries of target-rule evaluations, not prevalence estimates.

![Figure 5. Clinical PS4 evidence-cutoff shift grid on a shared LR scale.](figures/main/figure5_lr_axis_clinical_endpoint_grid.png)

The grid makes the threshold mechanism visible without treating selected trajectories as representative. Displayed examples show implemented movement relative to the fixed score; the cell annotations and Supplementary Table S9 carry the complete denominators.

## Box 1. Clinical interpretation scope

PS4 can become a load-bearing evidence element when other evidence is limited. Figure 5 demonstrates PS4 evidence overcall relative to the fixed-cutoff reference, PS4 undercall, and cutoff shifts that leave assigned evidence strength unchanged. These deliberately selected, high-contrast examples are illustrative rather than representative and are not used to estimate rates.

The labels describe signed-score tier changes relative to the fixed-cutoff score. A change wholly within nonpositive tiers does not imply gain or loss of positive PS4 evidence strength. These are not final variant classifications or estimates of clinical harm. Final ACMG/AMP classification requires all evidence criteria and clinical context, including disease mechanism, inheritance, phenotype fit, segregation, functional evidence, and expert review.

## Discussion

The Rowlands et al. (2024) observed-noncarrier endpoint formulation is intended to assign PS4 evidence strength by comparing observed case/control carrier counts across prespecified pathogenic-enrichment and lower-OR comparator regions; it allows those same observed counts to help define the cutoffs used in that comparison. The lower-OR comparator cutoff dependence has a closed-form identity, and the pathogenic-enrichment-cutoff dependence follows from the published formula. Their clinical relevance is determined by whether the resulting score movement crosses an evidence-strength cutpoint.

The fixed-cutoff repair is deliberately narrow. It retains the carrier-conditional binomial likelihood, integrated score, target OR, and Tavtigian mapping. Conditional on fixed study margins, carrier total, and target OR, it changes only the cutoff definitions. The observed allocation then enters the likelihood but not the compared regions. This distinction is especially important for same-row target rules: holding a row-derived \(x\) fixed between methods gives a valid controlled stress test of cutoff construction, while the target-selection procedure itself remains data-derived.

The exact atlas explains why modest median LR ratios can coexist with appreciable tier-change probabilities. A discrete tier changes whenever sufficient probability mass lies on opposite sides of a cutpoint under the two scores. The atlas consequently reports both directions and uses exact binomial sums at exact computational thresholds. Its result is a finite statement about the declared geometries, carrier totals, target values, and data-generating regimes.

The empirical analysis adds relevance rather than a population incidence estimate. Native-rule fractions answer how often a tier change occurred among rows eligible for that rule. Common support asks a different, paired question and changes the apparent ordering. The divergence between those summaries is informative: target selection alters both the score and the set of comparisons for which scoring is valid. The dataset-derived anchor also remains an internal sensitivity construction, whereas the genuinely external ClinVar target could not be estimated from the available full-panel data.

Figure 5 translates these findings onto the signed-score tier scale. Near a cutpoint, a cutoff shift can change the tier; farther away, even visibly large LR movement may remain within one tier. The selected trajectories demonstrate mechanisms, while the full cell summaries provide the denominators. Changes involving positive tiers concern criterion-level PS4 evidence assignment; wholly nonpositive changes do not imply gain or loss of positive PS4 evidence strength. Neither establishes an unobserved final variant classification.

The practical requirement is direct: continuous PS4 implementations should state the compared parameter regions, define their cutoffs independently of the allocation being scored, and disclose how the target OR was selected. A prespecified external target provides the clearest fixed-cutoff interpretation. Same-row targets can still serve transparent sensitivity analyses, provided their conditional role is stated.

## Limitations

The mathematical result is conditional on the carrier-conditional binomial likelihood and the target-region interpretation used by the Rowlands et al. (2024) observed-noncarrier endpoint formulation. The fixed-cutoff construction is a repair within that framework; it does not establish that every target-OR selection rule is clinically appropriate.

The exact atlas is finite and covers declared geometries rather than every possible study design. The empirical full-panel analysis uses frozen AZ PheWAS summary rows and prespecified quality, phenotype, and target-validity filters. Native denominators differ among target rules, and common-support analysis reduces the evaluated set. Dataset-derived anchors are not independent external evidence, and ClinVar external anchoring was non-estimable.

The analysis measures criterion-level PS4 tier changes, not final ACMG/AMP classification changes, patient outcomes, or population harm. The log-space audit validates tier stability for the evaluated records while leaving extreme log10 LR ratio magnitudes censored where individual beta tails underflow.

## Conclusions

Continuous PS4 likelihood-ratio scoring requires the pathogenic-enrichment and lower-OR regions to retain fixed meanings while an observed carrier allocation is evaluated. In the Rowlands et al. (2024) observed-noncarrier endpoint formulation, both cutoffs depend on that allocation.

A fixed-cutoff formulation restores the intended comparison under the same likelihood by defining the cutoffs without the scored allocation, conditional on fixed margins, carrier total, and target OR. Exact finite-sum and empirical analyses show that the practical consequence is selective: it depends on threshold proximity, target selection, analysis level, and eligibility support.

## Funding

This work was self-funded by the author. Neither the author nor Overdog.AI LTD received external grants, payments, services, or in-kind support for any aspect of this work.

## Competing interests

Chey Loveday contributed to the initial development of the methodology described by @Rowlands2024 and is a coauthor of @Allen2026, which credits contributions to derivation, boundary updating, and Lean4 verification. The author reports no financial competing interests.

## Ethics and consent

This methodological study used simulations and secondary analysis of already openly available aggregate case/control summary statistics from the AZ PheWAS portal under its stated data-use terms. It involved no new participant recruitment, intervention, contact, or collection of identifiable participant information, and no individual-level UK Biobank data were accessed or included. No new participant consent was obtained for this secondary aggregate-data analysis. The work did not involve new human-participant research; no study-specific ethics approval or exemption is claimed.

## Trial registration

Not applicable. This study did not prospectively assign people or groups to a health-related clinical or educational intervention.

## Author contributions

Chey Loveday: Conceptualization, Methodology, Software, Formal analysis, Investigation, Data curation, Visualization, Writing—original draft, Writing—review and editing, and Project administration.

## Acknowledgements

AstraZeneca UK Ltd is acknowledged as the producer of the AZ PheWAS results.

## Clinical use statement

This preprint evaluates a method for assigning PS4 evidence strength. It does not provide variant-specific clinical classifications and is not a substitute for disease-specific ACMG/AMP specifications or expert clinical interpretation.

## Data and code availability

**Data availability.** Simulation inputs and complete permitted derived outputs underlying the analyses are included in the release repository. Empirical case/control summary statistics were obtained from AstraZeneca Centre for Genomics Research PheWAS dataset `6319c068-fd59-46d8-85ee-82d82482eb14`. The [AZ CGR bulk-data landing page](https://public.cgr.astrazeneca.com/BULK-DOWNLOAD/V01/) provides the source access route; access and reuse are subject to the [AZ PheWAS Data License Agreement version 1.2](https://public.cgr.astrazeneca.com/BULK-DOWNLOAD/V01/LICENSE.html), including Research Use Only restrictions and CC BY 4.0 terms for non-restricted uses. No newly generated or source individual-level participant data are released.

**Code availability.** The release repository is private during final author review and medRxiv screening and will be made public immediately after the initial preprint is visibly posted. Repository commit: the public release will be identified by immutable tag `v1.0.0` at [CheyLoveday/ps4-lrcalc-endpoint-public](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public); its GitHub release will be titled “medRxiv v1”. Archive DOI: assigned after archival deposit and added to the versioned record. License: code is MIT; manuscript text and original figures are CC BY 4.0. The repository contains analysis code, frozen input manifests, exact-atlas and permitted summary audit outputs, manuscript sources, generated tables, figure sources, and Pandoc exports. Restricted-data caveat: source AZ PheWAS rows and individual-level UK Biobank data are not redistributed; access to the aggregate source is through the cited AZ portal and its agreement.

## Declaration of generative AI and AI-assisted technologies in the manuscript preparation process

OpenAI Codex and ChatGPT were used to assist with manuscript drafting, organization, figure-contract checks, and repository-based consistency checks. The author reviewed and edited AI-assisted content and takes responsibility for the content of this manuscript.

## Preprint versioning and journal submission disclosure

Preprint status: preprint, not peer reviewed. Preprint version/date: v1, prepared 18 September 2026. Supplement version: v1, paired with this manuscript version. Preprint DOI: assigned by medRxiv on posting. Preprint license: CC BY 4.0. Published article link: to be added following journal publication. Journal submission disclosure: any subsequent journal submission will disclose the preprint record and link it to the published article when available.
