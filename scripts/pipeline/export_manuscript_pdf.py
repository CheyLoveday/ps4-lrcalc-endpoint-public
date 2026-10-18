#!/usr/bin/env python3
"""Export the paired manuscript DOCXs as tagged PDFs using LibreOffice."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any
import unicodedata
import xml.etree.ElementTree as ET
from zipfile import ZipFile

PDF_FILTER = 'pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"}}'
MANIFEST_FILENAME = "pdf_export_manifest.json"


def document_content_findings(
    docx: Path, pdf_text: str, pdf_layout: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Conservatively map ordered DOCX table cells to extracted PDF text.

    Plain text does not contain table coordinates. Only a unique, ordered,
    nearby mapping can pass; ambiguous extraction needs exact-PDF visual review.
    Math structures are also left for that review. Punctuation and numeric
    signs are never discarded during matching.
    """
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
          "m": "http://schemas.openxmlformats.org/officeDocument/2006/math"}
    with ZipFile(docx) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
    def normalize(value: str) -> str:
        value = unicodedata.normalize("NFC", value)
        # Preserve real hyphens while undoing a line break immediately after
        # one. Other punctuation, numeric signs and decimal points stay exact.
        value = re.sub(r"([-\u2010\u2011])\s*\n\s*", r"\1", value)
        return re.sub(r"\s+", " ", value).strip()
    normalized_pdf = normalize(pdf_text)
    parents = {child: parent for parent in document.iter() for child in parent}
    def outside_table(node: ET.Element) -> bool:
        while node in parents:
            node = parents[node]
            if node.tag == f"{{{ns['w']}}}tbl":
                return False
        return True
    outside_prose = [normalize("".join(child.text or "" for child in paragraph.iter()
                                     if child.tag in {f"{{{ns['w']}}}t", f"{{{ns['m']}}}t"}))
                     for paragraph in document.findall(".//w:p", ns) if outside_table(paragraph)]
    outside_prose = [value for value in outside_prose if value]
    source_text = "".join(document.itertext())
    errors = [f"U+{ord(character):04X}" for character in ("\u00bf", "\ufffd")
              if character in pdf_text and character not in source_text]
    missing, association_failures, review_required = [], [], []
    cells: list[dict[str, Any]] = []
    for table_number, table in enumerate(document.findall(".//w:tbl", ns), 1):
        for row_number, row in enumerate(table.findall("w:tr", ns), 1):
            for cell_number, cell in enumerate(row.findall("w:tc", ns), 1):
                value = normalize("".join(node.text or "" for node in cell.iter()
                                          if node.tag in {f"{{{ns['w']}}}t", f"{{{ns['m']}}}t"}))
                identity = {"table": table_number, "row": row_number, "cell": cell_number}
                if not value:
                    review_required.append({**identity, "reason": "empty_or_image_only_cell"})
                    continue
                math = cell.find(".//m:oMath", ns) is not None
                # Numeric boundaries reject +123 for 123, 0.2 for 0.25, and
                # 123 for -123. Ordinary prose also needs full-word edges.
                left = r"(?<![\w+\-\u2212.])" if value[0].isdigit() else r"(?<!\w)"
                right = r"(?![\w.%])" if value[-1].isdigit() else r"(?!\w)"
                pattern = re.compile(left + re.escape(value).replace(r"\ ", r"\s*") + right)
                occurrences = [(hit.start(), hit.end()) for hit in pattern.finditer(normalized_pdf)]
                cells.append({"identity": identity, "value": value, "math": math,
                              "occurrences": occurrences, "pattern": pattern,
                              "outside_prose_count": sum(len(list(pattern.finditer(text)))
                                                         for text in outside_prose)})

    # Multiplicity is a necessary condition even where prose happens to
    # repeat a table value. Excess matches are ambiguous, never proof of a
    # particular cell's location.
    expected_counts: dict[str, int] = {}
    for cell in cells:
        expected_counts[cell["value"]] = expected_counts.get(cell["value"], 0) + 1
    seen_counts: dict[str, int] = {}
    wrapped_labels = {cell["value"]: _wrapped_label_locations(cell["value"], pdf_layout)
                      for cell in cells} if pdf_layout is not None else {}
    previous_by_table: dict[int, tuple[int, int]] = {}
    for cell in cells:
        identity, value = cell["identity"], cell["value"]
        occurrences = cell["occurrences"]
        count = expected_counts[value] + cell["outside_prose_count"]
        if len(occurrences) < count:
            if (not occurrences and wrapped_labels.get(value)
                    and re.search(r"[A-Za-z]", value) and re.search(r"\d", value)
                    and not re.search(r"\s", value)):
                review_required.append({**identity, "reason": "wrapped_alphanumeric_label_requires_visual_review"})
                continue
            # A long word split across PDF lines, or columns emitted out of
            # order, cannot be diagnosed from plain text. Numeric cells and
            # prose with no surviving distinctive fragment are definite
            # failures; partial text needs visual disposition.
            words = re.findall(r"[A-Za-z][A-Za-z_]{4,}", value)
            fragmented = any(word[:min(12, len(word))] in normalized_pdf for word in words)
            target = review_required if cell["math"] or (
                (count == 1 or not occurrences) and not re.search(r"\d", value) and fragmented) else missing
            reason = "math_extraction" if cell["math"] else (
                "ambiguous_text_extraction" if target is review_required else "missing_or_changed_cell")
            target.append({**identity, "reason": reason})
            continue
        if cell["outside_prose_count"]:
            review_required.append({**identity, "reason": "value_repeated_outside_table"})
        if len(occurrences) > count:
            review_required.append({**identity, "reason": "ambiguous_duplicate_occurrences"})
            continue
        occurrence_number = seen_counts.get(value, 0)
        seen_counts[value] = occurrence_number + 1
        start, end = occurrences[occurrence_number]
        prior = previous_by_table.get(identity["table"])
        if prior is not None and (start < prior[1] or start - prior[1] > 600):
            association_failures.append({**identity, "reason": "row_or_cell_order_or_gap"})
        if (pdf_layout is None and prior is not None and start >= prior[1]
                and normalized_pdf[prior[1]:start].strip()):
            review_required.append({**identity, "reason": "intervening_prose_requires_positional_evidence"})
        previous_by_table[identity["table"]] = (start, end)
        if cell["math"]:
            review_required.append({**identity, "reason": "math_structure_requires_visual_review"})
    table_sizes: dict[int, int] = {}
    for cell in cells:
        table = cell["identity"]["table"]
        table_sizes[table] = table_sizes.get(table, 0) + 1
    for table, size in table_sizes.items():
        if size == 1:
            review_required.append({"table": table, "reason": "single_cell_has_no_table_context"})
    if pdf_layout is not None:
        positional_findings = _positional_cell_findings(cells, outside_prose, pdf_layout)
        # Geometry is the association evidence; raw extraction order commonly
        # follows PDF drawing order rather than the printed row order.
        association_failures = []
        review_required = [item for item in review_required
                           if item["reason"] not in {"value_repeated_outside_table",
                              "ambiguous_duplicate_occurrences", "single_cell_has_no_table_context"}]
        review_required.extend(positional_findings)
    elif outside_prose:
        for table in table_sizes:
            review_required.append({"table": table, "reason": "table_location_requires_positional_evidence"})
    pages = pdf_text.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    blank_pages = [number for number, page in enumerate(pages, 1) if not page.strip()]
    status = "FAIL" if errors or missing or association_failures else (
        "REVIEW_REQUIRED" if review_required or blank_pages else "PASS")
    return {"status": status, "unexpected_error_glyphs": errors,
            "checked_cells": len(cells), "missing_cells": missing,
            "missing_prose_cells": missing, "association_failures": association_failures,
            "review_required_cells": review_required,
            "textless_pages_requiring_review": blank_pages,
            "docx_sha256": hashlib.sha256(docx.read_bytes()).hexdigest(),
            "cell_inventory": [{**cell["identity"], "text": cell["value"], "has_math": cell["math"]}
                               for cell in cells],
            "outside_table_paragraph_count": len(outside_prose),
            "position_evidence": "poppler_bbox_layout" if pdf_layout is not None else "plain_text"}



