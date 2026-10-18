# Stage 7A Analytical Review Rubric

This rubric governs human review of the analytical evidence package. It is not a
journal-manuscript signoff, and it does not assign main-text versus supplement
placement.

## Review Inputs

Use these artifacts as the review basis:

- `runs/stage7-analysis-review/document/walkthrough.html`
- `runs/stage7-analysis-review/audit/signoff.json`
- `runs/stage7-analysis-review/audit/content_findings.json`
- `runs/stage9-result-crosscheck/audit/signoff.json`
- `config/result_registry.yaml`
- `runs/contract-check/quantities/quantities.json`
- `manuscript/controlled_vocabulary.md`

## Per-Unit Decision

For each analytical unit, inspect the rendered text, linked result IDs, quantity
references, theorem hints, figures, and claim type. Record one of these statuses
in `manuscript/stage7_review_status.yaml`:

- `needs_author_review`: default; no decision recorded yet.
- `needs_revision`: the unit is conceptually correct but requires edits before
  package signoff.
- `hold`: the unit should not proceed into the gated package without a scoped
  decision or replacement.
- `signed_off`: the unit is acceptable for the gated analytical package.

Use `signed_off` only when the unit keeps theorem-backed, simulation-backed,
atlas-backed, and clinical-overlay claims distinct; every quantitative statement
is traceable to current-run quantities; and the wording follows
`manuscript/controlled_vocabulary.md`.

## Content Findings

The Stage 7A content findings are integration requirements, not waivers. Before
final package build, verify that:

- both Stage 6 top-discordance regimes are represented;
- MYH7 concentration is reported with row-denominator context;
- the Stage 6 Monte Carlo parity sampling rule is disclosed;
- Stage 6/7 numeric registry coverage is present before drafting interpolation.

## Stage 7A Signoff Conditions

Only flip `stage7a_signed_off` to `true` after all of the following are true:

- `runs/contract-check/audit/signoff.json` reports `PASS`;
- `runs/stage9-result-crosscheck/audit/signoff.json` reports `PASS`;
- `runs/stage7-analysis-review/audit/signoff.json` has automated status `PASS`;
- every analytical unit in `manuscript/stage7_review_status.yaml` is
  `signed_off`;
- `manual_review_status` is set to `PASS`;
- no content finding is being waived silently.

After editing review statuses, rerun `make review-walkthrough` so the source
hash manifest and review signoff capture the exact reviewed state.

## Later Manuscript Work

The actual manuscript comes after Stage 7A content signoff. Stage 9B-level work
will then decide final figure/table numbering, main versus supplement placement,
reference order, callout order, and final manuscript sentence-to-result mapping.
