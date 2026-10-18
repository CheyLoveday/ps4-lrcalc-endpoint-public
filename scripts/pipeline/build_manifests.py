#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.pipeline_common import (
    deep_get,
    extract_placeholder_paths,
    load_json,
    load_yaml,
    placeholder_quantity_roots,
    write_json,
)


POSITIONAL_STABLE_ID_RE = re.compile(
    r"^(?:fig|figure|section|sec|table|tbl|supp|supplement)S?\d+",
    re.IGNORECASE,
)


def missing_quantity_paths(
    template: str,
    quantities: dict,
    *,
    context_label: str,
    excluded_roots: set[str] | None = None,
) -> list[str]:
    excluded = {"render"}
    if excluded_roots is not None:
        excluded |= excluded_roots
    missing: list[str] = []
    for path in extract_placeholder_paths(template):
        root = path.split(".", 1)[0].strip()
        if root in excluded:
            continue
        try:
            deep_get(quantities, path)
        except (KeyError, IndexError, ValueError):
            missing.append(f"{context_label}:{path}")
    return missing


def string_list(value: object, *, context: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise SystemExit(f"{context} must be a list of strings")
    return list(value)


def known_result_ids(registry: dict | None) -> set[str]:
    if not registry:
        return set()
    results = registry.get("results", {})
    if not isinstance(results, dict):
        raise SystemExit("result registry must define a mapping at `results`")
    return set(results)


def require_result_ids(
    result_ids: list[str],
    *,
    known: set[str],
    context: str,
    require_present: bool,
) -> None:
    if require_present and not result_ids:
        raise SystemExit(f"{context} must declare result_ids")
    unknown = sorted(set(result_ids) - known) if known else []
    if unknown:
        raise SystemExit(f"{context} declares unknown result_ids: {', '.join(unknown)}")


def require_stable_id(stable_id: str, *, context: str, require_present: bool) -> None:
    if require_present and not stable_id:
        raise SystemExit(f"{context} must declare stable_id")
    if stable_id and POSITIONAL_STABLE_ID_RE.search(stable_id):
        raise SystemExit(f"{context} stable_id must not be order-dependent: {stable_id}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--structure-config", required=True)
    parser.add_argument("--reporting-contract", required=True)
    parser.add_argument("--result-registry", default=None)
    parser.add_argument("--quantities", required=True)
    parser.add_argument("--reporter-root", required=True)
    args = parser.parse_args()

    structure = load_yaml(args.structure_config)
    contract = load_yaml(args.reporting_contract)
    result_registry = load_yaml(args.result_registry) if args.result_registry else None
    registry_ids = known_result_ids(result_registry)
    registry_required = bool(result_registry)
    quantities = load_json(args.quantities)
    reporter_root = Path(args.reporter_root)
    inputs_root = Path(args.structure_config).resolve().parent.parent
    sections_dir = inputs_root / "manuscript" / "sections"
    section_prefix = str(structure.get("section_label_prefix", "AU"))
    figure_prefix = str(structure.get("figure_label_prefix", "AF"))
    review_groups = structure.get("review_groups", {})

    def review_group_key(section: dict) -> str:
        if section.get("review_group"):
            return str(section["review_group"])
        if section.get("placement") == "supplement":
            return "extended_checks"
        return "core_sequence"

    def review_group_label(key: str) -> str:
        group = review_groups.get(key, {})
        if isinstance(group, dict) and group.get("label"):
            return str(group["label"])
        return key.replace("_", " ").title()

    section_overrides = contract.get("sections", {})
    section_entries = []
    for index, section in enumerate(structure["sections"], start=1):
        group_key = review_group_key(section)
        display_id = str(section.get("review_id") or f"{section_prefix}{index:02d}")
        overrides = section_overrides.get(section["id"], {})
        result_ids = string_list(
            overrides.get("result_ids", section.get("result_ids", [])),
            context=f"section.{section['id']}.result_ids",
        )
        stable_id = str(overrides.get("stable_id") or section.get("stable_id") or section["id"])
        require_stable_id(
            stable_id,
            context=f"section.{section['id']}",
            require_present=registry_required,
        )
        require_result_ids(
            result_ids,
            known=registry_ids,
            context=f"section.{section['id']}",
            require_present=registry_required,
        )
        section_entries.append(
            {
                "id": section["id"],
                "title": section["title"],
                "file": section["file"],
                "placement": section.get("placement", "unassigned"),
                "review_group": group_key,
                "review_group_label": review_group_label(group_key),
                "display_id": display_id,
                "stable_id": stable_id,
                "result_ids": result_ids,
                "figures": section.get("figures", []),
            }
        )

    document_manifest = {
        "title": structure["title"],
        "authors": structure.get("authors", []),
        "subtitle": structure.get("subtitle", ""),
        "document_kind": structure.get("document_kind", "analytical_evidence_review_package"),
        "artifact_label": structure.get("artifact_label", "Analytical evidence review package"),
        "thesis": structure.get("thesis", ""),
        "primary_claim": structure.get("primary_claim", ""),
        "review_groups": review_groups,
        "result_registry": {
            "schema_id": result_registry.get("schema_id", "") if result_registry else "",
            "result_count": len(registry_ids),
            "source": str(args.result_registry or ""),
        },
        "sections": section_entries,
    }
    write_json(reporter_root / "document_manifest.json", document_manifest)

    visual_nodes = []
    visual_contract_nodes = contract.get("visual_abstract", {}).get("nodes", {})
    for node in structure.get("visual_abstract", {}).get("nodes", []):
        node_id = node["id"]
        if "detail" in node:
            raise SystemExit(
                f"visual_abstract node '{node_id}' in walkthrough_config.yaml "
                "declares an inline `detail:`. Move the text to "
                "config/reporting_contract.yaml under visual_abstract.nodes "
                f"as `{node_id}.detail_template` so numerics flow from quantities.json."
            )
        if node_id not in visual_contract_nodes:
            raise SystemExit(
                f"visual_abstract node '{node_id}' has no entry in "
                "config/reporting_contract.yaml. Add "
                f"visual_abstract.nodes.{node_id}.detail_template (and "
                "label_template if the label carries a quantity numeric)."
            )
        node_contract = visual_contract_nodes[node_id]
        result_ids = string_list(
            node_contract.get("result_ids", []),
            context=f"visual_abstract.{node_id}.result_ids",
        )
        require_result_ids(
            result_ids,
            known=registry_ids,
            context=f"visual_abstract.{node_id}",
            require_present=registry_required,
        )
        visual_nodes.append(
            {
                "id": node_id,
                "label": node["label"],
                "label_template": node_contract.get("label_template", ""),
                "type": node["type"],
                "detail_template": node_contract.get("detail_template", ""),
                "result_ids": result_ids,
            }
        )
    write_json(
        reporter_root / "visual_abstract_manifest.json",
        {
            "enabled": bool(structure.get("visual_abstract", {}).get("enabled", False)),
            "title": structure.get("visual_abstract", {}).get("title", "Argument structure"),
            "nodes": visual_nodes,
        },
    )

    contract_figures = contract.get("figures", {})
    missing_quantity_refs: list[str] = []

    for node_id, node_contract in contract.get("visual_abstract", {}).get("nodes", {}).items():
        for field in ("detail_template", "label_template"):
            missing_quantity_refs.extend(
                missing_quantity_paths(
                    node_contract.get(field, ""),
                    quantities,
                    context_label=f"visual_abstract.{node_id}.{field}",
                )
            )

    for stem, figure in contract_figures.items():
        for quantity_ref in figure.get("quantity_refs", []):
            if quantity_ref not in quantities:
                missing_quantity_refs.append(f"{stem}:{quantity_ref}")
        for field in (
            "description_template",
            "stats_template",
            "worked_example_template",
            "abbreviations",
        ):
            missing_quantity_refs.extend(
                missing_quantity_paths(
                    figure.get("legend", {}).get(field, ""),
                    quantities,
                    context_label=f"{stem}.legend.{field}",
                )
            )

    for section_id, overrides in section_overrides.items():
        for field in ("problem_template", "method_template", "result_template", "discussion_template"):
            missing_quantity_refs.extend(
                missing_quantity_paths(
                    overrides.get(field, ""),
                    quantities,
                    context_label=f"section.{section_id}.{field}",
                )
            )

    if missing_quantity_refs:
        missing_quantity_refs.sort()
        raise SystemExit("missing quantity refs in reporting contract: " + ", ".join(missing_quantity_refs))

    for index, (stem, figure) in enumerate(contract_figures.items(), start=1):
        review_id = str(figure.get("review_id") or f"{figure_prefix}{index:02d}")
        stable_id = str(figure.get("stable_id", ""))
        result_ids = string_list(figure.get("result_ids", []), context=f"{stem}.result_ids")
        require_stable_id(stable_id, context=f"figure.{stem}", require_present=registry_required)
        require_result_ids(
            result_ids,
            known=registry_ids,
            context=f"figure.{stem}",
            require_present=registry_required,
        )
        manifest = {
            "stem": stem,
            "stable_id": stable_id,
            "result_ids": result_ids,
            "figure_id": figure["figure_id"],
            "display_number": str(figure["display_number"]),
            "review_id": review_id,
            "title_text": figure["title_text"],
            "figure_class": figure["figure_class"],
            "source_analysis_ids": figure.get("source_analysis_ids", []),
            "required_legend_fields": figure.get("required_legend_fields", []),
            "quantity_refs": figure.get("quantity_refs", []),
            "theorem_refs": figure.get("theorem_refs", []),
            "cohort_refs": figure.get("cohort_refs", []),
            "render": figure.get("render", {}),
            "legend": figure.get("legend", {}),
            "heading": f"{review_id}. {figure['title_text']}",
        }
        write_json(reporter_root / "manifests" / f"{stem}.json", manifest)

    for section in section_entries:
        section_id = section["id"]
        overrides = section_overrides.get(section_id, {})
        quantity_refs = sorted(
            set().union(
                *(
                    set(placeholder_quantity_roots(overrides.get(f"{label}_template") or ""))
                    for label in ("problem", "method", "result", "discussion")
                )
            )
        )
        write_json(
            reporter_root / "section_manifests" / f"{section_id}.json",
            {
                "section_id": section_id,
                "stable_id": section.get("stable_id", section_id),
                "heading": section["title"],
                "placement": section.get("placement", "unassigned"),
                "review_group": section["review_group"],
                "review_group_label": section["review_group_label"],
                "display_id": section["display_id"],
                "result_ids": section.get("result_ids", []),
                "source_file": str(sections_dir / section["file"]),
                "figures": section.get("figures", []),
                "quantity_refs": quantity_refs,
                "result_template": overrides.get("result_template"),
                "discussion_template": overrides.get("discussion_template"),
                "problem_template": overrides.get("problem_template"),
                "method_template": overrides.get("method_template"),
            },
        )


if __name__ == "__main__":
    main()
