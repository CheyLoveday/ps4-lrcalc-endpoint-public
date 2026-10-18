from __future__ import annotations

import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import pytest

from scripts.pipeline.export_manuscript_pdf import PDF_FILTER, conversion_command, convert_docx, export_documents


def test_pdf_conversion_requests_tagging_and_an_isolated_profile(tmp_path: Path) -> None:
    command = conversion_command(
        source=tmp_path / "draft 20260913.docx", output_dir=tmp_path / "out", profile=tmp_path / "profile",
        soffice="bundled-soffice",
    )
    assert command[0] == "bundled-soffice"
    assert command[1] == f"-env:UserInstallation={(tmp_path / 'profile').as_uri()}"
    assert command[command.index("--convert-to") + 1] == PDF_FILTER
    assert json.loads(PDF_FILTER.split(":", 2)[2])["UseTaggedPDF"] == {"type": "boolean", "value": "true"}
    assert command[-1] == str(tmp_path / "draft 20260913.docx")


@pytest.mark.parametrize("status,payload", [(1, b"%PDF-1.7"), (0, None), (0, b""), (0, b"not a pdf")])
def test_pdf_conversion_rejects_failed_missing_empty_and_invalid_output(tmp_path: Path, monkeypatch, status, payload) -> None:
    def fake_run(command, **kwargs):
        assert kwargs["timeout"] == 17
        if payload is not None:
            (Path(command[command.index("--outdir") + 1]) / "input.pdf").write_bytes(payload)
        return subprocess.CompletedProcess(command, status, stdout="", stderr="diagnostic")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(RuntimeError):
        convert_docx(
            source=tmp_path / "input.docx", output_dir=tmp_path / "out", profile=tmp_path / "profile",
            soffice="bundled-soffice", timeout=17,
        )


def test_pdf_export_manifest_has_hashes_without_machine_paths(tmp_path: Path, monkeypatch) -> None:
    main = tmp_path / "main.docx"
    supplement = tmp_path / "supplement.docx"
    for path in (main, supplement):
        with ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body/></w:document>')
    profiles = []

    def fake_run(command, **kwargs):
        if "--version" in command:
            return subprocess.CompletedProcess(command, 0, stdout="LibreOffice test-version\n", stderr="")
        if command[0] == "pdftotext":
            return subprocess.CompletedProcess(command, 0, stdout="Visible text\f", stderr="")
        profiles.append(command[1])
        out = Path(command[command.index("--outdir") + 1]) / f"{Path(command[-1]).stem}.pdf"
        out.write_bytes(b"%PDF-1.7\nfixture")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    report = export_documents(main_docx=main, supplement_docx=supplement, out_root=tmp_path / "final")
    assert len(set(profiles)) == 2
    assert str(tmp_path) not in json.dumps(report)
    assert report["converter"]["version"] == "LibreOffice test-version"
    assert report["documents"]["main_manuscript"]["source"]["filename"] == "main.docx"
    for record in report["documents"].values():
        assert len(record["source"]["sha256"]) == 64
        assert len(record["output"]["sha256"]) == 64
    assert json.loads((tmp_path / "final" / "pdf_export_manifest.json").read_text()) == report


def test_document_coverage_rejects_disappeared_table_and_converter_glyphs(tmp_path):
    from scripts.pipeline.export_manuscript_pdf import document_content_findings
    path = tmp_path / "source.docx"
    with ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", '''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Unique scope statement</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>''')
    assert document_content_findings(path, "Unique scope statement\f")["status"] == "REVIEW_REQUIRED"
    report = document_content_findings(path, "Other visible text ¿\f\f")
    assert report["status"] == "FAIL"
    assert report["unexpected_error_glyphs"] == ["U+00BF"]
    assert report["missing_prose_cells"] == [{"table":1,"row":1,"cell":1,"reason":"missing_or_changed_cell"}]
    assert report["textless_pages_requiring_review"] == [2]


