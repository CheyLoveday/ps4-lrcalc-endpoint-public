# Clinical Analysis Planning Data

This directory holds seed/reference inputs for locking the clean clinical
analysis workflow.

These files are planning inputs, not generated run outputs. The current clinical
analysis source lock is the ten-gene AZ PheWAS snapshot:

- `BRCA1`, `BRCA2`, `PALB2`, `MLH1`, `MSH2`, `MSH6`, `LDLR`, `MYBPC3`,
  `HNF1A`, and `MYH7`.
- Keep the broader ACMG SF v3.2 seed as a reference input for accounting only.
- Keep acquisition data and raw API payload artifacts outside `artifacts/source/clinical_analysis_v1/`.

Once locked, the Snakemake workflow should consume frozen copies from:

```text
artifacts/source/clinical_analysis_v1/
```

## Files

| file | role |
|---|---|
| `acmg_sf_v32_official_gene_list_seed.csv` | ACMG SF v3.2 reference seed used for accounting; active acquisition is locked to the ten-gene snapshot |
| `inclusion_criteria_no_caution_late_onset_ad_v1.md` | human-readable inclusion/exclusion criteria for the primary panel |
| `selection_criteria_no_caution_late_onset_ad_v1.yaml` | primary inclusion/exclusion rule for the conservative ACMG-focused AD panel |
| `acmg_sf_v32_ad_eligibility_review_template.csv` | row-level review template consumed before panel derivation |
| `azphewas_phenotype_registry_schema.md` | schema and parse rules for AZ phenotype metadata, ICD-like tokens, and UKB field prefixes |
| `azphewas_phenotype_registry_template.csv` | row-level phenotype registry template |
| `azphewas_phenotype_codebook_seed.csv` | initial codebook for observed AZ phenotype prefixes |
| `azphewas_phenotype_anchor_terms_template.csv` | panel-row anchor concept template for phenotype matching |

## Rule

Do not start the new analysis from the old curated 54-gene CSV. Deterministic
clinical analysis uses the frozen ten-gene AZ PheWAS snapshot.

## Acquisition Policy

By default, deterministic clinical-analysis stages do not call external APIs.
Default config is dry-run/frozen mode:

```text
acquisition:
  dry_run: true
  live_api_enabled: false
```

For reproducibility, live API commands are documented here for explicit
operator-triggered acquisition only:

Use the currently frozen ten-gene snapshot id below.

```bash
uv run python -m scripts.clinical_analysis.build_azphewas_fetch_plan \
  --official-seed-csv workflow/clinical_analysis/seeds/acmg_sf_v32_official_gene_list_seed.csv \
  --snapshot-id clinical_analysis_v1_analysis_subset_probe \
  --traits-type binary \
  --base-url https://azphewas.com \
  --plan-out artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/fetch_plan.csv \
  --manifest-out artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/fetch_plan.manifest.json

uv run python -m scripts.clinical_analysis.fetch_azphewas_gene_level \
  --snapshot-id clinical_analysis_v1_analysis_subset_probe \
  --traits-type binary \
  --base-url https://azphewas.com \
  --plan-csv artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/fetch_plan.csv \
  --output-root artifacts/raw/azphewas/{snapshot_id}/gene_level \
  --out-csv artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/gene_level.csv \
  --manifest-out artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/gene_level/fetch_manifest.json \
  --no-dry-run

uv run python -m scripts.clinical_analysis.fetch_azphewas_variant_level \
  --snapshot-id clinical_analysis_v1_analysis_subset_probe \
  --traits-type binary \
  --base-url https://azphewas.com \
  --plan-csv artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/fetch_plan.csv \
  --output-root artifacts/raw/azphewas/{snapshot_id}/variant_level \
  --out-csv artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/variant_level.csv \
  --manifest-out artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/variant_level/fetch_manifest.json \
  --no-dry-run
```
