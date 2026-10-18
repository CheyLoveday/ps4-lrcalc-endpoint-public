from __future__ import annotations

from collections.abc import Sequence
import hashlib
import json
from pathlib import Path

import pytest

from scripts.validators.validate_preprint_pdf import (
    CommandResult,
    main,
    validate_pdf,
    write_report,
)

TITLE = "A fixed-cutoff PS4 manuscript"
AUTHOR = "Chey Loveday"

VALID_PDFINFO = """\
Title:           A fixed-cutoff PS4 manuscript
Author:          Chey Loveday
Tagged:          yes
JavaScript:      no
Pages:           45
Encrypted:       no
PDF version:     1.7
"""

VALID_TEXT = """\
A fixed-cutoff PS4 manuscript

Chey Loveday

Main manuscript text.

References

Reference list.

Supplementary Material

Supplementary text.
"""

VALID_FONTS = """\
name                                 type              encoding         emb sub uni object ID
------------------------------------ ----------------- ---------------- --- --- --- ---------
ABCDEE+ArialMT                       TrueType          WinAnsi          yes yes yes     12  0
FGHIJJ+TimesNewRomanPSMT             Type 1C           Custom           yes yes yes     24  0
"""


class FakeTools:
    def __init__(
        self,
        *,
        pdfinfo: CommandResult | None = None,
        pdftotext: CommandResult | None = None,
        pdffonts: CommandResult | None = None,
        qpdf_encryption: CommandResult | None = None,
        qpdf_json: CommandResult | None = None,
        unavailable: set[str] | None = None,
    ) -> None:
        self.results = {
            "pdfinfo": pdfinfo or CommandResult(0, VALID_PDFINFO),
            "pdftotext": pdftotext or CommandResult(0, VALID_TEXT),
            "pdffonts": pdffonts or CommandResult(0, VALID_FONTS),
        }
        self.qpdf_encryption = qpdf_encryption or CommandResult(0, "File is not encrypted\n")
        self.qpdf_json = qpdf_json or CommandResult(0, "{}\n")
        self.unavailable = unavailable or set()
        self.commands: list[list[str]] = []

    def locate(self, name: str) -> str | None:
        if name in self.unavailable:
            return None
        return f"/mock/bin/{name}"

    def run(self, command: Sequence[str]) -> CommandResult:
        argv = list(command)
        self.commands.append(argv)
        name = Path(argv[0]).name
        if name == "qpdf":
            if "--show-encryption" in argv:
                return self.qpdf_encryption
            return self.qpdf_json
        return self.results[name]


def _pdf(tmp_path: Path, data: bytes = b"%PDF-1.7\nmock body\n%%EOF\n") -> Path:
    path = tmp_path / "submission.pdf"
    path.write_bytes(data)
    return path


def _failed_checks(report: dict[str, object]) -> set[str]:
    findings = report["findings"]
    assert isinstance(findings, list)
    return {
        str(finding["check"]) for finding in findings if isinstance(finding, dict) and finding.get("status") == "FAIL"
    }


def _audit(
    path: Path,
    tools: FakeTools,
) -> dict[str, object]:
    return validate_pdf(
        path,
        expected_title=TITLE,
        expected_author=AUTHOR,
        tool_locator=tools.locate,
        command_runner=tools.run,
    )


def test_valid_pdf_passes_and_records_reproducibility_fields(tmp_path: Path) -> None:
    data = b"%PDF-1.7\nmock body\n%%EOF\n"
    path = _pdf(tmp_path, data)
    tools = FakeTools()

    report = _audit(path, tools)

    assert report["status"] == "PASS"
    assert report["hard_fail_count"] == 0
    assert report["sha256"] == hashlib.sha256(data).hexdigest()
    assert report["bytes"] == len(data)
    assert report["pages"] == 45
    assert report["schema_id"] == "preprint_pdf_audit_v1"
    assert report["tools"] == {
        "pdfinfo": {
            "available": True,
            "path": "/mock/bin/pdfinfo",
            "returncode": 0,
        },
        "pdffonts": {
            "available": True,
            "path": "/mock/bin/pdffonts",
            "returncode": 0,
            "font_count": 2,
        },
        "pdftotext": {
            "available": True,
            "path": "/mock/bin/pdftotext",
            "returncode": 0,
        },
        "qpdf": {
            "available": True,
            "path": "/mock/bin/qpdf",
            "returncodes": {"show_encryption": 0, "json": 0},
        },
    }
    assert [Path(command[0]).name for command in tools.commands] == [
        "pdfinfo",
        "pdftotext",
        "pdffonts",
        "qpdf",
        "qpdf",
    ]


@pytest.mark.parametrize(
    ("pdfinfo", "expected_checks"),
    [
        (
            VALID_PDFINFO.replace("Pages:           45", "Pages:           0"),
            {"PDF_HAS_PAGES"},
        ),
        (
            VALID_PDFINFO.replace("Encrypted:       no", "Encrypted:       yes"),
            {"PDF_NOT_ENCRYPTED"},
        ),
        (
            VALID_PDFINFO.replace("Tagged:          yes", "Tagged:          no"),
            {"PDF_TAGGED"},
        ),
        (
            VALID_PDFINFO.replace("Title:           A fixed-cutoff PS4 manuscript", "Title:"),
            {"PDF_TITLE_METADATA"},
        ),
        (
            VALID_PDFINFO.replace("Author:          Chey Loveday", "Author:"),
            {"PDF_AUTHOR_METADATA"},
        ),
        (
            VALID_PDFINFO.replace("JavaScript:      no", "JavaScript:      yes"),
            {"PDFINFO_JAVASCRIPT_ABSENT"},
        ),
    ],
)
def test_pdfinfo_contract_failures_are_hard(
    tmp_path: Path,
    pdfinfo: str,
    expected_checks: set[str],
) -> None:
    report = _audit(
        _pdf(tmp_path),
        FakeTools(pdfinfo=CommandResult(0, pdfinfo)),
    )

    assert report["status"] == "FAIL"
    assert expected_checks <= _failed_checks(report)


