# Third-party notices and data terms

The MIT and CC BY 4.0 grants in this repository apply only to material for
which Chey Loveday holds the relevant rights. They do not override upstream
data-use agreements, database rights, confidentiality terms, or attribution
requirements.

## AstraZeneca PheWAS summary statistics

The empirical analysis uses frozen extracts derived from AstraZeneca Centre
for Genomics Research PheWAS dataset
`6319c068-fd59-46d8-85ee-82d82482eb14`. AstraZeneca UK Ltd is acknowledged as
the producer. The public source route is the
[AZ CGR bulk-data landing page](https://public.cgr.astrazeneca.com/BULK-DOWNLOAD/V01/).
The source summary statistics remain governed by the AZ PheWAS
Data License Agreement version 1.2, including its Research Use Only
restrictions and its CC BY 4.0 terms for non-restricted uses. Any permitted
redistribution must preserve that agreement, its restrictions, and producer
attribution. A frozen copy of the official agreement that was in force for
this release is included as plain text at
`artifacts/raw/legal/AZ_PHEWAS_DATA_LICENSE_v1.2.txt`, with retrieval metadata
and a SHA-256 record beside it.

The public repository excludes source AZ PheWAS rows, normalized snapshots,
row identifiers, phenotype identifiers, and individual-level UK Biobank data.
Its permitted aggregate audit summaries and derived counts remain Research
Use Only and must not be used for clinical decision support, diagnosis,
therapy, patient-specific risk, regulatory submission, or re-identification.

## UK Biobank

The public package does not include individual-level UK Biobank data. Any
access-controlled source data remain governed by the relevant upstream terms.

## Publications and bibliographic metadata

Reference metadata is supplied for scholarly citation. The cited publications
and their contents remain under their publishers' or authors' applicable
terms. The optional `ps4lr_profile_run` workpack records expected paths for a
cited publication and its supplementary workbook, but those third-party files
are not redistributed and must be obtained under their applicable terms.

## Pandoc analytical DOCX reference

`assets/pandoc/reference.docx` is adapted from the complete default reference
data shipped with Pandoc 3.9.0.2, not an original document template relicensed
under this repository's MIT grant. Copyright (C) 2006–2024 John MacFarlane and
Pandoc contributors. The upstream material retains GPL-2.0-or-later terms;
the licence is included in `assets/pandoc/LICENSE-PANDOC.md`. See the
[versioned upstream copyright notice](https://github.com/jgm/pandoc/blob/3.9.0.2/COPYRIGHT)
and [reference XML sources](https://github.com/jgm/pandoc/tree/3.9.0.2/data/docx).

The reference was modified on 13 September 2026 for Calibri body text, black
headings, table borders, explicit Letter dimensions and margins, and
deterministic public metadata. Its XML source is directly available by
opening the DOCX as a ZIP archive; the reproducible transformation is
`scripts/pipeline/build_docx_reference.py`. The original scientific text,
figures and analysis code retain their separately stated licences.
