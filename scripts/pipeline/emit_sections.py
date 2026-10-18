#!/usr/bin/env python3
from __future__ import annotations

import argparse

from scripts.pipeline_common import (
    BLOCK_LABELS,
    load_json,
    md_to_html,
    parse_section_md,
    placeholder_quantity_roots,
    quantities_context,
    resolve_placeholders,
    write_json,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--section-manifest", required=True)
    parser.add_argument("--quantities", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    section_manifest = load_json(args.section_manifest)
    quantities = load_json(args.quantities)
    context = quantities_context(quantities)

    raw_blocks = parse_section_md(
        open(section_manifest["source_file"], encoding="utf-8").read()
    )
    block_map = {label: content for label, content in raw_blocks}

    emitted_blocks = []
    for label in ("problem", "method", "result", "discussion"):
        template = section_manifest.get(f"{label}_template")
        markdown = (
            resolve_placeholders(template, context, strict=True)
            if template is not None
            else block_map.get(label, "")
        )
        quantity_refs = placeholder_quantity_roots(template or "") if template is not None else []
        emitted_blocks.append(
            {
                "label": label,
                "markdown": markdown,
                "html": md_to_html(markdown) if markdown else "",
                "present": bool(markdown.strip()),
                "is_override": template is not None,
                "quantity_refs": quantity_refs,
            }
        )

    passthrough = [
        {
            "label": label,
            "markdown": content,
            "html": md_to_html(content),
            "present": bool(content.strip()),
            "is_override": False,
            "quantity_refs": [],
        }
        for label, content in raw_blocks
        if label not in BLOCK_LABELS
    ]

    write_json(
        args.out,
        {
            "section_id": section_manifest["section_id"],
            "stable_id": section_manifest.get("stable_id", section_manifest["section_id"]),
            "heading": section_manifest["heading"],
            "placement": section_manifest["placement"],
            "review_group": section_manifest.get("review_group", "core_sequence"),
            "review_group_label": section_manifest.get("review_group_label", "Core analytical sequence"),
            "display_id": section_manifest.get("display_id", section_manifest["section_id"]),
            "result_ids": section_manifest.get("result_ids", []),
            "figures": section_manifest.get("figures", []),
            "quantity_refs": sorted(
                set(section_manifest.get("quantity_refs", []))
                | set().union(*(set(block["quantity_refs"]) for block in emitted_blocks), set())
            ),
            "blocks": emitted_blocks + passthrough,
        },
    )


if __name__ == "__main__":
    main()
