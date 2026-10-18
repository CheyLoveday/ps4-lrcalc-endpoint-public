# Clinical Analysis v1 Source Root

This directory defines the source contract for the clinical-analysis Snakemake
workflow.

Public-release boundary: the clean repository distributes this README,
`freeze_manifest.json`, `selection_config.yaml`, and the two frozen-input
manifest JSON files. It does not distribute the row-universe CSV, anchor-table
CSV, AZ snapshot rows, fetch traces, phenotype registries, or raw payloads.
Those inputs must be obtained separately under their source terms before the
standalone clinical-analysis workflow can execute. The default
`make reproduce` target does not require them; it consumes permitted aggregate
manuscript summaries instead.

The workflow should consume frozen, audited files from this directory, not old
manuscript derivation outputs and not absolute paths outside the repository.

Source inputs are expected to be the frozen stage outputs. Live API extraction in
acquisition stages is not performed here by default.

## Full authorized local layout

```text
artifacts/source/clinical_analysis_v1/
  acmg_sf_v32_official_reference.csv
  acmg_sf_v32_ad_eligibility_review.csv
  acmg_sf_v32_inclusion_exclusion_accounting.csv
  panel_gene_disease_dyads.csv
  panel_curated.csv
  freeze_manifest.json
  selection_config.yaml
  az_row_universe_frozen.csv
  az_row_universe_frozen.manifest.json
  anchor_table_frozen.csv
  anchor_table_frozen.manifest.json
  azphewas_phenotype_registry.csv
  azphewas_phenotype_codebook.csv
  azphewas_phenotype_anchor_terms.csv
  acquisition/
    azphewas_fetch_plan.csv
    azphewas_fetch_plan.manifest.json
    gene_level/gene_level_flattened.csv
    gene_level/gene_level_fetch_manifest.json
    variant_level/variant_level_flattened.csv
    variant_level/variant_level_fetch_manifest.json
```

## Current Status

Planning seed files live under:

```text
workflow/clinical_analysis/seeds/
```

When the authorized row files are installed and their hashes match the retained
manifests, this directory is the deterministic Snakemake input root. In the
clean release it is a fail-closed contract and provenance surface only.

The retained manifests describe the ten-gene AZ PheWAS source lock
`clinical_analysis_v1_analysis_subset_probe`. The broader ACMG SF v3.2 seed is
retained only as provenance/accounting context and must not trigger broader
acquisition, refresh, or analysis work.

The Stage 1 contract now declares the three scoring prerequisites:

- `az_row_universe_frozen.csv`: broad AZ row universe, frozen before masks.
- `anchor_table_frozen.csv`: independent target-OR table; rows must not define
  their own `x_g`.
- `selection_config.yaml`: machine-readable G1-G4 admissibility and display
  gate definitions.

The locked schema ids live in `selection_config.yaml`:

- `az_row_universe_frozen_v1` for `az_row_universe_frozen.csv`.
- `anchor_table_frozen_v1` for `anchor_table_frozen.csv`.
- `admissibility_decisions_v1` for `runs/{run_id}/inputs/clinical/admissibility_decisions.csv`.

`freeze_manifest.json` records the `locked_freeze` state, expected hashes, and
redistribution status. A file marked `not_redistributed` is not expected to be
present in the clean release. The freeze intentionally does not promote old
`runs/manuscript_derivation/` outputs as source input.

## Rules

- Start deterministic clinical-analysis work only after the authorized locked
  ten-gene snapshot has been installed and hash-checked.
- Keep ACMG SF v3.2 seed material as accounting/provenance context only.
- Derive the no-caution late-onset AD primary panel from explicit accounting.
- Keep caution and excluded genes in accounting tables, not the headline
  denominator.
- Keep AZ PheWAS snapshots under `azphewas/{snapshot_id}/`.
- Do not consume `runs/manuscript_derivation/` as source input.
- Do not consume an unmanifested private ACMG SF panel path.
  directly.
- Do not add live acquisition artifacts as source inputs for deterministic stages.

## Contract and Gate Notes

The following acceptance and naming gates remain contract-bound in
`selection_config.yaml`:

- `AC1_notation_locked`
- `AC2_stage1_artifacts_named`
- `AC3_stage2_artifacts_named`
- `AC4_schemas_locked`
- `AC5_no_row_self_anchor`

Acquisition fetch manifests should expose explicit request status values for each
request row:

- `success`
- `source-no-data`
- `failure`
