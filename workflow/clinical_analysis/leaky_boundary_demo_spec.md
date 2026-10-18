# PS4-LR observed-count-dependent cutoff demo: freeze-first pipeline specification

## Purpose

Demonstrate that the PS4-LR-Calculator construction uses a plug-in null anchor rather than a fixed-margin null anchor, and that this can distort evidence-point assignment and Tavtigian tier placement in clinically relevant regimes. The demo substrate is not a clinical panel. It is a geometry-spanning row panel selected from a frozen, admissibility-filtered AZ PheWAS row universe on the ACMG SF v3.2 autosomal-dominant gene set.

## One-line framing

ACMG substrate -> target-OR admissible rows -> geometry-spanning demo panel.

## Scope lock

- Source lock: UK Biobank WGS 500k only. No exome 470k fallback.
- Source freeze: locked ten-gene AZ PheWAS WGS 500k snapshot only.
- Analysis subset: downstream PRIMARY_BINARY_CODE_MAPPABLE_AD / admissible rows only, selected after the source freeze.
- Primary ancestry stratum: European only.
- The main paper addresses the plug-in-null versus fixed-margin-null defect only. Mechanism-scope leakage is tracked separately in an appendix.

## Notation

Reserved symbols. Applied consistently throughout methods, figures, supplementary tables, and code.

```
a         case carriers of qualifying variant
b         control carriers of qualifying variant
c         case non-carriers
d         control non-carriers
N1        case margin, a + c
N2        control margin, b + d
OR_hat    empirical odds ratio, (a*d) / (b*c)
x_g       predeclared anchor OR for gene-mechanism family g
x_probe   evaluation probe, one of 0.5*x_g, x_g, 2*x_g, or 1
u_plug    plug-in null anchor, c / (c + d)
u_fixed   fixed-margin null anchor, N1 / (N1 + N2)
K_1       a*d - b*c
K_x       a*d - x_probe * b * c
```

K_1 is the fixed-margin null displacement at x_probe = 1. K_x is the general non-central boundary statistic. Case carriers are `a`, not `K_1`. Do not overload symbols.

## Pipeline stages

### Stage 1. Freeze the AZ source snapshot and analysis table

Use the locked ten-gene AZ PheWAS WGS 500k snapshot only. Do not mix in exome
470k data and do not expand acquisition or analysis beyond the locked gene set:
BRCA1, BRCA2, PALB2, MLH1, MSH2, MSH6, LDLR, MYBPC3, HNF1A, and MYH7.

Unit is the AZ PheWAS result row, not the gene. Non-AD, caution, and excluded
genes remain in the frozen source snapshot for auditability but cannot enter
the main demo unless they satisfy the downstream eligibility gates.

Masks to pull per gene:

```
ptv
raredmg
raredmg_mtr
flexdmg
flexnonsynmtr
UR
URmtr
syn        (sanity control only)
```

Endpoint pull rule:

- Include all predeclared ICD-10 dyads registered in `gene_binary_phenotype_dyad_registry`.
- Also freeze the portal top-ranked binary phenotype hit per mask for sanity comparison.
- Tag every frozen row as `row_source_type = {registry_dyad, portal_top_hit}`.
- Portal top-hit rows are frozen for auditability but are not eligible for the main demo unless they also satisfy the phenotype-family admissibility gate.

Frozen record schema:

```
gene
mechanism_class          {LoF_haploinsufficiency, DN_missense, activating_missense,
                          toxic_misfolding, mixed, other}
az_mask
dyad_phenotype           ICD-10 code or portal phecode
row_source_type          {registry_dyad, portal_top_hit}
ancestry                 EUR only for the primary freeze
sex_stratum              {all, female, male}
a, b, c, d
N1, N2
OR_hat, CI_lo, CI_hi, p
carrier_count_total      a + b
source_version           azphewas_wgs_500k
extraction_date
query_hash
```

Output:

```
artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv
artifacts/source/clinical_analysis_v1/az_row_universe_frozen.manifest.json
```

Machine-readable schema id: `az_row_universe_frozen_v1` in
`artifacts/source/clinical_analysis_v1/selection_config.yaml`.

### Stage 2. Freeze the anchor table

Separate artefact. `x_g` is frozen independently of the row universe. Join on `gene`, `mechanism_class`, and `scored_variant_class`. No row defines its own anchor.

Anchor table schema:

