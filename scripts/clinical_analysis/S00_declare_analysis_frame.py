#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from scripts.clinical_analysis.common import (
    canonical_bool,
    load_yaml,
    repo_relative,
    sha256_file,
    write_csv,
    write_json,
    write_yaml,
)


PANEL_COLUMNS = [
    "gene",
    "official_phenotype",
    "analysis_decision",
    "primary_set_eligible",
    "mechanism_class",
    "scored_variant_class",
    "decision_rationale",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Declare the clinical-analysis frame from frozen ACMG review inputs."
    )
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--official-reference", required=True)
    parser.add_argument("--eligibility-review", required=True)
    parser.add_argument("--selection-criteria", required=True)
    parser.add_argument("--analysis-registry-out", required=True)
    parser.add_argument("--panel-table-out", required=True)
    parser.add_argument("--exclusion-table-out", required=True)
    parser.add_argument("--audit-out", required=True)
    return parser.parse_args()


def _gene_column(frame: pd.DataFrame) -> str:
    for column in ("official_gene", "gene"):
        if column in frame.columns:
            return column
    raise SystemExit("input table needs either official_gene or gene column")


def _column_or_empty(frame: pd.DataFrame, column: str) -> pd.Series:
    if column in frame.columns:
        return frame[column].fillna("")
    return pd.Series([""] * len(frame), index=frame.index, dtype=object)


def main() -> None:
    args = parse_args()
    official = pd.read_csv(args.official_reference, dtype=str).fillna("")
    review = pd.read_csv(args.eligibility_review, dtype=str).fillna("")
    criteria = load_yaml(args.selection_criteria)

    official_gene = _gene_column(official)
    review_gene = _gene_column(review)
    if official[official_gene].duplicated().any():
        duplicated = sorted(official.loc[official[official_gene].duplicated(), official_gene].unique())
        raise SystemExit(f"official reference has duplicated genes: {duplicated[:10]}")
    if review.empty:
        raise SystemExit("eligibility review is empty; freeze the reviewed accounting before S00")

    official_genes = set(official[official_gene])
    reviewed_genes = set(review[review_gene])
    missing_review = sorted(official_genes - reviewed_genes)
    if missing_review:
        raise SystemExit(f"eligibility review is missing official genes: {missing_review[:20]}")

    headline_class = criteria.get("primary_inclusion", {}).get(
        "headline_decision_class",
        criteria.get("headline_decision_class", "PRIMARY_LATE_ONSET_AD"),
    )
    if headline_class == "PRIMARY_LATE_ONSET_AD" and "decision_classes" in criteria:
        declared = criteria["decision_classes"]
        if headline_class not in declared:
            raise SystemExit(f"headline class {headline_class!r} not declared in selection criteria")

    if "analysis_decision" not in review.columns:
        raise SystemExit("eligibility review missing analysis_decision column")

    primary_flags = (
        review["analysis_decision"].eq(headline_class)
        | _column_or_empty(review, "primary_set_eligible").map(canonical_bool)
    )

    panel = pd.DataFrame(
        {
            "gene": review[review_gene],
            "official_phenotype": _column_or_empty(review, "official_phenotype"),
            "analysis_decision": review["analysis_decision"],
            "primary_set_eligible": primary_flags.map(bool),
            "mechanism_class": _column_or_empty(review, "mechanism_class"),
            "scored_variant_class": _column_or_empty(review, "scored_variant_class"),
            "decision_rationale": _column_or_empty(review, "decision_rationale"),
        }
    )
    panel = panel[panel["primary_set_eligible"]].sort_values(["gene", "official_phenotype"])
    exclusions = review.loc[~primary_flags].copy().sort_values([review_gene, "analysis_decision"])

    write_csv(args.panel_table_out, panel, PANEL_COLUMNS)
    write_csv(args.exclusion_table_out, exclusions)

    registry = {
        "analysis_id": "ps4lr_shamir_mae_v1",
        "run_id": args.run_id,
        "selection_criteria_id": criteria.get("criteria_id"),
        "headline_decision_class": headline_class,
        "official_reference": {
            "path": repo_relative(args.official_reference),
            "sha256": sha256_file(args.official_reference),
            "rows": int(len(official)),
        },
        "eligibility_review": {
            "path": repo_relative(args.eligibility_review),
            "sha256": sha256_file(args.eligibility_review),
            "rows": int(len(review)),
        },
        "outputs": {
            "panel_gene_mechanism_table": repo_relative(args.panel_table_out),
            "panel_exclusion_table": repo_relative(args.exclusion_table_out),
        },
        "counts": {
            "official_genes": int(len(official_genes)),
            "reviewed_rows": int(len(review)),
            "primary_rows": int(len(panel)),
            "excluded_rows": int(len(exclusions)),
        },
    }
    write_yaml(args.analysis_registry_out, registry)

    audit = {
        "stage": "S00_declare_analysis_frame",
        "status": "PASS",
        "run_id": args.run_id,
        "inputs": registry,
        "outputs": {
            "analysis_registry": repo_relative(args.analysis_registry_out),
            "panel_gene_mechanism_table": repo_relative(args.panel_table_out),
            "panel_exclusion_table": repo_relative(args.exclusion_table_out),
        },
        "acceptance": {
            "all_official_genes_reviewed": not missing_review,
            "primary_rows_nonempty": int(len(panel)) > 0,
            "headline_decision_class": headline_class,
        },
    }
    write_json(args.audit_out, audit)


if __name__ == "__main__":
    main()
