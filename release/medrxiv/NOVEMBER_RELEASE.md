# November 2026 medRxiv release candidate

[Candidate manifest](MEDRXIV_V1_MANIFEST.json) records the three submission
PDFs, their page counts, publication sources, citation files, proof source
and evidence hashes. The Markdown files in the
[November edition](../../manuscript/versions/medrxiv/november/)
are its editable sources. Its Word and PDF exports are review artifacts.

The two clean EU workflows each verified 100 archived input objects,
regenerated 5,066 rows, independently checked 45,594 policy coordinates
and regenerated all nine aggregate reports. The final comparison
reconciled 48 products and 93 quantity entries. The historical exact
normalisation and first Linux sweep hash mismatches were retained. The
isolated variant p-value difference preserved the significance decision,
policy decisions and all nine aggregate reports. The manuscript trace
and checks on the later exact sweep inputs are bound in the manifest.

The reviewed supplement linked to 12 destinations in the private research
repository. The candidate redirects its 33 proof annotations and corresponding
Word relationships to a pinned commit in this repository. The DOCX check
found one changed member, `word/_rels/document.xml.rels`. The PDF checks
reproduced the extracted text and all 42 page rasters exactly using Poppler.
They also matched all 340 table rows, 1,746 populated cells and five figures.
The review inspected the proof navigation, tables and page flow.
[Document checks](november-document-verification.json)

## Sign-off and publication

1. Check the exact three PDF uploads and the submission metadata against the
   manifest. Inspect the medRxiv-generated proof and record author approval
   against the candidate commit and manifest checksum.
2. Enable GitHub immutable releases and create the private annotated
   `v1.0.0` tag on the approved commit. Record the tag object and peeled
   commit alongside the manifest checksum.
3. Verify that medRxiv v1 is publicly posted and record its DOI. Compare the
   posted documents with the approved package before changing visibility.
4. Make this standalone repository public. Confirm the pinned proof links
   work while signed out and confirm the repository is enabled in Zenodo.
   Publish the GitHub release titled **medRxiv v1** from the existing tag.
   [Zenodo GitHub setup](https://help.zenodo.org/docs/github/enable-repository/)
5. Verify the automatically assigned version DOI and archive contents against
   the tagged export. Add the verified DOIs to the citation materials on
   `main`, release notes, Overdog.ai project and publications pages, and
   posting verification record. Verify the immutable tag object and commit
   again after updating the records.