def _table_docx(path: Path, rows: list[list[str]], *, math_cells: set[tuple[int, int]] | None = None) -> Path:
    from xml.sax.saxutils import escape
    math_cells = math_cells or set()
    lines = ['<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
             'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><w:body><w:tbl>']
    for row_number, row in enumerate(rows, 1):
        lines.append("<w:tr>")
        for cell_number, value in enumerate(row, 1):
            text = escape(value)
            inner = f"<m:oMath><m:r><m:t>{text}</m:t></m:r></m:oMath>" if (row_number, cell_number) in math_cells else f"<w:r><w:t>{text}</w:t></w:r>"
            lines.append(f"<w:tc><w:p>{inner}</w:p></w:tc>")
        lines.append("</w:tr>")
    lines.append("</w:tbl></w:body></w:document>")
    with ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", "".join(lines))
    return path


@pytest.mark.parametrize("pdf_text,expected", [
    ("Maximum probability 0.255308\f", "PASS"),
    ("Maximum probability\f", "FAIL"),
    ("Maximum probability 0.999999\f", "FAIL"),
])
def test_numeric_table_cell_is_preserved(tmp_path, pdf_text, expected):
    from scripts.pipeline.export_manuscript_pdf import document_content_findings
    docx = _table_docx(tmp_path / "numeric.docx", [["Maximum probability", "0.255308"]])
    assert document_content_findings(docx, pdf_text)["status"] == expected


def test_sign_decimal_and_inequality_are_not_normalized_away(tmp_path):
    from scripts.pipeline.export_manuscript_pdf import document_content_findings
    docx = _table_docx(tmp_path / "numeric.docx", [["Bound", "123456789012345", "0.25", "≤ 1"]])
    for pdf_text in ("Bound -123456789012345 0.25 ≤ 1\f",
                     "Bound 123456789012345 0.2.5 ≤ 1\f",
                     "Bound 123456789012345 0.25 < 1\f"):
        assert document_content_findings(docx, pdf_text)["status"] == "FAIL"


def test_duplicate_and_swapped_cell_associations_fail(tmp_path):
    from scripts.pipeline.export_manuscript_pdf import document_content_findings
    docx = _table_docx(tmp_path / "duplicate.docx", [["Repeated explanatory statement", "A"],
                                                  ["Repeated explanatory statement", "B"]])
    assert document_content_findings(docx, "Repeated explanatory statement A B\f")["status"] == "FAIL"
    assert document_content_findings(docx, "Repeated explanatory statement B Repeated explanatory statement A\f")["status"] == "FAIL"


def test_math_and_figure_only_page_require_review(tmp_path):
    from scripts.pipeline.export_manuscript_pdf import document_content_findings
    docx = _table_docx(tmp_path / "math.docx", [["Expected", "=1"]], math_cells={(1, 2)})
    report = document_content_findings(docx, "Expected\f\f")
    assert report["status"] == "REVIEW_REQUIRED"
    assert report["review_required_cells"] == [{"table": 1, "row": 1, "cell": 2, "reason": "math_extraction"}]
    assert report["textless_pages_requiring_review"] == [2]


def _add_prose(docx: Path, text: str) -> Path:
    from xml.sax.saxutils import escape
    with ZipFile(docx) as archive:
        xml = archive.read("word/document.xml").decode()
    xml = xml.replace("<w:body>", f"<w:body><w:p><w:r><w:t>{escape(text)}</w:t></w:r></w:p>")
    with ZipFile(docx, "w") as archive:
        archive.writestr("word/document.xml", xml)
    return docx


def _layout(lines: list[tuple[float, list[tuple[float, str]]]]) -> dict:
    from scripts.pipeline.export_manuscript_pdf import parse_pdf_layout
    from xml.sax.saxutils import escape
    body = []
    for y, words in lines:
        body.append("<line>")
        for x, value in words:
            body.append(f'<word xMin="{x}" xMax="{x + len(value) * 5}" yMin="{y}" yMax="{y + 10}">{escape(value)}</word>')
        body.append("</line>")
    return parse_pdf_layout('<html><body><doc><page width="600" height="800"><flow><block>'
                            + "".join(body) + '</block></flow></page></doc></body></html>')


