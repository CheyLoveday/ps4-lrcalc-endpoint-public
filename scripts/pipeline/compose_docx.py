#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import os
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import quote
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from scripts.pipeline.export_manuscript_pandoc import (
    DEFAULT_DOCUMENT_AUTHOR,
    markdown_title,
    postprocess_docx,
)

try:
    from scripts.pipeline_common import load_json
except ModuleNotFoundError:
    from scripts.pipeline_common import load_json


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


BLOCK_HEADINGS = {
    "problem": "Problem",
    "method": "Method",
    "result": "Result",
    "discussion": "Discussion",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-root", required=True, help="Run root path")
    parser.add_argument("--document-manifest", required=True)
    parser.add_argument("--visual-manifest", required=True)
    parser.add_argument("--visual-abstract", required=True)
    parser.add_argument("--proof-summary-json", required=True)
    parser.add_argument("--proof-summary-md", required=True)
    parser.add_argument("--crosswalk-json", required=True)
    parser.add_argument("--crosswalk-md", required=True)
    parser.add_argument("--sections", nargs="+", required=True)
    parser.add_argument("--figure-manifests", nargs="+", required=True)
    parser.add_argument("--figure-metas", nargs="+", required=True)
    parser.add_argument("--legends", nargs="+", required=True)
    parser.add_argument("--out-markdown", required=True)
    parser.add_argument("--out-docx", required=True)
    parser.add_argument("--reference-docx", default="", help="Optional DOCX reference style template")
    return parser.parse_args()


def _read_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _as_path(run_root: Path, value: str) -> str:
    candidate = Path(value)
    if candidate.is_absolute():
        return candidate.resolve().as_posix()
    if candidate.exists():
        return candidate.resolve().as_posix()
    candidate = run_root / candidate
    return candidate.resolve().as_posix()


def _display_path(path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return resolved.as_posix()


def _to_markdown_heading(section_id: str, display_id: str, title: str) -> str:
    _ = section_id
    return f"### {display_id}. {title}"


def _visual_section(visual: dict[str, Any]) -> str:
    if not visual.get("enabled", False):
        return ""
    lines = ["## Visual Abstract"]
    title = visual.get("title")
    if title:
        lines.append(f"### {title}")
    for node in visual.get("nodes", []):
        label = node.get("label", "")
        detail = node.get("detail", "")
        if label and detail:
            lines.append(f"- **{label}**: {detail}")
        elif label:
            lines.append(f"- **{label}**")
        elif detail:
            lines.append(f"- {detail}")
    return "\n\n".join(lines)


def _figure_block(
    stem: str,
    *,
    figure_manifests: dict[str, Any],
    figure_metas: dict[str, Any],
    legends: dict[str, Any],
    run_root: Path,
    markdown_dir: Path,
) -> str:
    manifest = figure_manifests[stem]
    figure_id = manifest["figure_id"]
    legend = legends[figure_id]
    meta = figure_metas[figure_id]

    image_path = Path(_as_path(run_root, str(meta["image_path"])))
    if not image_path.exists():
        raise SystemExit(f"missing figure file: {image_path.as_posix()}")
    image_link = os.path.relpath(image_path, start=markdown_dir.resolve()).replace(os.sep, "/")

    title = manifest.get("title_text") or legend.get("title_text") or stem
    lines = [
        f"![{title}]({quote(image_link, safe='/')})",
        f"**{title}**",
        "",
        str(legend.get("description", "")).strip(),
        str(legend.get("stats", "")).strip(),
    ]
    worked = legend.get("worked_example")
    if worked:
        lines.append("")
        lines.append(f"Worked example: {worked}")
    abbreviations = legend.get("abbreviations")
    if abbreviations:
        lines.append("")
        lines.append(f"Abbreviations: {abbreviations}")
    return "\n\n".join(line for line in lines if line) + "\n"


def _section_blocks(
    section_payload: dict[str, Any],
    *,
    figure_manifests: dict[str, Any],
    figure_metas: dict[str, Any],
    legends: dict[str, Any],
    run_root: Path,
    markdown_dir: Path,
) -> list[str]:
    blocks = section_payload.get("blocks", [])
    pieces: list[str] = []
    for block in blocks:
        if not isinstance(block, dict) or block.get("present") is False:
            continue
        label = str(block.get("label", ""))
        heading = BLOCK_HEADINGS.get(label, label.title())
        if heading:
            pieces.append(f"#### {heading}")
        markdown = str(block.get("markdown", "")).strip()
        if markdown:
            pieces.append(markdown)

    for stem in section_payload.get("figures", []):
        pieces.append(
            _figure_block(
                stem,
                figure_manifests=figure_manifests,
                figure_metas=figure_metas,
                legends=legends,
                run_root=run_root,
                markdown_dir=markdown_dir,
            )
        )
    return pieces


def _section_block(
    section_meta: dict[str, Any],
    section_payload: dict[str, Any],
    *,
    figure_manifests: dict[str, Any],
    figure_metas: dict[str, Any],
    legends: dict[str, Any],
    run_root: Path,
    markdown_dir: Path,
) -> str:
    heading = _to_markdown_heading(
        section_meta["id"],
        str(section_meta.get("display_id", section_meta["id"])),
        section_meta["title"],
    )
    blocks = _section_blocks(
        section_payload,
        figure_manifests=figure_manifests,
        figure_metas=figure_metas,
        legends=legends,
        run_root=run_root,
        markdown_dir=markdown_dir,
    )
    return "\n\n".join([heading, *blocks]).strip()


def _load_mapping(paths: list[str], key: str) -> dict[str, Any]:
    payloads = [load_json(path) for path in paths]
    return {str(payload[key]): payload for payload in payloads}


_PAGEBREAK_BLOCK = (
    "```{=openxml}\n"
    '<w:p><w:r><w:br w:type="page"/></w:r></w:p>\n'
    "```"
)


def _strip_leading_h1(markdown_text: str) -> str:
    """Drop a single leading H1 line from appended markdown.

    compose_docx wraps proof_summary_md and crosswalk_md under H2 section
    headings. The appended files themselves start with a ``#`` H1 title,
    which would create an outline inversion (H1 nested under H2) in the
    generated DOCX outline. Strip only that leading H1 line, preserving
    the rest of the body.
    """
    lines = markdown_text.splitlines()
    index = 0
    while index < len(lines) and not lines[index].strip():
        index += 1
    if index < len(lines):
        stripped = lines[index].lstrip()
        if stripped.startswith("# ") and not stripped.startswith("## "):
            lines = lines[:index] + lines[index + 1 :]
            while lines and not lines[0].strip():
                lines.pop(0)
    return "\n".join(lines).strip()


def _provenance_appendix(proof_summary_json: dict[str, Any], *, run_root: Path) -> str:
    status = proof_summary_json.get(
        "proof_home_status",
        proof_summary_json.get("proof_reference_status", "unknown"),
    )
    commit = proof_summary_json.get(
        "proof_home_commit",
        proof_summary_json.get("proof_reference_commit", "unknown"),
    )
    build = proof_summary_json.get(
        "proof_home_build",
        proof_summary_json.get("proof_reference_build", "unknown"),
    )
    fingerprint = proof_summary_json.get(
        "proof_home_fingerprint",
        proof_summary_json.get("proof_reference_fingerprint", "unknown"),
    )
    run_id = run_root.name
    run_root_display = _display_path(run_root)
    lines = [
        "## Provenance appendix",
        "This appendix records the run and proof-home state used to produce "
        "this document. It is not part of the scientific argument.",
        "",
        f"- run id: `{run_id}`",
        f"- run root: `{run_root_display}`",
        f"- proof-home status: `{status}`",
        f"- proof-home commit: `{commit}`",
        f"- proof-home build: `{build}`",
        f"- proof-home fingerprint: `{fingerprint}`",
    ]
    return "\n".join(lines)


def _keep_compact_grid_tables_together(path: Path) -> None:
    """Keep the small numerical summary tables intact, not the long crosswalk."""
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with ZipFile(path) as source:
        entries = source.infolist()
        payloads = {entry.filename: source.read(entry.filename) for entry in entries}
    document = ET.fromstring(payloads["word/document.xml"])
    body = document.find(w + "body")
    if body is None:
        raise ValueError("DOCX has no document body")
    previous: ET.Element | None = None
    for element in body:
        rows = element.findall(w + "tr") if element.tag == w + "tbl" else []
        first_cell = rows[0].find(w + "tc") if rows else None
        first_label = "".join(first_cell.itertext()).strip() if first_cell is not None else ""
        if first_label == "Grid" and len(rows) <= 13:
            paragraphs = [paragraph for row in rows[:-1] for paragraph in row.iter(w + "p")]
            if previous is not None and previous.tag == w + "p":
                paragraphs.append(previous)
            for paragraph in paragraphs:
                properties = paragraph.find(w + "pPr")
                if properties is None:
                    properties = ET.Element(w + "pPr")
                    paragraph.insert(0, properties)
                if properties.find(w + "keepNext") is None:
                    ET.SubElement(properties, w + "keepNext")
        previous = element
    payloads["word/document.xml"] = ET.tostring(document, encoding="utf-8", xml_declaration=True)
    with ZipFile(path, "w") as target:
        for entry in entries:
            target.writestr(entry, payloads[entry.filename])


def _invoke_pandoc(*, markdown_path: Path, docx_path: Path, reference_docx: str | None) -> None:
    if shutil.which("pandoc") is None:
        raise SystemExit("pandoc not found on PATH; cannot compose DOCX")

    env = dict(os.environ)
    env.setdefault("SOURCE_DATE_EPOCH", "0")

    markdown_path = markdown_path.resolve()
    docx_path = docx_path.resolve()
    reference_args: list[str] = []
    if reference_docx:
        ref_path = Path(reference_docx)
        if not ref_path.is_absolute():
            ref_path = (REPO_ROOT / ref_path).resolve()
        if not ref_path.is_file():
            raise SystemExit(f"reference DOCX missing: {ref_path}")
        reference_args = ["--reference-doc", str(ref_path)]

    # Figure destinations are relative to the persisted Markdown, not the
    # caller's checkout directory. Each path remains one subprocess argument,
    # including when the checkout or output directory contains spaces.
    docx_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pandoc-docx-", dir=docx_path.parent) as directory:
        candidate = Path(directory) / docx_path.name
        args = [
            "pandoc",
            "--from", "markdown",
            "--to", "docx",
            "--standalone",
            "--fail-if-warnings",
            "--resource-path", str(markdown_path.parent),
            "--output", str(candidate),
            str(markdown_path),
            *reference_args,
        ]
        completed = subprocess.run(
            args, capture_output=True, text=True, check=False, env=env,
        )
        if completed.returncode != 0 or "[WARNING]" in completed.stderr:
            raise SystemExit(
                "pandoc failed or reported a warning; DOCX was not replaced\n"
                f"stdout:\n{completed.stdout}\n\nstderr:\n{completed.stderr}"
            )
        if not candidate.is_file() or candidate.stat().st_size == 0:
            raise SystemExit("pandoc produced no non-empty DOCX; output was not replaced")
        postprocess_docx(candidate, title=markdown_title(markdown_path), author=DEFAULT_DOCUMENT_AUTHOR)
        _keep_compact_grid_tables_together(candidate)
        candidate.replace(docx_path)


def main() -> None:
    args = parse_args()
    run_root = Path(args.run_root)

    if not run_root.exists():
        raise SystemExit(f"run root does not exist: {run_root}")
    _ = run_root
    out_markdown = Path(args.out_markdown)
    markdown_dir = out_markdown.parent

    document_manifest = load_json(args.document_manifest)
    sections = {
        str(payload.get("section_id", payload.get("id"))): payload
        for payload in [load_json(path) for path in args.sections]
    }
    figure_manifests = _load_mapping(list(args.figure_manifests), "stem")
    figure_metas = _load_mapping(list(args.figure_metas), "figure_id")
    legends = _load_mapping(list(args.legends), "figure_id")

    visual = load_json(args.visual_abstract)
    section_entries = document_manifest.get("sections", [])
    if not isinstance(section_entries, list):
        raise SystemExit(f"invalid document manifest: {args.document_manifest}")

    pieces: list[str] = [
        f"# {document_manifest.get('title', 'Walkthrough')}",
        str(document_manifest.get("subtitle", "")),
        f"**Authors:** {', '.join(document_manifest.get('authors', []))}" if document_manifest.get("authors") else "",
        str(document_manifest.get("thesis", "")),
    ]

    pieces.append(_visual_section(visual))

    previous_group: str | None = None
    for section in section_entries:
        group_key = str(section.get("review_group", "core_sequence"))
        group_label = str(section.get("review_group_label", group_key.replace("_", " ").title()))
        if previous_group is not None and previous_group != group_key:
            pieces.append(_PAGEBREAK_BLOCK)
        if previous_group != group_key:
            pieces.append(f"## {group_label}")
        section_payload = sections[section["id"]]
        pieces.append(
            _section_block(
                section,
                section_payload,
                figure_manifests=figure_manifests,
                figure_metas=figure_metas,
                legends=legends,
                run_root=run_root,
                markdown_dir=markdown_dir,
            )
        )
        previous_group = group_key

    proof_summary_json = load_json(args.proof_summary_json)
    pieces.append(_PAGEBREAK_BLOCK)
    pieces.append("## Proof summary")

    proof_summary_md = _strip_leading_h1(_read_text(args.proof_summary_md))
    if proof_summary_md:
        pieces.append(proof_summary_md)

    crosswalk_md = _strip_leading_h1(_read_text(args.crosswalk_md))
    if crosswalk_md:
        pieces.append(_PAGEBREAK_BLOCK)
        pieces.append("## Theorem crosswalk")
        pieces.append(crosswalk_md)

    pieces.append(_provenance_appendix(proof_summary_json, run_root=run_root))

    out_markdown.parent.mkdir(parents=True, exist_ok=True)
    out_markdown.write_text("\n\n".join(piece for piece in pieces if piece).strip() + "\n", encoding="utf-8")

    _invoke_pandoc(
        markdown_path=out_markdown,
        docx_path=Path(args.out_docx),
        reference_docx=args.reference_docx,
    )


if __name__ == "__main__":
    main()
