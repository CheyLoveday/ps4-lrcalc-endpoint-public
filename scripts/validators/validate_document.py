#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from scripts.pipeline_common import (
    PLACEHOLDER_RE,
    load_json,
    md_to_html,
    parse_section_md,
    quantities_context,
    resolve_placeholders,
    sha256_file,
    write_json,
)


THRESHOLD_PANEL_LABELS = [
    "Supporting ≥ 2.08",
    "Moderate ≥ 4.3",
    "Strong ≥ 18.7",
    "Very strong ≥ 350",
]
GRID_PANEL_LABELS = [
    "Grid A — balanced (N1=5000, N2=5000)",
    "Grid B — imbalanced (N1=1000, N2=9000)",
]
CLARE_PANEL_LABELS = [
    "Panel A — fully expected neutral-boundary table",
    "Panel B — mixed expected/observed table",
]
REPLICATE_PANEL_LABELS = [
    "Near-no-effect control",
    "High pathogenic-enrichment-side upgrade",
    "Low-n neutral-boundary harm",
]


def add_check(results: list[dict[str, Any]], name: str, passed: bool, detail: str) -> None:
    results.append({"check": name, "passed": passed, "detail": detail})


def expected_panel_labels(manifest: dict[str, Any]) -> list[str]:
    figure_class = manifest["figure_class"]
    if figure_class == "clare_check_table":
        return CLARE_PANEL_LABELS
    if figure_class == "leak_identity_lines":
        return [scenario["label"] for scenario in manifest.get("render", {}).get("scenarios", [])]
    if figure_class == "fixed_boundary_lines":
        return [panel["label"] for panel in manifest.get("render", {}).get("panels", [])]
    if figure_class in {"alt_upgrade_heatmap", "null_upgrade_heatmap"}:
        return THRESHOLD_PANEL_LABELS
    if figure_class in {"lr_geometry_heatmap", "net_distortion_heatmap"}:
        return GRID_PANEL_LABELS
    if figure_class == "replicate_scatter":
        return REPLICATE_PANEL_LABELS
    if figure_class == "leak_residual_histogram":
        return ["Residual histogram"]
    return []


def expected_legend(manifest: dict[str, Any], quantities: dict[str, Any]) -> dict[str, str]:
    context = quantities_context(quantities)
    context["render"] = manifest.get("render", {})
    legend = manifest.get("legend", {})
    return {
        "description": resolve_placeholders(legend.get("description_template", ""), context, strict=True),
        "stats": resolve_placeholders(legend.get("stats_template", ""), context, strict=True),
        "worked_example": resolve_placeholders(legend.get("worked_example_template", ""), context, strict=True),
        "abbreviations": resolve_placeholders(legend.get("abbreviations", ""), context, strict=True),
    }


