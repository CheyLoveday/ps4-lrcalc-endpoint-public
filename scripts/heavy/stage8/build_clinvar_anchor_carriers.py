#!/usr/bin/env python3
# ruff: noqa: E402
"""Build Stage 8 ClinVar P/LP carrier anchors from variant-level rows.

This script materializes the optional priority-1 ClinVar carrier table consumed
by `compute_anchor_targets.py`:

    gene, ancestry, phenotype_id, dyad, a, b, N1, N2

Carrier counts are aggregated from variant-level rows with ClinVar status P/LP.
Because AZ variant rows are per-variant summary rows (not subject-level unions),
the resulting table is explicitly labelled as a row-sum approximation.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.score_stage8 import (
    assign_dyad_to_phenotype,
    load_clinvar_status_map,
)
from scripts.pipeline_common import write_json

REQUIRED_VARIANT_COLUMNS: tuple[str, ...] = (
    "gene",
    "ancestry",
    "phenotype_id",
    "phenotype_name",
    "variant_id",
    "variant_name",
    "no_ab_cases",
    "no_bb_cases",
    "no_ab_controls",
    "no_bb_controls",
    "no_cases",
    "no_controls",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant-level", type=Path, required=True)
    parser.add_argument("--dyads", type=Path, required=True)
    parser.add_argument("--clinvar-status-tsv", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=None)
    return parser.parse_args()


def validate_columns(frame: pd.DataFrame, required: tuple[str, ...]) -> None:
    missing = [col for col in required if col not in frame.columns]
    if missing:
        raise SystemExit(
            f"variant-level input missing required columns: {missing}"
        )


def build_clinvar_plp_carriers(
    variant_level: pd.DataFrame,
    dyads_cfg: dict[str, Any],
    clinvar_status_map: dict[str, str],
) -> pd.DataFrame:
    df = variant_level.copy()
    validate_columns(df, REQUIRED_VARIANT_COLUMNS)

    df["variant_id"] = df["variant_id"].fillna(df["variant_name"]).astype(str)
    df["clinvar_status"] = df["variant_id"].map(clinvar_status_map).fillna("no_entry")
    df["dyad"] = [
        assign_dyad_to_phenotype(g, n, dyads_cfg)
        for g, n in zip(df["gene"], df["phenotype_name"], strict=False)
    ]
    df = df[df["dyad"].notna() & df["clinvar_status"].eq("P/LP")].copy()
    if df.empty:
        return pd.DataFrame(
            columns=[
                "gene",
                "ancestry",
                "phenotype_id",
                "dyad",
                "a",
                "b",
                "N1",
                "N2",
                "n_variants_plp",
                "n_variant_rows_plp",
                "carrier_union_method",
            ]
        )

    numeric_cols = [
        "no_ab_cases",
        "no_bb_cases",
        "no_ab_controls",
        "no_bb_controls",
        "no_cases",
        "no_controls",
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=numeric_cols)
    if df.empty:
        return pd.DataFrame(
            columns=[
                "gene",
                "ancestry",
                "phenotype_id",
                "dyad",
                "a",
                "b",
                "N1",
                "N2",
                "n_variants_plp",
                "n_variant_rows_plp",
                "carrier_union_method",
            ]
        )

    df["a"] = df["no_ab_cases"] + df["no_bb_cases"]
    df["b"] = df["no_ab_controls"] + df["no_bb_controls"]
    df["N1"] = df["no_cases"]
    df["N2"] = df["no_controls"]

    # Keep one row per variant-key tuple before aggregation to prevent
    # duplicate AZ rows (e.g. alternate rank rows) from double counting.
    # Tie-breakers are fully data-derived so dedup remains deterministic even
    # if the input row order is reshuffled.
    sort_cols = ["gene", "ancestry", "phenotype_id", "dyad", "variant_id"]
    ascending = [True, True, True, True, True]
    if "pvalue" in df.columns:
        df["pvalue"] = pd.to_numeric(df["pvalue"], errors="coerce")
        sort_cols.append("pvalue")
        ascending.append(True)
    if "odds_ratio" in df.columns:
        df["odds_ratio"] = pd.to_numeric(df["odds_ratio"], errors="coerce")
        sort_cols.append("odds_ratio")
        ascending.append(True)
    fingerprint_cols = [
        "variant_name",
        "no_ab_cases",
        "no_bb_cases",
        "no_ab_controls",
        "no_bb_controls",
        "no_cases",
        "no_controls",
    ]
    df["_row_fingerprint"] = df[fingerprint_cols].astype(str).agg("|".join, axis=1)
    sort_cols.append("_row_fingerprint")
    ascending.append(True)
    df = df.sort_values(sort_cols, ascending=ascending, na_position="last", kind="mergesort")
    df = df.drop_duplicates(
        subset=["gene", "ancestry", "phenotype_id", "dyad", "variant_id"],
        keep="first",
    )
    df = df.drop(columns=["_row_fingerprint"])

    grouped = df.groupby(["gene", "ancestry", "phenotype_id", "dyad"], dropna=False)
    out = grouped.agg(
        a=("a", "sum"),
        b=("b", "sum"),
        N1=("N1", "max"),
        N2=("N2", "max"),
        n_variants_plp=("variant_id", "nunique"),
        n_variant_rows_plp=("variant_id", "size"),
    ).reset_index()
    out["carrier_union_method"] = "variant_row_sum_approx"
    return out


def main() -> None:
    args = parse_args()
    variant_level = pd.read_csv(args.variant_level, low_memory=False)
    dyads_cfg = yaml.safe_load(args.dyads.read_text(encoding="utf-8"))
    clinvar_status_map = load_clinvar_status_map(args.clinvar_status_tsv)

    out = build_clinvar_plp_carriers(
        variant_level=variant_level,
        dyads_cfg=dyads_cfg,
        clinvar_status_map=clinvar_status_map,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)

    if args.manifest:
        manifest = {
            "variant_level": str(args.variant_level),
            "dyads": str(args.dyads),
            "clinvar_status_tsv": str(args.clinvar_status_tsv),
            "output": str(args.output),
            "n_rows_out": len(out),
            "carrier_union_method": "variant_row_sum_approx",
            "n_keys_by_gene": {
                str(g): int(n)
                for g, n in out.groupby("gene").size().items()
            } if len(out) else {},
        }
        write_json(args.manifest, manifest)


if __name__ == "__main__":
    main()
