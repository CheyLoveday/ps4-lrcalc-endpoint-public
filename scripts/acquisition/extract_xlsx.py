#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}

SHEET_OUTPUTS = {
    "Table S2": "xlsx_table_s2.csv",
    "Table S6": "xlsx_table_s6.csv",
    "Table S7": "xlsx_table_s7.csv",
    "Table S9": "xlsx_table_s9.csv",
    "Table S12": "xlsx_table_s12.csv",
    "Table S13": "xlsx_table_s13.csv",
}


def _column_index(cell_ref: str) -> int:
    letters = "".join(ch for ch in cell_ref if ch.isalpha())
    value = 0
    for char in letters:
        value = value * 26 + ord(char.upper()) - 64
    return value - 1


def _slug(value: str) -> str:
    value = value.strip().replace("≥", "ge").replace("<=", "le").replace(">=", "ge")
    value = re.sub(r"[^A-Za-z0-9]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_").lower()
    return value or "column"


def _shared_strings(zf: ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    strings: list[str] = []
    for item in root.findall("m:si", NS):
        strings.append("".join(text.text or "" for text in item.findall(".//m:t", NS)))
    return strings


def _cell_value(cell: ET.Element, shared: list[str]) -> str:
    cell_type = cell.attrib.get("t")
    if cell_type == "inlineStr":
        return "".join(text.text or "" for text in cell.findall(".//m:t", NS))
    raw = cell.find("m:v", NS)
    if raw is None or raw.text is None:
        return ""
    value = raw.text
    if cell_type == "s" and value:
        return shared[int(value)]
    if cell_type == "b":
        return "true" if value == "1" else "false"
    return value


def _read_sheet(zf: ZipFile, sheet_path: str, shared: list[str]) -> list[list[str]]:
    root = ET.fromstring(zf.read(sheet_path))
    rows: list[list[str]] = []
    for row in root.findall(".//m:sheetData/m:row", NS):
        values: dict[int, str] = {}
        for cell in row.findall("m:c", NS):
            ref = cell.attrib.get("r", "")
            if not ref:
                continue
            values[_column_index(ref)] = _cell_value(cell, shared)
        if values:
            width = max(values) + 1
            rows.append([values.get(index, "") for index in range(width)])
        else:
            rows.append([])
    width = max((len(row) for row in rows), default=0)
    return [row + [""] * (width - len(row)) for row in rows]


def _workbook_sheets(zf: ZipFile) -> dict[str, str]:
    workbook = ET.fromstring(zf.read("xl/workbook.xml"))
    rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    relmap = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels}
    out: dict[str, str] = {}
    for sheet in workbook.find("m:sheets", NS):
        name = sheet.attrib["name"]
        rid = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
        target = relmap[rid].lstrip("/")
        if not target.startswith("xl/"):
            target = f"xl/{target}"
        out[name] = target
    return out


def _header_row_index(rows: list[list[str]]) -> int:
    candidates = rows[:5]
    if not candidates:
        raise ValueError("sheet has no rows")
    return max(range(len(candidates)), key=lambda index: sum(1 for cell in candidates[index] if cell.strip()))


def _headers(rows: list[list[str]], header_index: int) -> list[str]:
    raw_headers = rows[header_index]
    groups: list[str] = []
    for col_index in range(len(raw_headers)):
        group_parts: list[str] = []
        for row in rows[:header_index]:
            if col_index < len(row) and row[col_index].strip():
                group_parts.append(row[col_index].strip())
        groups.append(" ".join(group_parts))

    seen: dict[str, int] = {}
    headers: list[str] = []
    for index, raw in enumerate(raw_headers):
        base = _slug(raw) if raw.strip() else f"column_{index + 1}"
        candidate = base
        if base in seen and groups[index]:
            candidate = f"{_slug(groups[index])}_{base}"
        count = seen.get(candidate, 0)
        seen[candidate] = count + 1
        if count:
            candidate = f"{candidate}_{count + 1}"
        headers.append(candidate)
    return headers


def _write_sheet(name: str, rows: list[list[str]], out_path: Path) -> int:
    header_index = _header_row_index(rows)
    headers = _headers(rows, header_index)
    headers = [*headers, "source_sheet", "internal_use_only", "count_redacted"]
    data_rows = rows[header_index + 1 :]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for row in data_rows:
            if not any(cell.strip() for cell in row):
                continue
            padded = row + [""] * (len(headers) - 3 - len(row))
            internal_use_only = "true" if name == "Table S2" else "false"
            count_redacted = "true" if name == "Table S2" else "false"
            writer.writerow([*padded[: len(headers) - 3], name, internal_use_only, count_redacted])
            written += 1
    return written


def extract_xlsx(xlsx_path: Path, out_dir: Path) -> dict[str, Any]:
    if not xlsx_path.exists():
        raise FileNotFoundError(xlsx_path)
    outputs: dict[str, Any] = {}
    with ZipFile(xlsx_path) as zf:
        shared = _shared_strings(zf)
        sheets = _workbook_sheets(zf)
        missing = sorted(set(SHEET_OUTPUTS) - set(sheets))
        if missing:
            raise ValueError(f"missing required sheets: {missing}")
        for sheet_name, filename in SHEET_OUTPUTS.items():
            rows = _read_sheet(zf, sheets[sheet_name], shared)
            out_path = out_dir / filename
            row_count = _write_sheet(sheet_name, rows, out_path)
            outputs[sheet_name] = {"path": out_path.as_posix(), "rows": row_count}
    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract Rowlands supplementary XLSX sheets to deterministic CSV.")
    parser.add_argument("--xlsx", type=Path, default=Path("artifacts/raw/rowlands_2024/Supplementary_Tables_Large_tocirculate.xlsx"))
    parser.add_argument("--out-dir", type=Path, default=Path("artifacts/source/rowlands_2024"))
    args = parser.parse_args()
    outputs = extract_xlsx(args.xlsx, args.out_dir)
    for sheet, payload in outputs.items():
        print(f"{sheet}: {payload['rows']} rows -> {payload['path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
