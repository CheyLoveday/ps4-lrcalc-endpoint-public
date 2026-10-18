#!/usr/bin/env python3
from __future__ import annotations

import argparse
import glob
from pathlib import Path

import pandas as pd

from scripts.clinical_analysis.common import (
    coerce_numeric,
    mask_from_consequence,
    mechanism_from_consequence,
    mechanism_from_mask,
    normalize_mask,
    repo_relative,
    required_columns,
    selection_config,
    sha256_file,
    stable_record_hash,
    validate_required_columns,
    write_csv,
    write_table_manifest,
)

SCHEMA_ID = "az_row_universe_frozen_v1"
OUTPUT_COLUMNS = [
    "row_id",
    "gene",
    "mechanism_class",
    "az_mask",
    "scored_variant_class",
    "dyad_phenotype",
    "phenotype_id",
    "row_source_type",
    "ancestry",
    "sex_stratum",
    "a",
    "b",
    "c",
    "d",
    "N1",
    "N2",
    "OR_hat",
    "CI_lo",
    "CI_hi",
    "p",
    "carrier_count_total",
    "source_version",
    "extraction_date",
    "query_hash",
    "source_file",
    "source_row",
]
VALID_AZ_MASKS = {"ptv", "raredmg", "raredmg_mtr", "flexdmg", "flexnonsynmtr", "UR", "URmtr", "syn"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Normalize raw AZ PheWAS rows into the locked Stage 1 row-universe schema."
    )
    parser.add_argument("--source-csv", action="append", default=[])
    parser.add_argument("--source-glob", action="append", default=[])
    parser.add_argument("--selection-config", default="artifacts/source/clinical_analysis_v1/selection_config.yaml")
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--manifest-out", required=True)
    parser.add_argument(
        "--primary-ancestry",
        default="European",
        help="Ancestry to keep, or 'all' to retain every ancestry in the source.",
    )
    parser.add_argument("--row-source-type", choices=["registry_dyad", "portal_top_hit"], default="registry_dyad")
    parser.add_argument("--row-mode", choices=["all-rows", "portal-top-hit"], default="all-rows")
    parser.add_argument("--source-version", default="azphewas_wgs_500k")
    parser.add_argument("--extraction-date", default="2026-04-27")
    return parser.parse_args()


def source_paths(args: argparse.Namespace) -> list[Path]:
    paths = [Path(path) for path in args.source_csv]
    for pattern in args.source_glob:
        paths.extend(Path(path) for path in sorted(glob.glob(pattern)))
    unique = []
    seen = set()
    for path in paths:
        key = str(path)
        if key not in seen:
            unique.append(path)
            seen.add(key)
    if not unique:
        raise SystemExit("at least one --source-csv or --source-glob is required")
    return unique


def read_sources(paths: list[Path]) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in paths:
        frame = pd.read_csv(path, low_memory=False)
        frame["source_file"] = repo_relative(path)
        frame["source_row"] = range(1, len(frame) + 1)
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def normalize_gene_level(frame: pd.DataFrame, args: argparse.Namespace) -> pd.DataFrame:
    required = [
        "gene",
        "phenotype_name",
        "phenotype_id",
        "ancestry",
        "collapsing_model",
        "p_value",
        "cases",
        "controls",
        "odds_ratio",
        "odds_ratio_lci",
        "odds_ratio_uci",
        "n_cases_with_qv",
        "n_controls_with_qv",
    ]
    validate_required_columns(frame, required, label="AZ gene-level source")
    out = pd.DataFrame(index=frame.index)
    out["gene"] = frame["gene"].astype(str).str.upper()
    out["az_mask"] = frame["collapsing_model"].map(normalize_mask)
    out["mechanism_class"] = out["az_mask"].map(mechanism_from_mask)
    out["scored_variant_class"] = out["az_mask"]
    out["dyad_phenotype"] = frame["phenotype_name"].astype(str)
    out["phenotype_id"] = frame["phenotype_id"].astype(str)
    out["ancestry"] = frame["ancestry"].astype(str)
    out["a"] = coerce_numeric(frame["n_cases_with_qv"], "n_cases_with_qv").round().astype("Int64")
    out["b"] = coerce_numeric(frame["n_controls_with_qv"], "n_controls_with_qv").round().astype("Int64")
    out["N1"] = coerce_numeric(frame["cases"], "cases").round().astype("Int64")
    out["N2"] = coerce_numeric(frame["controls"], "controls").round().astype("Int64")
    out["c"] = out["N1"] - out["a"]
    out["d"] = out["N2"] - out["b"]
    out["OR_hat"] = coerce_numeric(frame["odds_ratio"], "odds_ratio")
    out["CI_lo"] = coerce_numeric(frame["odds_ratio_lci"], "odds_ratio_lci")
    out["CI_hi"] = coerce_numeric(frame["odds_ratio_uci"], "odds_ratio_uci")
    out["p"] = coerce_numeric(frame["p_value"], "p_value")
    out["source_file"] = frame["source_file"]
    out["source_row"] = frame["source_row"]
    return out


