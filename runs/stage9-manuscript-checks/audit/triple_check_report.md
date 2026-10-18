# Manuscript, supplement, and release-boundary triple check

Checked: 3 August 2026

## Scope

This audit covers the shared scientific manuscript, the medRxiv and JCE main
variants, the supplementary material, the active bibliography, and the clean
repository export contract. It does not constitute the author's final
scientific read-through, declaration approval, figure sign-off, or medRxiv
submission-proof approval.

## Cross-references and citations

- Every Supplementary Methods section S1-S8 and Supplementary Table/Figure
  cited by the main manuscript has a corresponding labelled object in the
  supplement.
- Supplement-to-main references resolve to the title and numbered main figures
  and tables used by the active manuscript.
- The main variants and supplement cite the same six active bibliography keys.
- `manuscript/references.bib` contains exactly those six records: zero unknown
  citations and zero unused records.
- The article DOI metadata and the AstraZeneca source URL were checked against
  their primary metadata surfaces during release preparation.

## Numeric and terminology invariants

- Manuscript-facing numerics are emitted from the declared quantities and
  aggregate audit sources; the default rebuild reports `PASS`.
- The evidence thresholds remain 2.08, 4.3, 18.7, and 350.
- The exact atlas remains 2,100 cells under the manuscript convention.
- The promoted empirical scope remains 28 GLR-compatible genes and 49 usable
  gene-disease dyads.
- The controlled-vocabulary gate reports zero hard failures and zero warnings
  for the current medRxiv and JCE sources.
- Lean is described only as a formal validation layer, not as a source of
  derivation.

## Release and privacy boundary

- Source AstraZeneca PheWAS rows, normalized snapshots, row identifiers,
  phenotype identifiers, and individual-level UK Biobank data are not selected
  for the clean release.
- The default rebuild consumes frozen simulation inputs, permitted aggregate
  summaries, and hash/provenance manifests.
- The official AstraZeneca PheWAS data agreement and retrieval metadata are
  retained; third-party terms are not overridden by the repository licences.
- Code is MIT licensed. Manuscript text and original figures are CC BY 4.0.
- The clean exporter rejects prior Git history, unapproved paths, symlinks, LFS
  pointers, oversized blobs, missing required release files, and manifest hash
  drift.

## Current automated status

- `make verify-integrity`: pass.
- `make reproduce`: pass, 52 of 52 steps, 17 of 17 notebooks, run signoff
  `PASS`.
- Full regression suite: 429 passed.
- Stage 9B medRxiv manuscript gate: `PASS`, zero unknown or unused citations.
- Candidate main and supplementary DOCX audit: zero tracked changes, zero
  hidden text, zero private/local path hits, and populated title/author
  metadata.
- Strict release gate: expected fail-closed state while author-only metadata
  and approvals remain unresolved.

## Author and deposit blockers

Before the private release candidate can be tagged and deposited, the author
must supply or approve the public correspondence email; funding and support;
competing interests, including the relationship to Overdog.AI LTD; the exact
ethics/consent/oversight basis; CRediT contributions and acknowledgements;
publication/journal status; and the exact final main PDF and separate
supplementary PDF. The author must then complete the final scientific,
equation, table, and figure read-through and approve the converted medRxiv
proof.
