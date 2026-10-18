# medRxiv Submission Metadata

## Article

- Title: Observed-count-dependent cutoffs in PS4-LRCalc can misassign ACMG/AMP PS4 evidence strength
- Article type: Research article
- Subject category: Genetic and Genomic Medicine (recommended; confirm in submission system)
- Preprint status: preprint, not peer reviewed
- Document export date: 4 October 2026 (distinct from preparation and any later posting date)
- Private source repository: `CheyLoveday/ps4lr-refutation`; the clean-history candidate repository is `CheyLoveday/ps4-lrcalc-endpoint-public`
- Preprint version/date: v1 release candidate / prepared 18 September 2026; the visible posting date is assigned later by medRxiv
- Supplement version: v1, paired with manuscript v1
- Preprint DOI: assigned by medRxiv on posting
- Preprint licence: CC BY 4.0
- Published article link: none at initial preprint posting
- Journal submission disclosure: any subsequent journal submission will disclose the preprint record and link it to the published article when available

## Paste-Ready Abstract

**Background:** ACMG/AMP criterion PS4 assigns evidence from variant frequencies in affected and unaffected individuals. PS4-LRCalc extends PS4 by converting case/control carrier counts into continuous likelihood-ratio evidence weights. This interpretation requires the pathogenic-enrichment and lower-OR comparator regions to be defined before the observed carrier allocation is scored.

**Methods:** We compared the Rowlands et al. (2024) observed-noncarrier endpoint formulation with a fixed-cutoff formulation under the same carrier-conditional binomial likelihood. Conditional on fixed study margins, total carrier count, and a prespecified target odds ratio, the fixed formulation defines both integration cutoffs without the observed case-carrier allocation. We evaluated the consequence with a 2,100-cell exact finite-sum atlas and with variant-level and class-burden rows from a frozen UK Biobank whole-genome sequencing PheWAS source.

**Results:** Both implemented cutoffs depend on the observed case-carrier count. For the lower-OR comparator, the displacement from its fixed value is exactly the negative centred carrier count divided by the non-carrier total. The fixed target cutoff is the unique probability root of the expected-table odds-ratio equation; any distinct second root exceeds one. In the exact signed-tier atlas, 820 of 2,100 cells had nonzero probability of a Tavtigian tier change, with a maximum of 0.2553. Empirical tier changes depended on the target-OR selection rule, analysis level, and eligible denominator. Native-rule counts ranged from 4/598 to 127/745 at variant level and from 6/1,463 to 217/1,969 at class-burden level; paired common-support results did not preserve a single ordering across rules.

**Conclusion:** The Rowlands et al. (2024) observed-noncarrier formulation can change assigned PS4 evidence strength because the observed allocation helps define the models used to score it. The fixed-cutoff formulation preserves the likelihood and evidence scale while keeping the scored allocation out of the cutoff definitions, conditional on a prespecified target odds ratio. These are PS4 evidence-assignment events; final ACMG/AMP classification requires all evidence criteria and clinical context.

## Authors

- Authors, affiliations, ORCID IDs: Dr Chey Loveday; Overdog.AI LTD; ORCID 0000-0002-2291-372X
- Corresponding author and email: Dr Chey Loveday; chey@overdog.ai

## Ethics And Public-Data Statement

This methodological study used simulations and secondary analysis of already openly available aggregate case/control summary statistics from the AZ PheWAS portal under its stated data-use terms. It involved no new participant recruitment, intervention, contact, or collection of identifiable participant information, and no individual-level UK Biobank data were accessed or included. No new participant consent was obtained for this secondary aggregate-data analysis. The work did not involve new human-participant research; no study-specific ethics approval or exemption is claimed.

## Funding

This work was self-funded by the author. Neither the author nor Overdog.AI LTD received external grants, payments, services, or in-kind support for any aspect of this work.

## Competing Interests

Chey Loveday contributed to the initial development of the methodology described by @Rowlands2024 and is a coauthor of @Allen2026, which credits contributions to derivation, boundary updating, and Lean4 verification. The author reports no financial competing interests.

## Author Contributions

Chey Loveday: Conceptualization, Methodology, Software, Formal analysis, Investigation, Data curation, Visualization, Writing—original draft, Writing—review and editing, and Project administration.

## Acknowledgements

AstraZeneca UK Ltd is acknowledged as the producer of the AZ PheWAS results.

## Trial Registration

Not applicable. This study did not prospectively assign people or groups to a health-related clinical or educational intervention.

## Clinical Use Statement

This preprint evaluates a method for assigning PS4 evidence strength. It does not provide variant-specific clinical classifications and is not a substitute for disease-specific ACMG/AMP specifications or expert clinical interpretation.

## Data And Code

- Source-data access route: AZ CGR bulk-data landing page, `https://public.cgr.astrazeneca.com/BULK-DOWNLOAD/V01/`; dataset `6319c068-fd59-46d8-85ee-82d82482eb14`; access requires acceptance of the linked AZ PheWAS Data License Agreement
- Repository commit: create immutable tag `v1.0.0` privately from the exact reviewed commit before deposit; publish the repository and GitHub release titled “medRxiv v1” without moving the tag immediately after the initial preprint is visibly posted
- Archive DOI: assigned after archival deposit and added to the versioned record
- Public code and manuscript-artifact licence: MIT for code; CC BY 4.0 for manuscript text and original figures
- Source-data terms: AZ PheWAS Data License Agreement version 1.2, including Research Use Only restrictions and CC BY 4.0 terms for non-restricted uses
- Producer acknowledgement: AstraZeneca UK Ltd
- Repository visibility: private during final review and medRxiv screening; make public immediately after the initial preprint is visibly posted so the manuscript is not posted elsewhere first

## Generative AI Disclosure

OpenAI Codex and ChatGPT were used to assist with manuscript drafting, organization, figure-contract checks, and repository-based consistency checks. The author reviewed and edited AI-assisted content and takes responsibility for the content of this manuscript.

## Reporting Guidelines

This is a mathematical and computational methods study with simulations and secondary analysis of aggregate summary statistics. The manuscript and supplement report the model assumptions, data-generating regimes, parameter grids, target-selection rules, eligibility criteria, outcome definitions, numerical checks, and reproducibility materials. It is not a randomized trial, diagnostic-accuracy study, or systematic review; no compliance with a design-specific checklist for those study types is claimed.