def parse_pdf_layout(xhtml: str) -> dict[str, Any]:
    """Read Poppler bbox-layout words, retaining printed-page coordinates."""
    document = ET.fromstring(xhtml)
    pages = []
    for page_number, page in enumerate((node for node in document.iter()
                                      if node.tag.rsplit("}", 1)[-1] == "page"), 1):
        words = []
        for line_number, line in enumerate((node for node in page.iter()
                                           if node.tag.rsplit("}", 1)[-1] == "line"), 1):
            for word in line:
                if word.tag.rsplit("}", 1)[-1] != "word":
                    continue
                words.append({"text": "".join(word.itertext()), "line": line_number,
                              "box": [float(word.attrib[key])
                                      for key in ("xMin", "yMin", "xMax", "yMax")]})
        pages.append({"page": page_number, "width": float(page.attrib["width"]),
                      "height": float(page.attrib["height"]), "words": words})
    if not pages:
        raise ValueError("PDF position extraction contains no pages")
    return {"pages": pages}


def _position_matches(pattern: re.Pattern[str], page: dict[str, Any]) -> list[dict[str, Any]]:
    words, ranges, segments, cursor = page["words"], [], [], 0
    for word in words:
        text = unicodedata.normalize("NFC", word["text"])
        ranges.append((cursor, cursor + len(text)))
        segments.append(text)
        cursor += len(text) + 1
    matches = []
    for match in pattern.finditer(" ".join(segments)):
        indices = [number for number, (start, end) in enumerate(ranges)
                   if start < match.end() and end > match.start()]
        if not indices:
            continue
        boxes = [words[index]["box"] for index in indices]
        matches.append({"page": page["page"], "word_indices": indices,
                        "box": [min(box[0] for box in boxes), min(box[1] for box in boxes),
                                max(box[2] for box in boxes), max(box[3] for box in boxes)]})
    return matches



