#!/usr/bin/env python3
"""Fail-closed checks for one PDF supplied to a preprint submission.

The validator delegates PDF parsing to Poppler tools and, when installed,
qpdf.  Its core function accepts tool-locator and command-runner callables so
the audit is deterministic and unit-testable without invoking host binaries.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import unicodedata

SCHEMA_ID = "preprint_pdf_audit_v1"
DEFAULT_EXPECTED_TITLE = "Observed-count-dependent cutoffs in PS4-LRCalc can misassign ACMG/AMP PS4 evidence strength"
DEFAULT_EXPECTED_AUTHOR = "Chey Loveday"
REQUIRED_TOOLS = ("pdfinfo", "pdffonts", "pdftotext")
OPTIONAL_TOOLS = ("qpdf",)


@dataclass(frozen=True)
class CommandResult:
    """Small subprocess result type used by the injectable command runner."""

    returncode: int
    stdout: str = ""
    stderr: str = ""


ToolLocator = Callable[[str], str | None]
CommandRunner = Callable[[Sequence[str]], CommandResult]


def run_command(command: Sequence[str]) -> CommandResult:
    """Run one external inspection command without raising on tool failure."""

    try:
        completed = subprocess.run(
            list(command),
            check=False,
            capture_output=True,
            text=True,
            errors="replace",
        )
    except OSError as exc:
        return CommandResult(returncode=127, stderr=str(exc))
    return CommandResult(
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = re.sub(r"[^\w]+", " ", normalized, flags=re.UNICODE)
    return " ".join(normalized.split())


def _parse_pdfinfo(output: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in output.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        if key:
            fields[key] = value.strip()
    return fields


_FONT_ROW_RE = re.compile(
    r"^(?P<name>\S+)\s+"
    r"(?P<type>.+?)\s+"
    r"(?P<encoding>\S+)\s+"
    r"(?P<embedded>yes|no)\s+"
    r"(?P<subset>yes|no)\s+"
    r"(?P<unicode>yes|no)\s+"
    r"(?P<object>\d+)\s+"
    r"(?P<generation>\d+)\s*$",
    flags=re.IGNORECASE,
)


def _parse_pdffonts(output: str) -> list[dict[str, str]]:
    fonts: list[dict[str, str]] = []
    for line in output.splitlines():
        match = _FONT_ROW_RE.match(line.strip())
        if match:
            fonts.append({key: value.strip() for key, value in match.groupdict().items()})
    return fonts


def _has_javascript(value: str | bytes) -> bool:
    if isinstance(value, bytes):
        return re.search(rb"/(?:JavaScript|JS)\b", value, flags=re.IGNORECASE) is not None
    return re.search(r"/(?:JavaScript|JS)\b", value, flags=re.IGNORECASE) is not None


def _heading_present(text: str, heading: str) -> bool:
    pattern = rf"(?im)^\s*{re.escape(heading)}\s*:?[ \t]*$"
    return re.search(pattern, text) is not None


def _new_report(path: Path) -> dict[str, object]:
    return {
        "schema_id": SCHEMA_ID,
        "status": "FAIL",
        "pdf": path.as_posix(),
        "sha256": None,
        "bytes": None,
        "pages": None,
        "tools": {},
        "hard_fail_count": 0,
        "finding_count": 0,
        "findings": [],
    }


def _record(
    report: dict[str, object],
    check: str,
    passed: bool,
    detail: str,
) -> None:
    findings = report["findings"]
    assert isinstance(findings, list)
    findings.append(
        {
            "check": check,
            "status": "PASS" if passed else "FAIL",
            "severity": "info" if passed else "hard",
            "detail": detail,
        }
    )


def _finish(report: dict[str, object]) -> dict[str, object]:
    findings = report["findings"]
    assert isinstance(findings, list)
    hard_fail_count = sum(
        1
        for finding in findings
        if isinstance(finding, dict) and finding.get("status") == "FAIL" and finding.get("severity") == "hard"
    )
    report["hard_fail_count"] = hard_fail_count
    report["finding_count"] = len(findings)
    report["status"] = "PASS" if hard_fail_count == 0 else "FAIL"
    return report


def validate_pdf(  # noqa: C901 - one ordered audit keeps command evidence together
    pdf_path: str | Path,
    *,
    expected_title: str = DEFAULT_EXPECTED_TITLE,
    expected_author: str = DEFAULT_EXPECTED_AUTHOR,
    required_headings: Sequence[str] = ("References", "Supplementary Material"),
    tool_locator: ToolLocator = shutil.which,
    command_runner: CommandRunner = run_command,
) -> dict[str, object]:
    """Validate one preprint PDF and return a JSON-serializable audit."""

    path = Path(pdf_path)
    report = _new_report(path)

    exists = path.exists() and path.is_file()
    _record(report, "PDF_EXISTS", exists, f"input PDF: {path.as_posix()}")
    if not exists:
        return _finish(report)

    byte_count = path.stat().st_size
    report["bytes"] = byte_count
    report["sha256"] = _sha256(path)
    _record(report, "PDF_NONEMPTY", byte_count > 0, f"bytes={byte_count}")

    with path.open("rb") as handle:
        signature = handle.read(5)
    signature_ok = signature == b"%PDF-"
    _record(report, "PDF_SIGNATURE", signature_ok, f"signature={signature!r}")
    if byte_count == 0 or not signature_ok:
        return _finish(report)

    tool_paths = {name: tool_locator(name) for name in (*REQUIRED_TOOLS, *OPTIONAL_TOOLS)}
    tools_report: dict[str, object] = {}
    report["tools"] = tools_report
    for name in REQUIRED_TOOLS:
        available = tool_paths[name] is not None
        tools_report[name] = {
            "available": available,
            "path": tool_paths[name],
            "returncode": None,
        }
        _record(
            report,
            f"TOOL_{name.upper()}_AVAILABLE",
            available,
            tool_paths[name] or "not found on PATH",
        )
    qpdf_available = tool_paths["qpdf"] is not None
    tools_report["qpdf"] = {
        "available": qpdf_available,
        "path": tool_paths["qpdf"],
        "returncodes": {},
    }

    pdfinfo_fields: dict[str, str] = {}
    pdfinfo_path = tool_paths["pdfinfo"]
    if pdfinfo_path:
        result = command_runner([pdfinfo_path, path.as_posix()])
        pdfinfo_tool = tools_report["pdfinfo"]
        assert isinstance(pdfinfo_tool, dict)
        pdfinfo_tool["returncode"] = result.returncode
        pdfinfo_ok = result.returncode == 0
        _record(
            report,
            "PDFINFO_EXECUTION",
            pdfinfo_ok,
            result.stderr.strip() or f"returncode={result.returncode}",
        )
        if pdfinfo_ok:
            pdfinfo_fields = _parse_pdfinfo(result.stdout)

            page_text = pdfinfo_fields.get("Pages", "")
            try:
                pages = int(page_text)
            except ValueError:
                pages = 0
            report["pages"] = pages
            _record(report, "PDF_HAS_PAGES", pages > 0, f"pages={page_text or 'missing'}")

            encrypted_value = pdfinfo_fields.get("Encrypted", "")
            not_encrypted = encrypted_value.casefold() == "no"
            _record(
                report,
                "PDF_NOT_ENCRYPTED",
                not_encrypted,
                f"pdfinfo Encrypted={encrypted_value or 'missing'}",
            )

            tagged_value = pdfinfo_fields.get("Tagged", "")
            tagged = tagged_value.casefold() == "yes"
            _record(
                report,
                "PDF_TAGGED",
                tagged,
                f"pdfinfo Tagged={tagged_value or 'missing'}",
            )

            title_value = pdfinfo_fields.get("Title", "").strip()
            author_value = pdfinfo_fields.get("Author", "").strip()
            _record(
                report,
                "PDF_TITLE_METADATA",
                bool(title_value),
                title_value or "missing PDF Title metadata",
            )
            _record(
                report,
                "PDF_AUTHOR_METADATA",
                bool(author_value),
                author_value or "missing PDF Author metadata",
            )

            javascript_value = pdfinfo_fields.get("JavaScript", "")
            pdfinfo_js_absent = javascript_value.casefold() != "yes"
            _record(
                report,
                "PDFINFO_JAVASCRIPT_ABSENT",
                pdfinfo_js_absent,
                f"pdfinfo JavaScript={javascript_value or 'not reported'}",
            )

    extracted_text = ""
    pdftotext_path = tool_paths["pdftotext"]
    if pdftotext_path:
        result = command_runner([pdftotext_path, "-enc", "UTF-8", path.as_posix(), "-"])
        text_tool = tools_report["pdftotext"]
        assert isinstance(text_tool, dict)
        text_tool["returncode"] = result.returncode
        text_ok = result.returncode == 0
        _record(
            report,
            "PDFTOTEXT_EXECUTION",
            text_ok,
            result.stderr.strip() or f"returncode={result.returncode}",
        )
        if text_ok:
            extracted_text = result.stdout
            machine_text = bool(re.search(r"\w", extracted_text, flags=re.UNICODE))
            _record(
                report,
                "MACHINE_READABLE_TEXT",
                machine_text,
                f"extracted_characters={len(extracted_text)}",
            )
            canonical_document = _canonical_text(extracted_text)
            canonical_title = _canonical_text(expected_title)
            canonical_author = _canonical_text(expected_author)
            _record(
                report,
                "VISIBLE_TITLE",
                bool(canonical_title) and canonical_title in canonical_document,
                f"expected={expected_title}",
            )
            _record(
                report,
                "VISIBLE_AUTHOR",
                bool(canonical_author) and canonical_author in canonical_document,
                f"expected={expected_author}",
            )
            for heading in required_headings:
                check = re.sub(r"[^A-Z0-9]+", "_", heading.upper()).strip("_")
                _record(
                    report,
                    f"{check}_SECTION",
                    _heading_present(extracted_text, heading),
                    f"required heading: {heading}",
                )

    pdffonts_path = tool_paths["pdffonts"]
    if pdffonts_path:
        result = command_runner([pdffonts_path, path.as_posix()])
        fonts_tool = tools_report["pdffonts"]
        assert isinstance(fonts_tool, dict)
        fonts_tool["returncode"] = result.returncode
        fonts_ok = result.returncode == 0
        _record(
            report,
            "PDFFONTS_EXECUTION",
            fonts_ok,
            result.stderr.strip() or f"returncode={result.returncode}",
        )
        if fonts_ok:
            fonts = _parse_pdffonts(result.stdout)
            fonts_tool["font_count"] = len(fonts)
            _record(
                report,
                "FONT_TABLE_PARSED",
                bool(fonts),
                f"fonts={len(fonts)}",
            )
            unembedded = sorted(font["name"] for font in fonts if font["embedded"].casefold() != "yes")
            type3 = sorted(
                font["name"] for font in fonts if re.search(r"\btype\s*3\b", font["type"], flags=re.IGNORECASE)
            )
            _record(
                report,
                "ALL_FONTS_EMBEDDED",
                not unembedded,
                "unembedded=" + (", ".join(unembedded) if unembedded else "none"),
            )
            _record(
                report,
                "NO_TYPE3_FONTS",
                not type3,
                "type3=" + (", ".join(type3) if type3 else "none"),
            )

    if qpdf_available:
        qpdf_path = tool_paths["qpdf"]
        assert qpdf_path is not None
        qpdf_tool = tools_report["qpdf"]
        assert isinstance(qpdf_tool, dict)
        returncodes = qpdf_tool["returncodes"]
        assert isinstance(returncodes, dict)

        encryption = command_runner([qpdf_path, "--show-encryption", path.as_posix()])
        returncodes["show_encryption"] = encryption.returncode
        encryption_ok = encryption.returncode == 0
        _record(
            report,
            "QPDF_ENCRYPTION_EXECUTION",
            encryption_ok,
            encryption.stderr.strip() or f"returncode={encryption.returncode}",
        )
        if encryption_ok:
            qpdf_not_encrypted = "file is not encrypted" in encryption.stdout.casefold()
            _record(
                report,
                "QPDF_NOT_ENCRYPTED",
                qpdf_not_encrypted,
                encryption.stdout.strip() or "no encryption status returned",
            )

        objects = command_runner([qpdf_path, "--json", "--json-stream-data=none", path.as_posix()])
        returncodes["json"] = objects.returncode
        objects_ok = objects.returncode == 0
        _record(
            report,
            "QPDF_JAVASCRIPT_EXECUTION",
            objects_ok,
            objects.stderr.strip() or f"returncode={objects.returncode}",
        )
        if objects_ok:
            _record(
                report,
                "QPDF_JAVASCRIPT_ABSENT",
                not _has_javascript(objects.stdout),
                "qpdf object dictionary scan",
            )
    else:
        with path.open("rb") as handle:
            raw_pdf = handle.read()
        _record(
            report,
            "RAW_JAVASCRIPT_ABSENT",
            not _has_javascript(raw_pdf),
            "raw token scan used because qpdf is unavailable",
        )

    return _finish(report)


def write_report(path: str | Path, report: dict[str, object]) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate one PDF against the preprint release contract.")
    parser.add_argument("pdf", help="Explicit path to the single PDF to validate.")
    parser.add_argument("--out", required=True, help="JSON audit output path.")
    parser.add_argument("--expected-title", default=DEFAULT_EXPECTED_TITLE)
    parser.add_argument("--expected-author", default=DEFAULT_EXPECTED_AUTHOR)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = validate_pdf(
        args.pdf,
        expected_title=args.expected_title,
        expected_author=args.expected_author,
    )
    write_report(args.out, report)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
