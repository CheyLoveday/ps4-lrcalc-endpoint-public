#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from scripts.pipeline_common import load_yaml, sha256_file, write_json

SCHEMA_ID = "stage9c_manuscript_pandoc_export_v1"
COMBINED_LABEL = "combined_manuscript_with_supplement"
MAIN_WITH_LEGENDS_SOURCE = "main_manuscript_with_figure_legends.md"
PAGEBREAK_FILTER = Path("scripts/pipeline/pandoc_pagebreaks.lua")
WORDPROCESSINGML_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
OFFICE_MATH_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
PACKAGE_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
CORE_PROPERTIES_NS = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DC_NS = "http://purl.org/dc/elements/1.1/"
DCTERMS_NS = "http://purl.org/dc/terms/"
DEFAULT_DOCUMENT_AUTHOR = "Chey Loveday"
DEFAULT_REFERENCE_DOCX = Path("assets/pandoc/historical-reference.docx")
DEFAULT_REFERENCE_SHA256 = "262d8f14ea72f79d152a2be3ff73ca608c7101b27a92e8a3418ea6af31415c1f"

ET.register_namespace("w", WORDPROCESSINGML_NS)
ET.register_namespace("cp", CORE_PROPERTIES_NS)
ET.register_namespace("dc", DC_NS)
ET.register_namespace("dcterms", DCTERMS_NS)


