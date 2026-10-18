#!/usr/bin/env python3
# ruff: noqa: E402
"""Compare two Stage 8 scoring run directories."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline_common import write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--left", type=Path, required=True)
    parser.add_argument("--right", type=Path, required=True)
    parser.add_argument("--left-label", default="left")
    parser.add_argument("--right-label", default="right")
    parser.add_argument("--output-csv", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    return parser.parse_args()


def read_s0_total(run_dir: Path, granularity: str) -> dict[str, Any]:
    path = run_dir / "summary" / "s0_headline.json"
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload["by_granularity"][granularity]["__total__"]


def table_profile(run_dir: Path, filename: str) -> dict[str, Any]:
    path = run_dir / filename
    if not path.exists():
        return {"exists": False}
    frame = pd.read_csv(path, low_memory=False)
    class_col = "variant_class" if "variant_class" in frame.columns else "scored_variant_class"
    profile: dict[str, Any] = {
        "exists": True,
        "rows": len(frame),
        "columns": len(frame.columns),
    }
    if "ancestry" in frame.columns:
        profile["n_ancestries"] = int(frame["ancestry"].nunique())
        profile["ancestries"] = sorted(frame["ancestry"].dropna().astype(str).unique().tolist())
    if class_col in frame.columns:
        profile["n_classes"] = int(frame[class_col].nunique())
        profile["classes"] = sorted(frame[class_col].dropna().astype(str).unique().tolist())
    if "phenotype_id" in frame.columns:
        profile["n_phenotype_ids"] = int(frame["phenotype_id"].nunique())
    if "phenotype_icd_code" in frame.columns:
        profile["n_clinical_codes"] = int(frame["phenotype_icd_code"].nunique())
    return profile


def scalar_metrics(run_dir: Path) -> dict[str, float | int]:
    metrics: dict[str, float | int] = {}
    for granularity, prefix in (
        ("variant_level", "variant_s0"),
        ("class_burden", "burden_s0"),
    ):
        total = read_s0_total(run_dir, granularity)
        for key in [
            "n_admissible",
            "n_disagree",
            "fraction_disagree",
            "row_count_before_primary_dedup",
        ]:
            if key in total:
                metrics[f"{prefix}_{key}"] = total[key]
    for filename, prefix in (
        ("scored_variant_wide.csv", "variant_table"),
        ("scored_burden_wide.csv", "burden_table"),
    ):
        profile = table_profile(run_dir, filename)
        for key in [
            "rows",
            "columns",
            "n_ancestries",
            "n_classes",
            "n_phenotype_ids",
            "n_clinical_codes",
        ]:
            if key in profile:
                metrics[f"{prefix}_{key}"] = profile[key]
    return metrics


def comparable_rows(
    left: dict[str, float | int],
    right: dict[str, float | int],
    left_label: str,
    right_label: str,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for metric in sorted(set(left) | set(right)):
        left_value = left.get(metric)
        right_value = right.get(metric)
        delta = (
            float(right_value) - float(left_value)
            if isinstance(left_value, int | float) and isinstance(right_value, int | float)
            else None
        )
        rows.append({
            "metric": metric,
            left_label: left_value,
            right_label: right_value,
            "delta_right_minus_left": delta,
        })
    return pd.DataFrame(rows)


def main() -> None:
    args = parse_args()
    left = scalar_metrics(args.left)
    right = scalar_metrics(args.right)
    frame = comparable_rows(left, right, args.left_label, args.right_label)
    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(args.output_csv, index=False)
    write_json(
        args.output_json,
        {
            "left": str(args.left),
            "right": str(args.right),
            "left_label": args.left_label,
            "right_label": args.right_label,
            "comparison_csv": str(args.output_csv),
            "metrics": frame.to_dict(orient="records"),
            "profiles": {
                args.left_label: {
                    "variant": table_profile(args.left, "scored_variant_wide.csv"),
                    "burden": table_profile(args.left, "scored_burden_wide.csv"),
                },
                args.right_label: {
                    "variant": table_profile(args.right, "scored_variant_wide.csv"),
                    "burden": table_profile(args.right, "scored_burden_wide.csv"),
                },
            },
        },
    )


if __name__ == "__main__":
    main()
