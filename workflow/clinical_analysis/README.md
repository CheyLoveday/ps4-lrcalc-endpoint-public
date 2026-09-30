# Clinical Analysis Workflow

This is the clean Snakemake workflow home for the rebuilt clinical analysis.

It supersedes the earlier experimental panel prototype once implemented.

The workflow is **freeze-first**: it starts from frozen source inputs, derives the
subset downstream clinical inputs, and is deterministic unless explicitly switched to
live acquisition mode.

Run the implemented stages with:

```bash
make clinical-analysis RUN_ID=contract-check
```

This specialist command is not part of the public default rebuild. The clean
release retains input contracts and manifests but not the licensed row CSVs or
AZ snapshot payloads. It therefore fails closed until those inputs are obtained
separately under their source terms and verified against the manifests.

The workflow consumes the frozen source-root CSVs below; source acquisition and
freeze promotion are handled by explicit scripts in `scripts/clinical_analysis/`.

For acquisition planning and panel derivation, the workflow is locked to the
ten-gene clinical snapshot: `BRCA1`, `BRCA2`, `PALB2`, `MLH1`, `MSH2`,
`MSH6`, `LDLR`, `MYBPC3`, `HNF1A`, and `MYH7`.

## Current Frozen Clinical Snapshot

The private authorized source workspace used the freeze
`artifacts/source/clinical_analysis_v1/azphewas/clinical_analysis_v1_analysis_subset_probe/`.
Its retained manifests describe successful `glr` and `vlr` AZ PheWAS binary fetches for the locked
ten-gene downstream subset: `BRCA1`, `BRCA2`, `PALB2`, `MLH1`, `MSH2`, `MSH6`,
`LDLR`, `MYBPC3`, `HNF1A`, and `MYH7`.

The Stage 1 and Stage 2 contract paths are:

```text
artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv
artifacts/source/clinical_analysis_v1/az_row_universe_frozen.manifest.json
artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv
artifacts/source/clinical_analysis_v1/anchor_table_frozen.manifest.json
```

Raw AZ payloads for the live fetch are retained locally under
`artifacts/raw/azphewas/clinical_analysis_v1_analysis_subset_probe/` and are
not included in the clean release. The two CSVs above are likewise not
redistributed; only their manifest JSON files and access contract are present.

## Input Root

The workflow consumes frozen source inputs from:

```text
artifacts/source/clinical_analysis_v1/
```

It must not consume:

- `runs/manuscript_derivation/`
- `artifacts/source/azphewas_gene_downloads/`
- `artifacts/source/azphewas_ad_panel/`
- any unmanifested private ACMG SF panel path

Those paths can be used only as comparison or provenance inputs if explicitly
declared.

## First Contract

After authorized inputs are supplied, the first executable stage validates:

```text
artifacts/source/clinical_analysis_v1/freeze_manifest.json
artifacts/source/clinical_analysis_v1/selection_config.yaml
artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv
artifacts/source/clinical_analysis_v1/az_row_universe_frozen.manifest.json
artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv
artifacts/source/clinical_analysis_v1/anchor_table_frozen.manifest.json
artifacts/source/clinical_analysis_v1/acmg_sf_v32_official_reference.csv
artifacts/source/clinical_analysis_v1/acmg_sf_v32_ad_eligibility_review.csv
artifacts/source/clinical_analysis_v1/acmg_sf_v32_inclusion_exclusion_accounting.csv
```

and emit:

```text
runs/{run_id}/inputs/analysis_registry.yaml
runs/{run_id}/inputs/registry/panel_gene_mechanism_table.csv
runs/{run_id}/inputs/registry/panel_exclusion_table.csv
runs/{run_id}/audit/A00_declare_analysis_frame/audit.json
```

## Pipeline Stages (A00-A07)

