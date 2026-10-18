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
    parser.add_argument("--visual-manifest", required=True)
    parser.add_argument("--quantities", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    manifest = load_json(args.visual_manifest)
    quantities = load_json(args.quantities)
    context = quantities_context(quantities)

    nodes = []
    for node in manifest.get("nodes", []):
        detail_template = node.get("detail_template", "")
        label_template = node.get("label_template", "")
        label = resolve_placeholders(label_template, context, strict=True) if label_template else node["label"]
        refs = set(placeholder_quantity_roots(detail_template))
        refs.update(placeholder_quantity_roots(label_template))
        nodes.append(
            {
                "id": node["id"],
                "label": label,
                "type": node["type"],
                "detail": resolve_placeholders(detail_template, context, strict=True),
                "quantity_refs": sorted(refs),
                "result_ids": node.get("result_ids", []),
            }
        )

    write_json(
        args.out,
        {
            "enabled": manifest.get("enabled", False),
            "title": manifest.get("title", "Argument structure"),
            "quantity_refs": sorted(set().union(*(set(node["quantity_refs"]) for node in nodes), set())),
            "nodes": nodes,
        },
    )


if __name__ == "__main__":
    main()
