# Publication companion

The paper compares the observed-noncarrier endpoint formulation with a
fixed-cutoff reference under the same carrier-conditional likelihood. It
separates algebraic cutoff identities, exact finite-sum tier comparisons,
frozen empirical sensitivity results and numerical diagnostics. It does not
estimate final ACMG/AMP classifications, patient outcomes or population harm.
The scope is the formulation described by Rowlands and colleagues, with the
later updated-thresholds implementation excluded as stated in the paper.

## Read this first

| Reader | Start with | Then inspect |
| --- | --- | --- |
| Statistical | [Main paper PDF](manuscript/versions/medrxiv/final/main_manuscript.pdf), Methods and limitations | [Scientific supplement PDF](manuscript/versions/medrxiv/final/supplementary_material.pdf), S1-S4 and S6-S7 |
| Clinical | Main paper PDF, results, Table 2 and Figure 5 | Scientific supplement PDF, S5/S9, Tables S4/S8/S9 and Validation Scope |
| Mathematical | [Mathematical map](MATHEMATICAL_MAP.md) | [Formal-assurance PDF](manuscript/versions/medrxiv/final/ps4lr_formal_assurance_v1.pdf) and [scoped assurance](PUBLIC_FORMAL_ASSURANCE.md) |
| Computational | [Reproduction guide](REPRODUCE.md) and [pipeline guide](PIPELINE.md) | [Results locator](RESULTS.md) and [data dictionary](DATA_DICTIONARY.md) |
| Audit | [Public source map](PUBLIC_SOURCE_MAP.json) and [release manifest](PUBLIC_RELEASE_MANIFEST.json) | [Declaration inventory](formal/declaration-inventory.json), [correspondence review](formal/public-assurance/correspondence-review.md) and the stated data boundary |

The main paper develops the clinical question, cutoff comparison and bounded
results. The scientific supplement supplies the derivations, full tables and
selection/validation rules. The separate formal-assurance supplement gives
the human mathematical exposition and the exact scope of formal validation.
Historical appendix editions are provenance, not the successor assurance report.

## Compact publication map

| Topic | Main paper | Scientific supplement |
| --- | --- | --- |
| Endpoint displacement and mixed-table recovery | Figure 1; Methods | S2-S3/S8; Figure S1; Table S7 |
| Exact finite-sum comparison | Figure 2 | S4; Figures S2-S4; Tables S1-S3 |
| Empirical target-rule sensitivity | Figure 3; Table 2 | S5; Tables S4/S8 |
| Cutoff-effect components | Figure 4; Table 3 | S6; Table S5 |
| Numerical stability | Numerical limitations | S7; Table S6 |
| Clinical grid selection | Figure 5 | S9; Tables S8-S9 |
| Mathematical declarations and limitations | Methods and limitations | S8; [mathematical map](MATHEMATICAL_MAP.md) and [figure crosswalk](manuscript/theorem_to_figure_map.md) |

## Evidence classes

| Class | What it supports |
| --- | --- |
| `LEAN_CHECKED` | Registered conditional theorems and definitions with exact names, domains and modules; support lemmas are not extra scientific conclusions. |
| `ELEMENTARY_UNREGISTERED` | Transparent algebra without a registered theorem, including the S6 order-independent log-score decomposition. |
| `EXACT_FINITE_SUM` | Statistical computation over every point of the declared finite support, within the specified cell set and truth regime. |
| `AUDIT_BACKED` | Frozen empirical or numerical evidence within its audit and inclusion rules. |
| `INTERPRETIVE` | Scientific interpretation; no theorem or clinical validation is implied. |

Lean is a formal validation layer, not a derivation source. It does not verify
the whole paper, Python/SciPy or floating-point execution, empirical provenance,
calibration, coverage or clinical validity. A12 independent human mathematical
review remains `NOT_RUN`. Optional lean4lean remains
`OPTIONAL_COMPATIBILITY_NOT_MET`; the historical scoped assurance and limitations
are preserved in [PUBLIC_FORMAL_ASSURANCE.md](PUBLIC_FORMAL_ASSURANCE.md).

## Reproducibility and data boundary

Reading the three PDFs and inspecting source maps requires no rebuild.
`make verify-formal-assurance` is the lightweight, standard-library-only
source/receipt check. It performs no install, network access, proof compilation
or scientific execution. It is not a new checker run or complete package
qualification.

The [reproduction guide](REPRODUCE.md) describes the analytical baseline and
its heavier routes. `make reproduce` includes notebook work; full analysis,
sweep, proof and external-checker reproductions are separate explicit exercises.
They are not needed to read the reviewed package. The presentation pass does
not run those routes.

Permitted aggregate summaries and non-restricted inputs are tracked with their
existing licences. Individual-level records and restricted per-gene/source rows
are not redistributed. The [data dictionary](DATA_DICTIONARY.md) and
[third-party notices](THIRD_PARTY_NOTICES.md) describe the boundary; summary
statistics retain their Research Use Only restrictions where applicable.
This companion grants no additional data rights.

## Publication state

This repository is a **private candidate**. The baseline completed P2
qualification. The presentation-only derivative has focused document, scope and
package checks; the historical P2 verdict is bound to its original exact
candidate, and is not a claim of a fresh full run on the derivative.
P3 author review remains pending. There is no tag, DOI, public release,
submission or publication acceptance. Upload, portal readback, proof inspection,
private tagging and final author approval remain separate pending steps.
