#!/usr/bin/env python3
from __future__ import annotations

import argparse
from html.parser import HTMLParser
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from notebooks._helpers import collect_quantity_tokens, scan_stray_digits
from notebooks._constants import LITERAL_ALLOWLIST
from notebooks._run_context import resolve_run_root

try:
    from scripts.pipeline_common import load_json
except ModuleNotFoundError:
    from scripts.pipeline_common import load_json


class VisibleTextExtractor(HTMLParser):
    """Extract visible document text without scanning tags, attrs, CSS, or SVG."""

    _SKIP_TAGS = {"head", "script", "style", "svg", "noscript"}

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        _ = attrs
        if tag.lower() in self._SKIP_TAGS:
            self._skip_depth += 1
        elif tag.lower() in {"p", "div", "section", "article", "li", "br", "tr", "h1", "h2", "h3", "h4"}:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self._SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
        elif tag.lower() in {"p", "div", "section", "article", "li", "tr", "h1", "h2", "h3", "h4"}:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if data.strip():
            self._chunks.append(data)

    def text(self) -> str:
        return " ".join(" ".join(self._chunks).split())


def visible_text_from_html(html: str) -> str:
    parser = VisibleTextExtractor()
    parser.feed(html)
    parser.close()
    return parser.text()


HTML_WORKED_EXAMPLE_ASSIGNMENTS = {
    ("x", "1.5"),
    ("b", "5"),
    ("d", "295"),
}


def _is_html_structural_label_finding(item: dict[str, Any]) -> bool:
    value = re.escape(str(item.get("value", "")))
    context = str(item.get("context", ""))
    return bool(
        re.search(
            rf"\b(?:Sections?|Figures?)\s+(?:S?\d+\s*(?:,|and)?\s*)*{value}\b",
            context,
        )
    )


def _is_html_worked_example_finding(item: dict[str, Any]) -> bool:
    value = str(item.get("value", ""))
    context = str(item.get("context", ""))
    for symbol, expected in HTML_WORKED_EXAMPLE_ASSIGNMENTS:
        if value != expected:
            continue
        if re.search(rf"\b{re.escape(symbol)}\s*=\s*{re.escape(expected)}\b", context):
            return True
    return False


