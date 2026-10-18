# AZ PheWAS Phenotype Registry Schema

Date: 2026-04-23

## Purpose

Create a declared phenotype metadata dataset for AZ PheWAS / UKB coding.

Phenotype metadata should not be inferred ad hoc inside anchor-selection or
scoring scripts. Every anchor and every row-level coherence flag should join to
a declared phenotype registry.

## Why This Is Needed

AZ PheWAS rows carry phenotype metadata as fields such as:

```text
phenotype_id
phenotype_name
category_name
category_short_name
```

The `phenotype_name` field also embeds coding information, for example:

```text
41202#I249#Acute ischaemic heart disease unspecified
Union#I49#Other cardiac arrhythmias
Union#Block N30-N39#N30-N39 Other diseases of urinary system
40006#C021#Malignant neoplasm: Border of tongue
20002#1220#Diabetes
```

Those strings mix UKB field IDs, union phenotypes, ICD-10-like codes, ICD block
labels, cancer-registry fields, self-report fields, and category labels. The
pipeline needs to parse and audit these once, then consume the parsed registry.

## Source Fields Observed Locally

From local AZ gene-level collapsing rows:

```text
gene
traits_type
phenotype_id
phenotype_name
category_name
category_short_name
ancestry
collapsing_model
p_value
samples
cases
controls
case_frequency
control_frequency
odds_ratio
odds_ratio_lci
odds_ratio_uci
n_cases_with_qv
n_controls_with_qv
```

From local AZ variant-level rows:

```text
phenotype_id
phenotype_name
category_id
category_name
category_short_name
ancestry
```

Observed local gene-level snapshot summary, for schema design only:

| property | value |
|---|---:|
| unique `phenotype_id` plus `phenotype_name` pairs | 10,165 |
| common encoded prefixes | `Union`, `41202`, `20002`, `40002`, `40006`, `40001`, `40011`, `20001` |
| common categories | Musculoskeletal, Neoplasms, Digestive, Cardiovascular, Lab findings |

These counts come from old local artifacts and are not primary manuscript
numbers.

## Registry Output

The frozen workflow source should contain:

```text
artifacts/source/clinical_analysis_v1/azphewas_phenotype_registry.csv
artifacts/source/clinical_analysis_v1/azphewas_phenotype_codebook.csv
artifacts/source/clinical_analysis_v1/azphewas_phenotype_anchor_terms.csv
```

Planning templates live under:

```text
workflow/clinical_analysis/seeds/
```

## `azphewas_phenotype_registry.csv`

One row per unique AZ phenotype identifier/name pair.

Required columns:

```text
phenotype_registry_id
source
source_snapshot_id
phenotype_id
phenotype_name
category_id
category_name
category_short_name
az_prefix
ukb_field_id
az_code_token
coding_system_guess
icd10_code
icd10_block
icd10_chapter
phenotype_label
is_union_phenotype
is_block_phenotype
is_leaf_phenotype
is_self_report
is_hospital_inpatient
is_cancer_registry
is_death_registry
is_operation_code
anchor_search_allowed
anchor_search_notes
parse_status
parse_notes
source_file
source_sha256
```

## Parse Rules

### General Tokenization

Split `phenotype_name` on `#`.

Examples:

| phenotype name | prefix | code token | label |
|---|---|---|---|
| `41202#I249#Acute ischaemic heart disease unspecified` | `41202` | `I249` | `Acute ischaemic heart disease unspecified` |
| `Union#I49#Other cardiac arrhythmias` | `Union` | `I49` | `Other cardiac arrhythmias` |
| `Union#Block N30-N39#N30-N39 Other diseases of urinary system` | `Union` | `Block N30-N39` | `N30-N39 Other diseases of urinary system` |
| `40006#C021#Malignant neoplasm: Border of tongue` | `40006` | `C021` | `Malignant neoplasm: Border of tongue` |

### Prefix Semantics

Initial prefix map:

| prefix | likely meaning | notes |
|---|---|---|
| `Union` | AZ union phenotype | combines underlying UKB coding sources; may be leaf or block |
| `41202` | UKB hospital inpatient ICD diagnosis source | ICD-like code token |
| `40001` | UKB death cause source | verify exact UKB field semantics before manuscript use |
| `40002` | UKB death cause source | verify exact UKB field semantics before manuscript use |
| `40006` | UKB cancer registry histology/site source | ICD-like or cancer-registry code token |
| `40011` | UKB cancer registry source | verify exact UKB field semantics before manuscript use |
| `20001` | UKB self-reported cancer code | non-ICD phenotype coding |
| `20002` | UKB self-reported non-cancer illness code | non-ICD phenotype coding |

The exact UKB field semantics must be checked against UKB documentation before
manuscript methods text is finalized. The registry should keep these as
declared source-field IDs, not silently collapse them to ICD-10.

### ICD-10 Normalization

When `az_code_token` looks like an ICD-10 code:

- keep original token in `az_code_token`;
- create normalized code in `icd10_code`;
- do not insert punctuation unless a deterministic rule is declared;
- derive `icd10_chapter` from first letter only for broad grouping;
- set `coding_system_guess=ICD10_like`.

When token begins with `Block `:

- set `is_block_phenotype=true`;
- set `icd10_block` to the block span;
- leave `icd10_code` blank.

When prefix is `20001`, `20002`, or another UKB field without ICD semantics:

- set `coding_system_guess=UKB_field_code`;
- leave `icd10_code` blank unless a separate documented mapping exists.

## `azphewas_phenotype_codebook.csv`

One row per observed prefix/source coding system.

Required columns:

```text
az_prefix
source_name
source_description
coding_system
is_icd10_like
is_union_source
requires_external_ukb_lookup
manuscript_safe_label
notes
```

## `azphewas_phenotype_anchor_terms.csv`

One row per panel row and expected phenotype concept.

Required columns:

```text
panel_row_id
gene
disease_label
anchor_concept_id
anchor_concept_label
preferred_icd10_codes
preferred_icd10_blocks
preferred_az_prefixes
positive_match_terms
negative_match_terms
allow_union
allow_block
allow_self_report
anchor_match_priority
notes
```

This table keeps disease-specific anchor expectations separate from the raw AZ
phenotype registry.

## Hard Gates

S00/S01 should fail unless:

- phenotype registry exists and is hashed;
- every AZ row phenotype joins to one registry row;
- every anchor-selection candidate carries parsed phenotype metadata;
- every primary panel row has at least one declared anchor concept;
- ICD-like parsing errors are counted and exposed;
- no anchor is selected using raw substring matching alone.

## Non-Goals

Do not overclaim exact ICD-10 semantics for every AZ phenotype name. Some
phenotypes are UKB field codes, union constructs, self-report codes, cancer
registry codes, or block-level groupings. The registry should preserve this
heterogeneity rather than flattening it away.
