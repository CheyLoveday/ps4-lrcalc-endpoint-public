# Manuscript Source Layer

Start here for the manuscript sources included in the clean release candidate.
The medRxiv main text and shared supplement are the intended submission pair;
the full technical and JCE variants are separate source versions, not additional
deposited manuscripts.

- [medRxiv main manuscript](versions/medrxiv/main_manuscript.md) and
  [shared supplementary material](supplementary/supplementary_material.md)
- [Manuscript manifest](manuscript_manifest.yaml) and
  [version contracts](manuscript_versions.yaml), which select the source and
  figure inputs for each manuscript version
- [Main figure captions](figure_captions.md),
  [figure package manifest](figures/figure_package_manifest.json), and
  [figure style guide](figure_style_guide.md)
- [Formal validation layer](formal_validation_layer.md) and
  [theorem-to-figure map](theorem_to_figure_map.md)
- [Preparation review](versions/medrxiv/preparation_review_20260913.md),
  [medRxiv prepublication checklist](versions/medrxiv/prepublication_checklist.md),
  and [submission record](versions/medrxiv/submission_record.md); preparation
  records are not author approval or evidence of deposition
- [Reproduction instructions](../REPRODUCE.md), including the paired DOCX/PDF
  export and exact-file validation commands

Prepared document candidates and their hash manifests are under
`versions/medrxiv/final/`. Versioned and generated Markdown figure destinations
use the publication exporter's resource search path, not necessarily the
Markdown file's own directory. Use the documented exporter to render them;
the generated self-contained HTML and DOCX/PDF candidates embed the figures.
Viewing source Markdown directly on GitHub is not the document-layout check.

Rendered walkthrough output is canonical only at:

- `../runs/contract-check/document/walkthrough.html`

Do not keep a second rendered HTML copy under `manuscript/`.

Source contract for the walkthrough:

- ordering, reader-facing titles, and figure placement live in
  `walkthrough_config.yaml`
- baseline section blocks live in `sections/*.md`
- numeric-bearing rendered section text may be overridden by
  `config/reporting_contract.yaml`; this keeps review-facing numbers
  resolved from `runs/{run_id}/quantities/quantities.json`
- analytical units are required to contain all four labeled blocks:
  `problem`, `method`, `result`, and `discussion`
- the renderer should be treated as authoritative for structure checks; fix the
  source markdown or config, not the HTML artifact
- Stage 9B checks final manuscript placement, terminology, callout order,
  citations, generated empirical tables, and packaged figure outputs with
  `make stage9b-manuscript-checks`
- Stage 9E checks the promoted `main_redesign_v2` figure review pack against
  `figure_style_guide.md` and `figure_captions.md` with
  `make stage9e-figure-style-check`
- Source-worktree planning files and the local release tracker are intentionally
  excluded from the clean public export. Use the included preparation and
  submission records above; historical checkmarks are not release evidence for
  the final deposited files.
