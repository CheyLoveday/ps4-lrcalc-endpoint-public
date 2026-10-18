#!/usr/bin/env python3
# ruff: noqa: E402
"""Summarize Stage 8 panel32 clinical dyad review decisions."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline_common import write_json

SEX_STRAT_DYAD_TERMS = {
    "breast",
    "ovarian",
    "endometrial",
    "prostate",
    "female",
    "fabry",
}

BROAD_PROXY_DYADS = {
    "ACM_ARVC",
    "HCM",
    "DCM",
    "conduction",
    "MODY_T2DM",
    "lobular_breast",
    "medullary_thyroid",
    "pheochromocytoma",
    "fabry_cardiac",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--presence-summary",
        type=Path,
        default=Path("runs/stage8-panel32/phenotype_audit/clinical_dyad_presence_summary.csv"),
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=Path("runs/stage8-panel32/phenotype_audit/clinical_dyad_decision_review.csv"),
    )
    parser.add_argument(
        "--output-md",
        type=Path,
        default=Path("runs/stage8-panel32/phenotype_audit/clinical_dyad_decision_review.md"),
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=Path("runs/stage8-panel32/phenotype_audit/clinical_dyad_decision_review.json"),
    )
    return parser.parse_args()


def review_flags(row: pd.Series) -> list[str]:
    flags: list[str] = []
    if not bool(row["gene_level_glr_compatible"]):
        flags.append("no_glr_gene_level_source")
    if int(row["n_gene_level_labels"]) == 0:
        flags.append("no_gene_level_labels")
    if int(row["n_variant_level_labels"]) == 0:
        flags.append("no_variant_level_labels")
    text = f"{row['gene']} {row['dyad']}".lower()
    if any(term in text for term in SEX_STRAT_DYAD_TERMS):
        flags.append("sex_stratification_review")
    caveat = row.get("caveat", "")
    has_caveat = pd.notna(caveat) and str(caveat).strip() != ""
    if str(row["dyad"]) in BROAD_PROXY_DYADS or has_caveat:
        flags.append("broad_or_imperfect_proxy_review")
    return flags


def source_class(row: pd.Series) -> tuple[str, str, str]:
    status = str(row["source_status"])
    if status == "both":
        return (
            "ready_burden_and_variant",
            "review labels then eligible for candidate lock",
            "A" if not row["flags"] else "B",
        )
    if status == "gene_level_only":
        return (
            "burden_anchor_only",
            "review labels; variant-level scoring unavailable unless phenotype export is extended",
            "C",
        )
    if status == "variant_level_only":
        return (
            "variant_only_glr_blocked",
            "park for now or refetch GLR-compatible gene-level burden rows",
            "D",
        )
    return (
        "absent_in_available_az",
        "drop or defer; no matching AZ labels in current sources",
        "D",
    )


def build_review(summary: pd.DataFrame) -> pd.DataFrame:
    rows = summary.copy()
    rows["flags"] = rows.apply(lambda row: ";".join(review_flags(row)), axis=1)
    classes = rows.apply(source_class, axis=1, result_type="expand")
    rows["review_class"] = classes[0]
    rows["next_action"] = classes[1]
    rows["review_priority"] = classes[2]
    rows["total_labels"] = rows["n_gene_level_labels"] + rows["n_variant_level_labels"]
    keep = [
        "review_priority",
        "review_class",
        "gene",
        "dyad",
        "source_status",
        "gene_level_glr_compatible",
        "n_gene_level_labels",
        "n_gene_level_rows",
        "n_variant_level_labels",
        "n_variant_level_rows",
        "gene_level_codes",
        "variant_level_codes",
        "gene_level_code_specificities",
        "variant_level_code_specificities",
        "gene_level_match_qualities",
        "variant_level_match_qualities",
        "flags",
        "next_action",
        "example_gene_level_labels",
        "example_variant_level_labels",
        "caveat",
        "icd_patterns",
        "exclude_icd_patterns",
        "self_report_codes",
    ]
    return rows[keep].sort_values(["review_priority", "gene", "dyad"]).reset_index(drop=True)


def write_markdown(review: pd.DataFrame, path: Path) -> None:
    priority_counts = review["review_priority"].value_counts().sort_index().to_dict()
    class_counts = review["review_class"].value_counts().to_dict()
    lines = [
        "# Stage 8 panel32 clinical dyad decision review",
        "",
        "This file summarizes the clinical dyad presence pass. It is a review",
        "artifact, not the scoring lock.",
        "",
        "## Counts",
        "",
        "| class | dyads |",
        "|---|---:|",
    ]
    for klass, count in sorted(class_counts.items()):
        lines.append(f"| {klass} | {count} |")
    lines.extend([
        "",
        "| priority | dyads |",
        "|---|---:|",
    ])
    for priority, count in priority_counts.items():
        lines.append(f"| {priority} | {count} |")

    lines.extend([
        "",
        "## Interpretation",
        "",
        "- A: present at both burden/anchor and variant levels, with no automatic review flag.",
        "- B: present at both levels, but requires sex-stratification or broad-proxy review.",
        "- C: present only at burden/anchor level under current sources.",
        "- D: not ready for full-panel scoring under current sources.",
        "",
        "## Decision Table",
        "",
        "| prio | class | gene | dyad | source | GLR labels | variant labels | flags | next action |",
        "|---|---|---|---|---|---:|---:|---|---|",
    ])
    for row in review.itertuples(index=False):
        flags = row.flags if isinstance(row.flags, str) and row.flags else ""
        lines.append(
            f"| {row.review_priority} | {row.review_class} | {row.gene} | {row.dyad} | "
            f"{row.source_status} | {row.n_gene_level_labels} | "
            f"{row.n_variant_level_labels} | {flags} | {row.next_action} |"
        )
    lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    args = parse_args()
    summary = pd.read_csv(args.presence_summary)
    review = build_review(summary)
    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    review.to_csv(args.output_csv, index=False)
    write_markdown(review, args.output_md)
    write_json(
        args.output_json,
        {
            "presence_summary": str(args.presence_summary),
            "review_csv": str(args.output_csv),
            "review_md": str(args.output_md),
            "n_dyads": len(review),
            "review_class_counts": {
                str(k): int(v) for k, v in review["review_class"].value_counts().items()
            },
            "review_priority_counts": {
                str(k): int(v) for k, v in review["review_priority"].value_counts().sort_index().items()
            },
        },
    )


if __name__ == "__main__":
    main()