```
gene
mechanism_class
scored_variant_class     e.g. ptv, missense_revel_ge_0.5, hotspot_specific
phenotype_family
x_g
x_g_CI_lo, x_g_CI_hi
provenance_source        {UKB_independent_paper, UKB_meta, external_cohort,
                          pedigree_derived}
provenance_study         citation string
admissibility_rationale
freeze_date
checksum
```

Output:

```
artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv
artifacts/source/clinical_analysis_v1/anchor_table_frozen.manifest.json
```

Machine-readable schema id: `anchor_table_frozen_v1` in
`artifacts/source/clinical_analysis_v1/selection_config.yaml`.

### Stage 3. Filters in declared order

Filters are applied row-wise after the AZ freeze and anchor freeze are committed.

```
G1 mechanism admissibility
    scored row belongs to a single, declared gene-mechanism family
    az_mask is mechanism-matched for that family
    no direction inversion between scored variant class and phenotype

G2 target-OR credibility
    x_g comes from a pre-frozen external-to-row source, not from the row being scored
    x_g is estimated from the same variant class being evaluated
    x_g_CI_lo exceeds the predeclared minimum anchor-confidence threshold in config

G3 geometry coverage
    compute K_1, K_x, log(OR_hat / x_probe) at x_probe in {0.5*x_g, x_g, 2*x_g, 1}
    retain all admissible rows regardless of discrepancy magnitude

G4 presentation clarity
    a >= 10
    b >= 5
    applied last, as display threshold rather than admissibility rule
```

Output: `runs/{run_id}/inputs/clinical/admissibility_decisions.csv` with per-row
G1 to G4 decisions and rationale.

### Stage 4. Compute geometry on the full admissible pool

For every admissible row and every `x_probe`, compute and store:

```
x_probe
K_1
K_x
log_OR_ratio             log(OR_hat / x_probe)
EP_plug_in
EP_fixed_margin
delta_EP                 EP_plug_in - EP_fixed_margin
plug_in_tier_index
fixed_margin_tier_index
tier_shift_signed        plug_in_tier_index - fixed_margin_tier_index
M_tier_shift             boolean
M_interior               boolean
M_boundary               boolean
M_EP_mag                 boolean
```

Output: `geometry_computed.csv`.

### Stage 5. Select 6 to 8 demo rows

Predeclared axis-coverage targets:

```
near-low K_1             one row
moderate K_1             two rows, different margin geometry
high K_1 tier-flip       two rows, one LoF and one DN
K_x variation            spanned by the triptych 0.5x / x / 2x on all rows
mechanism class          at least two of {LoF_haploinsufficiency, DN_missense}
disease class            at least two of {metabolic, cancer, cardiac}
margin geometry          at least one balanced and one asymmetric example
```

Deterministic selection order:

1. Freeze the full admissible pool after Stage 4; do not pre-select named rows before the freeze is committed.
2. Fill axis buckets in fixed order: near-low `K_1`, moderate `K_1` balanced, moderate `K_1` asymmetric, high `K_1` LoF, high `K_1` DN, non-cancer high-signal, then reserve / alternate.
3. Within each bucket, rank rows by: `registry_dyad` over `portal_top_hit`; stronger anchor provenance; absolute `log_OR_ratio` at `x_g` closer to 0; larger `carrier_count_total`; then lexical row key.
4. Log all ties and tie-break decisions.

If an exact special-locus illustration is needed for the theorem figure, construct a synthetic row with matched margins to a real low-`K_1` row and label it clearly as synthetic.

Output: `selected_demo_rows.csv` with per-row axis-coverage rationale.

## Full provisional accounting table for the ACMG SF AD substrate

Pre-freeze provisional assessment across the PRIMARY_BINARY_CODE_MAPPABLE_AD substrate. Every listed entry receives G1 and G2 predisposition tags. These are provisional pending the actual freeze. A row marked G1_pass / G2_pass here is a candidate for the admissible pool, not a guarantee of inclusion. Anchor provenance codes: UKB-ind = independent UKB paper; UKB-meta = meta-analysis including UKB; ext = external cohort; ped = pedigree-derived; none = no usable anchor identified.

### Hereditary cancer (12 genes)

