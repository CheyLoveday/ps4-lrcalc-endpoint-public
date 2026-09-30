#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from scripts.pipeline_common import sha256_file, write_json


def copy_file(src: Path, dst: Path) -> dict[str, str]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return {
        "source": str(src),
        "dest": str(dst),
        "sha256": sha256_file(dst),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--source-sweep-dir", required=True)
    parser.add_argument("--structure-config", required=True)
    parser.add_argument("--reporting-contract", required=True)
    parser.add_argument("--result-registry", required=True)
    parser.add_argument("--section-dir", required=True)
    parser.add_argument("--module-map", required=True)
    parser.add_argument("--cards-dir", required=True)
    parser.add_argument("--out-root", required=True)
    parser.add_argument("--manifest-out", required=True)
    args = parser.parse_args()

    out_root = Path(args.out_root)
    inputs_root = out_root / "inputs"
    sweep_dir = Path(args.source_sweep_dir)
    section_dir = Path(args.section_dir)
    cards_dir = Path(args.cards_dir)
    sweep_csv = sweep_dir / "sweep_grid.csv"
    sweep_manifest = sweep_dir / "sweep_manifest.json"

    copied: list[dict[str, str]] = []

    copied.append(
        copy_file(
            Path(args.structure_config),
            inputs_root / "config" / "walkthrough_config.yaml",
        )
    )
    copied.append(
        copy_file(
            Path(args.reporting_contract),
            inputs_root / "config" / "reporting_contract.yaml",
        )
    )
    copied.append(
        copy_file(
            Path(args.result_registry),
            inputs_root / "config" / "result_registry.yaml",
        )
    )
    copied.append(
        copy_file(
            sweep_csv,
            inputs_root / "sweep" / "sweep_grid.csv",
        )
    )
    copied.append(
        copy_file(
            sweep_manifest,
            inputs_root / "sweep" / "sweep_manifest.json",
        )
    )
    copied.append(
        copy_file(
            sweep_dir / "run_sweep.py",
            inputs_root / "analysis_source" / "run_sweep.py",
        )
    )
    copied.append(
        copy_file(
            Path(args.module_map),
            inputs_root / "formal_source" / "lean_module_map.md",
        )
    )

    for section_path in sorted(section_dir.glob("*.md")):
        copied.append(
            copy_file(
                section_path,
                inputs_root / "manuscript" / "sections" / section_path.name,
            )
        )

    for card_path in sorted(cards_dir.glob("*.md")):
        copied.append(
            copy_file(
                card_path,
                inputs_root / "formal_source" / "theorem_cards" / card_path.name,
            )
        )

    write_json(
        args.manifest_out,
        {
            "run_id": args.run_id,
            "inputs_root": str(inputs_root),
            "copied_files": copied,
        },
    )


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