def repo_relative(path: Path, *, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def pandoc_version() -> str:
    result = subprocess.run(
        ["pandoc", "--version"],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.splitlines()[0]


def verify_reference_docx(path: Path, expected_sha256: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("expected reference DOCX SHA-256 is invalid")
    if not path.is_file() or sha256_file(path) != expected_sha256:
        raise ValueError("Pandoc reference DOCX is missing or differs from its expected SHA-256")


def resource_path_for(source: Path) -> str:
    paths = [
        ".",
        source.parent.as_posix(),
        "manuscript",
        "manuscript/figures",
        "manuscript/figures/main",
        "manuscript/figures/supplement",
    ]
    return ":".join(dict.fromkeys(paths))


def pandoc_command(
    *,
    source: Path,
    output: Path,
    references: Path,
    to_format: str,
    embed_html: bool = False,
    pandoc_release: str | None = None,
    reference_docx: Path | None = None,
) -> list[str]:
    command = [
        "pandoc",
        source.as_posix(),
        "--from",
        "markdown+tex_math_single_backslash+tex_math_dollars",
        "--to",
        to_format,
        "--citeproc",
        "--bibliography",
        references.as_posix(),
        "--metadata",
        "reference-section-title:References",
        "--resource-path",
        resource_path_for(source),
        "--lua-filter",
        PAGEBREAK_FILTER.as_posix(),
        "--standalone",
        "--output",
        output.as_posix(),
    ]
    if to_format == "docx" and reference_docx is not None:
        command[-2:-2] = ["--reference-doc", reference_docx.as_posix()]
    if embed_html:
        # --embed-resources was introduced in 2.19. The pinned release image
        # uses 2.17.1.1, whose equivalent standalone option is --self-contained.
        flag = "--embed-resources"
        if pandoc_release is not None:
            match = re.match(r"^pandoc (\d+)\.(\d+)(?:\.|\s|$)", pandoc_release)
            if match is None:
                raise ValueError("unrecognized Pandoc release for embedded HTML")
            if tuple(map(int, match.groups())) < (2, 19):
                flag = "--self-contained"
        command.insert(-2, flag)
    return command


def run_pandoc(command: list[str]) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(
            f"pandoc export failed\ncommand: {' '.join(command)}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )


def markdown_title(source: Path) -> str:
    """Return the first level-one Markdown heading for document metadata."""
    match = re.search(r"^#\s+(.+?)\s*$", source.read_text(encoding="utf-8"), re.MULTILINE)
    if match is None:
        raise ValueError(f"document source has no level-one title: {source}")
    return re.sub(r"[*_`]", "", match.group(1)).strip()


def serialize_opc_part(root: ET.Element, namespace: str) -> bytes:
    """Keep OPC part roots unprefixed for Office package-reader compatibility."""
    ET.register_namespace("", namespace)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def set_publication_table_widths(table: ET.Element, width_twips: int) -> bool:
    """Give the two narrative-heavy table layouts explicit readable column widths."""
    ns = {"w": WORDPROCESSINGML_NS}
    tag = lambda name: f"{{{WORDPROCESSINGML_NS}}}{name}"
    first_row = table.find("w:tr", ns)
    if first_row is None:
        return False
    headers = [
        re.sub(r"[^a-z0-9]", "", "".join(cell.itertext()).lower())
        for cell in first_row.findall("w:tc", ns)
    ]
    if (
        len(headers) == 4
        and headers[:3] == ["analysislevel", "targetorselectionrule", "tierchanges"]
        and headers[3].startswith("dominantcutoffcomponent")
    ):
        proportions = [18, 27, 12, 43]
    elif headers == ["analysislevel", "targetorselectionrule", "tierchanges", "pathogenicenrichmentcutoff", "lowerorcomparatorcutoff"]:
        proportions = [18, 30, 12, 20, 20]
    elif headers == ["selectedrow", "fixedlr", "implementedlr", "thresholdproximity", "tierdelta", "role"]:
        proportions = [13, 17, 18, 15, 10, 27]
    else:
        return False
    widths = [width_twips * value // 100 for value in proportions]
    widths[-1] += width_twips - sum(widths)
    properties = table.find("w:tblPr", ns)
    if properties is None:
        properties = ET.Element(tag("tblPr"))
        table.insert(0, properties)
    total_width = properties.find("w:tblW", ns)
    if total_width is None:
        total_width = ET.SubElement(properties, tag("tblW"))
    total_width.set(tag("w"), str(width_twips))
    total_width.set(tag("type"), "dxa")
    layout = properties.find("w:tblLayout", ns)
    if layout is None:
        layout = ET.SubElement(properties, tag("tblLayout"))
    layout.set(tag("type"), "fixed")
    grid = table.find("w:tblGrid", ns)
    if grid is None:
        grid = ET.Element(tag("tblGrid"))
        table.insert(list(table).index(properties) + 1, grid)
    for column in grid.findall("w:gridCol", ns):
        grid.remove(column)
    for index, width in enumerate(widths):
        column = ET.Element(tag("gridCol"), {tag("w"): str(width)})
        grid.insert(index, column)
    table_rows = table.findall("w:tr", ns)
    for row_index, row in enumerate(table_rows):
        column_index = 0
        for cell in row.findall("w:tc", ns):
            cell_properties = cell.find("w:tcPr", ns)
            if cell_properties is None:
                cell_properties = ET.Element(tag("tcPr"))
                cell.insert(0, cell_properties)
            span = cell_properties.find("w:gridSpan", ns)
            span_count = int(span.get(tag("val"), "1")) if span is not None else 1
            cell_width = cell_properties.find("w:tcW", ns)
            if cell_width is None:
                cell_width = ET.Element(tag("tcW"))
                cell_properties.insert(0, cell_width)
            cell_width.set(tag("w"), str(sum(widths[column_index:column_index + span_count])))
            cell_width.set(tag("type"), "dxa")
            column_index += span_count
        # The compact main summary fits on one page; keep its rows together
        # when the preceding narrative leaves too little room. The longer
        # supplementary selected-row table must remain free to paginate.
        if len(proportions) == 4 and len(table_rows) <= 10 and row_index < len(table_rows) - 1:
            for paragraph in row.findall(".//w:p", ns):
                paragraph_properties = paragraph.find("w:pPr", ns)
                if paragraph_properties is None:
                    paragraph_properties = ET.Element(tag("pPr"))
                    paragraph.insert(0, paragraph_properties)
                if paragraph_properties.find("w:keepNext", ns) is None:
                    ET.SubElement(paragraph_properties, tag("keepNext"))
    return True


def keep_equation_leadins(body: ET.Element) -> int:
    """Keep a prose introduction on the same page as its following display equation."""
    ns = {"w": WORDPROCESSINGML_NS, "m": OFFICE_MATH_NS}
    previous = None
    updated = 0
    for child in body:
        if child.tag in {f"{{{WORDPROCESSINGML_NS}}}{name}" for name in ("bookmarkStart", "bookmarkEnd")}:
            continue
        if child.tag != f"{{{WORDPROCESSINGML_NS}}}p":
            previous = None
            continue
        if child.find(".//m:oMathPara", ns) is not None and previous is not None:
            if "".join(node.text or "" for node in previous.findall(".//w:t", ns)).strip():
                properties = previous.find("w:pPr", ns)
                if properties is None:
                    properties = ET.Element(f"{{{WORDPROCESSINGML_NS}}}pPr")
                    previous.insert(0, properties)
                if properties.find("w:keepNext", ns) is None:
                    ET.SubElement(properties, f"{{{WORDPROCESSINGML_NS}}}keepNext")
                    updated += 1
        previous = child
    return updated


def postprocess_docx(  # noqa: C901 - one package rewrite keeps relationships atomic
    path: Path, *, title: str, author: str
) -> dict[str, Any]:
    """Harden pagination and remove private or stale package metadata."""
    namespace = {"w": WORDPROCESSINGML_NS}
    cant_split_tag = f"{{{WORDPROCESSINGML_NS}}}cantSplit"
    keep_next_tag = f"{{{WORDPROCESSINGML_NS}}}keepNext"
    p_pr_tag = f"{{{WORDPROCESSINGML_NS}}}pPr"
    tr_pr_tag = f"{{{WORDPROCESSINGML_NS}}}trPr"

    with ZipFile(path, "r") as source:
        payloads = {item.filename: source.read(item.filename) for item in source.infolist()}
        document_xml = source.read("word/document.xml")
        document = ET.fromstring(document_xml)
        body = document.find("w:body", namespace)
        if body is None:
            raise ValueError(f"generated DOCX has no document body: {path}")
        sections = document.findall(".//w:sectPr", namespace)
        if body.find("w:sectPr", namespace) is None:
            sections.append(ET.SubElement(body, f"{{{WORDPROCESSINGML_NS}}}sectPr"))
        page_sizes_added = 0
        page_margins_added = 0
        for section in sections:
            size = section.find("w:pgSz", namespace)
            if size is None:
                size = ET.Element(f"{{{WORDPROCESSINGML_NS}}}pgSz")
                # Letter matches the existing Pandoc/Writer default. Record it
                # explicitly so rendering does not depend on viewer settings.
                size.set(f"{{{WORDPROCESSINGML_NS}}}w", "12240")
                size.set(f"{{{WORDPROCESSINGML_NS}}}h", "15840")
                preceding_tags = {
                    f"{{{WORDPROCESSINGML_NS}}}{tag}"
                    for tag in ("headerReference", "footerReference", "footnotePr", "endnotePr", "type")
                }
                index = next(
                    (i for i, child in enumerate(section) if child.tag not in preceding_tags),
                    len(section),
                )
                section.insert(index, size)
                page_sizes_added += 1
            if section.find("w:pgMar", namespace) is None:
                margins = ET.Element(f"{{{WORDPROCESSINGML_NS}}}pgMar")
                for name, value in {
                    "top": "1440", "right": "1440", "bottom": "1440", "left": "1440",
                    "header": "720", "footer": "720", "gutter": "0",
                }.items():
                    margins.set(f"{{{WORDPROCESSINGML_NS}}}{name}", value)
                section.insert(list(section).index(size) + 1, margins)
                page_margins_added += 1
        tables_given_column_widths = 0
        text_width = 9360
        # A section's properties occur at its end, so walk backwards to use
        # the correct page width and margins for each preceding table.
        for child in reversed(body):
            section = child if child.tag == f"{{{WORDPROCESSINGML_NS}}}sectPr" else child.find("w:pPr/w:sectPr", namespace)
            if section is not None:
                size = section.find("w:pgSz", namespace)
                margins = section.find("w:pgMar", namespace)
                text_width = int(size.get(f"{{{WORDPROCESSINGML_NS}}}w", "12240")) - sum(
                    int(margins.get(f"{{{WORDPROCESSINGML_NS}}}{side}", "1440")) for side in ("left", "right")
                )
            if child.tag == f"{{{WORDPROCESSINGML_NS}}}tbl":
                tables_given_column_widths += int(set_publication_table_widths(child, text_width))
        equation_leadins_kept = keep_equation_leadins(body)
        rows = document.findall(".//w:tr", namespace)
        for row in rows:
            properties = row.find("w:trPr", namespace)
            if properties is None:
                properties = ET.Element(tr_pr_tag)
                row.insert(0, properties)
            if properties.find("w:cantSplit", namespace) is None:
                ET.SubElement(properties, cant_split_tag)

        table_caption_pattern = re.compile(r"^(?:(?:Supplementary\s+)?Table\s+(?:S)?\d+\.|Panel\s+[A-Z]\.)")
        for paragraph in document.findall(".//w:p", namespace):
            text = "".join(paragraph.itertext()).strip()
            if not table_caption_pattern.match(text):
                continue
            properties = paragraph.find("w:pPr", namespace)
            if properties is None:
                properties = ET.Element(p_pr_tag)
                paragraph.insert(0, properties)
            if properties.find("w:keepNext", namespace) is None:
                ET.SubElement(properties, keep_next_tag)
        payloads["word/document.xml"] = ET.tostring(
            document,
            encoding="utf-8",
            xml_declaration=True,
        )

        core = ET.fromstring(payloads["docProps/core.xml"])
        title_node = core.find(f"{{{DC_NS}}}title")
        if title_node is None:
            title_node = ET.SubElement(core, f"{{{DC_NS}}}title")
        title_node.text = title
        creator_node = core.find(f"{{{DC_NS}}}creator")
        if creator_node is None:
            creator_node = ET.SubElement(core, f"{{{DC_NS}}}creator")
        creator_node.text = author
        last_modified_by = core.find(f"{{{CORE_PROPERTIES_NS}}}lastModifiedBy")
        if last_modified_by is None:
            last_modified_by = ET.SubElement(
                core,
                f"{{{CORE_PROPERTIES_NS}}}lastModifiedBy",
            )
        last_modified_by.text = author
        payloads["docProps/core.xml"] = ET.tostring(
            core,
            encoding="utf-8",
            xml_declaration=True,
        )

        removed_parts: set[str] = set()
        if "docProps/custom.xml" in payloads:
            removed_parts.add("docProps/custom.xml")

        comments = payloads.get("word/comments.xml")
        if comments is not None:
            comment_root = ET.fromstring(comments)
            comment_count = len(comment_root.findall("w:comment", namespace))
            if comment_count:
                raise ValueError(f"generated DOCX contains {comment_count} non-empty comments: {path}")
            removed_parts.add("word/comments.xml")

        relationships = ET.fromstring(payloads["_rels/.rels"])
        for relationship in list(relationships):
            if relationship.get("Target") == "docProps/custom.xml":
                relationships.remove(relationship)
        payloads["_rels/.rels"] = serialize_opc_part(relationships, PACKAGE_REL_NS)

        document_relationships = ET.fromstring(payloads["word/_rels/document.xml.rels"])
        for relationship in list(document_relationships):
            if relationship.get("Target") == "comments.xml":
                document_relationships.remove(relationship)
        payloads["word/_rels/document.xml.rels"] = serialize_opc_part(document_relationships, PACKAGE_REL_NS)

        content_types = ET.fromstring(payloads["[Content_Types].xml"])
        removed_part_names = {f"/{name}" for name in removed_parts}
        for override in list(content_types):
            if override.get("PartName") in removed_part_names:
                content_types.remove(override)
        payloads["[Content_Types].xml"] = serialize_opc_part(content_types, CONTENT_TYPES_NS)

        for removed_part in removed_parts:
            payloads.pop(removed_part, None)

        privacy_scan = b"\n".join(payload for name, payload in payloads.items() if name.endswith((".xml", ".rels")))
        private_path_hits = [
            marker.decode("ascii")
            for marker in (b"/" b"Users/", b"file" b"://", b"C:\\" b"Users\\")
            if marker in privacy_scan
        ]
        tracked_change_count = sum(
            len(document.findall(f".//w:{tag}", namespace)) for tag in ("ins", "del", "moveFrom", "moveTo")
        )
        hidden_text_count = sum(len(document.findall(f".//w:{tag}", namespace)) for tag in ("vanish", "webHidden"))
        if private_path_hits or tracked_change_count or hidden_text_count:
            raise ValueError(
                "generated DOCX failed privacy/content hygiene: "
                f"private_paths={private_path_hits}, "
                f"tracked_changes={tracked_change_count}, hidden_text={hidden_text_count}"
            )

        with tempfile.NamedTemporaryFile(
            dir=path.parent,
            prefix=f".{path.stem}.",
            suffix=".docx",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
        try:
            with ZipFile(temporary_path, "w") as target:
                for item in source.infolist():
                    if item.filename in removed_parts:
                        continue
                    target.writestr(item, payloads[item.filename])
            os.replace(temporary_path, path)
        finally:
            temporary_path.unlink(missing_ok=True)
    return {
        "table_rows_marked_cant_split": len(rows),
        "sections_given_default_page_size": page_sizes_added,
        "sections_given_default_page_margins": page_margins_added,
        "tables_given_explicit_column_widths": tables_given_column_widths,
        "equation_leadins_marked_keep_next": equation_leadins_kept,
        "core_title": title,
        "core_author": author,
        "removed_empty_comments_part": "word/comments.xml" in removed_parts,
        "removed_custom_properties_part": "docProps/custom.xml" in removed_parts,
        "private_path_hits": private_path_hits,
        "tracked_change_count": tracked_change_count,
        "hidden_text_count": hidden_text_count,
    }


def export_document(
    *,
    label: str,
    source: Path,
    references: Path,
    out_root: Path,
    root: Path,
    author: str,
    reference_docx: Path | None = None,
) -> dict[str, Any]:
    out_root.mkdir(parents=True, exist_ok=True)
    outputs = {
        "docx": out_root / f"{label}.docx",
        "html": out_root / f"{label}.html",
    }
    run_pandoc(
        pandoc_command(
            source=source,
            output=outputs["docx"],
            references=references,
            to_format="docx",
            reference_docx=reference_docx,
        )
    )
    docx_postprocessing = postprocess_docx(
        outputs["docx"],
        title=markdown_title(source),
        author=author,
    )
    run_pandoc(
        pandoc_command(
            source=source,
            output=outputs["html"],
            references=references,
            to_format="html5",
            embed_html=True,
            pandoc_release=pandoc_version(),
        )
    )
    return {
        "label": label,
        "source": repo_relative(source, root=root),
        "outputs": {
            kind: {
                "path": repo_relative(path, root=root),
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
            for kind, path in outputs.items()
        },
        "docx_postprocessing": docx_postprocessing,
    }


def rewrite_supplement_for_combined(text: str) -> str:
    return text.replace("](../figures/", "](figures/")


def figure_legends_section(text: str) -> str:
    lines = text.strip().splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    normalized = [re.sub(r"^## (Figure \d+\.)", r"### \1", line) for line in lines]
    return "## Figure Legends\n\n" + "\n".join(normalized).lstrip()


def write_main_with_figure_legends(
    *,
    main_path: Path,
    figure_captions_path: Path,
    out_root: Path,
) -> Path:
    out_root.mkdir(parents=True, exist_ok=True)
    main_text = main_path.read_text(encoding="utf-8").rstrip()
    legends = figure_legends_section(figure_captions_path.read_text(encoding="utf-8"))
    rendered_source = (
        f"<!-- Generated by scripts.pipeline.export_manuscript_pandoc. -->\n\n{main_text}\n\n\\newpage\n\n{legends}\n"
    )
    path = out_root / MAIN_WITH_LEGENDS_SOURCE
    path.write_text(rendered_source, encoding="utf-8")
    return path


def write_combined_source(
    *,
    main_path: Path,
    supplement_path: Path,
    out_root: Path,
) -> Path:
    out_root.mkdir(parents=True, exist_ok=True)
    main_text = main_path.read_text(encoding="utf-8").rstrip()
    supplement_text = rewrite_supplement_for_combined(supplement_path.read_text(encoding="utf-8").strip())
    combined = (
        "<!-- Generated by scripts.pipeline.export_manuscript_pandoc. -->\n\n"
        f"{main_text}\n\n"
        "\\newpage\n\n"
        f"{supplement_text}\n"
    )
    combined_path = out_root / f"{COMBINED_LABEL}.md"
    combined_path.write_text(combined, encoding="utf-8")
    return combined_path


def build(args: argparse.Namespace) -> dict[str, Any]:
    if shutil.which("pandoc") is None:
        raise SystemExit("pandoc not found on PATH; cannot export manuscript documents")
    if not PAGEBREAK_FILTER.exists():
        raise SystemExit(f"Pandoc page-break filter is missing: {PAGEBREAK_FILTER}")

    root = Path.cwd()
    reference_docx = Path(getattr(args, "reference_docx", None) or DEFAULT_REFERENCE_DOCX)
    expected_reference = getattr(args, "reference_docx_sha256", None) or DEFAULT_REFERENCE_SHA256
    verify_reference_docx(reference_docx, expected_reference)
    manifest_path = Path(args.manifest)
    manifest = load_yaml(manifest_path)
    sources = manifest["sources"]
    references = Path(sources["references"])
    figure_captions_path = Path(
        getattr(args, "figure_captions_source", None) or sources.get("figure_captions", "manuscript/figure_captions.md")
    )
    out_root = Path(args.out_root)
    document_author = str(args.document_author)
    main_path = Path(args.main_source or sources["main_manuscript"])
    supplement_path = Path(args.supplement_source or sources["supplement"])
    rendered_main_source = write_main_with_figure_legends(
        main_path=main_path,
        figure_captions_path=figure_captions_path,
        out_root=out_root,
    )
    combined_source = write_combined_source(
        main_path=rendered_main_source,
        supplement_path=supplement_path,
        out_root=out_root,
    )

    exports = [
        export_document(
            label="main_manuscript",
            source=rendered_main_source,
            references=references,
            out_root=out_root,
            root=root,
            author=document_author,
            reference_docx=reference_docx,
        ),
        export_document(
            label="supplementary_material",
            source=supplement_path,
            references=references,
            out_root=out_root,
            root=root,
            author=document_author,
            reference_docx=reference_docx,
        ),
        export_document(
            label="figure_legends",
            source=figure_captions_path,
            references=references,
            out_root=out_root,
            root=root,
            author=document_author,
            reference_docx=reference_docx,
        ),
        export_document(
            label=COMBINED_LABEL,
            source=combined_source,
            references=references,
            out_root=out_root,
            root=root,
            author=document_author,
            reference_docx=reference_docx,
        ),
    ]
    admin_sources = [Path(path) for path in getattr(args, "admin_sources", []) or []]
    for source in admin_sources:
        label = source.stem if source.stem.startswith("submission_") else f"submission_{source.stem}"
        exports.append(
            export_document(
                label=label,
                source=source,
                references=references,
                out_root=out_root,
                root=root,
                author=document_author,
                reference_docx=reference_docx,
            )
        )
    source_paths = {
        "manifest": manifest_path,
        "main": main_path,
        "supplement": supplement_path,
        "references": references,
        "figure_captions": figure_captions_path,
        "reference_docx": reference_docx,
        "pagebreak_filter": PAGEBREAK_FILTER,
        "exporter_postprocessor": Path(__file__),
        **{f"admin_{index + 1}_{path.stem}": path for index, path in enumerate(admin_sources)},
    }
    payload = {
        "schema_id": SCHEMA_ID,
        "manifest": repo_relative(manifest_path, root=root),
        "main_source": repo_relative(main_path, root=root),
        "supplement_source": repo_relative(supplement_path, root=root),
        "figure_captions_source": repo_relative(figure_captions_path, root=root),
        "pandoc": pandoc_version(),
        "source_hashes": {
            key: {
                "path": repo_relative(path, root=root),
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
            for key, path in source_paths.items()
        },
        "rendered_main_source": repo_relative(rendered_main_source, root=root),
        "combined_source": repo_relative(combined_source, root=root),
        "documents": exports,
    }
    write_json(out_root / "pandoc_export_manifest.json", payload)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="manuscript/manuscript_manifest.yaml")
    parser.add_argument("--out-root", default="runs/stage9-manuscript-checks/document")
    parser.add_argument("--reference-docx", default=DEFAULT_REFERENCE_DOCX.as_posix())
    parser.add_argument("--reference-docx-sha256", default=DEFAULT_REFERENCE_SHA256)
    parser.add_argument(
        "--document-author",
        default=DEFAULT_DOCUMENT_AUTHOR,
        help="author recorded in generated DOCX core properties",
    )
    parser.add_argument(
        "--main-source",
        help="override the manifest main-manuscript source for a publication version",
    )
    parser.add_argument(
        "--supplement-source",
        help="override the manifest supplement source",
    )
    parser.add_argument(
        "--figure-captions-source",
        help="override the manifest figure-caption source",
    )
    parser.add_argument(
        "--admin-source",
        action="append",
        dest="admin_sources",
        default=[],
        help="additional submission-administration Markdown source to export",
    )
    args = parser.parse_args()
    build(args)


if __name__ == "__main__":
    main()
