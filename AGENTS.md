# AGENTS

## Purpose

This repo is a standalone publication workspace for the PS4-LR endpoint analysis.

The repo policy treats `formal/lean/` as the local Lean proof home for this
project. Lean remains a validation layer only, not a source of derivation.

Pipeline outputs are run-centric and deterministic under `runs/{run_id}/`; use
`runs/contract-check/` as the target rebuilt baseline run.

## Working rules

- Keep manuscript-facing materials under `manuscript/`.
- Keep theorem crosswalks, assumption ledgers, theorem cards, and the local
  Lean proof home under `formal/`.
- Keep tracked external source inputs under `artifacts/raw/`.
- Keep frozen sweep inputs and manifests under `artifacts/source/`.
- Keep generated workflow outputs under `runs/{run_id}/`.
- Preserve the run-root layout under `runs/{run_id}/`: `inputs/`, `metrics/`,
  `analysis/`, `quantities/`, `reporter/`, `figures/`, `document/`, `audit/`.
- Keep `runs/contract-check/` as the target rebuilt baseline. Treat
  `runs/manuscript_derivation/` as an optional external companion derivation,
  not as a default-build or public-repository requirement. Do not keep large
  exploratory run folders unless they are referenced by the final pipeline or
  public docs.
- Keep `.dev/plans/` for active rebuild/refactor plans only; do not restore
  `.dev` archive, diagnostic, handoff, or scan-output directories to the public
  tree.
- Keep automation/orchestration in `Snakefile`, `workflow/clinical_analysis/`,
  and `scripts/`. Do not keep archive/graveyard directories in the public repo;
  retire obsolete workflow fragments outside the tracked tree.
- Keep workflow/config contracts aligned: `config/config.yaml`,
  `config/reporting_contract.yaml`, and `manuscript/walkthrough_config.yaml`.
- Use `make reproduce` as the default rebuild contract; use
  `make verify-integrity` to hash-check frozen sweep/Lean inputs and `make test`
  for regression checks.
- Treat `runs/{run_id}/quantities/quantities.json` as the single numeric source
  for manuscript-facing numbers.
- Keep notebook outputs and notebook provenance records under
  `runs/{run_id}/reporter/notebook_outputs/` and
  `runs/{run_id}/reporter/notebook_refs/`; keep notebook-ref validation strict.
- Preserve the truth-label invariant in emitted scalar payloads:
  `u_alt -> alt_fixed/alternative`, `u_null -> null_pi/null`, and paired
  `net_lambda* -> paired/paired`; keep `decision_table.csv` without a `truth`
  column.
- Treat `manuscript/controlled_vocabulary.md` as normative before editing
  manuscript prose or legend/manuscript config text.
- Do not treat Lean as the source of derivation. Describe it as a formal
  validation layer only.
- Do not rerun or redesign the sweep unless a manuscript need specifically
  requires it.
- Keep theorem-backed and simulation-backed claims visibly distinct.

## Scope

In scope:

- manuscript structure
- figure planning
- formal validation crosswalks
- lightweight corroboration scripts
- tracked sweep/dyad handoff artifacts
- local Lean proof-home policy and metadata
- Snakemake reproducibility and integrity verification workflows (`make
  reproduce`, `make verify-integrity`)
- clinical-analysis freeze contracts under `artifacts/source/clinical_analysis_v1/`
  and `workflow/clinical_analysis/` (default dry-run, no live API in baseline)

Out of scope:

- moving the Lean proof home out of this repo
- discovery-style sweep redesign unless explicitly needed
- broad ACMG or Bayesian polemics
- routine regeneration or promotion of frozen sweep/notebook artifacts (for
  example `make regenerate-sweep PROMOTE=1` or `make run-notebooks`) unless
  explicitly requested
- gated heavy rebuild targets (`make reproduce-full FORCE=1`,
  `make rebuild-proofs FORCE=1`) unless explicitly requested
