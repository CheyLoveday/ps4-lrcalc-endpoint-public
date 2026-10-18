#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
from pathlib import Path

from bs4 import BeautifulSoup


LOADED_RE = re.compile(r"loaded sweep_grid\.csv:\s*(\d+)\s+rows\s+×\s+(\d+)\s+cols")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def first_dataframe_rows(html_text: str) -> list[list[str]]:
    soup = BeautifulSoup(html_text, "html.parser")
    table = soup.find("table", class_="dataframe")
    if table is None:
        return []
    rows: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = [cell.get_text(" ", strip=True) for cell in tr.find_all(["th", "td"])]
        if cells:
            rows.append(cells)
    return rows


def write_rows_csv(rows: list[list[str]], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerows(rows)


def locate(root: Path, suffix: str) -> Path | None:
    matches = sorted(root.rglob(suffix))
    return matches[0] if matches else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-html", required=True)
    parser.add_argument("--extract-dir", required=True)
    parser.add_argument("--manifest-in", required=True)
    parser.add_argument("--source-sweep-dir", required=True)
    parser.add_argument("--out-manifest", required=True)
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--out-head-csv", required=True)
    parser.add_argument("--out-status", required=True)
    parser.add_argument("--out-gap-note", required=True)
    args = parser.parse_args()

    raw_html = Path(args.raw_html)
    extract_dir = Path(args.extract_dir)
    manifest_in = Path(args.manifest_in)
    source_sweep_dir = Path(args.source_sweep_dir)
    out_manifest = Path(args.out_manifest)
    out_csv = Path(args.out_csv)
    out_head_csv = Path(args.out_head_csv)
    out_status = Path(args.out_status)
    out_gap_note = Path(args.out_gap_note)

    out_manifest.parent.mkdir(parents=True, exist_ok=True)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out_status.parent.mkdir(parents=True, exist_ok=True)
    out_gap_note.parent.mkdir(parents=True, exist_ok=True)

    source_manifest = source_sweep_dir / "output" / "sweep_manifest.json"
    source_csv = source_sweep_dir / "output" / "sweep_grid.csv"
    manifest_path = source_manifest if source_manifest.exists() else manifest_in
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    out_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    html_text = raw_html.read_text(encoding="utf-8", errors="ignore")
    rows_cols = LOADED_RE.search(html_text)
    html_reported_rows = int(rows_cols.group(1)) if rows_cols else None
    html_reported_cols = int(rows_cols.group(2)) if rows_cols else None

    head_rows = first_dataframe_rows(html_text)
    if head_rows:
        write_rows_csv(head_rows, out_head_csv)
    else:
        write_rows_csv([["status", "detail"], ["missing", "No dataframe preview found in canonical HTML"]], out_head_csv)

    extracted_csv = locate(extract_dir, "sweep_grid.csv")
    extracted_html = locate(extract_dir, "ps4_lr_sweep_results.html")

    status = {
        "canonical_html": str(raw_html),
        "canonical_html_sha256": sha256(raw_html),
        "extracted_html": str(extracted_html) if extracted_html else None,
        "extracted_html_sha256": sha256(extracted_html) if extracted_html else None,
        "raw_and_extracted_html_match": (
            sha256(raw_html) == sha256(extracted_html) if extracted_html else None
        ),
        "sweep_manifest_source": str(manifest_path),
        "source_sweep_dir": str(source_sweep_dir),
        "source_csv_available": source_csv.exists(),
        "source_manifest_available": source_manifest.exists(),
        "csv_available": source_csv.exists() or extracted_csv is not None,
        "csv_placeholder_written": not source_csv.exists() and extracted_csv is None,
        "html_reported_rows": html_reported_rows,
        "html_reported_rendered_columns": html_reported_cols,
        "manifest_reported_total_cells": manifest["grid_shape"]["total_cells"],
        "manifest_reported_csv_columns": manifest.get("csv_column_count"),
        "column_count_note": (
            "The HTML dataframe preview includes a rendered row-index column, "
            "so its displayed column count can exceed the CSV schema count by 1."
        ),
    }

    if source_csv.exists():
        shutil.copyfile(source_csv, out_csv)
        gap_lines = [
            "# Sweep Grid Availability",
            "",
            "The canonical `sweep_grid.csv` is present in the tracked publication handoff and was copied to the requested `--out-csv` path.",
            "",
            f"- source csv: `{source_csv}`",
            f"- output csv: `{out_csv}`",
            f"- source manifest: `{manifest_path}`",
            f"- total cells: `{manifest['grid_shape']['total_cells']}`",
            f"- csv columns: `{manifest.get('csv_column_count')}`",
        ]
    elif extracted_csv is not None:
        shutil.copyfile(extracted_csv, out_csv)
        gap_lines = [
            "# Sweep Grid Availability",
            "",
            "The canonical `sweep_grid.csv` was found in the normalized handoff tree and copied to the requested `--out-csv` path.",
            "",
            f"- source csv: `{extracted_csv}`",
            f"- output csv: `{out_csv}`",
        ]
    else:
        placeholder_rows = [
            [
                "artifact_status",
                "detail",
                "expected_total_cells",
                "expected_data_columns",
                "html_reported_rows",
                "html_reported_rendered_columns",
            ],
            [
                "missing_from_tracked_packet",
                "Canonical sweep/output/sweep_grid.csv was intentionally omitted from the tracked handoff package.",
                str(manifest["grid_shape"]["total_cells"]),
                str(manifest.get("csv_column_count", "")),
                str(html_reported_rows or ""),
                str(html_reported_cols or ""),
            ],
        ]
        write_rows_csv(placeholder_rows, out_csv)
        gap_lines = [
            "# Sweep Grid Gap",
            "",
            "The tracked handoff package intentionally excludes `sweep/output/sweep_grid.csv`.",
            "",
            "This workflow therefore writes an explicit placeholder CSV at the requested `--out-csv` path rather than fabricating missing cell-level science.",
            "",
            f"- output csv: `{out_csv}`",
            "",
            "Observed provenance:",
            f"- manifest total cells: `{manifest['grid_shape']['total_cells']}`",
            f"- manifest csv columns: `{manifest.get('csv_column_count')}`",
            f"- HTML reports loaded rows: `{html_reported_rows}`",
            f"- HTML reports rendered columns: `{html_reported_cols}`",
        ]

    out_status.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    out_gap_note.write_text("\n".join(gap_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
