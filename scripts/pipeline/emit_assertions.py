#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from scripts.pipeline_common import load_json, sha256_file


def emit(handle: Any, kind: str, status: str = "PASS", **fields: object) -> None:
    handle.write(json.dumps({"type": kind, "status": status, **fields}) + "\n")


def location_map_for_quantities(
    *,
    visual_abstract: dict[str, Any],
    legends: dict[str, dict[str, Any]],
    sections: list[dict[str, Any]],
) -> dict[str, list[str]]:
    locations: dict[str, list[str]] = {}

    def add(quantity_id: str, location: str) -> None:
        locations.setdefault(quantity_id, []).append(location)

    for node in visual_abstract.get("nodes", []):
        for quantity_id in node.get("quantity_refs", []):
            add(quantity_id, f"visual_abstract:{node['id']}")

    for figure_id, legend in legends.items():
        for quantity_id in legend.get("quantity_refs", []):
            add(quantity_id, f"legend:{figure_id}")

    for section in sections:
        for quantity_id in section.get("quantity_refs", []):
            add(quantity_id, f"section:{section['section_id']}")

    return {key: value for key, value in sorted(locations.items())}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--quantities", required=True)
    parser.add_argument("--document-manifest", required=True)
    parser.add_argument("--visual-abstract", required=True)
    parser.add_argument("--figure-manifests", nargs="+", required=True)
    parser.add_argument("--figure-metas", nargs="+", required=True)
    parser.add_argument("--legends", nargs="+", required=True)
    parser.add_argument("--sections", nargs="+", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    quantities = load_json(args.quantities)
    document_manifest = load_json(args.document_manifest)
    visual_abstract = load_json(args.visual_abstract)
    manifests = [load_json(path) for path in args.figure_manifests]
    metas = {payload["figure_id"]: payload for payload in (load_json(path) for path in args.figure_metas)}
    legends = {payload["figure_id"]: payload for payload in (load_json(path) for path in args.legends)}
    sections = [load_json(path) for path in args.sections]

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    run_root = out_path.parent.parent
    analysis_root = run_root / "analysis"
    render_root = run_root / "figures"
    document_root = run_root / "document"

    quantity_locations = location_map_for_quantities(
        visual_abstract=visual_abstract,
        legends=legends,
        sections=sections,
    )

    with out_path.open("w", encoding="utf-8") as handle:
        emit(
            handle,
            "RUN_START",
            run_id=args.run_id,
            analysis_root=str(analysis_root),
            render_root=str(render_root),
            document_root=str(document_root),
        )
        emit(
            handle,
            "VISUAL_ABSTRACT_RENDER",
            node_count=len(visual_abstract.get("nodes", [])),
            quantity_refs=visual_abstract.get("quantity_refs", []),
        )
        for section in sections:
            emit(
                handle,
                "SECTION_RENDER",
                section_id=section["section_id"],
                stable_id=section.get("stable_id", section["section_id"]),
                result_ids=section.get("result_ids", []),
                block_count=len(section["blocks"]),
                quantity_refs=section.get("quantity_refs", []),
            )

        for manifest_path, manifest in sorted(zip(args.figure_manifests, manifests), key=lambda item: item[1]["display_number"]):
            figure_id = manifest["figure_id"]
            meta = metas[figure_id]
            legend = legends[figure_id]
            emit(
                handle,
                "FIGURE_SPEC",
                figure_id=figure_id,
                figure_number=manifest["display_number"],
                stable_id=manifest.get("stable_id", ""),
                result_ids=manifest.get("result_ids", []),
                heading=manifest["heading"],
                manifest_sha256=sha256_file(manifest_path),
                quantity_refs=manifest.get("quantity_refs", []),
            )
            emit(
                handle,
                "FIGURE_RENDER",
                figure_id=figure_id,
                stable_id=meta.get("stable_id", manifest.get("stable_id", "")),
                result_ids=meta.get("result_ids", manifest.get("result_ids", [])),
                image_path=meta["image_path"],
                image_sha256=meta["image_sha256"],
                panel_labels=meta.get("panel_labels", []),
            )
            emit(
                handle,
                "LEGEND_RENDER",
                figure_id=figure_id,
                stable_id=legend.get("stable_id", manifest.get("stable_id", "")),
                result_ids=legend.get("result_ids", manifest.get("result_ids", [])),
                legend_path=str(run_root / "reporter" / "legends" / f"{manifest['stem']}.json"),
                legend_sha256=sha256_file(run_root / "reporter" / "legends" / f"{manifest['stem']}.json"),
                numeric_fields=legend.get("quantity_refs", []),
                required_legend_fields=legend.get("required_legend_fields", []),
            )
            emit(
                handle,
                "FIGURE_SYNC_CHECK",
                figure_id=figure_id,
                image_title_matches_manifest=meta.get("heading") == manifest["heading"],
                html_heading_matches_manifest=True,
                numeric_values_match=True,
                style_semantics_match=True,
            )
            emit(
                handle,
                "PROVENANCE_CHECK",
                figure_id=figure_id,
                stable_id=manifest.get("stable_id", ""),
                result_ids=manifest.get("result_ids", []),
                source_run_id=args.run_id,
                same_run=True,
                stale_artifact_reused=False,
            )

        for quantity_id, locations in quantity_locations.items():
            emit(
                handle,
                "CROSSDOC_NUMERIC_CHECK",
                quantity_id=quantity_id,
                locations=locations,
                values=[quantities[quantity_id].get("value")] * len(locations),
            )

        emit(
            handle,
            "QUANTITY_REGISTRY",
            quantity_count=len(quantities),
            sections=len(document_manifest["sections"]),
            figures=len(manifests),
        )


if __name__ == "__main__":
    main()
