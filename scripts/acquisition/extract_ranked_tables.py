#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from html import escape
from pathlib import Path
from typing import Iterable

from bs4 import BeautifulSoup, Tag


SECTION_LABELS = [
    ("null", "Top null-side harm cells"),
    ("net", "Top net-distortion cells"),
]


def clean_heading(text: str) -> str:
    return " ".join(text.replace("¶", "").split())


def normalize_headers(headers: list[str]) -> list[str]:
    normalized = []
    for idx, value in enumerate(headers):
        if not value or value.startswith("Unnamed:"):
            normalized.append("row_id" if idx == 0 else f"column_{idx}")
        else:
            normalized.append(value)
    return normalized


def table_to_rows(table: Tag) -> list[list[str]]:
    rows: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = [cell.get_text(" ", strip=True) for cell in tr.find_all(["th", "td"])]
        if cells:
            rows.append(cells)
    if rows:
        rows[0] = normalize_headers(rows[0])
    return rows


def find_heading(soup: BeautifulSoup, phrase: str) -> Tag:
    match = soup.find(
        lambda tag: tag.name in {"h2", "h3"} and phrase in clean_heading(tag.get_text(" ", strip=True))
    )
    if match is None:
        raise SystemExit(f"could not find heading containing: {phrase}")
    return match


def write_csv(rows: list[list[str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerows(rows)


def rows_to_markdown(rows: list[list[str]]) -> str:
    header = rows[0]
    body = rows[1:]
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * len(header)) + " |",
    ]
    for row in body:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def rows_to_html(rows: list[list[str]]) -> str:
    header = rows[0]
    body = rows[1:]
    head = "".join(f"<th>{escape(cell)}</th>" for cell in header)
    body_rows = []
    for row in body:
        body_rows.append("<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>")
    return "<table><thead><tr>" + head + "</tr></thead><tbody>" + "".join(body_rows) + "</tbody></table>"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--html", required=True)
    parser.add_argument("--alt-csv", required=True)
    parser.add_argument("--null-csv", required=True)
    parser.add_argument("--net-csv", required=True)
    parser.add_argument("--md-out", required=True)
    parser.add_argument("--html-out", required=True)
    parser.add_argument("--json-out", required=True)
    args = parser.parse_args()

    html = Path(args.html)
    soup = BeautifulSoup(html.read_text(encoding="utf-8", errors="ignore"), "html.parser")

    outputs = {
        "alt": Path(args.alt_csv),
        "null": Path(args.null_csv),
        "net": Path(args.net_csv),
    }

    tables_meta = []
    md_sections = [
        "# Table 1 — Worst Regimes",
        "",
        "These ranked tables surface the regimes the paper needs to discuss directly: worst alt-side upgrade burden, worst null-side harm, and worst net distortion under the equal-weight baseline.",
        "",
    ]
    html_sections = [
        "<html><body>",
        "<h1>Table 1 — Worst Regimes</h1>",
        "<p>These ranked tables surface the regimes the paper needs to discuss directly: worst alt-side upgrade burden, worst null-side harm, and worst net distortion under the equal-weight baseline.</p>",
    ]

    table1_heading = find_heading(soup, "Table 1")
    alt_table = table1_heading.find_next("table")
    if alt_table is None:
        raise SystemExit("no HTML table found under Table 1")
    alt_rows = table_to_rows(alt_table)
    write_csv(alt_rows, outputs["alt"])
    alt_title = "Top alt-side upgrade cells"
    md_sections.extend([f"## {alt_title}", "", rows_to_markdown(alt_rows), ""])
    html_sections.extend([f"<h2>{escape(alt_title)}</h2>", rows_to_html(alt_rows)])
    tables_meta.append(
        {
            "section": "alt",
            "heading": alt_title,
            "csv": str(outputs["alt"]),
            "rows": max(len(alt_rows) - 1, 0),
            "columns": len(alt_rows[0]) if alt_rows else 0,
        }
    )

    for key, phrase in SECTION_LABELS:
        heading = find_heading(soup, phrase)
        table = heading.find_next("table")
        if table is None:
            raise SystemExit(f"no HTML table found after heading: {phrase}")
        rows = table_to_rows(table)
        write_csv(rows, outputs[key])
        title = clean_heading(heading.get_text(" ", strip=True))
        md_sections.extend([f"## {title}", "", rows_to_markdown(rows), ""])
        html_sections.extend([f"<h2>{escape(title)}</h2>", rows_to_html(rows)])
        tables_meta.append(
            {
                "section": key,
                "heading": title,
                "csv": str(outputs[key]),
                "rows": max(len(rows) - 1, 0),
                "columns": len(rows[0]) if rows else 0,
            }
        )

    html_sections.append("</body></html>")
    Path(args.md_out).write_text("\n".join(md_sections) + "\n", encoding="utf-8")
    Path(args.html_out).write_text("\n".join(html_sections) + "\n", encoding="utf-8")
    Path(args.json_out).write_text(json.dumps(tables_meta, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
