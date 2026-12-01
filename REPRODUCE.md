# Reproducibility Quickstart

This repository reruns from tracked simulation fixtures, permitted aggregate
empirical summaries, and a small pinned Python toolchain. It does not
redistribute individual-level participant data or the row-level AstraZeneca
PheWAS source export.

Status: private medRxiv release candidate. A clean clone regenerates the
untracked `runs/contract-check/` baseline. The release is verified with
`make reproduce`, `make verify-integrity`, `make test`,
`make release-hygiene`, and the manuscript gates.

## Prerequisites

- `uv` (https://docs.astral.sh/uv/)
- `bash`
- `pandoc` (required for DOCX output; missing pandoc fails loudly)
- LibreOffice (`soffice`) for the scripted tagged-PDF export below; Word's
  accessible-PDF export is an optional alternative.
- Python deps come from `pyproject.toml` via `uv` (includes `papermill` for
  the review notebook surface).
- Optional: `lake` (only needed when rebuilding Lean proofs).

Install the exact locked development environment:

```bash
uv sync --extra dev --locked
```

All Python dependency versions are pinned by `uv.lock`. Deterministic seeds
and analysis settings are recorded in the frozen inputs and run manifests.
The batch figure renderer explicitly uses the noninteractive Agg backend so
contour-label placement does not depend on a desktop plotting backend.

## The default path: `make reproduce`

```bash
make reproduce
```

This is the target command for the rebuilt analytical evidence package. Outputs are:

- `runs/contract-check/document/walkthrough.html`
- `runs/contract-check/document/analysis_package.docx`
- `runs/contract-check/figures/` (9 PNGs)
- `runs/contract-check/quantities/quantities.json`
- `runs/contract-check/reporter/notebook_outputs/`
- `runs/contract-check/reporter/notebook_refs/`
- `runs/contract-check/audit/signoff.json`

The Stage 9A result crosscheck and Stage 7A review package have separate Make
targets. `manuscript/stage7_review_rubric.md` is tracked source, and the Stage 8
publication-status JSON is a frozen aggregate input rather than a default-DAG
output.

For a full output map, see [`RESULTS.md`](RESULTS.md).

`make reproduce` runs the deterministic Snakemake DAG only. It does **not**
regenerate heavyweight upstream analysis and does **not** rebuild Lean proofs.
With the locked environment already installed, it takes about two minutes on
the tested Apple Silicon macOS environment; allow longer for installation or a
different machine.

The analytical DOCX embeds all nine baseline figures. Missing image resources,
Pandoc warnings, or a missing configured style reference fail the build rather
than producing an incomplete document. Its complete reference package is
tracked at `assets/pandoc/reference.docx`; maintainers can regenerate that
internal template with `python -m scripts.pipeline.build_docx_reference
--out-docx assets/pandoc/reference.docx` using the recorded Pandoc version.
This template is separate from the submission-manuscript export route.

## Verifying frozen inputs without a full run

```bash
make verify-integrity
```

Hash-checks the frozen sweep manifest (`artifacts/source/sweep_integrity.json`)
and the Lean source fingerprint (`formal/migration435/source-fingerprint.json`). Use this to
confirm the released inputs match the frozen fixtures declared for the rebuild.
Compiled `.olean` verification is deliberately reserved for
`make rebuild-proofs FORCE=1`.

## Verifying the run

```bash
cat runs/contract-check/audit/signoff.json
```

For the rebuilt baseline, a passing build:

- `signoff.json` has `"status": "PASS"`
- `validation.json` has `"hard_fail_count": 0` and `"document_ready": true`
- 9 figures render
- 17 rendered section-review notebooks exist under `reporter/notebook_outputs/`
- 17 notebook provenance records exist under `reporter/notebook_refs/`
- `quantities.json` has 89 keys, including the Stage 6 atlas and Stage 8
  full-panel empirical-overlay quantities

You can also run `make test` to execute the regression and release-contract
suite. Run it after `make reproduce` for the complete clean-clone check.

```bash
make stage9a-result-crosscheck
```

Runs the result-first audit after `make reproduce`. A passing Stage 9A signoff
means every review-facing quantity is either owned by a stable result object or
explicitly classified as global/config/provenance, and every generated figure,
section, visual node, and notebook provenance record carries stable `result_ids`.

## Heavy / specialist targets

These rerun upstream work the analytical package otherwise treats as frozen, and are
gated by `FORCE=1` so they don't run by accident.

```bash
make reproduce-full FORCE=1
```

Adds two steps to the default pipeline:

1. Re-execute the frozen sweep in scratch and verify manifest parity.
2. Rebuild Lean proofs (`PROOFS=1`) before running the deterministic DAG.

Use this only when the rebuild contracts have been locked and you want a
cold rebuild of the sweep, Lean validation layer, and default DAG. It does not
acquire restricted clinical inputs or run every optional manuscript gate.

```bash
make regenerate-sweep FORCE=1            # scratch rerun + parity check, no mutation
make regenerate-sweep PROMOTE=1 FORCE=1  # also overwrite the canonical sweep dir
```

Use only when you intend to refresh the frozen sweep itself.

```bash
make rebuild-proofs FORCE=1
```

Rebuilds the local Lean proof home (`lake build`) and re-verifies the proof
fingerprints. Useful when working on the proofs themselves.

The optional companion empirical derivation is also gated because its
row-level source inputs are not redistributed:

```bash
make companion-derivation FORCE=1
```

Run it only after acquiring the inputs independently under their source terms.
It is not needed by the default build.

## Build the medRxiv candidate

```bash
make medrxiv-candidate
```

This rebuilds the analytical package, runs the medRxiv manuscript gate, and
exports two separate review files:

- `runs/stage9-manuscript-checks/versions/medrxiv/document/main_manuscript.docx`
- `runs/stage9-manuscript-checks/versions/medrxiv/document/supplementary_material.docx`

Convert the paired DOCXs with the standard-library PDF helper:

```bash
uv run python -m scripts.pipeline.export_manuscript_pdf \
  --main-docx runs/stage9-manuscript-checks/versions/medrxiv/document/main_manuscript.docx \
  --supplement-docx runs/stage9-manuscript-checks/versions/medrxiv/document/supplementary_material.docx \
  --out-root runs/stage9-manuscript-checks/versions/medrxiv/pdf
```

The helper uses `soffice` on `PATH`; add `--soffice` followed by an executable
path to select a specific LibreOffice installation. This preparation used the
external LibreOffice runtime; this repository does not bundle it. Each conversion uses an isolated temporary profile and the
`UseTaggedPDF=true` export filter. The helper rejects failed, missing, empty,
or non-PDF output and records source/output SHA-256 hashes and converter
version in `pdf_export_manifest.json`. Both PDFs must convert successfully
before either delivered PDF is replaced. The helper itself needs only Python's
standard library and LibreOffice.

The output filenames are `main_manuscript.pdf` and
`supplementary_material.pdf`. Microsoft Word's
electronic-distribution/accessibility PDF option remains an alternative.
Inspect every rendered page, validate the exact PDFs, and retain their hashes.
The frozen publication candidates and review records belong under
`manuscript/versions/medrxiv/final/`; ordinary reruns use the ignored run
directory above so they do not overwrite the frozen files. Run:

```bash
make medrxiv-release-check \
  MEDRXIV_MAIN_PDF=runs/stage9-manuscript-checks/versions/medrxiv/pdf/main_manuscript.pdf \
  MEDRXIV_SUPPLEMENT_PDF=runs/stage9-manuscript-checks/versions/medrxiv/pdf/supplementary_material.pdf
```

The release check intentionally fails if either PDF path is omitted or if the
author-only declaration placeholders remain. A passing technical check does
not record final author approval: the author must review the exact files and
declarations and approve deposition in
[`submission_record.md`](manuscript/versions/medrxiv/submission_record.md).
Conversion requests PDF tagging; the PDF validator and page review establish
whether the resulting files satisfy the publication checks.

Release status remains private during final review and medRxiv screening.
The immutable `v1.0.0` tag is planned pending final author approval and
does not yet exist. It will be created privately from the reviewed commit
before deposit; the repository and release will become public immediately
after the initial preprint is visibly posted. Correspondence:
[chey@overdog.ai](mailto:chey@overdog.ai).

## Released-data boundary

The default rebuild uses a summary-only empirical contract. Restricted source
rows are represented by provenance and hash manifests, not silently substituted
or fabricated. See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) and
`artifacts/source/clinical_analysis_v1/README.md` for the access and
redistribution boundary. `PUBLIC_RELEASE_MANIFEST.json` records every file and
SHA-256 digest in the clean-history release repository.
See [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md) for released-variable semantics,
units, and missing-value conventions.

