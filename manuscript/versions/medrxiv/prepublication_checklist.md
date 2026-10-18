# medRxiv Pre-Publication Checklist

For the clinical-genetics methods manuscript *Observed-count-dependent cutoffs in PS4-LRCalc can misassign ACMG/AMP PS4 evidence strength*.

Status snapshot: 29 September 2026. The integrated source awaits remote empirical validation and new final documents. The 13/17 September preparation evidence is historical and does not certify the integrated candidate. Source facts and prior factual author declarations remain distinguished from exact-file verification below. Tick only facts verified for the files being deposited. Unticked items are blocked, require author confirmation, must be repeated immediately before submission, or are labelled as post-posting actions. Human eligibility and exact-file approval are recorded separately in `submission_record.md`.

## Official-Scope Corrections

- [x] Planned article type: **Research article**.
- [x] Recommended subject category: **Genetic and Genomic Medicine**; confirm the live submission-system label.
- [x] medRxiv permits one subject category; **Genetic and Genomic Medicine** is the intended sole category.
- [x] The manuscript is framed as an original methods/computational health-research article with exact analysis and empirical reanalysis, not as a rebuttal, commentary, or narrative review.
- [x] Project-selected packaging contract: one self-contained main-manuscript PDF containing main text, main figures/tables, captions, references, and declarations; the supplement is a separate accessible file. A combined repository copy is optional and is not the planned medRxiv upload route.
- [x] Public code before submission is not a general medRxiv requirement. Because this repository contains manuscript source, it remains private through final review and medRxiv screening to avoid a separate public manuscript posting; its temporary access restriction is stated accurately and it is scheduled for public release immediately after medRxiv v1 is visibly posted.

## Related Work, Scope, And Competing-Interest Preflight