| Gene | Mechanism | Mask | Dyad | x_g source | G1 | G2 | Role |
|---|---|---|---|---|---|---|---|
| BRCA1 | LoF haplo | ptv | C50 (F) / C56 | UKB-ind Jackson 2023 | pass | pass | ADMISSIBLE |
| BRCA2 | LoF haplo | ptv | C50 / C56 / C25 / C61 | UKB-ind Jackson 2023 | pass | pass | ADMISSIBLE |
| PALB2 | LoF haplo | ptv | C50 (F) | UKB-meta Wilcox 2023 | pass | pass (meta) | ADMISSIBLE (meta-anchored) |
| APC | LoF haplo | ptv | C18-C20 | ext InSiGHT / burden only | pass | weak | EXCLUDE (no clean WGS-only x_g) |
| MLH1 | LoF haplo | ptv | C18-C20 / C54 | UKB-ind Jackson 2023 | pass | pass | ADMISSIBLE |
| MSH2 | LoF haplo | ptv | C18-C20 / C54 / C65-67 | UKB-ind Jackson 2023 | pass | pass | ADMISSIBLE |
| MSH6 | LoF haplo | ptv | C18-C20 / C54 | UKB-ind Jackson 2023 | pass | pass | ADMISSIBLE |
| PMS2 | LoF haplo | ptv (ex 1-10) | C18-C20 | UKB-ind Fummey 2024 (null) | pass | fail (null) | EXCLUDE |
| PTEN | LoF haplo | ptv | C50 / C73 | none; n<40 | pass | fail | EXCLUDE |
| TP53 | DN missense | flexdmg | C50 + composite | ext ped; CH-confounded in UKB | partial | fail | EXCLUDE |
| STK11 | LoF haplo | ptv | C18 / C25 / C50 / C56 | none; n~15-25 | pass | fail | EXCLUDE |
| BMPR1A | LoF haplo | ptv | D12 / K63.5 | none | pass | fail | EXCLUDE |

### Lipid / familial hypercholesterolaemia (3 genes)

| Gene | Mechanism | Mask | Dyad | x_g source | G1 | G2 | Role |
|---|---|---|---|---|---|---|---|
| LDLR | LoF haplo + class-2 DN | ptv | E78.0 / I25.1 / I21 | UKB-ind Trinder 2020 / Islam 2024 | pass | pass | ADMISSIBLE |
| APOB | GoF receptor-binding | variant-specific R3527Q | E78.0 / I25.1 | ext; PTV mask inverts | fail (mask inverts) | fail | SCOPE-LEAK |
| PCSK9 | GoF | variant-specific | E78.0 / I25.1 | ext; PTV mask inverts to HR 0.51 Dron 2023 | fail (mask inverts) | fail | SCOPE-LEAK |

### HCM sarcomeric (9 genes)

| Gene | Mechanism | Mask | Dyad | x_g source | G1 | G2 | Role |
|---|---|---|---|---|---|---|---|
| MYBPC3 | LoF haplo | ptv | I42.1 / I42.2 | UKB-ind Biddinger 2022 OR 72 | pass | pass | ADMISSIBLE |
| MYH7 | DN missense | raredmg | I42.1 / I42.2 | UKB-ind Biddinger 2022 OR 61 | pass | pass | ADMISSIBLE |
| TNNT2 | DN missense | raredmg | I42.1 | UKB panel-anchored Bourfiss 2022 | partial | weak (panel) | EXCLUDE (marginal) |
| TNNI3 | DN missense | raredmg | I42.1 | panel only | partial | fail | EXCLUDE |
| TPM1 | DN missense | raredmg | I42.1 | none; n<30 | partial | fail | EXCLUDE |
| MYL2 | DN missense | raredmg | I42.1 | none; n<30 | partial | fail | EXCLUDE |
| MYL3 | DN missense | raredmg | I42.1 | none; n<30 | partial | fail | EXCLUDE |
| ACTC1 | DN missense | raredmg | I42.1 / I42.2 | none; n<30 | partial | fail | EXCLUDE |
| PRKAG2 | hotspot missense | raredmg | I42.1 / I45.6 | none | partial | fail | EXCLUDE |

### DCM (7 genes)