## Review notebooks

```bash
make run-notebooks
```

Executes the per-unit review notebooks (one `.py` per analytical unit,
processed through `papermill`) and emits provenance entries under
`runs/contract-check/reporter/notebook_refs/`. Notebook outputs land in
`runs/contract-check/reporter/notebook_outputs/`. Notebook execution is part of
the default Snakemake DAG, so `make reproduce` includes this output; this
target refreshes only the notebook surface against an existing run.

## Stage 7 content review and package build

```bash
make review-walkthrough
make analysis-package-build
```

`make review-walkthrough` rebuilds the deterministic Stage 7A analytical review
package. It records source hashes and reports `READY_FOR_REVIEW` until
`manuscript/stage7_review_rubric.md` has been applied and
`manuscript/stage7_review_status.yaml` marks every analytical unit reviewed,
sets `manual_review_status: PASS`, and sets `stage7a_signed_off: true`.

In the isolated repository this review uses the released clinical aggregate
and two metadata-only provenance manifests. Its release hash and original-audit
hash are verified; a rate absent from the permitted aggregate is reported as
unavailable, not as zero. The original clinical audit and row payloads are not
redistributed.

The Stage 9E figure-style check likewise distinguishes the public repository
from the full analysis workspace. Public mode verifies the released figure,
metadata and style hashes against `PUBLIC_RELEASE_MANIFEST.json`; it records
the single declared empirical row input as not redistributed. This is frozen
figure/provenance validation, not a claim to have rerun restricted empirical
inputs. Missing ordinary inputs and altered released artifacts still fail.