- [x] The 2024 PS4-LRCalc paper acknowledges Chey Loveday for a contribution to the initial development of the methodology: [Rowlands et al., 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11503184/).
- [x] [Allen et al., 2026 v1](https://www.medrxiv.org/content/10.64898/2026.05.13.26353095v1) is a distinct related application preprint, posted 17 May 2026, on which Chey Loveday is a coauthor; it is not a prior version of this manuscript.
- [x] The public analysis code linked by Allen et al. documents a fixed-quadratic boundary calculation for both cutoffs. It does not support a claim that the published 2026 application used the historic observed-noncarrier endpoint or requires correction. Because the preprint does not pin a release/hash, this is evidence about the publicly documented implementation, not cryptographic proof of every deposited calculation.
- [x] Author ratifies the final scope wording: this manuscript concerns the observed-noncarrier endpoint formulation described in Rowlands et al. (2024), not the public updated-thresholds implementation documented by Allen et al. (2026).
- [x] Allen et al. (2026) is cited as related work in the exact manuscript and supplementary sources.
- [x] The source competing-interests declaration transparently records the verified Rowlands/Allen methodological relationship, reports no financial competing interests, and states Overdog.AI LTD as the affiliation.

## 1. Eligibility And Author Approval

- [x] The work is a complete health-sciences methods/research article containing methods, exact finite-sum analysis, simulations, and aggregate empirical reanalysis.
- [ ] Dr Chey Loveday has reviewed and approved the exact final main PDF, supplement, metadata, declarations, and selected licence, and consents to deposition on medRxiv.
- [ ] Immediately before deposit, recheck that the manuscript has not appeared on another preprint server or public online venue as a manuscript, including in any public repository containing manuscript text.
- [ ] Author confirms that the manuscript has not been accepted for publication and has not already been published.
- [ ] If journal submission is planned or active, record the journal and confirm its preprint policy.
- [ ] Confirm **Research article** and **Genetic and Genomic Medicine** in the live medRxiv form.

## 2. Final Main PDF And Separate Supplement

- [ ] Regenerate the main PDF at `final/main_manuscript.pdf` from the integrated source and bind its exact bytes to the final manifest.
- [ ] Regenerate the supplement at `final/supplementary_material.pdf` from the same accepted input closure.
- [ ] Regenerate and audit the paired DOCXs; record their producing source and exact hashes. Earlier export manifests do not certify the integrated candidate.
- [ ] Verify the exact title, full author name, affiliation and abstract in the regenerated main PDF.
- [ ] Public corresponding-author email is present and identical in the main PDF and submission form.
- [x] Current manuscript and submission-metadata sources use the author-provided public corresponding email `chey@overdog.ai`.
- [ ] Author order, spelling, initials, ORCID, and affiliation match across PDFs and the submission form.
- [ ] Inspect every page of the regenerated final main/supplement pair and record actual counts and exact PDF hashes. The earlier 20/33-page reviews and hash pairs in `preparation_review_20260913.md` are historical and do not certify the integrated closeout bytes.
- [ ] Inspect legibility, clipping and caption layout on every page at the actual embedding size; bind complete coverage to the regenerated PDF hashes.
- [ ] Audit the new DOCXs for tracked changes, hidden text, private paths, comments and document metadata; bind the result to their exact hashes.
- [ ] Repeat privacy/metadata inspection on the exact final PDFs and uploaded conversion proof.
- [ ] Confirm permission or an applicable licence for every third-party item; no unverified third-party figure, logo, substantial quotation, or data excerpt is included.
- [x] The manuscript says it is a preprint and is not peer reviewed.
- [x] The clinical-use statement says the work is not variant-specific clinical guidance and is not a substitute for expert interpretation.

## 3. Manuscript Declarations

- [x] Data Availability identifies AZ PheWAS dataset `6319c068-fd59-46d8-85ee-82d82482eb14`, the live unauthenticated bulk-data landing page, the provider agreement, non-redistribution of source rows, and absence of released individual-level participant data.
- [ ] Code Availability names the exact repository URL and immutable `v1.0.0` tag after the private tag exists.
- [ ] Add the archival DOI if/when a persistent software archive is created; do not invent it in advance.
- [x] The Funding statement says the work was self-funded by the author and that neither the author nor Overdog.AI LTD received external grants, payments, services, or in-kind support for any aspect of it.
- [x] The declaration includes the verified Rowlands/Allen methodological relationship and reports no financial competing interests. Approval of the exact final package remains unchecked in section 1.
- [x] Ethics text accurately describes simulations, aggregate AZ PheWAS summary data, no individual-level UK Biobank data, no new recruitment/intervention/contact, and no identifiable participant collection.
- [x] Evidence for the medRxiv already-openly-available-data route has been checked: the AZ source documents public aggregate summary-statistic access under a data-use agreement, and the release boundary excludes source rows and individual-level UK Biobank data.
- [x] Ethics placeholders have been replaced with the open-aggregate-data statement: no newly recruited participants, no source individual-level UK Biobank data, no new participant consent for the secondary analysis, and no study-specific ethics approval or exemption claimed.
- [x] Manuscript, submission metadata, and JCE declaration sources contain the same ethics/consent wording. Final author confirmation of that factual declaration remains in `submission_record.md`.
- [x] Trial registration is stated as not applicable because no people or groups were prospectively assigned to a health-related intervention.
- [x] The sole-author CRediT statement is populated consistently across declaration sources; approval of the exact final package remains in section 1.
- [x] Acknowledgements consistently name AstraZeneca UK Ltd as producer of the AZ PheWAS results; no additional acknowledgement is asserted.
- [x] Generative-AI assistance is disclosed and author responsibility is stated.
- [x] Submission metadata explains the mathematical/computational study design and its reporting materials without claiming compliance with an inapplicable trial, diagnostic-accuracy, or systematic-review checklist.

## Current Scientific Source Corrections

- [x] Supplementary Methods S6 defines evidence points as log(LR)/log(2.08), uses evidence-point differences for the additive decomposition, and states how component dominance is compared.
- [x] All main manuscript variants distinguish signed evidence-point boundaries from reciprocal LR cutpoints.
- [x] Supplementary Methods S3 states the positive carrier-total, observed-noncarrier, and target conditions needed for mixed-table cancellation.
- [x] Main-text descriptions of supplementary Figure S3 specify the central 99.99% displayed binomial support; exact atlas sums remain over the complete count space.
- [x] Figure 5 caption and selection-method sources use numeric target-gap bins for every target rule, with an explicit numerical tolerance at the bin boundaries.
- [x] Regenerated and validated the dependent figure package, tables, manuscript candidates and PDFs after the scientific source corrections. The final September source suite passed 505 tests, including added portability regressions; fresh-clone verification remains a separate exact-commit check.

## 4. Privacy, Provenance, And Permissions

- [x] The selected September source files and document packages have been checked for credentials, local paths, restricted payloads and private metadata. This preparation check does not replace the exact clean-repository manifest/history scan below.
- [ ] Complete the final contextual review for direct and indirect participant/family identifiers, rare identifying combinations, dates, locations, pedigrees, accession credentials, and embedded metadata.
- [ ] Confirm that each released aggregate table cannot reasonably be combined with public information to identify a participant or family.
- [x] The released-manuscript plan identifies the empirical source dataset and provider agreement.
- [x] Source AZ PheWAS rows and normalized snapshots are classified `not_redistributed`; only permitted aggregate summaries and internally generated analysis outputs are planned for the clean repo.
- [x] The tracked-file manifest and third-party notices have been reviewed against the AZ agreement and the other released external inputs.
- [ ] Re-run the restricted-payload, Git-LFS, and history scan on the new final clean-history repository.

## 5. Code Release

- [x] Preserved the previous private repository and local checkout under the dated `ps4-lrcalc-endpoint-public-archive-20260913` name, and created the replacement repository explicitly private at `https://github.com/CheyLoveday/ps4-lrcalc-endpoint-public`.
- [ ] Verify the replacement's independent root history and exact remote commit after exporting and pushing the reviewed candidate.
- [ ] Immutable tag `v1.0.0` exists privately before deposit and points to the exact reviewed source used to produce the final PDFs; the submitted PDF hashes are recorded alongside it. The GitHub release “medRxiv v1” is published from that unchanged tag after posting.
- [ ] Code Availability cites that tag rather than an unpinned branch.
- [x] The release-source README documents purpose, layout, installation, dependencies, execution order, expected runtime, expected outputs, and restricted-data boundaries.
- [x] Python dependencies are recorded in `pyproject.toml` and pinned in `uv.lock`.
- [x] Deterministic seeds and software/package versions needed for the released manuscript-facing runs are recorded in the clean repo.
- [ ] In a fresh clone of the exact new release repository, regenerate the default figures/tables and validate packaged empirical figures/tables against released hashes and permitted summaries; restricted-input reruns remain separately gated.
- [ ] Run `make verify-integrity`, `make reproduce`, `make medrxiv-candidate`, appropriate regression tests, and `make release-hygiene` in that fresh clone.
- [ ] Confirm that the fresh clone remains clean after all final-release gates.
- [ ] Run the secret/history scan on the exact new clean-history repository for API keys, tokens, passwords, local paths, sensitive files, restricted data, LFS pointers, and oversized blobs.
- [x] Code licence: MIT. Manuscript text and original figures: CC BY 4.0. Third-party material retains upstream terms.

## 6. Data And Supplements

- [x] The public-export selection includes the released simulation grids, sample sizes, carrier-count construction, odds-ratio settings, cutoffs, scenario identifiers, and random seeds used for the manuscript; the final inventory is `PUBLIC_RELEASE_MANIFEST.json` in the isolated repository.
- [x] Complete permitted derived results underlying the main figures and tables are present in documented reusable formats; non-redistributed source-row dependencies are explicit.
- [x] `DATA_DICTIONARY.md` defines the manuscript-facing released fields, coding conventions, units, and missing-value conventions.
- [x] The empirical-processing code and non-redistributed-input contract document the transformation from cited source material to released aggregate summaries.
- [x] Large/restricted source datasets are excluded from the repository rather than treated as ordinary medRxiv supplements.
- [ ] Open each exact final supplemental file and confirm its filename is informative and its contents are necessary to interpret or reproduce the preprint.

## 7. Submission Form And Final Action

- [ ] medRxiv account is registered and accessible.
- [ ] Upload only the intended final main PDF and separate supplement under this project's selected packaging route.
- [ ] Form metadata matches the main PDF exactly: title, paste-ready abstract, author, ORCID, affiliation, corresponding author/email, article type, and category.
- [ ] Complete all data, ethics, consent, funding, competing-interest, intervention-registration, and reporting-guideline fields.
- [ ] Review and record the selected reuse licence; planned manuscript licence is CC BY 4.0, one of medRxiv's supported choices rather than a mandated option.
- [ ] Inspect the converted/submission proof for symbols, equations, figure placement, captions, hyperlinks, and tables.
- [ ] Author acknowledges that medRxiv screens but does not peer review before posting; screening normally takes roughly 2–4 days but may take longer, includes automated prior-online/plagiarism checks and clinical/public-harm review, cannot be scheduled or embargoed to a requested date/time, and may generate author queries.
- [ ] Author acknowledges medRxiv's text-mining consent and that a posted preprint is public and citable, ordinarily cannot be removed, retains earlier versions after revision, and remains accessible with a withdrawal statement if withdrawn.
- [ ] Save the confirmation email, submission identifier, final submitted files and hashes, private-repo commit, later public tag/release, archive DOI if any, licence, and submission/posting dates in `submission_record.md`.

## 8. After Visible Posting (Not Predeposit Blockers)

- [ ] Update repository wording to posted/public and run the `POSTED` gate.
- [ ] Make the repository public and publish the GitHub release “medRxiv v1” from the existing unchanged `v1.0.0` tag.
- [ ] Test the public repository, release, and data-access links in a private/incognito browser session without author credentials.
- [ ] If practical, archive the public tagged release in a persistent repository, record its DOI, and update the versioned citation metadata.

## Current Hard Blockers

1. Complete and validate the new private clean-history release repository with the intended public Git identity.
2. Record accepted/published, prior-posting, and journal-submission eligibility confirmations in `submission_record.md`.
3. Complete the final author read-through and exact-file approval, including all declarations, acknowledgements, AI-assisted content, licence, and deposition consent.
4. Finish the fresh-clone rebuild, regenerate candidate DOCX files and separate PDFs, and complete page-by-page/PDF-validator inspection.
5. Create the private immutable tag and complete medRxiv account/upload/converted-proof actions.

## Official Sources Previously Checked

- medRxiv Submission Guide: <https://www.medrxiv.org/submit-a-manuscript>
- medRxiv FAQ: <https://www.medrxiv.org/about/FAQ>
- medRxiv Screening Procedures: <https://connect.medrxiv.org/news/2022/06/13/screening_procedures>
- Genetic and Genomic Medicine collection: <https://www.medrxiv.org/collection/genetic-and-genomic-medicine>
- Rowlands et al. (2024): <https://pmc.ncbi.nlm.nih.gov/articles/PMC11503184/>
- Allen et al. (2026 v1): <https://www.medrxiv.org/content/10.64898/2026.05.13.26353095v1>
- AZ CGR bulk-data landing page: <https://public.cgr.astrazeneca.com/BULK-DOWNLOAD/V01/>

The software-release, clean-clone, privacy, data-dictionary, incognito-link, and archival-DOI items above are deliberately stricter project controls where medRxiv does not make them universal submission prerequisites.