def normalize_variant_level(frame: pd.DataFrame, args: argparse.Namespace) -> pd.DataFrame:
    required = [
        "gene",
        "phenotype_name",
        "phenotype_id",
        "ancestry",
        "consequence_type",
        "pvalue",
        "no_cases",
        "no_controls",
        "case_carriers",
        "control_carriers",
        "case_noncarriers",
        "control_noncarriers",
        "odds_ratio",
        "odds_ratio_lci",
        "odds_ratio_uci",
    ]
    validate_required_columns(frame, required, label="AZ variant-level source")
    out = pd.DataFrame(index=frame.index)
    out["gene"] = frame["gene"].astype(str).str.upper()
    out["mechanism_class"] = frame["consequence_type"].map(mechanism_from_consequence)
    out["az_mask"] = frame["consequence_type"].map(mask_from_consequence)
    out["scored_variant_class"] = out["az_mask"]
    out["dyad_phenotype"] = frame["phenotype_name"].astype(str)
    out["phenotype_id"] = frame["phenotype_id"].astype(str)
    out["ancestry"] = frame["ancestry"].astype(str)
    out["a"] = coerce_numeric(frame["case_carriers"], "case_carriers").round().astype("Int64")
    out["b"] = coerce_numeric(frame["control_carriers"], "control_carriers").round().astype("Int64")
    out["c"] = coerce_numeric(frame["case_noncarriers"], "case_noncarriers").round().astype("Int64")
    out["d"] = coerce_numeric(frame["control_noncarriers"], "control_noncarriers").round().astype("Int64")
    out["N1"] = coerce_numeric(frame["no_cases"], "no_cases").round().astype("Int64")
    out["N2"] = coerce_numeric(frame["no_controls"], "no_controls").round().astype("Int64")
    out["OR_hat"] = coerce_numeric(frame["odds_ratio"], "odds_ratio")
    out["CI_lo"] = coerce_numeric(frame["odds_ratio_lci"], "odds_ratio_lci")
    out["CI_hi"] = coerce_numeric(frame["odds_ratio_uci"], "odds_ratio_uci")
    out["p"] = coerce_numeric(frame["pvalue"], "pvalue")
    out["source_file"] = frame["source_file"]
    out["source_row"] = frame["source_row"]
    return out


def normalize_snapshot_level(frame: pd.DataFrame, args: argparse.Namespace) -> pd.DataFrame:
    required = [
        "gene",
        "phenotype_name",
        "phenotype_id",
        "ancestry",
        "az_mask",
        "mechanism_class",
        "a",
        "b",
        "c",
        "d",
        "N1",
        "N2",
        "OR_hat",
        "CI_lo",
        "CI_hi",
        "p",
        "carrier_count_total",
    ]
    validate_required_columns(frame, required, label="normalized AZ snapshot")
    out = pd.DataFrame(index=frame.index)
    out["gene"] = frame["gene"].astype(str).str.upper()
    out["az_mask"] = frame["az_mask"].map(normalize_mask)
    out = out[out["az_mask"].isin(VALID_AZ_MASKS)].copy()
    source = frame.loc[out.index].copy()
    out["mechanism_class"] = source["mechanism_class"].astype(str)
    out.loc[out["mechanism_class"].str.strip().eq(""), "mechanism_class"] = out["az_mask"].map(mechanism_from_mask)
    out["scored_variant_class"] = out["az_mask"]
    out["dyad_phenotype"] = source["phenotype_name"].astype(str)
    out["phenotype_id"] = source["phenotype_id"].astype(str)
    out["ancestry"] = source["ancestry"].astype(str)
    for column in ["a", "b", "c", "d", "N1", "N2", "carrier_count_total"]:
        out[column] = coerce_numeric(source[column], column).round().astype("Int64")
    for column in ["OR_hat", "CI_lo", "CI_hi", "p"]:
        out[column] = coerce_numeric(source[column], column)
    out["source_file"] = source["source_file"]
    out["source_row"] = source["source_row"]
    return out


