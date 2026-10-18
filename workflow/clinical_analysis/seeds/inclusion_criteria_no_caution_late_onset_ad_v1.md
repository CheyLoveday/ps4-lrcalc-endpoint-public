# Inclusion Criteria: No-Caution Late-Onset AD ACMG Set

Criteria ID: `no_caution_late_onset_reproduction_neutral_ad_v1`

Date: 2026-04-23

## Purpose

Define the primary ACMG-focused analysis set.

This is not a comprehensive ACMG SF v3.2 analysis. It is the most defensible
adult autosomal-dominant subset for an AZ PheWAS / UKB empirical analysis.

## Starting Frame

Use the ACMG SF v3.2 official gene list as provenance/accounting context:

```text
workflow/clinical_analysis/seeds/acmg_sf_v32_official_gene_list_seed.csv
```

The executable clinical-analysis scope is locked to the ten genes in
`clinical_analysis_v1_analysis_subset_probe`. This criteria note must not be
used to expand acquisition, refresh, or analysis beyond that locked snapshot.

## Primary Inclusion Rule

A row enters the headline primary set only if all mandatory criteria are true:

| criterion | required value | operational meaning |
|---|---|---|
| `official_acmg_sf_v32_gene` | `true` | Gene is in the official ACMG SF v3.2 source frame. |
| `is_autosomal_dominant` | `true` | The gene-phenotype row is in the AD analytic frame. |
| `adult_or_late_onset` | `true` | Disease risk is plausibly visible in adult UKB participants. |
| `reproduction_neutral_enough_for_ukb` | `true` | Pathogenic variants do not usually prevent survival to reproductive age or having children before UKB ascertainment. |
| `trigger_only_susceptibility` | `false` | The row is not mainly a pharmacologic/anesthetic/environmental trigger susceptibility. |
| `ukb_adult_population_cohort_fit` | `good` | The phenotype can be coherently represented in UKB/AZ PheWAS. |
| `caution_flag` | `false` | No material concern about depletion, surveillance distortion, phenotype heterogeneity, or anchor incoherence. |
| `phenotype_anchor_expected_in_azphewas` | `true` | A defensible disease-relevant AZ PheWAS anchor is expected. |

If any mandatory criterion is uncertain, the row does not enter the primary
set. Uncertainty maps to `CAUTION_AD`, not to inclusion.

## Decision Classes

Use exactly these analysis decisions:

| decision | primary set | meaning |
|---|---:|---|
| `PRIMARY_LATE_ONSET_AD` | yes | Adult/late-onset AD row with low reproductive-selection concern and no caution flag. |
| `CAUTION_AD` | no | AD row with plausible biological relevance but a material UKB/anchor/ascertainment concern. |
| `EXCLUDE_EARLY_REPRO_AD` | no | AD row excluded for early onset, de novo enrichment, pediatric disease, severe survival bias, or reproductive-selection concern. |
| `EXCLUDE_TRIGGER_ONLY_AD` | no | AD row excluded because the phenotype is mainly trigger-dependent. |
| `EXCLUDE_NON_AD` | no | Official ACMG SF v3.2 gene outside the AD frame. |
| `COMPARISON_ONLY` | no | Old-project or contextual gene not in the declared primary frame. |

## Inclusion Bias Principle

The primary set should prefer easy, defensible rows over maximal coverage.

Rows should be excluded from the headline set if a reviewer could reasonably
argue that UKB is not a clean adult population substrate for that gene-disease
relationship.

## Caution Triggers

A row should be marked `CAUTION_AD` if any of these apply:

| trigger | reason |
|---|---|
| strong prophylactic intervention or surveillance | UKB prevalence and phenotype capture may be distorted. |
| early-onset but not clearly exclusion-level | Adult cohort survival/ascertainment may be biased. |
| high de novo fraction | Inherited adult population carriage may not represent disease mechanism cleanly. |
| broad syndromic architecture | No single AZ PheWAS phenotype is likely to be coherent enough for a headline anchor. |
| strong phenotype heterogeneity | Anchor selection may become arbitrary or unstable. |
| weak or ambiguous AZ PheWAS anchor | Target OR would float free of the declared clinical frame. |
| sex-limited or sex-skewed disease with denominator concerns | UKB case/control structure may require special handling before headline use. |

`CAUTION_AD` rows may be kept in audit tables or sensitivity analyses, but they
must not enter the headline denominator.

## Hard Exclusions

Use hard exclusion rather than caution when the reason is structural:

| exclusion | examples of rationale |
|---|---|
| `EXCLUDE_NON_AD` | AR or XL rows are outside the AD analytic frame. |
| `EXCLUDE_EARLY_REPRO_AD` | Neonatal, pediatric, severe de novo, developmental, or strongly reproduction/survival-biased disease. |
| `EXCLUDE_TRIGGER_ONLY_AD` | Malignant hyperthermia-like rows where the phenotype is mainly triggered exposure susceptibility. |

## Required Review Fields

Every official row must carry:

```text
official_version
official_gene
official_phenotype
official_inheritance
is_autosomal_dominant
adult_or_late_onset
reproduction_neutral_enough_for_ukb
trigger_only_susceptibility
ukb_adult_population_cohort_fit
caution_flag
phenotype_anchor_expected_in_azphewas
analysis_decision
primary_set_eligible
decision_rationale
reviewer
review_date
source_notes
```

## Accounting Requirement

The final accounting table must reconcile the locked clinical-analysis scope
against the provenance frame:

```text
ACMG SF v3.2 provenance genes represented in the locked scope
non-AD exclusions
AD rows reviewed
primary no-caution AD rows
caution AD rows
hard-excluded AD rows
```

No AZ fetch should start from this note. Deterministic analysis uses the frozen
ten-gene snapshot unless live acquisition is explicitly requested.