| Gene | Mechanism | Mask | Dyad | x_g source | G1 | G2 | Role |
|---|---|---|---|---|---|---|---|
| LMNA | mixed DN + LoF | raredmg / flexdmg | I42.0 + I44-I45 | UKB-ind Lazarte 2022 | mixed | partial | EXCLUDE from main (mixed mechanism) |
| TTN | hiPSI PTV only | non-portal custom | I42.0 / I48 | UKB-ind Schafer 2017 | fail (mask) | pass | SCOPE-LEAK (portal-incompatible) |
| MYH7 | cross-reference to HCM admissible family | raredmg | I42.0 / I42.1 / I42.2 | same as HCM row | cross-ref | cross-ref | see HCM; not recounted |
| RBM20 | hotspot missense + trunc | raredmg + trunc | I42.0 / I48 | UKB-ind Floyd 2026 | scope-restricted | partial | EXCLUDE from main (scope restriction) |
| FLNC | trunc for DCM | ptv (trunc only) | I42.0 | UKB-ind Shah 2022 | scope-restricted | partial | EXCLUDE from main (scope restriction) |
| BAG3 | LoF haplo | flexdmg / ptv | I42.0 | panel only | pass | fail | EXCLUDE |
| DES | mixed | flexdmg | I42.0 / I42.5 | panel only | mixed | fail | EXCLUDE |

### ACM / desmosomal (5 genes)

| Gene | Mechanism | Mask | Dyad | x_g source | G1 | G2 | Role |
|---|---|---|---|---|---|---|---|
| PKP2 | LoF haplo; population-deflated | ptv | I42.8 / I48 | UKB-ind Hylind 2022 deflated OR 0.047 vs proband | pass | fail (anchor pathology) | SCOPE-LEAK |
| DSP | LoF haplo | ptv | I42.0 / I42.8 | UKB-ind Shah 2022 panel | pass | weak | EXCLUDE |
| DSC2 | mixed | flexdmg | I42.8 | panel NS Bourfiss 2022 | mixed | fail | EXCLUDE |
| DSG2 | LoF haplo | ptv | I42.8 | panel NS | pass | fail | EXCLUDE |
| TMEM43 | single founder | none | I42.8 | founder absent in UK | fail | fail | EXCLUDE |

### Channelopathy (4 genes)

| Gene | Mechanism | Mask | Dyad | x_g source | G1 | G2 | Role |
|---|---|---|---|---|---|---|---|
| KCNQ1 | LoF channel-disrupting | flexdmg | QTc continuous / I45.8 | UKB-ind Nauffal 2022 (QTc) | pass (continuous only) | fail (binary) | EXCLUDE from main (continuous only) |
| KCNH2 | mixed LoF + trafficking | flexdmg | QTc continuous / I45.8 | UKB-ind Nauffal 2022 (QTc) | pass (continuous only) | fail (binary) | EXCLUDE from main (continuous only) |
| SCN5A | mixed LQT3 GoF / Brugada LoF / DCM | flexdmg | I45.8 / I49.8 / I44-I45 | UKB panel Shah 2022 | fail (mixed) | fail | SCOPE-LEAK |
| RYR2 | CPVT trigger-enhanced | raredmg | I47.2 / I46 | none; CPVT<40y depletes UKB | pass | fail | EXCLUDE |

### HTAD / aortopathy (7 genes)

| Gene | Mechanism | Mask | Dyad | x_g source | G1 | G2 | Role |
|---|---|---|---|---|---|---|---|
| FBN1 | DN missense + LoF | flexdmg | I71 / Q87.4 | common-var only Ashvetiya 2021 | partial | fail | EXCLUDE |
| TGFBR1 | DN kinase | flexdmg | I71 | none; n<10 | partial | fail | EXCLUDE |
| TGFBR2 | DN kinase | flexdmg | I71 | none; n<15 | partial | fail | EXCLUDE |
| SMAD3 | LoF / DN | flexdmg | I71 (dyad) / M15-M19 (off-dyad) | off-dyad OA PheWAS hit only | partial | fail | EXCLUDE |
| ACTA2 | DN missense | raredmg | I71 | none | partial | fail | EXCLUDE |
| MYH11 | DN missense | raredmg | I71 | none | partial | fail | EXCLUDE |
| COL3A1 | glycine missense + trunc | raredmg | I71 / Q79.6 | none | partial | fail | EXCLUDE |

### Endocrine tumour predisposition (9 genes)

