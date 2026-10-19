# Reproducibility closeout for author review

The qualified manuscript package is unchanged. This closeout adds source
custody records, a recovery contract and static presentation QA. It does not
add analysis, formal proof execution, submission approval or a public data
deposition.

| Check | Result and scope |
| --- | --- |
| Archived collection | 659 files, 11,214,441,329 bytes; checksum-manifest inventory reconciled with fresh exact-version S3 metadata |
| Source versus derivation | 337 source files (1,468,362,859 bytes), 31 raw-folder files (39,104,233 bytes), 291 generated derivation files (9,706,974,237 bytes) |
| Canonical per-gene freeze | All 64 canonical CSV identities match the archived checksum inventory and original per-gene manifests |
| Final Stage 8 inputs | Exact versions and sizes of both frozen inputs verified remotely; raw data not downloaded to the Mac |
| Independent PC backup | Pending author execution; data-free recovery kit prepared privately for 661 exact-version files |
| Regeneration | Chain documented from the canonical freeze to final Stage 8 inputs; no new end-to-end run claimed |
| Display QA | All nine generated table blocks match retained Markdown; eight exact-table zero displays are zero in source JSON; no primary-quantity nonzero-to-zero displays found |
| Software | Tested document/audit Python 3.13.1 identified separately from `>=3.11` compatibility; observed numerical packages match the lockfile |
| Figure legends | Body counts 113 / 111 / 124 / 99 / 305; Figure 5 remains a future journal-format advisory |
| Author-review PDFs and ZIP | Byte-identical to the prepared candidate |

Read the [restore and regeneration guide](docs/reproducibility/RESTORE.md),
[machine-readable lineage contract](release/reproducibility/regeneration-contract.json),
[static display report](release/reproducibility/display-audit.json), and
[execution-environment manifest](release/reproducibility/execution-environment.json).

The archived 9.71 GB derivation tree is generated research output, rather than
a single 9 GB original AZ download. Its mixed contents must not be deposited
wholesale. The AZ licence permits redistribution under its specified
conditions; that does not clear correspondence or unrelated third-party
material. No source-data DOI is currently claimed.

The earlier paths for 25 panel32 acquisition CSVs and completeness of their
raw API responses are not established in the archive. Their canonical frozen
successors are retained. This is a reconstruction contract from the canonical
freeze, not proof that every original response can be recovered.

Fresh S3 HEADs verify immutable version references, lengths and storage
checksums. Original whole-file SHA-256 values come from the archived manifest;
multipart storage checksums are not treated as whole-file SHA-256. The PC
verifier must hash every restored file before the independent backup is marked
verified. The current PC backup receipt is still pending.

The display report checks static source correspondence and the specified
precision edge cases. It does not rederive every prose numeral or visually
reinspect every figure. Existing reviewed figure/document evidence keeps its
original scope. The formatter's synthetic tiny-positive edge still rounds to
zero and is detected by the new audit; the frozen paper's checked values do
not exhibit that problem. No frozen formatter, table or figure was changed.

Both cloud code reviews completed with no findings on the preceding candidate
heads (`5a26378fbf` private and `14d91bec4f` standalone). Those reviews predate
these additive reproducibility materials and do not constitute author approval
or independent human mathematical review.

Before signoff, retain a passing PC backup receipt or explicitly accept that
backup remains pending, review the stated source-availability limits, and
approve the exact prepared manuscript files. Submission, tagging, deposition
and public visibility remain separate author decisions.