def expected_section_blocks(section_manifest: dict[str, Any], quantities: dict[str, Any]) -> dict[str, str]:
    context = quantities_context(quantities)
    raw_blocks = parse_section_md(Path(section_manifest["source_file"]).read_text(encoding="utf-8"))
    block_map = {label: content for label, content in raw_blocks}
    expected: dict[str, str] = {}
    for label in ("problem", "method", "result", "discussion"):
        template = section_manifest.get(f"{label}_template")
        markdown = (
            resolve_placeholders(template, context, strict=True)
            if template is not None
            else block_map.get(label, "")
        )
        expected[label] = md_to_html(markdown) if markdown else ""
    return expected


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--html", required=True)
    parser.add_argument("--assertions", required=True)
    parser.add_argument("--quantities", required=True)
    parser.add_argument("--document-manifest", required=True)
    parser.add_argument("--visual-manifest", required=True)
    parser.add_argument("--visual-abstract", required=True)
    parser.add_argument("--sections", nargs="+", required=True)
    parser.add_argument("--section-manifests", nargs="+", required=True)
    parser.add_argument("--figure-metas", nargs="+", required=True)
    parser.add_argument("--figure-manifests", nargs="+", required=True)
    parser.add_argument("--legends", nargs="+", required=True)
    parser.add_argument("--crosswalk", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    html_path = Path(args.html)
    html_text = html_path.read_text(encoding="utf-8")
    soup = BeautifulSoup(html_text, "html.parser")
    visible_text = soup.get_text(" ", strip=True)

    assertions = [
        json.loads(line)
        for line in Path(args.assertions).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    quantities = load_json(args.quantities)
    document_manifest = load_json(args.document_manifest)
    visual_manifest = load_json(args.visual_manifest)
    visual_abstract = load_json(args.visual_abstract)
    figure_metas = {payload["figure_id"]: payload for payload in (load_json(path) for path in args.figure_metas)}
    figure_manifests = {payload["figure_id"]: payload for payload in (load_json(path) for path in args.figure_manifests)}
    legends = {payload["figure_id"]: payload for payload in (load_json(path) for path in args.legends)}
    sections = {payload["section_id"]: payload for payload in (load_json(path) for path in args.sections)}
    section_manifests = {
        payload["section_id"]: payload for payload in (load_json(path) for path in args.section_manifests)
    }
    crosswalk = load_json(args.crosswalk)

    results: list[dict[str, Any]] = []

    add_check(
        results,
        "ASSERTION_STATUS_PASS",
        all(entry.get("status") == "PASS" for entry in assertions),
        f"{len(assertions)} reporter assertions",
    )
    add_check(
        results,
        "NO_UNRESOLVED_PLACEHOLDERS",
        PLACEHOLDER_RE.search(visible_text) is None,
        "HTML contains no unresolved placeholders",
    )

    image_sources = [img.get("src", "") for img in soup.select(".figure-block img")]
    add_check(
        results,
        "NO_STALE_BASE64_REUSE",
        all(not src.startswith("data:image") for src in image_sources),
        "Figure images are linked as run artifacts",
    )

    figure_blocks = {
        block.get("data-figure-id"): block
        for block in soup.select(".figure-block")
        if block.get("data-figure-id")
    }
    add_check(
        results,
        "FIGURE_BLOCK_COUNT",
        len(figure_blocks) == len(figure_metas),
        f"{len(figure_blocks)} figure blocks vs {len(figure_metas)} renders",
    )

    document_run_root = html_path.parent.parent.resolve()

    for figure_id, manifest in sorted(figure_manifests.items(), key=lambda item: item[1]["display_number"]):
        meta = figure_metas[figure_id]
        legend = legends[figure_id]
        block = figure_blocks.get(figure_id)

        add_check(
            results,
            "PANEL_LABEL_MATCH",
            meta.get("panel_labels", []) == expected_panel_labels(manifest),
            f"{figure_id}:{meta.get('panel_labels', [])}",
        )
        add_check(
            results,
            "FIGURE_NUMBER_MATCH",
            (
                block is not None
                and block.get("data-display-number") == manifest["display_number"]
                and meta.get("display_number") == manifest["display_number"]
                and block.find("h4") is not None
                and block.find("h4").get_text(strip=True) == manifest["heading"]
                and meta.get("heading") == manifest["heading"]
            ),
            manifest["heading"],
        )

        expected = expected_legend(manifest, quantities)
        add_check(
            results,
            "LEGEND_NUMBERS_MATCH_QUANTITY_REGISTRY",
            all(legend.get(field, "") == expected[field] for field in expected),
            figure_id,
        )

        add_check(
            results,
            "LEGEND_FIELD_PRESENCE",
            all(legend.get(field, "").strip() for field in manifest["required_legend_fields"]),
            figure_id,
        )

        if block is None:
            add_check(results, "IMAGE_TITLE_MATCH", False, figure_id)
            continue

        for field_name, css_name in (
            ("description", ".fig-description"),
            ("stats", ".fig-stats"),
            ("worked_example", ".fig-worked-example"),
            ("abbreviations", ".fig-abbreviations"),
        ):
            element = block.select_one(css_name)
            add_check(
                results,
                "LEGEND_FIELD_PRESENCE",
                element is not None and legend.get(field_name, "").strip() != "",
                f"{figure_id}:{field_name}",
            )
            if element is not None:
                add_check(
                    results,
                    "LEGEND_NUMBERS_MATCH_QUANTITY_REGISTRY",
                    expected[field_name] in element.get_text(" ", strip=True),
                    f"{figure_id}:{field_name}",
                )

        img = block.find("img")
        if img is None:
            add_check(results, "IMAGE_TITLE_MATCH", False, figure_id)
            add_check(results, "FIGURE_SOURCE_RUN_MATCHES_DOCUMENT_RUN", False, figure_id)
            add_check(results, "IMAGE_HASH_MATCHES_RENDER_META", False, figure_id)
            continue

        src = img.get("src", "")
        image_path = (html_path.parent / src).resolve()
        add_check(
            results,
            "FIGURE_SOURCE_RUN_MATCHES_DOCUMENT_RUN",
            str(image_path).startswith(str(document_run_root)),
            str(image_path),
        )
        add_check(
            results,
            "IMAGE_HASH_MATCHES_RENDER_META",
            image_path.exists() and sha256_file(image_path) == meta["image_sha256"],
            str(image_path),
        )
        add_check(
            results,
            "IMAGE_TITLE_MATCH",
            img.get("alt", "") == manifest["heading"],
            figure_id,
        )

    visual_nodes = {node["id"]: node for node in visual_abstract.get("nodes", [])}
    for node in visual_manifest.get("nodes", []):
        expected_detail = resolve_placeholders(
            node.get("detail_template", ""),
            quantities_context(quantities),
            strict=True,
        )
        actual_node = visual_nodes.get(node["id"])
        add_check(
            results,
            "VISUAL_ABSTRACT_NUMBERS_MATCH_QUANTITY_REGISTRY",
            actual_node is not None and actual_node.get("detail") == expected_detail and expected_detail in html_text,
            node["id"],
        )

    section_text = soup.get_text(" ", strip=True)
    for section_id, section_manifest in section_manifests.items():
        expected_blocks = expected_section_blocks(section_manifest, quantities)
        section_payload = sections[section_id]
        actual_blocks = {block["label"]: block for block in section_payload["blocks"]}

        is_supplement = section_manifest.get("placement") == "supplement"

        for label, expected_html in expected_blocks.items():
            actual_block = actual_blocks.get(label)
            if actual_block is None:
                add_check(results, "SECTION_BLOCK_SYNC", False, f"{section_id}:{label}")
                continue
            add_check(
                results,
                "SECTION_BLOCK_SYNC",
                actual_block.get("html", "") == expected_html,
                f"{section_id}:{label}",
            )
            if expected_html:
                expected_text = BeautifulSoup(expected_html, "html.parser").get_text(" ", strip=True)
                if label == "result":
                    check_name = (
                        "SUPPLEMENT_NUMBERS_MATCH_QUANTITY_REGISTRY"
                        if is_supplement
                        else "SECTION_RESULT_NUMBERS_MATCH_QUANTITY_REGISTRY"
                    )
                elif label == "problem":
                    check_name = "PROBLEM_NUMBERS_TRACKED"
                elif label == "method":
                    check_name = "METHOD_NUMBERS_TRACKED"
                elif label == "discussion":
                    check_name = "DISCUSSION_NUMBERS_TRACKED"
                else:
                    check_name = None

                if check_name is None:
                    continue

                add_check(
                    results,
                    check_name,
                    expected_text in section_text,
                    f"{section_id}:{label}",
                )

    crosswalk_cards = {entry.get("card") for entry in crosswalk}
    theorem_refs = sorted(
        set().union(*(set(manifest.get("theorem_refs", [])) for manifest in figure_manifests.values()), set())
    )
    for theorem_ref in theorem_refs:
        add_check(
            results,
            "THEOREM_REF_CANONICAL",
            theorem_ref in crosswalk_cards,
            theorem_ref,
        )

    hard_fail_count = sum(1 for result in results if not result["passed"])
    figures_ready_count = sum(
        1
        for figure_id in figure_metas
        if not any(
            (not result["passed"]) and figure_id in str(result["detail"])
            for result in results
            if result["check"] in {"FIGURE_NUMBER_MATCH", "PANEL_LABEL_MATCH", "IMAGE_HASH_MATCHES_RENDER_META", "IMAGE_TITLE_MATCH"}
        )
    )

    write_json(
        args.out,
        {
            "run_id": quantities["run_id"]["value"],
            "hard_fail_count": hard_fail_count,
            "warn_count": 0,
            "figures_ready": f"{figures_ready_count}/{len(figure_metas)}",
            "document_ready": hard_fail_count == 0,
            "checks": results,
            "document_title": document_manifest["title"],
        },
    )


if __name__ == "__main__":
    main()