def _wrapped_label_locations(value: str, layout: dict[str, Any]) -> list[dict[str, Any]]:
    """Find exact character-preserving label wraps in one printed column.

    This evidence only changes a missing alphanumeric label into a review
    requirement. Pure numbers, signs and changed characters cannot use it.
    """
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value) or re.search(r"\s", value):
        return []
    locations = []
    for page in layout["pages"]:
        words = page["words"]
        for index, first in enumerate(words):
            combined = first["text"]
            if not value.startswith(combined) or combined == value:
                continue
            previous = first
            selected = [first]
            selected_indices = [index]
            for following_index, following in enumerate(words[index + 1:index + 5], index + 1):
                if (following["line"] == previous["line"]
                        or abs(following["box"][0] - first["box"][0]) > 3
                        or not (0 < following["box"][1] - previous["box"][1] <= 30)
                        or following["box"][1] - previous["box"][3] > 6):
                    break
                combined += following["text"]
                selected.append(following)
                selected_indices.append(following_index)
                if combined == value:
                    locations.append({"page": page["page"], "word_indices": selected_indices,
                                      "box": [min(word["box"][0] for word in selected),
                                              min(word["box"][1] for word in selected),
                                              max(word["box"][2] for word in selected),
                                              max(word["box"][3] for word in selected)]})
                    break
                if not value.startswith(combined):
                    break
                previous = following
    return locations


def _positional_cell_findings(cells: list[dict[str, Any]], outside_prose: list[str],
                              layout: dict[str, Any]) -> list[dict[str, Any]]:
    """Only accept a unique printed row with non-overlapping, ordered cells.

    A match inside an intact outside-table paragraph is explicitly excluded.
    Split/merged cells and math that cannot be mapped are left for visual review.
    """
    excluded: dict[int, set[int]] = {}
    for page in layout["pages"]:
        excluded[page["page"]] = set()
        for text in outside_prose:
            pattern = re.compile(re.escape(text).replace(r"\ ", r"\s*"))
            for match in _position_matches(pattern, page):
                excluded[page["page"]].update(match["word_indices"])
    rows: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for cell in cells:
        rows.setdefault((cell["identity"]["table"], cell["identity"]["row"]), []).append(cell)
    findings = []
    used: set[tuple[int, tuple[int, ...]]] = set()
    previous: dict[int, tuple[int, float]] = {}
    for (table, row), row_cells in rows.items():
        if len(row_cells) < 2:
            findings.extend({**cell["identity"], "reason": "single_cell_has_no_table_context"}
                            for cell in row_cells)
            continue
        candidates = []
        for cell in row_cells:
            ordinary = [match for page in layout["pages"]
                        for match in _position_matches(cell["pattern"], page)]
            matches = [match for match in ordinary + _wrapped_label_locations(cell["value"], layout)
                       if not excluded[match["page"]].intersection(match["word_indices"])
                       and (match["page"], tuple(match["word_indices"])) not in used]
            candidates.append(matches)
        sequences = []
        for anchor in candidates[0]:
            sequences_for_anchor = [[anchor]]
            for matches in candidates[1:]:
                next_sequences = []
                for sequence in sequences_for_anchor:
                    first, last = sequence[0], sequence[-1]
                    for match in matches:
                        height = max(first["box"][3] - first["box"][1],
                                     match["box"][3] - match["box"][1])
                        if (match["page"] == first["page"]
                                and abs(match["box"][1] - first["box"][1]) <= max(4, min(height, 20) * 0.5)
                                and match["box"][0] >= last["box"][2] + 8
                                and match["box"][0] - last["box"][2] <= 300):
                            next_sequences.append(sequence + [match])
                # A large matching fan-out is intrinsically ambiguous. Do not
                # spend unbounded time trying to manufacture an association.
                sequences_for_anchor = next_sequences[:3]
                if not sequences_for_anchor:
                    break
            sequences.extend(sequences_for_anchor)
            if len(sequences) > 1:
                break
        if len(sequences) != 1:
            findings.extend({**cell["identity"], "reason": "ambiguous_printed_row_or_cell_location"}
                            for cell in row_cells)
            continue
        sequence = sequences[0]
        location = (sequence[0]["page"], min(match["box"][1] for match in sequence))
        if table in previous and location < previous[table]:
            findings.extend({**cell["identity"], "reason": "printed_row_order_requires_review"}
                            for cell in row_cells)
            continue
        previous[table] = location
        used.update((match["page"], tuple(match["word_indices"])) for match in sequence)
    return findings