@pytest.mark.parametrize(
    ("text", "expected_check"),
    [
        ("", "MACHINE_READABLE_TEXT"),
        (VALID_TEXT.replace(TITLE, "Different title"), "VISIBLE_TITLE"),
        (VALID_TEXT.replace(AUTHOR, "Different author"), "VISIBLE_AUTHOR"),
        (VALID_TEXT.replace("References", "Bibliography"), "REFERENCES_SECTION"),
        (
            VALID_TEXT.replace("Supplementary Material", "Appendix"),
            "SUPPLEMENTARY_MATERIAL_SECTION",
        ),
    ],
)
def test_text_contract_failures_are_hard(
    tmp_path: Path,
    text: str,
    expected_check: str,
) -> None:
    report = _audit(
        _pdf(tmp_path),
        FakeTools(pdftotext=CommandResult(0, text)),
    )

    assert report["status"] == "FAIL"
    assert expected_check in _failed_checks(report)


@pytest.mark.parametrize(
    ("font_row", "expected_check"),
    [
        (
            "ArialMT TrueType WinAnsi no no yes 12 0\n",
            "ALL_FONTS_EMBEDDED",
        ),
        (
            "VectorFont Type 3 Custom yes no no 14 0\n",
            "NO_TYPE3_FONTS",
        ),
    ],
)
def test_font_contract_failures_are_hard(
    tmp_path: Path,
    font_row: str,
    expected_check: str,
) -> None:
    report = _audit(
        _pdf(tmp_path),
        FakeTools(pdffonts=CommandResult(0, VALID_FONTS + font_row)),
    )

    assert report["status"] == "FAIL"
    assert expected_check in _failed_checks(report)


def test_qpdf_detects_encryption_and_javascript(tmp_path: Path) -> None:
    tools = FakeTools(
        qpdf_encryption=CommandResult(0, "R = 6\nP = -4\n"),
        qpdf_json=CommandResult(0, '{"/S":"/JavaScript","/JS":"alert(1)"}'),
    )

    report = _audit(_pdf(tmp_path), tools)

    assert report["status"] == "FAIL"
    assert {"QPDF_NOT_ENCRYPTED", "QPDF_JAVASCRIPT_ABSENT"} <= _failed_checks(report)


def test_qpdf_is_optional_and_raw_scan_still_rejects_javascript(
    tmp_path: Path,
) -> None:
    tools = FakeTools(unavailable={"qpdf"})
    report = _audit(_pdf(tmp_path, b"%PDF-1.7\n/JavaScript /JS\n%%EOF\n"), tools)

    assert report["status"] == "FAIL"
    assert "RAW_JAVASCRIPT_ABSENT" in _failed_checks(report)
    qpdf = report["tools"]["qpdf"]  # type: ignore[index]
    assert qpdf["available"] is False  # type: ignore[index]


def test_missing_required_tool_fails_closed(tmp_path: Path) -> None:
    tools = FakeTools(unavailable={"pdffonts"})

    report = _audit(_pdf(tmp_path), tools)

    assert report["status"] == "FAIL"
    assert "TOOL_PDFFONTS_AVAILABLE" in _failed_checks(report)
    assert all(Path(command[0]).name != "pdffonts" for command in tools.commands)


@pytest.mark.parametrize(
    ("data", "expected_check"),
    [
        (b"", "PDF_NONEMPTY"),
        (b"not a PDF", "PDF_SIGNATURE"),
    ],
)
def test_empty_or_non_pdf_input_fails_before_tools(
    tmp_path: Path,
    data: bytes,
    expected_check: str,
) -> None:
    tools = FakeTools()

    report = _audit(_pdf(tmp_path, data), tools)

    assert report["status"] == "FAIL"
    assert expected_check in _failed_checks(report)
    assert tools.commands == []


def test_missing_input_produces_a_serializable_failure_report(tmp_path: Path) -> None:
    missing = tmp_path / "missing.pdf"
    tools = FakeTools()

    report = _audit(missing, tools)
    output = tmp_path / "audit" / "report.json"
    write_report(output, report)

    assert report["status"] == "FAIL"
    assert _failed_checks(report) == {"PDF_EXISTS"}
    assert json.loads(output.read_text(encoding="utf-8")) == report
    assert tools.commands == []


def test_cli_requires_exactly_one_pdf_and_an_output_path() -> None:
    with pytest.raises(SystemExit) as missing_pdf:
        main(["--out", "audit.json"])
    assert missing_pdf.value.code == 2

    with pytest.raises(SystemExit) as multiple_pdfs:
        main(["one.pdf", "two.pdf", "--out", "audit.json"])
    assert multiple_pdfs.value.code == 2

    with pytest.raises(SystemExit) as missing_output:
        main(["one.pdf"])
    assert missing_output.value.code == 2
