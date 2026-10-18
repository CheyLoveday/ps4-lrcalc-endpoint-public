#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import re

from scripts.pipeline_common import write_text

TABLE_SOURCES = {
    "main_table_2": "target_rule_sensitivity.md",
    "main_table_3": "endpoint_component_decomposition.md",
    "supplementary_table_1": "exact_target_top_cells.md",
    "supplementary_table_2": "exact_neutral_top_cells.md",
    "supplementary_table_3": "exact_ranked_cells.md",
    "supplementary_table_4": "target_rule_sensitivity.md",
    "supplementary_table_5": "full_endpoint_component_decomposition.md",
    "supplementary_table_6": "numerical_stability_validation.md",
    "supplementary_table_9": "clinical_endpoint_grid.md",
}


def replace_generated_block(text: str, block_id: str, replacement: str) -> str:
    begin = f"<!-- BEGIN GENERATED {block_id} -->"
    end = f"<!-- END GENERATED {block_id} -->"
    pattern = re.compile(
        rf"{re.escape(begin)}\n.*?\n{re.escape(end)}",
        flags=re.DOTALL,
    )
    updated, count = pattern.subn(
        f"{begin}\n{replacement.strip()}\n{end}",
        text,
    )
    if count != 1:
        raise ValueError(f"expected exactly one generated block for {block_id}; found {count}")
    return updated


def sync_file(
    path: Path,
    *,
    block_ids: tuple[str, ...],
    table_root: Path,
) -> None:
    text = path.read_text(encoding="utf-8")
    for block_id in block_ids:
        source = table_root / TABLE_SOURCES[block_id]
        replacement = source.read_text(encoding="utf-8")
        text = replace_generated_block(text, block_id, replacement)
    write_text(path, text)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--main", default="manuscript/main_manuscript.md")
    parser.add_argument(
        "--supplement",
        default="manuscript/supplementary/supplementary_material.md",
    )
    parser.add_argument(
        "--table-root",
        default="runs/stage9-manuscript-checks/tables",
    )
    args = parser.parse_args()

    table_root = Path(args.table_root)
    sync_file(
        Path(args.main),
        block_ids=("main_table_2", "main_table_3"),
        table_root=table_root,
    )
    sync_file(
        Path(args.supplement),
        block_ids=(
            "supplementary_table_1",
            "supplementary_table_2",
            "supplementary_table_3",
            "supplementary_table_4",
            "supplementary_table_5",
            "supplementary_table_6",
            "supplementary_table_9",
        ),
        table_root=table_root,
    )


if __name__ == "__main__":
    main()
