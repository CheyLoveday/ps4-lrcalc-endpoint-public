# Notebook review surface

This directory contains the notebook review layer. It is **read-only for scientific
values**: notebooks load resolved JSON from `runs/{run_id}/reporter/` and render it
alongside figures and scan outputs. They must not compute quantities into prose.

## Running a notebook

1. Ensure the baseline run exists (`runs/contract-check` by default).
2. Activate the same Python environment used by the pipeline (`uv sync --dev`).
3. Execute all notebooks with the bundled runner:

```bash
uv run python scripts/run_notebooks.py --run-id contract-check
```

4. To execute one notebook in-place with papermill, use the same conversion flow
   via the runner:

```bash
uv run python scripts/run_notebooks.py --run-id contract-check --fail-fast
```

5. Inspect the generated notebook output under `runs/contract-check/reporter/notebook_outputs/` and:
   - `quantities` load log
   - section prose blocks
   - inlined figure tags
   - stray-digit scan report
   - emitted provenance manifest path in `runs/contract-check/reporter/notebook_refs/`

## Runtime API

All notebooks share the same imports:

```python
from notebooks._helpers import (
    emit_refs,
    inline_figure,
    load_tracked_quantities,
    render_section,
    scan_stray_digits,
)
```

- `load_tracked_quantities` validates `runs/{run_id}/quantities/quantities.json`
  via `PS4LR_RUN_ID` (defaults to `contract-check`).
- `render_section` loads the resolved section payload from
  `runs/{run_id}/reporter/sections/{section_id}.json`.
- `inline_figure` returns Markdown image markup for a run-specific PNG.
- `scan_stray_digits` reports tracked, allowlisted, and stray numeric tokens.
- `emit_refs` writes `runs/{run_id}/reporter/notebook_refs/{notebook}.json`.

## Environment variables

- `PS4LR_RUN_ID` (optional): run id to load (default `contract-check`).