`make analysis-package-build` then checks the Stage 7A hashes, the
`runs/contract-check` signoff, the Stage 8 publication status, and the required
Stage 6/8 quantity keys before writing `runs/stage7-analysis-package/`.

## Stage 8 full-panel status

```bash
make stage8-panel32 STAGE8_STEPS=score STAGE8_RUN=full_panel_stage8
```

The promoted Stage 8 scope is the `full_panel_stage8` run: 28 GLR-compatible
genes and 49 usable dyads. Its authoritative publication status is
`runs/stage8-panel32/audit/publication_status.json`. The clean release contains
that permitted aggregate status but not the licensed source rows required to
rerun this specialist target. Acquire those rows independently under the source
terms before invoking it. The frozen primary analysis did not contain a usable
full-panel ClinVar carrier table, so ClinVar-only anchoring is recorded as
non-estimable.

## Useful shortcuts

- `scripts/reproduce.sh --help` — direct pipeline entrypoint
- `make results` — print the canonical output paths
- `make clean` — remove `runs/contract-check/` and Snakemake metadata
- `make test` — run the regression suite
- `make terminology-check` — scan selected source, publication table text and
  figure text records using the installed environment, with no data acquisition,
  cloud call, package installation or document/figure rebuild. Missing surfaces
  and an incomplete hash-bound semantic review block the final gate.
- `make release-hygiene` — verify the clean repository closure, hashes,
  secrets/local paths, size limits, and licences

## Environment notes

- `pandoc` is required for DOCX generation; a missing tool fails loudly,
  never silently produces a stub.
- Every default run validates the Lean source tree against
  `formal/migration435/source-fingerprint.json`; compiled `.olean` validation is explicit via
  `make rebuild-proofs FORCE=1`.
- Run `make test` after `make reproduce`. Tests for optional, non-redistributed
  source data report explicit skips when those inputs are absent; the default
  release contract must otherwise pass.
