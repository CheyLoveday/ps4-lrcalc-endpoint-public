#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

from scripts.pipeline_common import sha256_file


DEFAULT_GEOMETRY = "runs/contract-check/analysis/clinical/geometry_computed.csv"
DEFAULT_ROW_UNIVERSE = "artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv"
DEFAULT_ANCHORS = "artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv"


def build_projection(geometry: pd.DataFrame, row_universe: pd.DataFrame, anchors: pd.DataFrame) -> pd.DataFrame:
    row_cols = [
        "row_id",
        "a",
        "b",
        "c",
        "d",
        "N1",
        "N2",
        "OR_hat",
        "carrier_count_total",
        "dyad_phenotype",
        "phenotype_id",
        "row_source_type",
    ]
    anchor_cols = ["anchor_key", "x_g", "x_g_CI_lo", "x_g_CI_hi", "provenance_source"]
    projected = geometry.merge(row_universe[row_cols], on="row_id", how="left", validate="many_to_one")
    projected = projected.merge(anchors[anchor_cols], on="anchor_key", how="left", validate="many_to_one")
    projected["n"] = projected["carrier_count_total"]
    projected["atlas_x"] = projected["x_probe"]
    projected["truth_policy"] = "agnostic"
    projected["projection_unit"] = "row_id_x_probe_label"
    projected["anchor_role"] = "target_threshold_and_provenance_only"
    return projected


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build row-level disease-gene projection coordinates without assigning silent truth probabilities."
    )
    parser.add_argument("--geometry-csv", default=DEFAULT_GEOMETRY)
    parser.add_argument("--row-universe-csv", default=DEFAULT_ROW_UNIVERSE)
    parser.add_argument("--anchors-csv", default=DEFAULT_ANCHORS)
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--manifest-out", required=True)
    args = parser.parse_args()

    geometry_path = Path(args.geometry_csv)
    row_path = Path(args.row_universe_csv)
    anchor_path = Path(args.anchors_csv)
    geometry = pd.read_csv(geometry_path)
    row_universe = pd.read_csv(row_path)
    anchors = pd.read_csv(anchor_path)
    projected = build_projection(geometry, row_universe, anchors)
    missing = int(projected[["a", "b", "N1", "N2", "n"]].isna().any(axis=1).sum())
    if missing:
        raise SystemExit(f"projection has {missing} rows missing row-level coordinates")

    out_csv = Path(args.out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    projected.to_csv(out_csv, index=False)
    manifest: dict[str, Any] = {
        "schema_id": "failure_space_row_projection_v1",
        "truth_policy": "agnostic",
        "projection_unit": "row_id_x_probe_label",
        "anchor_role": "target_threshold_and_provenance_only",
        "rows": int(len(projected)),
        "unique_row_ids": int(projected["row_id"].nunique()),
        "distinct_genes": sorted(str(value) for value in projected["gene"].dropna().unique()),
        "sources": {
            "geometry_csv": {"path": geometry_path.as_posix(), "sha256": sha256_file(geometry_path)},
            "row_universe_csv": {"path": row_path.as_posix(), "sha256": sha256_file(row_path)},
            "anchors_csv": {"path": anchor_path.as_posix(), "sha256": sha256_file(anchor_path)},
        },
    }
    Path(args.manifest_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.manifest_out).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"rows": manifest["rows"], "truth_policy": manifest["truth_policy"]}, indent=2))


if __name__ == "__main__":
    main()