def validate_cell_review(pdf: Path, coverage: dict[str, Any], review: Any,
                         rendered_pages: dict[str, Any]) -> None:
    """Require exact-image, located dispositions for every ambiguous finding.

    Regions are normalized [left, top, right, bottom] coordinates in the
    referenced rendered page. This function validates evidence binding; an
    actual reviewer still has to inspect each referenced region.
    """
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    if (coverage.get("status") not in {"PASS", "REVIEW_REQUIRED"}
            or coverage.get("missing_cells") or coverage.get("association_failures")
            or coverage.get("unexpected_error_glyphs")):
        raise ValueError("PDF content coverage has hard failures")
    if (not isinstance(rendered_pages, dict) or rendered_pages.get("pdf_sha256") != digest
            or not isinstance(rendered_pages.get("pages"), list)):
        raise ValueError("Rendered page inventory differs from the exact PDF")
    pages = {}
    for item in rendered_pages["pages"]:
        number, image_sha = item.get("page"), item.get("sha256")
        if (not isinstance(number, int) or isinstance(number, bool) or number < 1
                or number in pages or not re.fullmatch(r"[0-9a-f]{64}", str(image_sha or ""))):
            raise ValueError("Rendered page inventory is invalid")
        pages[number] = image_sha
    if (not isinstance(review, dict) or review.get("status") != "COMPLETE"
            or review.get("pdf_sha256") != digest or review.get("unresolved_findings") != []):
        raise ValueError("PDF cell review is incomplete or unbound")
    expected = coverage.get("review_required_cells", [])
    dispositions = review.get("cell_dispositions")
    if not isinstance(dispositions, list) or len(dispositions) != len(expected):
        raise ValueError("Every ambiguous cell needs a located visual disposition")
    remaining = [dict(finding) for finding in expected]
    for item in dispositions:
        if not isinstance(item, dict):
            raise ValueError("Invalid cell disposition")
        finding = item.get("finding")
        if finding not in remaining:
            raise ValueError("Cell disposition does not resolve a unique recorded finding")
        remaining.remove(finding)
        page, region = item.get("page"), item.get("region")
        if (item.get("pdf_sha256") != digest or not isinstance(page, int) or isinstance(page, bool) or page not in pages
                or item.get("page_sha256") != pages[page]
                or item.get("decision") != "VERIFIED_PRESENT_AND_CORRECT"
                or not isinstance(item.get("note"), str) or not item["note"].strip()
                or not isinstance(region, list) or len(region) != 4
                or any(not isinstance(value, (int, float)) or isinstance(value, bool)
                       for value in region)
                or not (0 <= region[0] < region[2] <= 1 and 0 <= region[1] < region[3] <= 1)):
            raise ValueError("Cell disposition needs exact PDF/page hashes, region, decision and note")
    textless = review.get("textless_page_dispositions")
    expected_textless = coverage.get("textless_pages_requiring_review", [])
    if not isinstance(textless, list) or len(textless) != len(expected_textless):
        raise ValueError("Textless pages need exact-image visual dispositions")
    if sorted(item.get("page", 0) for item in textless if isinstance(item, dict)) != sorted(expected_textless):
        raise ValueError("Textless page review does not cover the recorded pages")
    for item in textless:
        page = item["page"]
        if (page not in pages or item.get("page_sha256") != pages[page]
                or item.get("pdf_sha256") != digest or item.get("decision") != "VERIFIED_VISUALLY"
                or not isinstance(item.get("note"), str) or not item["note"].strip()):
            raise ValueError("Textless page review is unbound or incomplete")


