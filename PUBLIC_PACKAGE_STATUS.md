# Three-PDF publication candidate - not release approval

The P1 formal report is now included beside the byte-identical main manuscript
and scientific supplement under `manuscript/versions/medrxiv/final/`.
Its P1 page review is retained as a labelled projection in
`formal/public-assurance/formal-report-review.json`. P0 narrative/status fields
remain historical; the source map identifies the later report integration.

Run `make verify-formal-assurance` for the original scoped mathematical/source
integrity gate. Run `make verify-medrxiv-package` for the extended three-PDF
identity and strict PDF checks. These are separate decisions: formal assurance
can pass while document/release qualification fails. Existing release targets
are preserved, not replaced by lightweight checks.

P2 qualification is pending and may be blocked. The strict PDF checker requires
tagged PDFs and embedded fonts; P1's visual/text review alone does not establish
those requirements. No diagnostic is waived or hidden. See the private PR #5
P2 qualification record for command outcomes and the remaining release gates.

The legacy private release profile launches a full restricted-data/scientific
rebuild; the medRxiv target has document-regeneration prerequisites. Those must
not be invoked against a frozen paper or silently counted as passed. A future
versioned, authorized qualification plan must resolve that conflict if present.

The source has standalone history derived only from the curated publication
root, not private development history. No private phase runners, plans,
operational logs, restricted rows or compiler products have been transferred.
Repository visibility remains private; author approval, release locking,
tagging, submission and posting remain P3/P4. No DOI or approval is asserted.
