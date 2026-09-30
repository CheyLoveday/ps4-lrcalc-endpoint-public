# Publication preparation review — 13 September 2026

This is a preparation record, not author approval or a submission certificate.
The manuscript concerns the Rowlands et al. (2024) observed-noncarrier endpoint
formulation, not the public updated-thresholds implementation documented by
Allen et al. (2026). No manuscript has been deposited by this preparation run.

## Corrections

- Recorded Dr Chey Loveday, Overdog.AI LTD, and `chey@overdog.ai` consistently.
- Added the author's no-competing-interests declaration, with transparent
  disclosure of the verified methodological relationship to the related work.
- Completed the simulations/open-aggregate-data ethics statement without
  inventing an ethics approval or exemption; added trial-registration,
  contributions, acknowledgement, and clinical-use statements.
- Distinguished raw integrated scores from log-LR evidence points in the
  endpoint decomposition, including Figure 4's axis notation.
- Made the signed evidence-point cutpoints, mixed-table cancellation
  assumptions, and displayed versus full binomial support explicit.
- Corrected the S1 worked example's carrier total from 10 to 15 and added
  observed-table consistency checks. The displayed odds ratios remain 1 and
  1.475 because the carrier total cancels in those ratios.
- Corrected Figure 5 target-gap equality handling with an absolute tolerance
  of `1e-12`. This moves 898 of 9,391 evaluations between display bins, but
  changes no scores or overall tier-change totals: 393 changes, comprising
  130 upward and 263 downward changes. Figure 5 and Table S9 are rebuilt
  together. Cutpoint proximity uses the minimum distance of either score.
- Replaced absolute notebook figure links with portable, URL-encoded relative
  links. The numeric audit still checks visible text and genuine stray values.
- Repaired DOCX package namespaces, made missing page dimensions/margins
  explicit, improved table pagination, and added a reproducible tagged-PDF
  exporter with portable source/output hash records.
- Reworked figure typography for the manuscript's actual embedding width and
  removed internal analytical labels from submission-facing S1/S5 artwork.
- Corrected the Figure 1 family-colour legend and Figure 2 contour description;
  moved the supplementary-figure section to a new page to avoid an orphaned
  S1 caption fragment. Table S9 suppresses display-only negative zero without
  changing stored values.
- Rechecked all seven bibliography records and citation use in both directions;
  Allen et al. is explicitly formatted as a medRxiv preprint.
- Exercised the candidate in a fresh environment and a dated path containing
  spaces. The first clone exposed two release-check dependencies on omitted
  empirical inputs; these were replaced with explicit, hash-checked public
  aggregate/frozen-figure routes, not relaxed numerical checks. Metadata-only
  provenance was added while original clinical audits and rows remain excluded.
- Pinned the batch renderer to Agg after confirming that automatic contour-label
  placement depended on the active plotting backend. Repeated and relocated
  renders now agree exactly; analysis values are unchanged.
- Repaired the separate analytical DOCX's missing image resources and incomplete
  style reference. All nine figures now embed, missing resources fail closed,
  and the 26-page supporting document has been visually checked. The complete
  reference is reproducibly generated with public metadata and upstream licence
  attribution; it is not used by the submission-manuscript exporter.
- Reconciled two historical Stage 7 reporting findings with the current exact
  signed-atlas and unique-comparison estimands. Historical findings remain in
  the audit and are not labelled resolved by reporting. Supersession requires
  checked current contracts and rendered quantity references. The complete
  findings inventory and consumed source root/files are hash-bound; partial
  findings deletion, changed evidence, unsigned inputs and missing digests fail.

## Repository preservation

The previous private repository was preserved as
`CheyLoveday/ps4-lrcalc-endpoint-public-archive-20260913`, retaining its original
four commits and head `f48642d64b8523bfbff5e97347672a77389a2a7a`. Its local
checkout was preserved under the same dated directory name and its origin
updated to that repository. The replacement
`CheyLoveday/ps4-lrcalc-endpoint-public` was created explicitly private.

The clean-export contract is allowlisted, requires independent Git history, and excludes
source AZ PheWAS rows, individual-level participant data, local working files,
unrelated documents, old analysis history, and Git LFS pointers. The export's
`PUBLIC_RELEASE_MANIFEST.json` is the authoritative source-file inventory.