def file_record(path: Path) -> dict[str, Any]:
    return {
        "filename": path.name,
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def conversion_command(*, source: Path, output_dir: Path, profile: Path, soffice: str) -> list[str]:
    return [
        soffice,
        f"-env:UserInstallation={profile.resolve().as_uri()}",
        "--headless",
        "--norestore",
        "--convert-to",
        PDF_FILTER,
        "--outdir",
        str(output_dir.resolve()),
        str(source.resolve()),
    ]


def convert_docx(*, source: Path, output_dir: Path, profile: Path, soffice: str, timeout: float) -> Path:
    output_dir.mkdir(parents=True)
    profile.mkdir(parents=True)
    result = subprocess.run(
        conversion_command(source=source, output_dir=output_dir, profile=profile, soffice=soffice),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    output = output_dir / f"{source.stem}.pdf"
    if result.returncode or not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError(
            f"PDF conversion failed for {source.name}: exit={result.returncode}\n"
            f"{result.stdout}\n{result.stderr}"
        )
    with output.open("rb") as handle:
        if handle.read(5) != b"%PDF-":
            raise RuntimeError(f"Converter output is not a PDF: {source.name}")
    return output


def export_documents(
    *, main_docx: Path, supplement_docx: Path, out_root: Path, soffice: str = "soffice", timeout: float = 120,
) -> dict[str, Any]:
    sources = {"main_manuscript": main_docx, "supplementary_material": supplement_docx}
    for source in sources.values():
        if not source.is_file() or source.suffix.lower() != ".docx":
            raise ValueError(f"Expected an existing DOCX input: {source}")
    version = subprocess.run(
        [soffice, "--headless", "--version"],
        capture_output=True, text=True, timeout=timeout, check=True,
    ).stdout.strip()
    if not version:
        raise RuntimeError("LibreOffice did not report its version")
    out_root.mkdir(parents=True, exist_ok=True)
    outputs: dict[str, Any] = {}
    # Both conversions must succeed before replacing either delivered PDF.
    with tempfile.TemporaryDirectory(prefix=".pdf-export-", dir=out_root) as temporary:
        scratch = Path(temporary)
        converted: dict[str, Path] = {}
        for label, source in sources.items():
            converted[label] = convert_docx(
                source=source, output_dir=scratch / label, profile=scratch / f"profile-{label}",
                soffice=soffice, timeout=timeout,
            )
        # Persist the converted pair before any extraction or review work.
        # A failed coverage stage must leave the actual PDFs inspectable.
        for label, output in converted.items():
            destination = out_root / f"{label}.pdf"
            shutil.copyfile(output, destination)
            outputs[label] = {"source": file_record(sources[label]), "output": file_record(destination)}
        for label, output in converted.items():
            try:
                text = subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", str(output), "-"],
                                      capture_output=True, text=True, check=True, timeout=timeout).stdout
                try:
                    xhtml = subprocess.run(["pdftotext", "-bbox-layout", "-enc", "UTF-8", str(output), "-"],
                                           capture_output=True, text=True, check=True, timeout=timeout).stdout
                    layout = parse_pdf_layout(xhtml)
                except (ET.ParseError, ValueError, KeyError, subprocess.SubprocessError):
                    layout = None
                outputs[label]["content_coverage"] = document_content_findings(sources[label], text, layout)
            except (OSError, subprocess.SubprocessError) as error:
                outputs[label]["content_coverage"] = {
                    "status": "FAIL", "extraction_error": type(error).__name__,
                    "missing_cells": [], "association_failures": [], "unexpected_error_glyphs": [],
                    "review_required_cells": [], "textless_pages_requiring_review": [],
                }
    manifest = {
        "schema_id": "ps4_manuscript_pdf_export_v1",
        "converter": {"name": "LibreOffice", "version": version.splitlines()[0]},
        "filter": PDF_FILTER,
        "tagged_pdf_requested": True,
        "validation": "Run the manuscript PDF validator and inspect every rendered page before deposit.",
        "documents": outputs,
    }
    (out_root / MANIFEST_FILENAME).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--main-docx", required=True, type=Path)
    parser.add_argument("--supplement-docx", required=True, type=Path)
    parser.add_argument("--out-root", required=True, type=Path)
    parser.add_argument("--soffice", default="soffice", help="LibreOffice executable; defaults to PATH")
    parser.add_argument("--timeout", type=float, default=120, help="Per-conversion timeout in seconds")
    args = parser.parse_args()
    manifest = export_documents(
        main_docx=args.main_docx, supplement_docx=args.supplement_docx, out_root=args.out_root,
        soffice=args.soffice, timeout=args.timeout,
    )
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