| Gene | Mechanism | Mask | Dyad | x_g source | G1 | G2 | Role |
|---|---|---|---|---|---|---|---|
| RET | activating missense for MEN2; LoF for Hirschsprung | variant-specific | C73 / D35.0 | UKB-ind West 2025 deflated 2.2% to age 75 | fail (mask conflates) | fail | SCOPE-LEAK |
| MEN1 | LoF haplo | ptv | E21.0 / D35.1 | biochem burden; n~15-25 | pass | fail | EXCLUDE |
| MAX | LoF haplo | ptv | D35.0 / C74.1 | none; n<30 | pass | fail | EXCLUDE |
| TMEM127 | LoF haplo | ptv | D35.0 / C74.1 | none; n<10 | pass | fail | EXCLUDE |
| SDHB | LoF haplo | ptv | D35.0 / C74.1 / C75.5 | none; events<10 | pass | fail | EXCLUDE |
| SDHC | LoF haplo | ptv | D35.0 / C74.1 / C75.5 | none; n<20 | pass | fail | EXCLUDE |
| SDHD | LoF haplo + imprinting | ptv | D35.0 / C74.1 / C75.5 | none; n<30 paternal | pass | fail | EXCLUDE |
| SDHAF2 | LoF haplo | ptv | D35.0 / C74.1 / C75.5 | none; n<5 | pass | fail | EXCLUDE |
| VHL | LoF haplo | ptv | C64 / D33 / D35.0 | none; high-risk tier n<30 | pass | fail | EXCLUDE |

### HHT (3 genes)

| Gene | Mechanism | Mask | Dyad | x_g source | G1 | G2 | Role |
|---|---|---|---|---|---|---|---|
| ENG | LoF haplo | ptv | I78.0 | none | pass | fail | EXCLUDE |
| ACVRL1 | LoF haplo | ptv | I78.0 | none | pass | fail | EXCLUDE |
| SMAD4 | LoF haplo (HHT + JPS) | ptv | D12 / C18-C19 / I78.0 | none | pass | fail | EXCLUDE |

### Other (3 genes)

| Gene | Mechanism | Mask | Dyad | x_g source | G1 | G2 | Role |
|---|---|---|---|---|---|---|---|
| HNF1A | LoF haplo | ptv | E11 / E13 / E14 | UKB-ind Mirshahi 2022 / Patel 2025 | pass | pass | ADMISSIBLE |
| TTR | toxic-misfolding missense | variant-specific missense | I50 / E85.1 / I42.7 | UKB-ind Aung 2024 (missense-only) | scope-restricted | partial | SCOPE-LEAK |
| NF2 | LoF haplo | ptv | D33 / C70 / D36 | none; n<30 | pass | fail | EXCLUDE |

## Accounting summary

The definitive accounting object is the frozen manifest. The provisional admissible pool is:

```
LoF haplo, ptv-matched:
    BRCA1, BRCA2, PALB2, MLH1, MSH2, MSH6, LDLR, MYBPC3, HNF1A

DN missense, raredmg-matched:
    MYH7
```

PALB2 is retained as meta-anchored and must be flagged as such in the anchor table provenance column. The freeze may shrink the admissible pool further if carrier or event counts fail G4 at the chosen dyad.

## Artefacts to produce

```
artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv
artifacts/source/clinical_analysis_v1/az_row_universe_frozen.manifest.json
artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv
artifacts/source/clinical_analysis_v1/anchor_table_frozen.manifest.json
runs/{run_id}/inputs/clinical/admissibility_decisions.csv
geometry_computed.csv
selected_demo_rows.csv
selection_script.py
artifacts/source/clinical_analysis_v1/freeze_manifest.json      locked Stage 1/2 names, schema ids, checksums as artifacts exist
artifacts/source/clinical_analysis_v1/selection_config.yaml     locked notation, thresholds, schemas, and acceptance criteria
```

## Reproducibility discipline

```
selection_script.py is deterministic given the two frozen inputs
all filter thresholds live in selection_config.yaml and are committed before Stage 1
freeze_manifest.json includes checksums, source version, extraction dates, and the git commit hash of selection_script.py
no row is selected before Stage 1 is committed and checksummed
synthetic theorem row, if used, is generated by a separate documented function and stored separately from empirical rows
```

## Reviewer-facing claim

Rows were selected to span predeclared discrepancy regimes of the plug-in versus fixed-margin null comparison across `K_1`, `K_x`, margin geometry, and sparsity, within a universe frozen prior to filtering on a clinically legible ACMG SF v3.2 autosomal-dominant substrate with target-OR admissibility control. Gene identity is incidental to that coverage and is reported only for reproducibility against the AZ PheWAS portal.

## Appendix, separately framed

Mechanism-scope leakage is a related but formally distinct pathology from the plug-in null defect addressed in the main paper. PKP2 population deflation, RET penetrance deflation, APOB and PCSK9 direction inversion, TTR mechanism-specific missense dependence, and TTN portal incompatibility illustrate scope leakage under standard portal masks. These defects can compound with null-construction leakage, but the two are independent. The present paper addresses only the null-construction defect.
