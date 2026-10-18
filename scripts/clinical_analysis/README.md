# Clinical Analysis Scripts

Clinical-analysis-v1 stage implementations live here. The stage set includes explicit
acquisition scripts for AZ PheWAS fetch planning and raw extraction plus downstream
row-level normalization, gate application, and geometry scoring.

All scripts are deterministic in default mode and write structured manifests or
audit records.

Public-release boundary: these implementations and schemas are distributed,
but the licensed AZ row files, normalized snapshot rows, fetch traces, and raw
payloads are not. The standalone clinical workflow fails closed until those
inputs are independently obtained and verified. The default manuscript rebuild
uses permitted aggregate summaries and does not invoke this acquisition path.

## Implemented Stages

| script | role | stable outputs |
|---|---|---|
| `S00_declare_analysis_frame.py` | validate the frozen ACMG review/accounting frame | `runs/{run_id}/inputs/analysis_registry.yaml`, registry tables, `audit/A00_declare_analysis_frame/audit.json` |
| `build_azphewas_fetch_plan.py` | build A01 request plan for the locked ten-gene snapshot, both families (`glr`, `vlr`) | `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/fetch_plan.csv`, `fetch_plan.manifest.json` |
| `fetch_azphewas_gene_level.py` | execute (or dry-run) A02 gene-level AZ PheWAS requests | `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/gene_level.csv`, `gene_level/fetch_manifest.json` |
| `fetch_azphewas_variant_level.py` | execute (or dry-run) A03 variant-level AZ PheWAS requests | `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/variant_level.csv`, `variant_level/fetch_manifest.json` |
| `normalize_azphewas_snapshot.py` | normalize gene/variant AZ payloads into the frozen snapshot schema | `artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/snapshot_normalized.csv`, `snapshot_manifest.json` |
| `audit_azphewas_snapshot.py` | audit snapshot provenance and coverage reconciliation | `runs/{run_id}/audit/A05_audit_azphewas_snapshot/audit.json`, `runs/{run_id}/audit/A05_audit_azphewas_snapshot/reconciliation.csv` |
| `normalize_row_universe.py` | normalize AZ PheWAS candidate rows into the Stage 1 schema | `artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv`, `.manifest.json` |
| `build_anchor_table.py` | freeze the independent Stage 2 anchor table | `artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv`, `.manifest.json` |
| `apply_admissibility.py` | apply locked G1-G4 gates | `runs/{run_id}/inputs/clinical/admissibility_decisions.csv`, `admissibility_manifest.json` |
| `score_geometry.py` | score plug-in vs fixed-margin geometry on admissible rows | `runs/{run_id}/analysis/clinical/geometry_computed.csv`, `geometry_manifest.json` |

The clinical workflow entry point is `workflow/clinical_analysis/Snakefile`.
It consumes the frozen source root and writes run-scoped clinical outputs under
`runs/{run_id}/`.

## Stage Semantics

- **A01 acquisition plan** uses the locked ten-gene analysis set and emits one
  request per gene per family (`glr`, `vlr`) for the selected snapshot.
- **A02/A03 fetchers** are deterministic in default configuration and run in
  dry-run mode unless explicitly disabled. They:
  - produce request-level raw JSON payload captures,
  - produce request-level flattened CSV traces,
  - produce aggregate flattened outputs.
- Fetcher request status is explicitly one of:
  - `success`
  - `source-no-data`
  - `failure`
- This script set does **not** run live API calls by default (`--dry-run` defaults
  to true in acquisition configuration).

## Source snapshot recorded by the retained manifests

The current locked source snapshot is
`clinical_analysis_v1_analysis_subset_probe`, covering the ten predefined
analysis genes: `BRCA1`, `BRCA2`, `PALB2`, `MLH1`, `MSH2`, `MSH6`, `LDLR`,
`MYBPC3`, `HNF1A`, and `MYH7`.

Authorized-workspace source paths (not redistributed in the clean release):

- `artifacts/source/clinical_analysis_v1/azphewas/clinical_analysis_v1_analysis_subset_probe/gene_level.csv`
- `artifacts/source/clinical_analysis_v1/azphewas/clinical_analysis_v1_analysis_subset_probe/variant_level.csv`
- `artifacts/source/clinical_analysis_v1/azphewas/clinical_analysis_v1_analysis_subset_probe/snapshot_normalized.csv`
- `artifacts/source/clinical_analysis_v1/azphewas/clinical_analysis_v1_analysis_subset_probe/snapshot_freeze_manifest.json`
- `artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv`
- `artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv`

The raw payload capture for this snapshot is local under
`artifacts/raw/azphewas/clinical_analysis_v1_analysis_subset_probe/` and is
not included in the clean release. Public checkout contents are limited to the
selection/freeze contracts and permitted manifest records described in
`artifacts/source/clinical_analysis_v1/README.md`.

## Endpoint Parity Requirement

Before changing fetch code or running live acquisition, compare the clinical
fetchers against the older successful acquisition scripts and manifests:

```text
scripts/acquisition/download_azphewas_genes.py
artifacts/source/azphewas_ad_panel/variant_level/download_manifest.json
scripts/acquisition/fetch_azphewas_collapsing_csv_v2.py
artifacts/source/azphewas_ad_panel/gene_level/fetch_manifest.json
```

The retained successful variant-level manifest used:

```text
dataset_id=6319c068-fd59-46d8-85ee-82d82482eb14
traits_type=binary
model_id=7dd3518d-dbbc-437c-b0d6-af0ade7ca368
model_query_param=collapsing_model_ids
outputs=37
errors=0
```

If live variant-level requests fail with HTTP 403 or zero retained rows, do not
conclude that variant-level data are absent until the URL shape, model id,
query parameter, request headers, and manifest status have been compared
against the retained successful path.

## Expected Stage Outputs by Rule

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
  - `runs/{run_id}/audit/A05_audit_azphewas_snapshot/reconciliation.csv`
- `A06_normalize_row_universe`
  - `artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv`
  - `artifacts/source/clinical_analysis_v1/az_row_universe_frozen.manifest.json`
- `A07_build_anchor_table`
  - `artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv`
  - `artifacts/source/clinical_analysis_v1/anchor_table_frozen.manifest.json`
- `apply_admissibility`
  - `runs/{run_id}/inputs/clinical/admissibility_decisions.csv`
  - `runs/{run_id}/inputs/clinical/admissibility_manifest.json`
- `score_geometry`
  - `runs/{run_id}/analysis/clinical/geometry_computed.csv`
  - `runs/{run_id}/analysis/clinical/geometry_manifest.json`

## Live acquisition command pattern (not run)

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

These commands are for explicit live re-runs only and are intentionally not part of
default deterministic stage execution.