def test_table_numeric_value_surviving_only_in_prose_cannot_pass(tmp_path):
    from scripts.pipeline.export_manuscript_pdf import document_content_findings
    docx = _add_prose(_table_docx(tmp_path / "source.docx", [["Bound", "0.25"]]), "Prior result 0.25")
    report = document_content_findings(docx, "Prior result 0.25 Bound\f")
    assert report["status"] == "FAIL"
    assert report["missing_cells"] == [{"table": 1, "row": 1, "cell": 2, "reason": "missing_or_changed_cell"}]
    assert report["cell_inventory"][1]["text"] == "0.25"
    assert len(report["docx_sha256"]) == 64


def test_positional_evidence_rejects_far_away_prose_as_table_cell(tmp_path):
    from scripts.pipeline.export_manuscript_pdf import document_content_findings
    docx = _table_docx(tmp_path / "source.docx", [["Bound", "0.25"]])
    layout = _layout([(100, [(40, "Bound")]), (450, [(40, "Prior"), (80, "result"), (140, "0.25")])])
    report = document_content_findings(docx, "Bound Prior result 0.25\f", layout)
    assert report["status"] == "REVIEW_REQUIRED"
    assert all(finding["reason"] == "ambiguous_printed_row_or_cell_location"
               for finding in report["review_required_cells"])


def test_positional_evidence_accepts_unique_complete_printed_row(tmp_path):
    from scripts.pipeline.export_manuscript_pdf import document_content_findings
    docx = _add_prose(_table_docx(tmp_path / "source.docx", [["Bound", "0.25"]]), "Prior result 0.25")
    layout = _layout([(40, [(40, "Prior"), (80, "result"), (140, "0.25")]),
                      (100, [(40, "Bound"), (240, "0.25")])])
    report = document_content_findings(docx, "Prior result 0.25 Bound 0.25\f", layout)
    assert report["status"] == "PASS"
    assert report["position_evidence"] == "poppler_bbox_layout"


def _visual_review_fixture(tmp_path):
    import hashlib
    pdf = tmp_path / "source.pdf"
    pdf.write_bytes(b"%PDF-1.7\nreview-fixture")
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    finding = {"table": 1, "row": 1, "cell": 2, "reason": "math_structure_requires_visual_review"}
    coverage = {"status": "REVIEW_REQUIRED", "review_required_cells": [finding],
                "textless_pages_requiring_review": [2]}
    pages = {"pdf_sha256": digest, "pages": [{"page": 1, "sha256": "a" * 64}, {"page": 2, "sha256": "b" * 64}]}
    review = {"status": "COMPLETE", "pdf_sha256": digest, "unresolved_findings": [],
              "cell_dispositions": [{"finding": finding, "pdf_sha256": digest, "page": 1,
                                     "page_sha256": "a" * 64, "region": [0.1, 0.2, 0.5, 0.3],
                                     "decision": "VERIFIED_PRESENT_AND_CORRECT", "note": "The bound is visible in row 1, column 2."}],
              "textless_page_dispositions": [{"page": 2, "pdf_sha256": digest, "page_sha256": "b" * 64,
                                              "decision": "VERIFIED_VISUALLY", "note": "Figure page inspected."}]}
    return pdf, coverage, review, pages


def test_located_visual_cell_dispositions_bind_exact_pdf_and_page(tmp_path):
    from scripts.pipeline.export_manuscript_pdf import validate_cell_review
    validate_cell_review(*_visual_review_fixture(tmp_path))


@pytest.mark.parametrize("change", ["copied_findings", "pdf", "page_hash", "page", "region", "decision", "note", "textless"])
def test_cell_review_rejects_unlocated_or_unbound_dispositions(tmp_path, change):
    from scripts.pipeline.export_manuscript_pdf import validate_cell_review
    pdf, coverage, review, pages = _visual_review_fixture(tmp_path)
    item = review["cell_dispositions"][0]
    if change == "copied_findings":
        review["cell_dispositions"] = coverage["review_required_cells"]
    elif change == "pdf":
        item["pdf_sha256"] = "c" * 64
    elif change == "page_hash":
        item["page_sha256"] = "c" * 64
    elif change == "page":
        item["page"] = 8
    elif change == "region":
        item["region"] = [0.5, 0.2, 0.1, 0.3]
    elif change == "decision":
        item["decision"] = "UNREVIEWED"
    elif change == "note":
        item["note"] = " "
    else:
        review["textless_page_dispositions"] = []
    with pytest.raises(ValueError):
        validate_cell_review(pdf, coverage, review, pages)


