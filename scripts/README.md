# Scripts

This directory holds the build, validation, and acquisition code for the
PS4-LRCalc endpoint-analysis pipeline. Each subpackage has a focused role:

- `pipeline/` — active build/render/emit modules invoked by the root
  `Snakefile` DAG (compute summaries, build quantities, render figures, emit
  legends/sections/assertions, render document, compose docx,
  decompose AZ PheWAS regimes, reproduce orchestration, etc.).
- `validators/` — integrity, document, fingerprint, and signoff guards
  (`verify_sweep_integrity`, `verify_lean_fingerprint`, `validate_document`,
  `signoff_run`, `validate_notebook_refs`, plus standalone numeric / property
  / contour checks).
- `acquisition/` — source acquisition and extraction helpers
  (`download_*`, `fetch_*`, `extract_*`).
- `heavy/` — optional rerun-heavy work behind explicit `FORCE=1` gates: sweep
  regeneration, the `ps4lr_profile_run` workpack runners, sweep planning.
- `legacy_current/` — private-workspace compatibility and retired exploratory
  scripts. The clean release retains only the implementation delegated to by
  the public `run_gatekeeper.py` wrapper.
- `clinical_analysis/` — clinical-analysis-v1 stage implementations for the
  freeze-first AZ PheWAS workflow.
- `pipeline_common.py`, `_audit.py` — shared helpers; every subpackage can
  import via `from scripts.pipeline_common import ...`.
- `run_notebooks.py` — CLI entrypoint for executing the section review
  notebooks (matches `make run-notebooks`).
- `run_gatekeeper.py` — compatibility CLI for the supplementary audit
  gatekeeper scaffold.
- `reproduce.sh` — top-level shim that delegates to `pipeline/reproduce.sh`.
