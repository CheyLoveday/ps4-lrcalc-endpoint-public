# Results — Where to Look

This page maps the output of the rebuilt endpoint-analysis pipeline so a reader,
reviewer, or auditor can navigate without reading the build logic. The target
run id is `contract-check`; the rebuilt baseline is rooted at
`runs/contract-check/`.

Status: the generated baseline is not stored in the clean release checkout.
Run `make reproduce` to create the `runs/contract-check/` outputs mapped below.

## At a glance

For the rebuilt `make reproduce` contract:

| Artifact | Path |
|---|---|
| Analytical review HTML | `runs/contract-check/document/walkthrough.html` |
| Analytical package DOCX | `runs/contract-check/document/analysis_package.docx` |
| Top-level signoff | `runs/contract-check/audit/signoff.json` |
| Validation detail | `runs/contract-check/audit/validation.json` |
| Stray-digits report | `runs/contract-check/audit/stray_digits_report.json` |
| Canonical numeric source | `runs/contract-check/quantities/quantities.json` |
| Assertions ledger | `runs/contract-check/reporter/assertions.jsonl` |
| Rendered section-review notebooks | `runs/contract-check/reporter/notebook_outputs/*.out.ipynb` |
| Notebook provenance records | `runs/contract-check/reporter/notebook_refs/*.json` |
| Theorem crosswalk | `runs/contract-check/inputs/formal/theorem_crosswalk.{md,json}` |
| Proof reference summary | `runs/contract-check/inputs/formal/proof_reference_summary.{md,json}` |
| Stage 9A result-first signoff | `runs/stage9-result-crosscheck/audit/signoff.json` |
| Stage 7A content-review signoff | `runs/stage7-analysis-review/audit/signoff.json` |
| Stage 7A human-review rubric | `manuscript/stage7_review_rubric.md` |
| Stage 8 publication status | `runs/stage8-panel32/audit/publication_status.json` |

The rebuilt signoff payload reports `"status": "PASS"` when complete, and
`validation.json` should show `"hard_fail_count": 0`. The canonical numeric
source contains 89 registry keys, including Stage 6 atlas and Stage 8
full-panel empirical-overlay quantities.

The Stage 9A result-first signoff reports `"status": "PASS"` when every
review-facing quantity, figure, section, visual node, and notebook provenance
record is linked to stable result IDs rather than order-dependent figure or
section numbers.

The Stage 7A signoff is intentionally `READY_FOR_REVIEW` until the rubric has
been applied and `manuscript/stage7_review_status.yaml` records human signoff.

## Figures and section payloads

Figure filenames below are compatibility output stems for locating generated
files. They are not scientific identifiers and are not final manuscript figure
numbers. The authoritative identity layer is `config/result_registry.yaml`
plus each generated manifest's `stable_id` and `result_ids`.

```
runs/contract-check/
  figures/
    figure01_clare_check.{png,render.json}
    figure02_boundary_leak.{png,render.json}
    figure03_fixed_boundary_replacement.{png,render.json}
    figure04_distortion_geometry.{png,render.json}
    figure05_upgrade_burden.{png,render.json}
    figure06_null_harm.{png,render.json}
    figure07_net_distortion.{png,render.json}
    figure08_replicate_divergence.{png,render.json}
    figureS01_leak_residual_validation.{png,render.json}

  reporter/
    legends/                 # one JSON per figure
    manifests/               # per-figure render manifests
    sections/                # rendered analytical-unit payloads (one JSON per unit id)
    section_manifests/       # per-unit build manifests
    notebook_outputs/        # rendered section-review .out.ipynb files
    notebook_refs/           # provenance records for rendered notebooks
    document_manifest.json   # overall document structure
    visual_abstract.json     # rendered visual-abstract payload
    visual_abstract_manifest.json
    assertions.jsonl         # numeric assertions tying prose to quantities.json
```

## Metrics and analysis

```
runs/contract-check/
  metrics/
    params.json                       # canonical parameter snapshot
    tier_distortion_summary.json
    null_side_summary.json
    lr_geometry_summary.json
    net_distortion_summary.json
    replicate_divergence_summary.json
    leak_residual_summary.json
    worst_regimes_summary.json

  analysis/
    decision_table.csv                # full per-cell sweep decision table
```

## Inputs (staged for the run)

The pipeline copies declared inputs into a per-run directory so every run is
self-contained. These are derived from `artifacts/source/` and the
review-unit sources in `manuscript/sections/` at run time.

```
runs/contract-check/inputs/
  config/                  # walkthrough_config + reporting_contract used in this run
  manuscript/sections/     # review-unit sources used for this build
  formal/                  # crosswalk, proof reference summary, fingerprint OK files
  formal_source/           # theorem cards + Lean module map
  sweep/                   # frozen sweep_grid.csv + sweep_manifest.json
  analysis_source/         # frozen run_sweep.py
  integrity/               # sweep_integrity.ok marker
  staged.json              # manifest of every staged file with hashes
```

## Optional companion derivations (real-world anchors)

An explicit opt-in target can emit regime decompositions for cancer/cardio
anchors used as interpretive overlays:

```
runs/manuscript_derivation/
  {gene}_regime_decomposition.json     # per-gene regime payload
  all_genes_regime_rowwise.csv         # combined rowwise decomposition
  gene_target_population_summary.json
  clingen_vcep_anchor_panel.json
  vcep_tier_consequences.json
```

Run `make companion-derivation FORCE=1` only when its external source inputs
are available. This companion does not feed manuscript quantities and is not
part of the default build or public checkout. Fixed source inputs for the
deterministic manuscript DAG live under `artifacts/source/`; large exploratory
run roots are not part of the public output map.

## Stage 6 and Stage 8 promoted artifacts

The review-facing Stage 6 atlas and Stage 8 clinical overlay remain
separate evidence layers, but their review-facing numerics are ingested
through `runs/contract-check/quantities/quantities.json`.

```
runs/stage6-failure-atlas/
  audit/failure_atlas_signoff.json
  audit/full_atlas_summary.json

artifacts/source/manuscript_public_v1/
  clinical_consequences_summary.json

runs/stage8-panel32/
  audit/panel32_input_contract.json
  audit/publication_status.json
  full_panel_stage8/stage8_scoring_run.json
  full_panel_stage8/summary/full_panel_summary_manifest.json
  full_panel_stage8/summary/s2_policy.json
  full_panel_stage8/summary/clinical_assay_tables/
```

The promoted Stage 8 scope is `full_panel_stage8`: 28 GLR-compatible genes and
49 usable dyads. GLA, NF1, JUP, and PKD1 are excluded from the full-panel
headline. The frozen primary Stage 8 inputs do not include a usable full-panel
ClinVar carrier table, so ClinVar-only anchoring is reported as
non-estimable rather than as an informative sensitivity result.

## Quick verification

```bash
cat runs/contract-check/audit/signoff.json
```

For the rebuilt baseline, a passing run shows `"status": "PASS"`. To recheck declared
input integrity without running the pipeline, use `make verify-integrity`.