def test_extraction_failure_keeps_actual_pdfs_and_fail_manifest(tmp_path, monkeypatch):
    main = _table_docx(tmp_path / "main.docx", [["Bound", "0.25"]])
    supplement = _table_docx(tmp_path / "supplement.docx", [["Bound", "0.25"]])
    def fake_run(command, **kwargs):
        if "--version" in command:
            return subprocess.CompletedProcess(command, 0, stdout="LibreOffice test-version\n", stderr="")
        if command[0] == "pdftotext":
            raise subprocess.CalledProcessError(1, command)
        out = Path(command[command.index("--outdir") + 1]) / f"{Path(command[-1]).stem}.pdf"
        out.write_bytes(b"%PDF-1.7\nfixture")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    report = export_documents(main_docx=main, supplement_docx=supplement, out_root=tmp_path / "final")
    assert all(record["content_coverage"]["status"] == "FAIL" for record in report["documents"].values())
    assert (tmp_path / "final/main_manuscript.pdf").is_file()
    assert (tmp_path / "final/supplementary_material.pdf").is_file()
    assert (tmp_path / "final/pdf_export_manifest.json").is_file()


def test_fragmented_duplicate_prose_headers_require_review_without_numeric_relaxation(tmp_path):
    from scripts.pipeline.export_manuscript_pdf import document_content_findings
    docx = _table_docx(tmp_path / "header.docx", [["Median implemented/fixed LR", "A"],
                                              ["Median implemented/fixed LR", "B"]])
    report = document_content_findings(docx, "Median implemented/ fixed LR A Median implemented/ fixed LR B\f")
    assert report["status"] == "REVIEW_REQUIRED"
    assert report["missing_cells"] == []
    assert sum(item["reason"] == "ambiguous_text_extraction" for item in report["review_required_cells"]) == 2


def test_printed_row_matching_does_not_take_duplicate_numbers_from_adjacent_rows(tmp_path):
    from scripts.pipeline.export_manuscript_pdf import document_content_findings
    docx = _table_docx(tmp_path / "source.docx", [["First", "0.25"], ["Second", "0.25"]])
    layout = _layout([(100, [(40, "First"), (240, "0.25")]),
                      (117.3, [(40, "Second"), (240, "0.25")])])
    assert document_content_findings(docx, "First 0.25 Second 0.25\f", layout)["status"] == "PASS"
    misplaced = _layout([(100, [(40, "First"), (240, "0.25")]),
                         (117.3, [(40, "Second")]), (400, [(240, "0.25")])])
    assert document_content_findings(docx, "First 0.25 Second 0.25\f", misplaced)["status"] != "PASS"


def test_geometry_supported_wrapped_alphanumeric_label_requires_review(tmp_path):
    from scripts.pipeline.export_manuscript_pdf import document_content_findings
    docx = _table_docx(tmp_path / "label.docx", [["Figure5A.01", "18.70"]])
    layout = _layout([(100, [(40, "Figure5A.")]), (113, [(40, "01")]), (100, [(240, "18.70")])])
    report = document_content_findings(docx, "Figure5A.\n01 18.70\f", layout)
    assert report["status"] == "REVIEW_REQUIRED"
    assert report["missing_cells"] == []
    assert any(item["reason"] == "wrapped_alphanumeric_label_requires_visual_review"
               for item in report["review_required_cells"])
    changed = _layout([(100, [(40, "Figure5A.")]), (113, [(40, "02")]), (100, [(240, "18.70")])])
    assert document_content_findings(docx, "Figure5A.\n02 18.70\f", changed)["status"] == "FAIL"
    assert document_content_findings(docx, "Figure5A.\n01 18.70\f")["status"] == "FAIL"
