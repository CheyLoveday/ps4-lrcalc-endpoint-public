# Source restoration and regeneration contract

The publication snapshot separates an exact frozen result from future provider
data. Ordinary `make reproduce` rebuilds the retained analytical package. It
does not acquire every historical AZ response or recreate the full upstream
collection. No new scientific analysis was run for this closeout.

## Restore the publication snapshot

[regeneration-contract.json](../../release/reproducibility/regeneration-contract.json)
lists the canonical per-gene inputs, the two final Stage 8 input identities,
source manifests, selection configuration and producing code. The final assay
uses 28 GLR-compatible genes and 49 dyads. The older ten-gene
`clinical_analysis_v1` probe is not the publication reconstruction contract.
The 32-gene source freeze retains four additional variant-style gene-level
entries (GLA, NF1, JUP, PKD1), excluded from the burden input.

Original data bytes remain in the private versioned EU archive. Public readers
have no anonymous archive URL or deposited DOI at present. Request the exact
snapshot from the corresponding author, subject to the recorded licence and
eligibility checks. A future citable archive should replace that request route
only after its selected inventory, permissions and accession are confirmed.
The retained licence is available under
`artifacts/raw/legal/AZ_PHEWAS_DATA_LICENSE_v1.2.txt`.

Restore into a fresh directory on the data-holding machine. Preserve the exact
paths, filenames, bytes and line endings; do not convert CSVs to Parquet as a
substitute for originals. Verify offline before any processing:

```sh
python scripts/release/verify_source_snapshot.py \
  --manifest release/reproducibility/regeneration-contract.json \
  --root /path/to/restored-snapshot --report restore-verification.json
```

Every canonical file must match its SHA-256 and size. Missing inputs, byte
changes and symlink substitutions fail verification. `restore-verification.json`
must be a new output file. A checksum check establishes byte restoration, not
successful regeneration of results.

The private PC recovery kit additionally contains exact S3 bucket/key/VersionId
references for all 659 archived files and the two final Stage 8 inputs. It is
private because the collection also contains correspondence, legacy documents
and mixed-source material. Its own report remains pending until executed on
the author's PC. No source-data downloads are performed on the Mac.

## Regeneration path

The machine-readable contract joins these existing steps:

1. Historical AZ acquisition: `scripts/acquisition/download_azphewas_genes.py`
   and `scripts/acquisition/fetch_azphewas_collapsing_csv_v2.py`, with original
   source labels and paths retained per gene. The historical panel32 README
   records dataset `6319c068-fd59-46d8-85ee-82d82482eb14` and dominant model
   `7dd3518d-dbbc-437c-b0d6-af0ade7ca368`.
2. Canonical per-gene freeze: `artifacts/source/azphewas_panel32/by_gene/`,
   checked against each original gene manifest and the panel manifest.
3. Stage 8 preparation: `python -m scripts.heavy.stage8.panel32_pipeline
   --config config/stage8/panel32_analysis.yaml --output-root runs/stage8-panel32`.
   This normalizes GLR burden inputs and concatenates variant files. Perform
   this only in a separate restored checkout on the data-holding machine, not
   over a qualified publication tree. Compare its two output hashes with the
   contract; changed bytes require investigation, never silent promotion.
4. Scoring and summary: `scripts/heavy/stage8/run_stage8_pipeline.py` and
   `score_stage8.py`, using the frozen `full_panel_stage8/stage8_scoring_run.json`,
   generated full-panel configuration, phenotype lock and scoring policies.
   The exact scientific command/parameters and dependencies are identified in
   the contract; this closeout does not claim a newly executed end-to-end run.
5. Manuscript-facing reporting reads frozen summaries and the numeric
   `quantities.json` authority. Public replay validates retained evidence; it
   does not replay omitted restricted rows.

There is a preservation limit before step 2: the archive has all 64 canonical
per-gene CSVs, but 25 earlier `panel32/variant_level/genes/*.csv` source paths
named by the original manifests are absent from its inventory. Their frozen
canonical successors are retained. The original raw-response JSON for that
fetch is also not established as retained here. We therefore claim recovery
from the canonical freeze, not completeness of every original HTTP response.
The contract records every such unresolved earlier edge explicitly.

## Retrieve a different provider version

Use [AZ's bulk-download page](https://public.cgr.astrazeneca.com/BULK-DOWNLOAD/)
or the existing acquisition scripts in a fresh provider-capture directory on
the data-holding machine. Pin dataset, model, ancestry, endpoint and query
parameters from the historical acquisition records; retain response bytes,
URLs, timestamps and software versions. A current provider response is not
automatically the April 2026 publication snapshot.

After arranging a candidate capture at the contract's canonical paths, run:

```sh
python scripts/release/verify_source_snapshot.py \
  --manifest release/reproducibility/regeneration-contract.json \
  --root /path/to/provider-capture --provider-capture \
  --report provider-version-comparison.json
```

A changed file yields `DIFFERENT_SOURCE_VERSION` and a failing exit status;
missing paths yield `MISSING`. The verifier never changes either snapshot.
Acquisition may include timestamps/provenance columns, so even equivalent
scientific rows can be a different byte version. No live acquisition was
performed to test provider equivalence in this closeout.

For any later derivative, retain the original snapshot and create a separate
manifest with source hashes, software, parameters and output hashes.

## Licence and deposition boundary

[AZ licence v1.2](https://public.cgr.astrazeneca.com/BULK-DOWNLOAD/V01/LICENSE.html)
section 10 permits redistribution under its conditions, including carrying
the licence, preserving Research Use Only restrictions and content fidelity.
This supports a possible selected AZ-data deposition; it does not establish
that every file in this private archive is covered by that agreement. The
per-file custody classifications are triage, not completed rights/content
clearance. Correspondence, legacy manuscripts and unrelated third-party
material must be excluded from a data release. No deposition or visibility
change has been made.

[Nature's reporting policy](https://www.nature.com/nature/editorial-policies/reporting-standards)
requires transparent minimum-data access and favours repositories for large
datasets. This guide documents the current access limitation without claiming
a permanent public source-data archive.
