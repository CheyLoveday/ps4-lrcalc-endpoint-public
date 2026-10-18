# Supplementary Source Layer

The active supplementary source is `supplementary_material.md`, coordinated by
`../manuscript_manifest.yaml`. It contains Supplementary Methods S1-S9,
Supplementary Figures S1-S5, Supplementary Tables S1-S9, and the supplementary
validation-scope section used by the Stage 9 manuscript assembly checks.

The former `manuscript/supplementary/steps/` scaffold was a historical planning
surface with unfinished placeholders and an obsolete non-passing health report.
It is not part of the current manuscript-facing assembly layer. Current
pipeline provenance lives in:

- `runs/contract-check/inputs/`
- `runs/contract-check/reporter/`
- `runs/contract-check/audit/`
- `runs/stage6-failure-atlas/audit/`
- `runs/stage8-panel32/audit/publication_status.json`
- `runs/stage9-manuscript-checks/`
