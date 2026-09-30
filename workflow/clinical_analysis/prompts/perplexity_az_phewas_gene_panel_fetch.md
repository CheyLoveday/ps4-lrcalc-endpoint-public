# Deprecated prompt: AZ PheWAS REST API fetch

This prompt is not part of the deterministic clinical-analysis workflow. Do not
use it to refresh or expand the current analysis. The active scope is the
ten-gene snapshot `clinical_analysis_v1_analysis_subset_probe`.

If live acquisition is explicitly requested later, use the locked ten-gene list
below and the repository fetchers/manifests.

---

## Prompt

You are helping me gather AstraZeneca PheWAS data for the locked ten-gene
clinical-analysis subset only. The role of this prompt is data gathering only;
do not perform analysis, interpretation, or gene-set expansion.

### Target gene list (10 canonical HGNC symbols)

BRCA1, BRCA2, PALB2, MLH1, MSH2, MSH6, LDLR, MYBPC3, HNF1A, MYH7.

### Data source

AstraZeneca PheWAS portal (azphewas.com), 500k whole-genome-sequenced
individuals release, 11 collapsing models per gene, all available
ancestry strata.

### API constraints (verified)

- Collapsing model IDs must be passed as repeated query parameters, not
  as a comma-separated single value. For example, correct form is
  `collapsing_model_ids=1&collapsing_model_ids=2&...` not
  `collapsing_model_ids=1,2,...`.
- Requests must include Origin and Referer headers pointing at the
  azphewas.com domain. Requests without these headers are rejected or
  silently return empty payloads.
- The dataset is the 500k WGS release. Use the current release
  identifier per the portal's published endpoints.

Please verify the current exact endpoint shapes, parameter names, and
required headers against the AZ PheWAS API documentation before issuing
requests, and report any changes from the above.

### What I need you to return

For each of the 10 genes, produce two deliverables.

Deliverable 1. Gene-level collapsing summary.

Columns: gene symbol, collapsing model ID, collapsing model name,
phenotype, phenotype category, ancestry stratum, case total (N1),
control total (N2), case carrier count, control carrier count, odds
ratio point estimate, odds ratio 95 percent CI lower, odds ratio 95
percent CI upper, p-value, association identifier.

Retain all 11 collapsing models per gene. Retain all ancestry strata
available. Do not pre-filter to European only. Do not pre-filter by
phenotype relevance.

Deliverable 2. Variant-level records within scope.

Columns: gene symbol, variant identifier (rsID or HGVS), chromosome,
position, reference allele, alternate allele, consequence, collapsing
model, phenotype, ancestry stratum, case carrier count, control carrier
count, case total, control total, odds ratio, CI, p-value.

Variant-level scope: any variant that is a qualifying variant in at
least one of the 11 collapsing models for its gene, across all
phenotypes and ancestry strata returned by the gene-level summary.

### Output format

Two CSV files per gene, or two consolidated CSVs spanning the locked ten-gene
scope. Either is acceptable. If CSV is not feasible for the variant level due to
size, provide gzipped TSV. File naming convention:
`az_phewas_gene_level_{symbol}.csv` and
`az_phewas_variant_level_{symbol}.csv`, or `az_phewas_gene_level_full.csv`
and `az_phewas_variant_level_full.csv` at locked-scope level.

### Rate limit, pagination, and reproducibility

Respect the portal's published rate limit. If the limit is not
published, assume a conservative one request per second per endpoint
and space accordingly. Report any rate-limit responses. Paginate fully
on any endpoint that returns page-limited results. Record the exact
request URLs, parameter strings, and header sets you used, and provide
them back as a reproducibility manifest alongside the CSVs.

### What to do if something is missing

If the API does not expose variant-level records for a particular
collapsing model or ancestry stratum, report that explicitly in the
manifest. Do not substitute from other sources without flagging. If a
gene is not present in the dataset at all, report that and list the
portal's own reason if surfaced.

### Deliverables summary

1. Gene-level CSVs (one per gene, or locked-scope wide).
2. Variant-level CSVs (one per gene, or locked-scope wide).
3. Reproducibility manifest listing: exact endpoints used, parameter
   shapes, header sets, rate-limit behaviour observed, any missing or
   empty genes, and any deviations from the spec above.
4. A short prose summary listing the total number of rows returned per
   gene at gene level and variant level, plus any anomalies.

Do not attempt any analysis, mechanism interpretation, or statistical
recomputation on the returned data. This is a data-gathering job only.
The downstream analysis sits in a separate workflow.

### If browsing or direct REST access is not available

If you cannot issue the requests directly, produce a precise fetch
specification that a downstream job can execute. The specification
must include: each endpoint URL in full, every required query parameter
with exact name and encoding, every required header with exact name and
value, the expected response schema per endpoint, and the exact file
layout expected for the returned CSVs. Cite the AZ PheWAS documentation
pages you used to derive the spec.

---

## End of prompt

## Notes for the author (not for Perplexity)

- This prompt must not be used unless live acquisition is explicitly requested.
- It preserves all ancestries, all collapsing models, and all phenotypes within
  the locked ten-gene scope only.
- VCEP curation-method detail is not a scope concern for this
  fetch. The manuscript frame is ACMG SF AD panel in UK Biobank; the
  VCEP layer is downstream supporting detail.
- Expected return volume rough estimate: gene-level CSVs at roughly
  tens to low hundreds of rows per gene; variant-level CSVs at roughly
  hundreds to low thousands of rows per gene. Locked-scope variant-level
  output may still be large. Plan storage accordingly.
- Prefer the repository fetchers and dry-run manifests over this external
  prompt whenever possible.
