#!/usr/bin/env python3
from __future__ import annotations

import argparse

from scripts.pipeline_common import (
    load_json,
    placeholder_quantity_roots,
    quantities_context,
    resolve_placeholders,
    write_json,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--quantities", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    manifest = load_json(args.manifest)
    quantities = load_json(args.quantities)
    context = quantities_context(quantities)
    context["render"] = manifest.get("render", {})

    legend = manifest.get("legend", {})
    description_template = legend.get("description_template", "")
    stats_template = legend.get("stats_template", "")
    worked_example_template = legend.get("worked_example_template", "")
    abbreviations_template = legend.get("abbreviations", "")
    field_quantity_refs = {
        "description": placeholder_quantity_roots(description_template),
        "stats": placeholder_quantity_roots(stats_template),
        "worked_example": placeholder_quantity_roots(worked_example_template),
        "abbreviations": placeholder_quantity_roots(abbreviations_template),
    }
    payload = {
        "figure_id": manifest["figure_id"],
        "display_number": manifest["display_number"],
        "stable_id": manifest.get("stable_id", ""),
        "result_ids": manifest.get("result_ids", []),
        "heading": manifest["heading"],
        "title_text": manifest["title_text"],
        "description": resolve_placeholders(description_template, context, strict=True),
        "stats": resolve_placeholders(stats_template, context, strict=True),
        "worked_example": resolve_placeholders(worked_example_template, context, strict=True),
        "abbreviations": resolve_placeholders(abbreviations_template, context, strict=True),
        "field_quantity_refs": field_quantity_refs,
        "quantity_refs": sorted(
            set(manifest.get("quantity_refs", []))
            | set().union(*(set(refs) for refs in field_quantity_refs.values()), set())
        ),
        "required_legend_fields": manifest.get("required_legend_fields", []),
    }
    write_json(args.out, payload)


if __name__ == "__main__":
    main()
