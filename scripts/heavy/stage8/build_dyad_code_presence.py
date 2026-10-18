#!/usr/bin/env python3
# ruff: noqa: E402
"""Build a clinical-dyad AZ phenotype-code presence report.

This is intentionally separate from the statistical phenotype audit. The input
frame is the scope-lock's clinical dyad list; the output answers only which AZ
phenotype labels/codes exist for those anchors in the available panel32
gene-level and variant-level exports.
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
    parse_phenotype_parts,
    phenotype_code_matches_pattern,
    self_report_code_matches,
)
from scripts.pipeline_common import load_json, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dyad-frame",
        type=Path,
        default=Path("config/stage8/panel32_clinical_dyad_frame.yaml"),
    )
    parser.add_argument(
        "--row-universe",
        type=Path,
        default=Path("runs/stage8-panel32/inputs/az_row_universe_panel32_glr.csv"),
    )
    parser.add_argument(
        "--variant-level",
        type=Path,
        default=Path("runs/stage8-panel32/inputs/panel32_variant_level.csv"),
    )
    parser.add_argument(
        "--input-contract",
        type=Path,
        default=Path("runs/stage8-panel32/audit/panel32_input_contract.json"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("runs/stage8-panel32/phenotype_audit"),
    )
    return parser.parse_args()


def dyad_records(frame: dict[str, Any]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for gene, dyads in sorted(frame.items()):
        for dyad, cfg in sorted(dyads.items()):
            records.append({
                "gene": str(gene),
                "dyad": str(dyad),
                "icd_patterns": [str(x) for x in cfg.get("icd_patterns", [])],
                "exclude_icd_patterns": [str(x) for x in cfg.get("exclude_icd_patterns", [])],
                "self_report_codes": [str(x) for x in cfg.get("self_report_codes", [])],
                "caveat": str(cfg.get("caveat", "")),
            })
    return records


def read_gene_level(path: Path) -> pd.DataFrame:
    cols = [
        "gene",
        "dyad_phenotype",
        "ancestry",
        "az_mask",
        "scored_variant_class",
        "a",
        "b",
        "N1",
        "N2",
        "OR_hat",
        "p",
    ]
    frame = pd.read_csv(path, usecols=cols, low_memory=False)
    frame = frame.rename(columns={
        "dyad_phenotype": "phenotype_name",
        "az_mask": "model",
        "p": "p_value",
    })
    frame["source"] = "gene_level_glr"
    frame["carrier_count"] = frame["a"] + frame["b"]
    return frame


def read_variant_level(path: Path) -> pd.DataFrame:
    cols = [
        "gene",
        "phenotype_name",
        "ancestry",
        "consequence_type",
        "odds_ratio",
        "pvalue",
    ]
    optional_cols = ["derived_case_carriers", "derived_control_carriers"]
    header = pd.read_csv(path, nrows=0)
    usecols = cols + [col for col in optional_cols if col in header.columns]
    frame = pd.read_csv(path, usecols=usecols, low_memory=False)
    frame = frame.rename(columns={
        "consequence_type": "model",
        "odds_ratio": "OR_hat",
        "pvalue": "p_value",
    })
    frame["source"] = "variant_level"
    if {"derived_case_carriers", "derived_control_carriers"}.issubset(frame.columns):
        frame["carrier_count"] = (
            frame["derived_case_carriers"].fillna(0)
            + frame["derived_control_carriers"].fillna(0)
        )
    else:
        frame["carrier_count"] = pd.NA
    return frame


def annotate_codes(frame: pd.DataFrame) -> pd.DataFrame:
    parsed = frame["phenotype_name"].apply(parse_phenotype_parts)
    frame = frame.copy()
    frame["phenotype_prefix"] = parsed.str[0]
    frame["clinical_code"] = parsed.str[1]
    frame["code_specificity"] = frame["clinical_code"].apply(code_specificity)
    return frame


def code_specificity(code: object) -> str:
    text = str(code)
    if text.startswith("Block "):
        return "block_rollup"
    if text[:1].isalpha() and len(text) == 3 and text[1:].isdigit():
        return "three_char_icd"
    if text[:1].isalpha() and len(text) > 3 and text[1:].isdigit():
        return "icd_leaf"
    if text.isdigit():
        return "self_report_or_field_code"
    return "other"


def match_quality(prefix: str, code: str, record: dict[str, Any]) -> tuple[str, str]:
    code = str(code)
    if any(
        phenotype_code_matches_pattern(code, pattern)
        for pattern in record["exclude_icd_patterns"]
    ):
        return "", "excluded"
    for self_report_code in record["self_report_codes"]:
        if self_report_code_matches(prefix, code, self_report_code):
            return self_report_code, "self_report_exact"
    for pattern in record["icd_patterns"]:
        if not phenotype_code_matches_pattern(code, pattern):
            continue
        if pattern.startswith("Block "):
            return pattern, "block_rollup"
        if code == pattern:
            return pattern, "icd_exact"
        return pattern, "icd_leaf"
    return "", "unknown"


def matches_frame(frame: pd.DataFrame, record: dict[str, Any]) -> pd.DataFrame:
    sub = frame[frame["gene"] == record["gene"]].copy()
    if sub.empty:
        return sub
    icd_patterns = record["icd_patterns"]

    def row_matches(row: pd.Series) -> bool:
        _, quality = match_quality(row["phenotype_prefix"], row["clinical_code"], record)
        return quality not in {"unknown", "excluded"}

    matched = sub[sub.apply(row_matches, axis=1)].copy()
    if matched.empty:
        return matched
    matched["dyad"] = record["dyad"]
    matched["icd_patterns"] = ",".join(icd_patterns)
    matched["self_report_codes"] = ",".join(record["self_report_codes"])
    matched["caveat"] = record["caveat"]
    qualities = matched.apply(
        lambda row: match_quality(row["phenotype_prefix"], row["clinical_code"], record),
        axis=1,
    )
    matched["matched_pattern"] = qualities.str[0]
    matched["match_quality"] = qualities.str[1]
    return matched


def find_dyad_overlaps(source_frames: list[pd.DataFrame], dyads: list[dict[str, Any]]) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    by_gene: dict[str, list[dict[str, Any]]] = {}
    for record in dyads:
        by_gene.setdefault(record["gene"], []).append(record)
    combined = pd.concat(source_frames, ignore_index=True, sort=False)
    combined = combined[["gene", "source", "phenotype_name", "phenotype_prefix", "clinical_code"]].drop_duplicates()
    for row in combined.itertuples(index=False):
        hits: list[str] = []
        patterns: list[str] = []
        qualities: list[str] = []
        for record in by_gene.get(row.gene, []):
            pattern, quality = match_quality(row.phenotype_prefix, row.clinical_code, record)
            if quality in {"unknown", "excluded"}:
                continue
            hits.append(record["dyad"])
            patterns.append(pattern)
            qualities.append(quality)
        if len(hits) > 1:
            records.append({
                "gene": row.gene,
                "source": row.source,
                "phenotype_name": row.phenotype_name,
                "phenotype_prefix": row.phenotype_prefix,
                "clinical_code": row.clinical_code,
                "matched_dyads": ";".join(hits),
                "matched_patterns": ";".join(patterns),
                "match_qualities": ";".join(qualities),
                "n_dyads": len(hits),
            })
    if not records:
        return pd.DataFrame(columns=[
            "gene",
            "source",
            "phenotype_name",
            "phenotype_prefix",
            "clinical_code",
            "matched_dyads",
            "matched_patterns",
            "match_qualities",
            "n_dyads",
        ])
    return pd.DataFrame(records).sort_values(["gene", "source", "clinical_code", "phenotype_name"])


def summarize_labels(matched: pd.DataFrame) -> pd.DataFrame:
    if matched.empty:
        return pd.DataFrame()
    return (
        matched.groupby(
            [
                "gene",
                "dyad",
                "source",
                "phenotype_name",
                "phenotype_prefix",
                "clinical_code",
                "code_specificity",
            ],
            dropna=False,
        )
        .agg(
            n_rows=("phenotype_name", "size"),
            n_ancestries=("ancestry", "nunique"),
            ancestries=("ancestry", lambda values: ";".join(sorted({str(v) for v in values}))),
            n_models=("model", "nunique"),
            models=("model", lambda values: ";".join(sorted({str(v) for v in values})[:12])),
            min_p=("p_value", "min"),
            max_or=("OR_hat", "max"),
            carrier_count_sum=("carrier_count", "sum"),
            matched_patterns=("matched_pattern", lambda values: ";".join(sorted({str(v) for v in values}))),
            match_qualities=("match_quality", lambda values: ";".join(sorted({str(v) for v in values}))),
            icd_patterns=("icd_patterns", "first"),
            self_report_codes=("self_report_codes", "first"),
            caveat=("caveat", "first"),
        )
        .reset_index()
        .sort_values(["gene", "dyad", "source", "clinical_code", "phenotype_name"])
    )


def summarize_dyads(
    dyads: list[dict[str, Any]],
    label_summary: pd.DataFrame,
    glr_genes: set[str],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for record in dyads:
        sub = label_summary[
            (label_summary["gene"] == record["gene"])
            & (label_summary["dyad"] == record["dyad"])
        ]
        glr = sub[sub["source"] == "gene_level_glr"]
        variant = sub[sub["source"] == "variant_level"]
        source_status = "absent"
        if not glr.empty and not variant.empty:
            source_status = "both"
        elif not glr.empty:
            source_status = "gene_level_only"
        elif not variant.empty:
            source_status = "variant_level_only"

        rows.append({
            "gene": record["gene"],
            "dyad": record["dyad"],
            "gene_level_glr_compatible": record["gene"] in glr_genes,
            "source_status": source_status,
            "n_gene_level_labels": len(glr),
            "n_gene_level_rows": int(glr["n_rows"].sum()) if not glr.empty else 0,
            "n_variant_level_labels": len(variant),
            "n_variant_level_rows": int(variant["n_rows"].sum()) if not variant.empty else 0,
            "gene_level_codes": ";".join(sorted({str(v) for v in glr["clinical_code"]})),
            "variant_level_codes": ";".join(sorted({str(v) for v in variant["clinical_code"]})),
            "gene_level_code_specificities": ";".join(sorted({str(v) for v in glr["code_specificity"]})),
            "variant_level_code_specificities": ";".join(sorted({str(v) for v in variant["code_specificity"]})),
            "gene_level_match_qualities": ";".join(sorted({str(v) for v in glr["match_qualities"]})),
            "variant_level_match_qualities": ";".join(sorted({str(v) for v in variant["match_qualities"]})),
            "example_gene_level_labels": " | ".join(glr["phenotype_name"].head(5).astype(str)),
            "example_variant_level_labels": " | ".join(variant["phenotype_name"].head(5).astype(str)),
            "icd_patterns": ",".join(record["icd_patterns"]),
            "exclude_icd_patterns": ",".join(record["exclude_icd_patterns"]),
            "self_report_codes": ",".join(record["self_report_codes"]),
            "caveat": record["caveat"],
        })
    return pd.DataFrame(rows).sort_values(["gene", "dyad"])


def markdown_summary(summary: pd.DataFrame) -> str:
    status_counts = summary["source_status"].value_counts().to_dict()
    lines = [
        "# Stage 8 panel32 clinical dyad code presence",
        "",
        "This report uses the clinical dyad frame as the decision frame and checks",
        "which AZ phenotype labels/codes are present. It is not a statistical-hit",
        "ranking and does not lock `dyads.yaml`.",
        "",
        "## Source status counts",
        "",
        "| status | dyads |",
        "|---|---:|",
    ]
    for status, count in sorted(status_counts.items()):
        lines.append(f"| {status} | {count} |")
    lines.extend([
        "",
        "## Dyad summary",
        "",
        "| gene | dyad | status | GLR labels | variant labels | GLR compatible |",
        "|---|---|---|---:|---:|---|",
    ])
    for row in summary.itertuples(index=False):
        lines.append(
            f"| {row.gene} | {row.dyad} | {row.source_status} | "
            f"{row.n_gene_level_labels} | {row.n_variant_level_labels} | "
            f"{bool(row.gene_level_glr_compatible)} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    dyad_frame = yaml.safe_load(args.dyad_frame.read_text(encoding="utf-8"))
    dyads = dyad_records(dyad_frame)
    contract = load_json(args.input_contract)
    glr_genes = set(contract.get("glr_compatible_genes", []))

    gene_level = annotate_codes(read_gene_level(args.row_universe))
    variant_level = annotate_codes(read_variant_level(args.variant_level))
    matched_frames: list[pd.DataFrame] = []
    for record in dyads:
        for source_frame in [gene_level, variant_level]:
            matched = matches_frame(source_frame, record)
            if not matched.empty:
                matched_frames.append(matched)

    matched_all = pd.concat(matched_frames, ignore_index=True, sort=False) if matched_frames else pd.DataFrame()
    label_summary = summarize_labels(matched_all)
    dyad_summary = summarize_dyads(dyads, label_summary, glr_genes)
    overlap_summary = find_dyad_overlaps([gene_level, variant_level], dyads)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    labels_out = args.output_dir / "clinical_dyad_presence_labels.csv"
    summary_out = args.output_dir / "clinical_dyad_presence_summary.csv"
    md_out = args.output_dir / "clinical_dyad_presence.md"
    overlap_out = args.output_dir / "clinical_dyad_overlap_labels.csv"
    manifest_out = args.output_dir / "clinical_dyad_presence.manifest.json"
    label_summary.to_csv(labels_out, index=False)
    dyad_summary.to_csv(summary_out, index=False)
    overlap_summary.to_csv(overlap_out, index=False)
    md_out.write_text(markdown_summary(dyad_summary), encoding="utf-8")
    write_json(
        manifest_out,
        {
            "stage": "stage8_panel32_clinical_dyad_code_presence",
            "dyad_frame": str(args.dyad_frame),
            "row_universe": str(args.row_universe),
            "variant_level": str(args.variant_level),
            "input_contract": str(args.input_contract),
            "labels": str(labels_out),
            "summary": str(summary_out),
            "overlap_labels": str(overlap_out),
            "markdown": str(md_out),
            "n_dyads": len(dyad_summary),
            "n_overlap_labels": len(overlap_summary),
            "overlap_by_gene": (
                {str(k): int(v) for k, v in overlap_summary.groupby("gene").size().items()}
                if not overlap_summary.empty
                else {}
            ),
            "source_status_counts": {
                str(k): int(v)
                for k, v in dyad_summary["source_status"].value_counts().items()
            },
        },
    )


if __name__ == "__main__":
    main()
