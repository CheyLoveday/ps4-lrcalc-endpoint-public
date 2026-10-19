# PS4-LRCalc Endpoint Analysis

Observed-count-dependent cutoffs can change criterion-level PS4 evidence
strength relative to the fixed-cutoff reference under the same likelihood.
This publication companion separates conditional algebra, finite statistical
computation, empirical sensitivity and numerical audit evidence. It does not
estimate final variant classifications, patient outcomes or population harm.

## Start here

| Route | Read |
| --- | --- |
| Paper and supplements | [Main PDF](manuscript/versions/medrxiv/final/main_manuscript.pdf), [scientific supplement PDF](manuscript/versions/medrxiv/final/supplementary_material.pdf), [formal-assurance PDF](manuscript/versions/medrxiv/final/ps4lr_formal_assurance_v1.pdf) |
| Reader guide and limitations | [Publication companion](PUBLICATION_COMPANION.md) |
| Mathematical names and exact source | [Mathematical map](MATHEMATICAL_MAP.md) |
| Results | [Results locator](RESULTS.md) |
| Reproduction | [Reproduction guide](REPRODUCE.md) |
| Scoped formal assurance | [Formal assurance](PUBLIC_FORMAL_ASSURANCE.md) |
| Variables and data boundary | [Data dictionary](DATA_DICTIONARY.md) |


