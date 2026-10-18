# Pipeline — Rule Graph and Data Flow

This page describes the Snakemake DAG for turning declared inputs into the
analytical evidence package. Read this when you want to understand *how* the artifacts
in [`RESULTS.md`](RESULTS.md) are produced, or when you need to modify a rule.

Status: rebuilt `runs/contract-check/` baseline available. The public
analytical package is verified by the baseline reproducibility contract, the
Stage 9A result-first crosscheck, the Stage 7A content-review gate, and the
promoted Stage 8 publication-status artifact.

## High-level flow

```
artifacts/source/   manuscript/sections/   formal/theorem_cards/   config/result_registry.yaml
       │                    │                       │
       ▼                    ▼                       ▼
  ┌─────────────────────────────────────────────────────┐
  │             stage_run_inputs                        │
  │   (copies + hashes inputs into runs/{run}/inputs/)  │
  └────────────────────┬────────────────────────────────┘
                       ▼
       ┌────────────────────────────────────────────┐
       │ proof_reference_check  +  compute_summaries│
       │ (Lean validation layer)  (8 metric JSONs)  │
       └────────────────────┬───────────────────────┘
                            ▼
                   build_quantities
            (canonical quantities.json — single
             source of truth for every number;
             ingests locked Stage 6 and Stage 8
             summary/status artifacts)
                            ▼
                   build_manifests
           (figure manifests, section manifests,
              visual_abstract manifest)
                            ▼
   ┌──────────┬──────────────┬──────────────┬─────────────┐
   ▼          ▼              ▼              ▼             ▼
 render_   emit_legends   emit_sections  emit_visual_  emit_
 figure                                  abstract      assertions
 (×9)
   │          │              │              │             │
   └──────────┴───────┬──────┴──────────────┴─────────────┘
                     ▼
              render_document
        (deterministic HTML walkthrough)
                     ▼
              compose_docx
        (pandoc → analysis_package.docx)
                     ▼
            validate_document
            (291 contract checks)
                     ▼
                signoff
        (audit/signoff.json with PASS/FAIL)
                     ▼
              run_notebooks
        (rendered section-review notebooks
         + notebook_refs provenance)
                     ▼
        validate_notebook_refs
        (stray-digits guard)
```

`make stage9a-result-crosscheck` runs after the deterministic DAG. It checks
stable result IDs across the registry, quantities, figure manifests, section
payloads, visual abstract nodes, notebook refs, and active source templates.

## Key invariant

**No rendered sentence containing a number may exist unless that number is
traceable to a current-run quantity object in `quantities.json`.**

This is enforced end-to-end:

1. `build_quantities` is the only writer of `quantities.json`.
2. `build_manifests` reads `quantities.json` and produces figure/section
   manifests that template into prose.
3. `emit_*` rules resolve placeholders strictly from the manifest payloads.
4. `validate_document` cross-checks rendered HTML against `quantities.json`
   and reports any stray numerics.

## Three evidence layers (kept distinct)

1. **Theorem-backed**: algebraic claims validated against the local Lean
   proof home (`formal/lean/`). Lean is a *validation* layer, never a
   derivation source.
2. **Simulation-backed**: deterministic Stage 5 sweep outputs staged under
   `artifacts/source/` and verified by declared manifests.
3. **Atlas-backed**: Stage 6 finite-sample atlas outputs under
   `runs/stage6-failure-atlas/`, including exact lattice, Monte Carlo parity,
   and clinical consequence summaries.
4. **Clinical-overlay**: the promoted Stage 8 `full_panel_stage8` assay under
   `runs/stage8-panel32/` plus the retained companion regime decompositions in
   `runs/manuscript_derivation/`.

## Run-root layout

Every run lives under `runs/{run_id}/` with deterministic subdirs:

```
inputs/      staged copies of source inputs (sweep, config, sections, theorem cards)
metrics/     8 summary JSONs from compute_summaries
analysis/    decision_table.csv
quantities/  quantities.json
reporter/    manifests, legends, sections, assertions, visual abstract
             rendered section-review notebooks and notebook_refs
figures/     PNGs + render metadata
document/    walkthrough.html + analysis_package.docx
audit/       validation.json, signoff.json, stray_digits_report.json
```

## Configuration and contracts

- `config/config.yaml` — main config; validated against `config/config.schema.yaml`.
- `config/reporting_contract.yaml` — declares every figure, legend, section,
  and theorem ref the build must produce; missing entries fail loudly.
- `config/result_registry.yaml` — stable result-object backbone; sections,
  figures, notebooks, tables, and future manuscript numbering are
  representations of these result IDs.
- `manuscript/walkthrough_config.yaml` — title, analytical-unit order,
  review groups, figure placement, visual-abstract structure.

## Side derivations

The Snakefile's optional `decompose_azphewas_regimes` rule reads AZ PheWAS
collapsing CSVs and declared geometry-bridge inputs and writes per-gene regime
JSONs into `runs/manuscript_derivation/`. It is not an input to the manuscript
quantities or the default `make reproduce` contract. Run it only with
`make companion-derivation FORCE=1` when the external inputs are available;
the large outputs are not tracked in the public repository.

`build_quantities` also reads locked Stage 6 and Stage 8 side artifacts:
`runs/stage6-failure-atlas/audit/failure_atlas_signoff.json`,
`runs/stage6-failure-atlas/audit/full_atlas_summary.json`,
`artifacts/source/manuscript_public_v1/clinical_consequences_summary.json`, and
`runs/stage8-panel32/audit/publication_status.json` with the corresponding
full-panel summary and policy files. Those inputs are treated as status-gated
numeric sources, not as free prose literals. The public Stage 6 clinical file
is aggregate-only; row identifiers, phenotype identifiers, and source rows are
not redistributed.

## Where the rule logic lives

- The DAG itself is in the root `Snakefile`.
- Build/render/emit modules live under `scripts/pipeline/` and are invoked as
  `python -m scripts.pipeline.<name>` from the rule shell commands.
- Integrity, document, fingerprint, and signoff guards live under
  `scripts/validators/` (`verify_sweep_integrity`, `verify_lean_fingerprint`,
  `proof_reference_check`, `validate_document`, `signoff_run`,
  `validate_notebook_refs`, plus standalone validator scripts).
- Source acquisition / extraction helpers live under `scripts/acquisition/`.
- Heavyweight optional reruns (sweep regeneration, profile-run workpack
  runners) live under `scripts/heavy/`.
- Shared helpers (`pipeline_common.py`, `_audit.py`) live at the top of
  `scripts/` so every subpackage can `from scripts.pipeline_common import …`.
- The private source workspace contains compatibility and retired exploratory
  scripts under `scripts/legacy_current/`; the clean release retains only the
  gatekeeper implementation required by the public compatibility wrapper.

## Companion specifications

- [`workflow/clinical_analysis/leaky_boundary_demo_spec.md`](workflow/clinical_analysis/leaky_boundary_demo_spec.md)
  — freeze-first pipeline specification for the AZ PheWAS / ACMG SF v3.2 AD
  observed-count-dependent cutoff demonstration. Defines the row universe, notation, gates, and stage
  contracts that the clinical-analysis workflow targets.
