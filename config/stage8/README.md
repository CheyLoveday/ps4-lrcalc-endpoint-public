# Stage 8 Configuration

Stage 8 is rerunnable from `config/stage8/pipeline.yaml`.

Run the default panel32 pipeline:

```bash
make stage8-panel32
```

Run only scoring, using existing prepared inputs and phenotype review files:

```bash
make stage8-panel32 STAGE8_STEPS=score
```

Run one named scoring configuration:

```bash
make stage8-panel32 STAGE8_STEPS=score STAGE8_RUN=candidate_ab_stage8
```

Run the promoted full-panel review assay:

```bash
make stage8-panel32 STAGE8_STEPS=score STAGE8_RUN=full_panel_stage8
```

List configured scoring runs:

```bash
make stage8-list-runs
```

## Swapping Dyads

For publication-locked scoring, edit `config/stage8/dyads.yaml` only after
clinical review.

For full-panel review scoring, edit the `full_panel_stage8.dyads` selector
in `pipeline.yaml` only through a reviewed config change. The current selector
pulls A/B/C usable dyads from
`runs/stage8-panel32/phenotype_audit/clinical_dyad_decision_review.csv`.
Burden and variant rows are reported as parallel measurement layers over the
same gene-disease dyad assay.
Generated run-specific dyad and anchor-policy YAML files are written to:

```text
runs/stage8-panel32/generated_configs/{run_name}/
```

This keeps run-specific generated configs auditable while preserving the
source config as the reviewed entry point.

## Outputs

Each scoring run writes:

```text
runs/stage8-panel32/{output_subdir}/anchor_targets.csv
runs/stage8-panel32/{output_subdir}/scored_variant_wide.csv
runs/stage8-panel32/{output_subdir}/scored_burden_wide.csv
runs/stage8-panel32/{output_subdir}/summary/
runs/stage8-panel32/{output_subdir}/stage8_scoring_run.json
```

The summary directory also includes:

```text
full_panel_summary_table.csv
full_panel_domain_rollup.csv
full_panel_summary_manifest.json
clinical_assay_tables/
```

`stage8_scoring_run.json` records `analysis_status`, `allowed_use`,
`panel_scope`, input row counts, and input sha256 hashes. Treat
`candidate_ab_stage8` as design calibration only. `full_panel_stage8` is the
review-facing assay when its status files report:

- `stage8_scoring_run.json`: `analysis_status=locked_full_panel_manuscript_assay`
  and `allowed_use=manuscript_facing_empirical_assay`
- `summary/clinical_assay_tables/clinical_assay_tables_manifest.json`:
  `analysis_status=locked_full_panel_assay` and
  `allowed_use=manuscript_facing_empirical_assay_table`
- `runs/stage8-panel32/audit/publication_status.json`: `status=PASS`

The promoted scope is 28 GLR-compatible genes and 49 usable dyads. GLA, NF1,
JUP, and PKD1 are excluded from the full-panel headline. The frozen primary run
does not provide a usable full-panel ClinVar carrier table, so ClinVar-only
anchoring is non-estimable unless a future frozen input contract changes that.

Configured run comparisons write under:

```text
runs/stage8-panel32/audit/run_comparisons/
```