- `A00_declare_analysis_frame`
  - `runs/{run_id}/inputs/analysis_registry.yaml`
  - `runs/{run_id}/inputs/registry/panel_gene_mechanism_table.csv`
  - `runs/{run_id}/inputs/registry/panel_exclusion_table.csv`
  - `runs/{run_id}/audit/A00_declare_analysis_frame/audit.json`
- `A01_build_azphewas_fetch_plan`
  - `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/fetch_plan.csv`
  - `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/fetch_plan.manifest.json`
- `A02_fetch_azphewas_gene_level`
  - `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/gene_level.csv`
  - `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/gene_level/fetch_manifest.json`
- `A03_fetch_azphewas_variant_level`
  - `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/variant_level.csv`
  - `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/variant_level/fetch_manifest.json`
- `A04_normalize_azphewas_snapshot`
  - `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/snapshot_normalized.csv`
  - `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/snapshot_manifest.json`
- `A05_audit_azphewas_snapshot`
  - `runs/{run_id}/audit/A05_audit_azphewas_snapshot/audit.json`
- `A06_normalize_row_universe`
  - `artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv`
  - `artifacts/source/clinical_analysis_v1/az_row_universe_frozen.manifest.json`
- `A07_build_anchor_table`
  - `artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv`
  - `artifacts/source/clinical_analysis_v1/anchor_table_frozen.manifest.json`

Downstream deterministic stages continue with:

- `admissibility_decisions`
  - `runs/{run_id}/inputs/clinical/admissibility_decisions.csv`
  - `runs/{run_id}/inputs/clinical/admissibility_manifest.json`
- `geometry`
  - `runs/{run_id}/analysis/clinical/geometry_computed.csv`
  - `runs/{run_id}/analysis/clinical/geometry_manifest.json`

## Principle

The workflow starts from the frozen ten-gene AZ PheWAS snapshot. The broader
ACMG SF v3.2 seed remains a reference input for accounting only; deterministic
clinical analysis and acquisition planning do not expand beyond the locked
ten genes.

Filter gates are named `G1` through `G4` in clinical-analysis source material
to avoid collision with manuscript figure IDs `F1` through `F4`.

## Contract Acceptance Criteria

The naming acceptance criteria are declared in
`artifacts/source/clinical_analysis_v1/selection_config.yaml`:

- `AC1_notation_locked`
- `AC2_stage1_artifacts_named`
- `AC3_stage2_artifacts_named`
- `AC4_schemas_locked`
- `AC5_no_row_self_anchor`

## Live Acquisition (not run in default mode)

`config.example.yaml` defaults keep acquisition deterministic by default:

```text
acquisition:
  dry_run: true
  live_api_enabled: false
```

No default commands in this pipeline execute live HTTP calls.

Before any live acquisition, confirm endpoint parity with the old successful
code and manifests:

```text
scripts/acquisition/download_azphewas_genes.py
artifacts/source/azphewas_ad_panel/variant_level/download_manifest.json
scripts/acquisition/fetch_azphewas_collapsing_csv_v2.py
artifacts/source/azphewas_ad_panel/gene_level/fetch_manifest.json
```

For variant-level fetching, the known successful retained manifest used:

```text
dataset_id=6319c068-fd59-46d8-85ee-82d82482eb14
traits_type=binary
model_id=7dd3518d-dbbc-437c-b0d6-af0ade7ca368
model_query_param=collapsing_model_ids
```

A broad HTTP 403 result means the new fetch path needs parity debugging against
that old successful path before anyone concludes that variant-level data are
unavailable.

Live command set for the currently frozen ten-gene snapshot (for reproducible
rerun outside default tests):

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

## Audit Gates

- Acquisition manifest status fields are expected to use explicit values:
  - `success`
  - `source-no-data`
  - `failure`
- All deterministic table outputs use per-stage manifests/audit files as listed above.
- Selection and gating behavior is governed by schema-locked acceptance criteria
  (`AC1`-`AC5`) in `selection_config.yaml`.