def _filter_html_findings(findings: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    filtered: list[dict[str, Any]] = []
    allowed_count = 0
    for item in findings:
        if _is_html_structural_label_finding(item) or _is_html_worked_example_finding(item):
            allowed_count += 1
            continue
        filtered.append(item)
    return filtered, allowed_count


def build_report_for_notebook(path: Path) -> dict[str, Any]:
    payload = load_json(path)
    stray = payload.get("stray_digits", {})
    findings = stray.get("findings", [])
    return {
        "notebook": payload.get("notebook_name") or path.stem,
        "section_id": payload.get("section_id"),
        "result_ids": payload.get("result_ids", []),
        "found": len(findings) == 0,
        "stray_count": len(findings),
        "tracked_count": len(payload.get("quantities", [])),
        "generated_at_utc": payload.get("generated_at_utc"),
        "source": str(path),
        "summary": {
            "tracked": stray.get("tokens", {}).get("tracked", []),
            "allowlisted": stray.get("tokens", {}).get("allowlisted", []),
            "stray": stray.get("tokens", {}).get("stray", []),
        },
    }


def _build_missing_row(section_id: str, *, ref_dir: Path) -> dict[str, Any]:
    return {
        "notebook": section_id,
        "section_id": section_id,
        "result_ids": [],
        "found": False,
        "stray_count": 0,
        "tracked_count": 0,
        "generated_at_utc": None,
        "source": str(ref_dir / f"{section_id}.json"),
        "error": "missing_notebook_ref",
        "summary": {"tracked": [], "allowlisted": [], "stray": []},
    }


def _collect_section_quantity_tokens(section_payloads: list[dict[str, Any]], quantities: dict[str, Any]) -> set[str]:
    tokens: set[str] = set()
    for payload in section_payloads:
        for path in payload.get("quantity_refs", []):
            if not isinstance(path, str):
                continue
            current = quantities
            try:
                for key in path.split("."):
                    current = current[key]
            except (KeyError, TypeError):
                continue
            collect_quantity_tokens(current, tokens)
    return tokens


def discover_expected_notebooks(run_root: Path) -> list[str]:
    manifest_dir = run_root / "reporter" / "section_manifests"
    if not manifest_dir.exists():
        return []
    return sorted(p.stem for p in manifest_dir.glob("*.json"))


def load_section_manifest_result_ids(run_root: Path) -> dict[str, list[str]]:
    manifest_dir = run_root / "reporter" / "section_manifests"
    result_ids_by_section: dict[str, list[str]] = {}
    if not manifest_dir.exists():
        return result_ids_by_section
    for path in sorted(manifest_dir.glob("*.json")):
        if not path.is_file():
            continue
        try:
            payload = load_json(path)
        except Exception:
            continue
        section_id = str(payload.get("section_id") or path.stem)
        result_ids = payload.get("result_ids", [])
        if isinstance(result_ids, list):
            result_ids_by_section[section_id] = [str(item) for item in result_ids]
    return result_ids_by_section


def collect_reports(run_root: Path) -> dict[str, Any]:
    ref_dir = run_root / "reporter" / "notebook_refs"
    expected = discover_expected_notebooks(run_root)
    manifest_result_ids = load_section_manifest_result_ids(run_root)

    found_rows: list[dict[str, Any]] = []
    section_to_rows: dict[str, list[dict[str, Any]]] = {}

    for path in sorted(ref_dir.glob("*.json")) if ref_dir.exists() else []:
        if not path.is_file():
            continue
        try:
            payload = load_json(path)
            section_id = str(payload.get("section_id", path.stem))
            row = build_report_for_notebook(path)
        except Exception as exc:  # noqa: BLE001
            section_id = path.stem
            row = {
                "notebook": path.stem,
                "section_id": section_id,
                "found": False,
                "stray_count": 0,
                "tracked_count": 0,
                "generated_at_utc": None,
                "source": str(path),
                "error": str(exc),
                "summary": {"tracked": [], "allowlisted": [], "stray": []},
            }

        found_rows.append(row)
        section_to_rows.setdefault(section_id, []).append(row)

    report_rows: list[dict[str, Any]] = []

    for section_id in expected:
        refs = section_to_rows.get(section_id, [])
        if not refs:
            report_rows.append(_build_missing_row(section_id, ref_dir=ref_dir))
            continue

        report_rows.append(refs[0])
        expected_result_ids = sorted(manifest_result_ids.get(section_id, []))
        actual_result_ids = sorted(str(item) for item in refs[0].get("result_ids", []))
        if expected_result_ids and actual_result_ids != expected_result_ids:
            report_rows[-1]["found"] = False
            report_rows[-1]["error"] = "result_id_mismatch"
            report_rows[-1]["expected_result_ids"] = expected_result_ids
        for duplicate in refs[1:]:
            duplicated = dict(duplicate)
            duplicated["found"] = False
            duplicated["error"] = "duplicate_notebook_ref"
            report_rows.append(duplicated)

    for row in found_rows:
        section_id = str(row.get("section_id", row.get("notebook", "")))
        if section_id not in expected:
            duplicate = dict(row)
            duplicate.setdefault("error", "unexpected_notebook_ref")
            duplicate["found"] = False
            duplicate["error"] = "unexpected_notebook_ref"
            report_rows.append(duplicate)

    # Stable dedupe by (section, notebook) pair while preserving canonical diagnostics.
    deduped: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for row in report_rows:
        key = (str(row.get("section_id", "")), str(row.get("notebook", "")))
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        deduped.append(row)
    report_rows = deduped

    notebook_stray = [row for row in report_rows if row.get("stray_count", 0) > 0]
    missing_refs = [
        row["notebook"] for row in report_rows if row.get("error") == "missing_notebook_ref"
    ]
    unexpected_refs = [
        row["notebook"]
        for row in report_rows
        if row.get("error") in {"unexpected_notebook_ref", "duplicate_notebook_ref", "invalid_notebook_ref"}
        or row.get("error") == "result_id_mismatch"
    ]

    total_stray = sum(int(row.get("stray_count", 0)) for row in report_rows)
    hard_fail_count = len(notebook_stray) + len(missing_refs) + len(unexpected_refs)

    return {
        "notebooks": report_rows,
        "notebook_count": len(report_rows),
        "stray_count": total_stray,
        "stray_tokens": sorted(
            {value for row in report_rows for value in row.get("summary", {}).get("stray", [])}
        ),
        "hard_fail_count": hard_fail_count,
        "notebooks_with_stray_digits": sorted(row.get("notebook", "") for row in notebook_stray),
        "missing_notebook_refs": missing_refs,
        "unexpected_notebook_refs": sorted(set(unexpected_refs)),
        "detail": "ok" if hard_fail_count == 0 else "failed",
    }


def scan_html(run_root: Path, quantities: dict[str, Any], *, html_path: Path | None = None) -> dict[str, Any]:
    html = html_path if html_path is not None else run_root / "document" / "walkthrough.html"
    if not html.exists():
        return {"found": False, "stray_count": 0, "status": "missing_html", "stray_tokens": []}

    text = visible_text_from_html(html.read_text(encoding="utf-8"))
    sections_dir = run_root / "reporter" / "sections"
    section_payloads = []
    if sections_dir.exists():
        for path in sorted(sections_dir.glob("*.json")):
            if not path.is_file():
                continue
            try:
                section_payloads.append(load_json(path))
            except Exception:
                continue

    tracked_tokens = collect_quantity_tokens(quantities)
    tracked_tokens.update(_collect_section_quantity_tokens(section_payloads, quantities))
    allowlist = set(LITERAL_ALLOWLIST)
    for token in tracked_tokens:
        allowlist.add(token)
    scanned = scan_stray_digits(text, allowlist=allowlist, tracked=tracked_tokens)
    findings, context_allowlisted = _filter_html_findings(scanned["findings"])
    counts = dict(scanned["counts"])
    counts["stray"] = len({item["value"] for item in findings})
    return {
        "found": len(findings) == 0,
        "stray_count": len(findings),
        "status": "pass" if len(findings) == 0 else "fail",
        "stray_tokens": sorted({item["value"] for item in findings}),
        "findings": findings,
        "context_allowlisted_count": context_allowlisted,
        "counts": counts,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-root", default=None, help="Run root path override")
    parser.add_argument("--run-id", default=None, help="Run id override")
    parser.add_argument("--quantities-json", default=None)
    parser.add_argument("--strict", action="store_true", help="Exit non-zero on any stray or missing notebook refs")
    parser.add_argument("--html", default=None, help="Optional explicit html input")
    parser.add_argument("--out", required=True, help="Output report path")
    args = parser.parse_args()

    run_root = resolve_run_root(run_id=args.run_id) if args.run_root is None else Path(args.run_root)
    quantities_path = Path(args.quantities_json) if args.quantities_json else (run_root / "quantities" / "quantities.json")
    quantities = load_json(quantities_path) if quantities_path.exists() else {}
    html_path = Path(args.html) if args.html else run_root / "document" / "walkthrough.html"

    payload = {
        "run_root": str(run_root),
        "quantities_path": str(quantities_path),
        "generated_at_utc": scan_stray_digits("", allowlist=LITERAL_ALLOWLIST)["scan_time_utc"],
        "html_path": str(html_path),
        **collect_reports(run_root),
    }
    if html_path.exists():
        payload["html_scan"] = scan_html(run_root, quantities, html_path=html_path)
        if args.strict and payload["html_scan"]["status"] != "pass":
            payload["hard_fail_count"] = int(payload.get("hard_fail_count", 0)) + 1
    payload["status"] = "PASS" if payload.get("hard_fail_count", 0) == 0 else "FAIL"
    if payload["status"] != "PASS":
        payload["detail"] = payload["detail"] + "; strict enforcement required"
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if args.strict and payload["status"] != "PASS":
        raise SystemExit(f"notebook stray-digit validation failed ({payload['hard_fail_count']} hard failures)")


if __name__ == "__main__":
    main()
