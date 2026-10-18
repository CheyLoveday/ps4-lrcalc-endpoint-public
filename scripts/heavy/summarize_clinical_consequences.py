#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

from scripts.pipeline_common import sha256_file


DEFAULT_GEOMETRY = "runs/contract-check/analysis/clinical/geometry_computed.csv"
DEFAULT_GEOMETRY_MANIFEST = "runs/contract-check/analysis/clinical/geometry_manifest.json"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def bool_series(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series
    return series.astype(str).str.lower().isin({"true", "1", "yes"})


def rate(numerator: int, denominator: int) -> float:
    return float(numerator / denominator) if denominator else 0.0


def summarize(geometry: pd.DataFrame) -> dict[str, Any]:
    scoreable = bool_series(geometry["comparison_scoreable"])
    shifted = bool_series(geometry["M_tier_shift"])
    scoreable_geometry = geometry[scoreable].copy()
    shifted_geometry = geometry[shifted & scoreable].copy()

    by_label: dict[str, Any] = {}
    for label, group in scoreable_geometry.groupby("x_probe_label", sort=True):
        group_shifted = bool_series(group["M_tier_shift"])
        denominator = int(len(group))
        numerator = int(group_shifted.sum())
        by_label[str(label)] = {
            "comparison_scoreable_rows": denominator,
            "tier_shift_count": numerator,
            "tier_shift_rate": rate(numerator, denominator),
            "tier_upgrade_count": int((group["tier_shift_signed"].astype(float) > 0).sum()),
            "tier_downgrade_count": int((group["tier_shift_signed"].astype(float) < 0).sum()),
            "unique_row_ids_with_shift": int(group.loc[group_shifted, "row_id"].nunique()),
        }

    by_gene: dict[str, Any] = {}
    for gene, group in scoreable_geometry.groupby("gene", sort=True):
        group_shifted = bool_series(group["M_tier_shift"])
        denominator = int(len(group))
        numerator = int(group_shifted.sum())
        by_gene[str(gene)] = {
            "comparison_scoreable_rows": denominator,
            "tier_shift_count": numerator,
            "tier_shift_rate": rate(numerator, denominator),
            "unique_row_ids_with_shift": int(group.loc[group_shifted, "row_id"].nunique()),
        }

    unique_shifted_rows = shifted_geometry["row_id"].nunique()
    unique_scoreable_rows = scoreable_geometry["row_id"].nunique()
    return {
        "schema_id": "clinical_consequence_summary_v1",
        "source_consumes_comparison_scoreable": True,
        "rows": int(len(geometry)),
        "comparison_scoreable_rows": int(scoreable.sum()),
        "unique_scoreable_row_ids": int(unique_scoreable_rows),
        "tier_shift_count": int((shifted & scoreable).sum()),
        "tier_shift_rate_probe_rows": rate(int((shifted & scoreable).sum()), int(scoreable.sum())),
        "unique_row_ids_with_any_shift": int(unique_shifted_rows),
        "unique_row_id_any_shift_rate": rate(int(unique_shifted_rows), int(unique_scoreable_rows)),
        "x_probe_label_counts": {str(key): int(value) for key, value in geometry["x_probe_label"].value_counts().sort_index().items()},
        "tier_shift_by_x_probe_label": by_label,
        "tier_shift_by_gene": by_gene,
        "invariants": {
            "sum_x_probe_label_tier_shift_count": int(sum(item["tier_shift_count"] for item in by_label.values())),
            "expected_stage5_probe_row_tier_shift_count": 120,
            "stage5_probe_row_tier_shift_count_matches": int(sum(item["tier_shift_count"] for item in by_label.values())) == 120,
            "rates_are_probe_row_stratified_unless_unique_row_metric_is_named": True,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize observed Stage 6 clinical/AZ tier consequences.")
    parser.add_argument("--geometry-csv", default=DEFAULT_GEOMETRY)
    parser.add_argument("--geometry-manifest", default=DEFAULT_GEOMETRY_MANIFEST)
    parser.add_argument("--out-json", required=True)
    args = parser.parse_args()

    geometry_path = Path(args.geometry_csv)
    geometry = pd.read_csv(geometry_path)
    payload = summarize(geometry)
    payload["sources"] = {
        "geometry_csv": {
            "path": geometry_path.as_posix(),
            "sha256": sha256_file(geometry_path),
            "bytes": geometry_path.stat().st_size,
        },
        "geometry_manifest": load_json(Path(args.geometry_manifest)),
    }
    out = Path(args.out_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "tier_shift_count": payload["tier_shift_count"],
                "unique_row_ids_with_any_shift": payload["unique_row_ids_with_any_shift"],
                "stage5_invariant": payload["invariants"]["stage5_probe_row_tier_shift_count_matches"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