## Exact artifact and verification records

The intended paired documents are under `final/`. The Pandoc and PDF export
manifests bind the manuscript sources to generated file hashes. The final
verification results must be read alongside their recorded source inventory;
earlier passing runs are not certificates for later edits.

The final September source regression suite passed all 582 tests, including
the clean-export, document-resource, backend-determinism and review-integrity
regressions. The default
reproduction workflow, frozen-input integrity check, result crosscheck,
figure-style check, and DEFAULT/JCE/MEDRXIV manuscript checks passed. The
strict RELEASE check of the 13 September candidate was blocked only by the
then-unconfirmed funding statement (four marker findings across the main
manuscript and submission metadata), not by an unresolved numerical or
citation failure. The factual funding declaration was supplied on 17
September and requires a new exact-candidate check. Fresh-clone and remote
verification must additionally be bound to that candidate's exact commit;
these source-workspace results are not a substitute for that check.
After the renderer correction, all nine baseline PNGs, `quantities.json`, and
`analysis/decision_table.csv` matched the independently rebuilt clone byte for
byte. The manuscript-facing figure and reviewed PDF bytes were unchanged.

The reviewed candidate PDFs passed the PDF validator with zero hard failures;
both are tagged, have embedded fonts, and contain the intended public author
and title metadata. All 53 pages were visually inspected. After the final
caption/pagination/display-only corrections, only main pages 18–19 and
supplementary pages 8–9 and 27–29 changed; those pages were rechecked and all
other page rasters were confirmed byte-identical to the reviewed versions.

## Funding-declaration update — 17 September 2026

The author confirmed that the work was self-funded and received no external
grants, payments, or in-kind support. The same declaration now appears in the
generic manuscript, medRxiv manuscript and submission metadata, and JCE
declaration sources. The medRxiv prepublication, submission and freeze records
record that factual confirmation without implying final approval or deposition
consent.

Historical funding-update record (17 September 2026; not current closeout evidence): the paired medRxiv candidates were regenerated from those sources. The
strict medRxiv RELEASE gate and PDF validator both passed with zero hard
failures. The regenerated main PDF is 20 pages, SHA-256
`a833268f09ff537864a01974f090da6c110657c4f7d973b2ce77b1b10aeef32a`;
the regenerated supplement is 33 pages, SHA-256
`2d4a33dc6bd584a97dcc40dd01c5cb21f615eb6095da69410b2fec08db6fa5ab`.
At 110 dpi, the exact final main-PDF comparison shows only page 15 changed,
where the funding declaration appears; all 33 supplementary pages are
visually identical to the preceding reviewed candidate. The updated main,
combined-manuscript and submission-metadata DOCX renders likewise change only
their corresponding funding pages, with no page-count or layout change.

Historical pre-funding-confirmation pair (13 September 2026; distinct from the funding-update hashes above):

- Main PDF: `final/main_manuscript.pdf`, 20 pages;
  SHA-256 `180076545b5c9bb5f8e7a386f3a1497751748f805945931a0bdf999a0b45177f`.
- Supplement: `final/supplementary_material.pdf`, 33 pages;
  SHA-256 `9a87b1e73de7ad1a5b7503a0c5faad4ef55abda4157778eb8375808b73b0625d`.

This is technical candidate review, not the author's final approval. The
funding marker present in the 13 September candidate was deliberately retained
pending factual confirmation; it is not a declaration about later candidate
revisions.

## Remaining author and submission actions

The 17 September 2026 update records the author's factual statement that the
work was self-funded and received no external grants, payments, or in-kind
support. It requires regenerated exact final documents and checks; it does not
constitute author approval of those later bytes. The exact final-file
read-through, author approval, eligibility confirmations, and deposition
consent remain in `submission_record.md`. The immutable `v1.0.0` (release title “medRxiv v1”) tag,
DOI, public visibility change, and medRxiv deposition are not claimed by this
record. No DOI or posting date is invented in advance.

The hash pairs above are historical records of different document generations. Neither pair certifies the 29 September integrated source or its future final PDFs.
