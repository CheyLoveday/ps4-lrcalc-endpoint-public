#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

from scripts.pipeline_common import sha256_file


DEFAULT_GEOMETRY = "runs/contract-check/analysis/clinical/geometry_computed.csv"
DEFAULT_GEOMETRY_MANIFEST = "runs/contract-check/analysis/clinical/geometry_manifest.json"
DEFAULT_DECISIONS = "runs/contract-check/inputs/clinical/admissibility_decisions.csv"
DEFAULT_DECISIONS_MANIFEST = "runs/contract-check/inputs/clinical/admissibility_manifest.json"
DEFAULT_ROW_UNIVERSE = "artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv"
DEFAULT_ROW_UNIVERSE_MANIFEST = "artifacts/source/clinical_analysis_v1/az_row_universe_frozen.manifest.json"
DEFAULT_ANCHORS = "artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv"
DEFAULT_ANCHORS_MANIFEST = "artifacts/source/clinical_analysis_v1/anchor_table_frozen.manifest.json"
DEFAULT_VARIANT_LEVEL = (
    "artifacts/source/clinical_analysis_v1/azphewas/"
    "clinical_analysis_v1_analysis_subset_probe/variant_level.csv"
)
DIRECT_ATLAS_COLUMNS = {"N1", "N2", "n", "a", "b"}
ROW_UNIVERSE_COLUMNS = {
    "row_id",
    "gene",
    "a",
    "b",
    "c",
    "d",
    "N1",
    "N2",
    "OR_hat",
    "carrier_count_total",
}
GEOMETRY_COLUMNS = {
    "row_id",
    "x_probe_label",
    "x_probe",
    "gene",
    "M_tier_shift",
    "tier_shift_signed",
    "comparison_scoreable",
}
ANCHOR_COLUMNS = {"anchor_key", "gene", "x_g", "x_g_CI_lo", "x_g_CI_hi", "provenance_source"}
VARIANT_COLUMNS = {
    "variant_id",
    "variant_name",
    "gene",
    "phenotype_id",
    "no_cases",
    "no_controls",
    "odds_ratio",
    "ab_or_bb_cases",
    "ab_or_bb_controls",
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def source_hash(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"path": path.as_posix(), "missing": True}
    return {"path": path.as_posix(), "sha256": sha256_file(path), "bytes": path.stat().st_size}


def note_selection_hash(*manifests: dict[str, Any]) -> str | None:
    for manifest in manifests:
        for note in manifest.get("notes", []):
            if isinstance(note, str) and note.startswith("selection_config_sha256="):
                return note.split("=", 1)[1]
    return None


def require_columns(df: pd.DataFrame, required: set[str]) -> list[str]:
    return sorted(required - set(df.columns))


def row_universe_arithmetic(row_universe: pd.DataFrame) -> dict[str, Any]:
    a = row_universe["a"].astype(float)
    b = row_universe["b"].astype(float)
    c = row_universe["c"].astype(float)
    d = row_universe["d"].astype(float)
    n1 = row_universe["N1"].astype(float)
    n2 = row_universe["N2"].astype(float)
    n = row_universe["carrier_count_total"].astype(float)
    failures = (
        ((a + c - n1).abs() > 1e-9)
        | ((b + d - n2).abs() > 1e-9)
        | ((a + b - n).abs() > 1e-9)
    )
    return {
        "checked_rows": int(len(row_universe)),
        "failure_count": int(failures.sum()),
        "n_column_policy": "use carrier_count_total as n = a + b",
    }


def x_probe_counts(geometry: pd.DataFrame) -> dict[str, int]:
    return {str(key): int(value) for key, value in Counter(geometry["x_probe_label"].astype(str)).items()}


def tier_shift_counts(geometry: pd.DataFrame) -> dict[str, Any]:
    by_label = geometry.groupby("x_probe_label")["M_tier_shift"].sum().to_dict()
    by_gene = geometry.groupby("gene")["M_tier_shift"].sum().to_dict()
    return {
        "total": int(geometry["M_tier_shift"].sum()),
        "by_x_probe_label": {str(key): int(value) for key, value in by_label.items()},
        "by_gene": {str(key): int(value) for key, value in by_gene.items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Preflight Stage 6 disease-gene overlay inputs.")
    parser.add_argument("--geometry-csv", default=DEFAULT_GEOMETRY)
    parser.add_argument("--geometry-manifest", default=DEFAULT_GEOMETRY_MANIFEST)
    parser.add_argument("--decisions-csv", default=DEFAULT_DECISIONS)
    parser.add_argument("--decisions-manifest", default=DEFAULT_DECISIONS_MANIFEST)
    parser.add_argument("--row-universe-csv", default=DEFAULT_ROW_UNIVERSE)
    parser.add_argument("--row-universe-manifest", default=DEFAULT_ROW_UNIVERSE_MANIFEST)
    parser.add_argument("--anchors-csv", default=DEFAULT_ANCHORS)
    parser.add_argument("--anchors-manifest", default=DEFAULT_ANCHORS_MANIFEST)
    parser.add_argument("--variant-level-csv", default=DEFAULT_VARIANT_LEVEL)
    parser.add_argument("--out-json", required=True)
    args = parser.parse_args()

    geometry_path = Path(args.geometry_csv)
    decisions_path = Path(args.decisions_csv)
    row_universe_path = Path(args.row_universe_csv)
    anchors_path = Path(args.anchors_csv)
    variant_path = Path(args.variant_level_csv)
    geometry = pd.read_csv(geometry_path)
    decisions = pd.read_csv(decisions_path)
    row_universe = pd.read_csv(row_universe_path)
    anchors = pd.read_csv(anchors_path)
    variant_header = pd.read_csv(variant_path, nrows=0) if variant_path.exists() else pd.DataFrame()
    geometry_manifest = load_json(Path(args.geometry_manifest))
    decisions_manifest = load_json(Path(args.decisions_manifest))
    row_universe_manifest = load_json(Path(args.row_universe_manifest))
    anchors_manifest = load_json(Path(args.anchors_manifest))

    direct_missing = sorted(DIRECT_ATLAS_COLUMNS - set(geometry.columns))
    geometry_missing = require_columns(geometry, GEOMETRY_COLUMNS)
    row_missing = require_columns(row_universe, ROW_UNIVERSE_COLUMNS)
    anchor_missing = require_columns(anchors, ANCHOR_COLUMNS)
    variant_missing = sorted(VARIANT_COLUMNS - set(variant_header.columns)) if variant_path.exists() else sorted(VARIANT_COLUMNS)

    joined = geometry[["row_id"]].merge(
        row_universe[["row_id", "a", "b", "N1", "N2", "carrier_count_total"]],
        on="row_id",
        how="left",
        validate="many_to_one",
    )
    joined_missing = int(joined[["a", "b", "N1", "N2", "carrier_count_total"]].isna().any(axis=1).sum())
    joined_projection_feasible = not row_missing and joined_missing == 0
    direct_projection_feasible = not direct_missing and not geometry_missing

    selection_hash = note_selection_hash(
        geometry_manifest,
        decisions_manifest,
        row_universe_manifest,
        anchors_manifest,
    )
    report: dict[str, Any] = {
        "schema_id": "failure_space_overlay_input_preflight_v1",
        "status": "PASS_WITH_JOIN_REQUIRED" if joined_projection_feasible and not direct_projection_feasible else "PASS" if direct_projection_feasible else "FAIL",
        "projection_policy": {
            "direct_geometry_projection_feasible": direct_projection_feasible,
            "direct_geometry_missing_atlas_columns": direct_missing,
            "joined_row_projection_feasible": joined_projection_feasible,
            "joined_row_projection_join_key": "row_id",
            "joined_missing_coordinate_rows": joined_missing,
            "anchor_rows_are_threshold_provenance_only": True,
            "truth_policy_default": "bracket",
        },
        "selection_config_sha256": selection_hash,
        "tables": {
            "geometry": {
                **source_hash(geometry_path),
                "rows": int(len(geometry)),
                "columns": list(geometry.columns),
                "missing_required_columns": geometry_missing,
                "distinct_genes": sorted(str(value) for value in geometry["gene"].dropna().unique()),
                "unique_row_ids": int(geometry["row_id"].nunique()),
                "duplicate_row_id_x_probe_label": int(geometry.duplicated(["row_id", "x_probe_label"]).sum()),
                "x_probe_label_counts": x_probe_counts(geometry),
                "comparison_scoreable_true": int(geometry["comparison_scoreable"].astype(bool).sum()),
                "tier_shift": tier_shift_counts(geometry),
            },
            "decisions": {
                **source_hash(decisions_path),
                "rows": int(len(decisions)),
                "distinct_genes": sorted(str(value) for value in decisions["gene"].dropna().unique()),
                "unique_row_ids": int(decisions["row_id"].nunique()),
                "duplicate_row_id_x_probe_label": int(decisions.duplicated(["row_id", "x_probe_label"]).sum()),
            },
            "row_universe": {
                **source_hash(row_universe_path),
                "rows": int(len(row_universe)),
                "missing_required_columns": row_missing,
                "distinct_genes": sorted(str(value) for value in row_universe["gene"].dropna().unique()),
                "unique_row_ids": int(row_universe["row_id"].nunique()),
                "arithmetic": row_universe_arithmetic(row_universe),
            },
            "anchors": {
                **source_hash(anchors_path),
                "rows": int(len(anchors)),
                "missing_required_columns": anchor_missing,
                "anchor_key_duplicates": int(anchors.duplicated(["anchor_key"]).sum()),
            },
            "variant_level": {
                **source_hash(variant_path),
                "missing_required_columns": variant_missing,
                "projection_unit": "variant-phenotype association row",
            },
        },
        "hard_failures": [],
    }
    if geometry_missing:
        report["hard_failures"].append({"table": "geometry", "missing_columns": geometry_missing})
    if row_missing:
        report["hard_failures"].append({"table": "row_universe", "missing_columns": row_missing})
    if anchor_missing:
        report["hard_failures"].append({"table": "anchors", "missing_columns": anchor_missing})
    if not selection_hash:
        report["hard_failures"].append({"table": "manifests", "missing": "selection_config_sha256"})
    if row_universe_arithmetic(row_universe)["failure_count"]:
        report["hard_failures"].append({"table": "row_universe", "failed": "2x2 arithmetic"})
    if joined_missing:
        report["hard_failures"].append({"table": "joined_projection", "missing_coordinate_rows": joined_missing})
    if report["hard_failures"]:
        report["status"] = "FAIL"

    out = Path(args.out_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "hard_failures": report["hard_failures"]}, indent=2))


if __name__ == "__main__":
    main()