def finalize(frame: pd.DataFrame, args: argparse.Namespace) -> pd.DataFrame:
    frame = frame[frame["az_mask"].isin(VALID_AZ_MASKS)].copy()
    if frame.empty:
        raise SystemExit("no rows remain after filtering to valid AZ masks")

    ancestry_filter = str(args.primary_ancestry).strip()
    if ancestry_filter.lower() not in {"all", "*"}:
        frame = frame[frame["ancestry"].eq(ancestry_filter)].copy()
    if frame.empty:
        raise SystemExit(f"no rows remain for ancestry={ancestry_filter!r}")
    frame["row_source_type"] = args.row_source_type
    frame["sex_stratum"] = "all"
    frame["carrier_count_total"] = frame["a"] + frame["b"]
    frame["source_version"] = args.source_version
    frame["extraction_date"] = args.extraction_date

    count_columns = ["a", "b", "c", "d", "N1", "N2", "carrier_count_total"]
    negative_counts = frame[count_columns].lt(0).any(axis=1)
    if negative_counts.any():
        raise SystemExit(f"{int(negative_counts.sum())} rows have negative count values")

    bad_counts = frame[(frame["a"] + frame["c"] != frame["N1"]) | (frame["b"] + frame["d"] != frame["N2"])]
    if not bad_counts.empty:
        raise SystemExit(f"{len(bad_counts)} rows violate a+c=N1 or b+d=N2")

    frame["query_hash"] = [
        stable_record_hash([row.source_file, row.source_row, row.gene, row.phenotype_id, row.az_mask])
        for row in frame.itertuples(index=False)
    ]
    frame["row_id"] = [
        "azrow_" + stable_record_hash(
            [
                row.gene,
                row.mechanism_class,
                row.az_mask,
                row.scored_variant_class,
                row.dyad_phenotype,
                row.row_source_type,
                row.ancestry,
                row.sex_stratum,
                row.query_hash,
            ]
        )[:20]
        for row in frame.itertuples(index=False)
    ]

    if args.row_mode == "portal-top-hit":
        frame = (
            frame.sort_values(["gene", "az_mask", "ancestry", "sex_stratum", "p", "row_id"])
            .groupby(["gene", "az_mask", "ancestry", "sex_stratum"], as_index=False, sort=False)
            .head(1)
        )

    return frame.sort_values(["gene", "mechanism_class", "az_mask", "dyad_phenotype", "row_id"])


def main() -> None:
    args = parse_args()
    paths = source_paths(args)
    raw = read_sources(paths)
    if {"snapshot_row_id", "endpoint_family", "az_mask", "carrier_count_total"}.issubset(raw.columns):
        normalized = normalize_snapshot_level(raw, args)
    elif "collapsing_model" in raw.columns:
        normalized = normalize_gene_level(raw, args)
    else:
        normalized = normalize_variant_level(raw, args)
    out = finalize(normalized, args)

    config = selection_config(args.selection_config)
    validate_required_columns(out, required_columns(config, SCHEMA_ID), label=SCHEMA_ID)
    write_csv(args.out_csv, out, OUTPUT_COLUMNS)
    write_table_manifest(
        table_path=args.out_csv,
        manifest_path=args.manifest_out,
        schema_id=SCHEMA_ID,
        stage="stage1_row_universe",
        frame=out,
        sources=[args.selection_config, *paths],
        parameters={
            "primary_ancestry": args.primary_ancestry,
            "row_source_type": args.row_source_type,
            "row_mode": args.row_mode,
            "source_version": args.source_version,
            "extraction_date": args.extraction_date,
        },
        notes=[
            "Counts use locked notation a=case carriers, b=control carriers, c=case non-carriers, d=control non-carriers.",
            f"selection_config_sha256={sha256_file(args.selection_config)}",
        ],
    )


if __name__ == "__main__":
    main()