Scope: the target is the observed-noncarrier endpoint formulation described in
[Rowlands et al. (2024)](https://doi.org/10.1136/jmg-2024-110034). It does not
analyse the public updated-thresholds implementation documented by the later
[Allen et al. (2026)](https://doi.org/10.64898/2026.05.13.26353095) application.

Status: **private candidate; P2-qualified baseline; P3 author review pending**.
The presentation-only derivative receives focused scope/document/package checks;
historical P2 qualification remains attached to the exact baseline candidate.
No tag, DOI, public release or submission exists. See the
[publication companion](PUBLICATION_COMPANION.md#publication-state) for the
current boundary. The generated analytical baseline is rebuilt separately under
`runs/contract-check/`; it is not required for reading the reviewed PDFs.

Author: Dr Chey Loveday, Overdog.AI LTD
([ORCID 0000-0002-2291-372X](https://orcid.org/0000-0002-2291-372X)).
Correspondence: [chey@overdog.ai](mailto:chey@overdog.ai).

The clean-history release repository is
[`CheyLoveday/ps4-lrcalc-endpoint-public`](https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public).
It remains private through final review and medRxiv screening. It is intended
to become public immediately after the initial medRxiv version is visibly
posted. The immutable `v1.0.0` tag is planned pending final author
approval and will be created privately from the exact reviewed commit before
deposit; its GitHub release, titled “medRxiv v1”, and archive DOI will
be published only after posting. The tag and archive DOI do not exist yet.

## Where to start, by who you are

| You are… | Read… |
|---|---|
| A reader who wants the analytical package output | [`RESULTS.md`](RESULTS.md) |
| A reviewer rerunning the build | [`REPRODUCE.md`](REPRODUCE.md) |
| A reader interpreting released variables | [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md) |
| Someone modifying the pipeline | [`PIPELINE.md`](PIPELINE.md) |
| An auditor checking provenance | `make verify-integrity`, `PUBLIC_RELEASE_MANIFEST.json`, and `runs/contract-check/audit/` after rebuilding |

## Rebuild contract

```bash
make reproduce
```

`make reproduce` is the contract for the rebuilt analytical evidence package.
After the command completes, the canonical results live under
`runs/contract-check/`:

- `runs/contract-check/document/walkthrough.html`
- `runs/contract-check/document/analysis_package.docx`
- `runs/contract-check/figures/` (9 PNG figures + render manifests)
- `runs/contract-check/quantities/quantities.json` (canonical numerics)
- `runs/contract-check/reporter/sections/` (per-section payloads)
- `runs/contract-check/reporter/notebook_outputs/` (rendered section-review notebooks)
- `runs/contract-check/reporter/notebook_refs/` (notebook provenance records)
- `runs/contract-check/audit/signoff.json` (`PASS` on success)

Other release surfaces are separate from `make reproduce`: run
`make stage9a-result-crosscheck` for the result-representation audit and
`make review-walkthrough` for the Stage 7A review package. The tracked
`manuscript/stage7_review_rubric.md` is the human-review protocol, while
`runs/stage8-panel32/audit/publication_status.json` is a frozen aggregate input
consumed by the default rebuild rather than an output it creates.

`make reproduce` does **not** rerun heavyweight upstream analysis or rebuild
Lean proofs by default. Those live behind explicit gated targets as they are
reintroduced into the rebuild — see [`REPRODUCE.md`](REPRODUCE.md).

## Frozen versus recomputed

- Frozen or staged publication inputs: the released subsets of
  `artifacts/source/`,
  `formal/lean_fingerprint*.json`, `formal/lean/`, and the source
  analytical-package source/config files.
- Recomputed by the target `make reproduce` contract: staged run inputs,
  metrics, quantities, figures, section payloads, rendered section-review
  notebooks, HTML, DOCX, validation, and signoff under `runs/contract-check/`.
- Heavy reruns are opt-in: the upstream sweep (`make regenerate-sweep`) and Lean
  proof rebuild (`make rebuild-proofs`) require explicit gated commands.
- Release size policy: rebuild `runs/contract-check/` locally rather than
  tracking it. The large `runs/manuscript_derivation/` companion is optional,
  requires external inputs, and is not part of the default build or public
  checkout. Compact fixed inputs belong in `artifacts/source/`; exploratory
  run roots are excluded unless referenced by the final pipeline.

## Repository layout

```
artifacts/raw/legal/   retained third-party licence text and provenance only
artifacts/source/      frozen simulation inputs, permitted summaries, manifests
config/                workflow + contract YAML
formal/                local Lean proof home, theorem cards, fingerprints
manuscript/            section source Markdown, walkthrough config
notebooks/             one .py review notebook per section
runs/                  run-rooted outputs; target baseline at runs/contract-check/
scripts/               source code for the pipeline:
    pipeline/            active build/render/emit modules (Snakefile DAG)
    validators/          integrity, document, fingerprint, signoff guards
    acquisition/         source acquisition + extraction helpers
    heavy/               optional rerun-heavy work (sweep regen, profile-run workpack)
    release/             clean-history export tooling
    pipeline_common.py   shared helpers used across subpackages
tests/                 regression and release-contract tests
workflow/              Snakemake includes
workpacks/             optional PS4-LR profile runner; source inputs separate

Snakefile              root pipeline DAG
Makefile               user-facing targets (reproduce, results, verify-integrity, ...)
```

## Make targets

| Target | What it does |
|---|---|
| `make reproduce` | Target build for the analytical evidence package from declared inputs. |
| `make medrxiv-candidate` | Rebuild, validate, and export separate main-manuscript and supplementary DOCX candidates. |
| `make release-candidate-check FORCE=1 RELEASE_PROFILE=private MEDRXIV_MAIN_PDF=/abs/main.pdf MEDRXIV_SUPPLEMENT_PDF=/abs/supplement.pdf` | Run the private restricted-input release gate and validate the exact final PDFs. |
| `make release-candidate-check FORCE=1 RELEASE_PROFILE=public MEDRXIV_MAIN_PDF=/abs/main.pdf MEDRXIV_SUPPLEMENT_PDF=/abs/supplement.pdf` | Run the public-clone gate against permitted inputs and the private empirical attestation. |
| `make medrxiv-release-check MEDRXIV_MAIN_PDF=/abs/main.pdf MEDRXIV_SUPPLEMENT_PDF=/abs/supplement.pdf` | Validate the exact final PDFs and run the strict predeposit manuscript gate. |
| `make results` | List the canonical output paths so you know where to look. |
| `make verify-integrity` | Hash-check the frozen sweep and Lean source fingerprint. |
| `make release-hygiene` | Check the clean repository closure, file hashes, local paths, secrets, LFS pointers, size limits, and licence metadata. |
| `make stage9a-result-crosscheck` | Verify result IDs across quantities, figures, sections, notebooks, and visual nodes. |
| `make test` | Run the pytest regression suite. |
| `make review-walkthrough` | Build the Stage 7A deterministic analytical review package. |
| `make analysis-package-build` | Build the gated Stage 7B analytical package after Stage 7A content signoff. |
| `make stage8-panel32` | Rerun Stage 8 after separately acquiring the licensed source rows; those rows are not in the release. |
| `make clean` | Remove `runs/contract-check/` and Snakemake metadata. |
| `make reproduce-full FORCE=1` | Heavy mode: verify sweep regeneration, rebuild proofs, then run the default DAG. |
| `make regenerate-sweep FORCE=1` | Specialist: scratch-rerun and verify frozen sweep parity. Add `PROMOTE=1` to mutate. |
| `make rebuild-proofs FORCE=1` | Specialist: rebuild Lean proof home (`lake build`) and verify. |
| `make run-notebooks` | Refresh only the rendered section-review notebooks and notebook refs. |

The `FORCE=1` gate exists because heavy targets are expensive and shouldn't
run by accident.

## Released-data boundary

The default rebuild does not require individual-level participant data or the
row-level AstraZeneca PheWAS source export. Those source rows are not
redistributed. The repository contains the source licence and provenance,
frozen simulation inputs, aggregate or summary-only empirical artifacts, and
the code needed to rebuild the manuscript-facing package. The empirical source
and access terms are documented in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)
and `artifacts/source/clinical_analysis_v1/`.
Variable semantics, units, and missing-value conventions are in
[`DATA_DICTIONARY.md`](DATA_DICTIONARY.md).

The optional `make companion-derivation FORCE=1` and specialist Stage 8 reruns
require inputs obtained separately under their source terms. Absence of those
inputs does not weaken or silently skip the default `make reproduce` contract.
The guarded `ps4lr_profile_run` workpack likewise contains code and settings
only; the cited publication supplement it can ingest is not redistributed.

## Licensing

Code is released under the [MIT licence](LICENSE). Manuscript text and original
figures are released under
[CC BY 4.0](LICENSE-MANUSCRIPT.md). Third-party data and source material are not
relicensed; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the
source-specific manifests.

## Evidence layers (kept distinct in the analytical package)

1. **Theorem-backed** — algebraic results validated against the local Lean
   proof home (`formal/lean/`). Lean is treated as a validation layer only.
2. **Simulation-backed** — deterministic Monte Carlo sweep frozen at
   `artifacts/source/sweeps/clare_refute_sweep_v1/`.
3. **Atlas-backed** — exact and Monte Carlo Stage 6 finite-sample atlas outputs
   under `runs/stage6-failure-atlas/`.
4. **Clinical-overlay** — Stage 8 full-panel empirical assay
   (`full_panel_stage8`: 28 GLR-compatible genes, 49 dyads). Large companion
   regime decompositions are optional and can be rebuilt separately with
   `make companion-derivation FORCE=1` when their external inputs are present.

## Expected runtime and outputs

With dependencies already installed, the full deterministic rebuild takes
about two minutes on the tested Apple Silicon macOS environment; package
installation and slower machines can add several minutes. The medRxiv
candidate target then produces separate files at:

- `runs/stage9-manuscript-checks/versions/medrxiv/document/main_manuscript.docx`
- `runs/stage9-manuscript-checks/versions/medrxiv/document/supplementary_material.docx`

The preparation workflow converts those DOCX files to PDF using a specified
LibreOffice installation; this repository does not bundle LibreOffice. An
author-exported Microsoft Word PDF is also supported.
Final PDF candidates and their review records are collected under
`manuscript/versions/medrxiv/final/` when generated. Pass the exact PDFs
explicitly to `make medrxiv-release-check`, complete the rendered-page checks,
and obtain final author approval before deposit. Conversion alone does not
certify the documents as ready for submission.

## Verify a run quickly

```bash
cat runs/contract-check/audit/signoff.json
```

For the rebuilt baseline, a passing build should report `"status": "PASS"` with
top-level `"hard_fail_count": 0` and `"validation_hard_fail_count": 0`. The
frozen Stage 8 publication status should also
report `"status": "PASS"` and records ClinVar-only anchoring as non-estimable
for the frozen primary full-panel run.

## Current formal-source candidate

See [PUBLIC_FORMAL_ASSURANCE.md](PUBLIC_FORMAL_ASSURANCE.md) and run
`make verify-formal-assurance` for the scoped F6 evidence/source gate.
P1-P4 publication and exact-document qualification remain separate.
