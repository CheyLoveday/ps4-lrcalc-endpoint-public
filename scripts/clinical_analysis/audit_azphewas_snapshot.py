#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd

from scripts.clinical_analysis.common import load_json, repo_relative, sha256_file, write_csv, write_json


REQUIRED_COLUMNS = [
    "snapshot_row_id",
    "endpoint_family",
    "snapshot_id",
    "dataset_id",
    "traits_type",
    "official_acmg_sf_v32_gene",
    "gene",
    "phenotype_id",
    "phenotype_name",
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
    "source_file",
    "source_generation",
    "fresh_fetch_or_inherited",
    "raw_response_sha256",
    "downstream_analysis_label",
    "provenance_source",
    "provenance_snapshot_id",
    "provenance_dataset_id",
    "provenance_endpoint_family",
    "provenance_traits_type",
    "provenance_source_file",
    "provenance_source_sha256",
    "provenance_source_row",
    "provenance_normalizer_version",
]
REQUIRED_PROVENANCE_COLUMNS = [
    "snapshot_id",
    "source_file",
    "source_generation",
    "fresh_fetch_or_inherited",
    "raw_response_sha256",
    "official_acmg_sf_v32_gene",
    "downstream_analysis_label",
    "provenance_source",
    "provenance_snapshot_id",
    "provenance_dataset_id",
    "provenance_endpoint_family",
    "provenance_traits_type",
    "provenance_source_file",
    "provenance_source_sha256",
    "provenance_source_row",
    "provenance_normalizer_version",
]
NUMERIC_COLUMNS = ["a", "b", "c", "d", "N1", "N2", "OR_hat", "CI_lo", "CI_hi", "p", "carrier_count_total"]
COUNT_COLUMNS = ["a", "b", "c", "d", "N1", "N2", "carrier_count_total"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit a normalized AZ PheWAS snapshot table.")
    parser.add_argument("--snapshot-csv", required=True)
    parser.add_argument("--manifest", default="")
    parser.add_argument("--source-reconciliation", default="")
    parser.add_argument("--schema-reconciliation", default="")
    parser.add_argument("--plan-csv", default="")
    parser.add_argument("--failure-table", default="")
    parser.add_argument("--audit-out", required=True)
    parser.add_argument("--reconciliation-out", required=True)
    parser.add_argument("--strict", action=argparse.BooleanOptionalAction, default=True)
    return parser.parse_args()


def add_check(rows: list[dict[str, Any]], check: str, passed: bool, detail: str = "") -> None:
    rows.append({"check": check, "passed": bool(passed), "status": "pass" if passed else "fail", "detail": detail})


def audit_snapshot(frame: pd.DataFrame, args: argparse.Namespace) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    add_check(checks, "required_columns_present", not missing, ",".join(missing))
    if missing:
        return checks

    add_check(checks, "snapshot_row_id_unique", frame["snapshot_row_id"].is_unique)
    add_check(checks, "endpoint_family_valid", set(frame["endpoint_family"].dropna()) <= {"glr", "vlr"})
    add_check(checks, "provenance_endpoint_matches_row", bool((frame["endpoint_family"] == frame["provenance_endpoint_family"]).all()))
    add_check(checks, "provenance_snapshot_matches_row", bool((frame["snapshot_id"] == frame["provenance_snapshot_id"]).all()))
    add_check(checks, "provenance_dataset_matches_row", bool((frame["dataset_id"] == frame["provenance_dataset_id"]).all()))
    add_check(checks, "provenance_source_file_complete", bool(frame["provenance_source_file"].astype(str).str.len().gt(0).all()))
    add_check(checks, "provenance_sha256_complete", bool(frame["provenance_source_sha256"].astype(str).str.len().eq(64).all()))
    add_check(
        checks,
        "required_provenance_columns_complete",
        bool(all(frame[column].astype(str).str.strip().ne("").all() for column in REQUIRED_PROVENANCE_COLUMNS)),
        ",".join(REQUIRED_PROVENANCE_COLUMNS),
    )
    add_check(checks, "numeric_columns_parse", numeric_columns_parse(frame), ",".join(NUMERIC_COLUMNS))

    numeric = frame.copy()
    for column in NUMERIC_COLUMNS:
        numeric[column] = pd.to_numeric(numeric[column], errors="coerce")
    add_check(checks, "numeric_columns_non_missing", not numeric[NUMERIC_COLUMNS].isna().any().any())
    add_check(checks, "count_columns_integer", count_columns_integer(numeric), ",".join(COUNT_COLUMNS))
    add_check(checks, "count_columns_non_negative", bool((numeric[COUNT_COLUMNS] >= 0).all().all()))
    add_check(checks, "case_count_identity", bool(((numeric["a"] + numeric["c"]) == numeric["N1"]).all()))
    add_check(checks, "control_count_identity", bool(((numeric["b"] + numeric["d"]) == numeric["N2"]).all()))
    add_check(checks, "carrier_count_identity", bool(((numeric["a"] + numeric["b"]) == numeric["carrier_count_total"]).all()))
    add_check(checks, "or_ci_positive", bool((numeric[["OR_hat", "CI_lo", "CI_hi"]] > 0).all().all()))
    add_check(checks, "p_value_range", bool(numeric["p"].between(0, 1).all()))

    if args.manifest:
        manifest = load_json(args.manifest)
        add_check(checks, "manifest_row_count_matches", int(manifest.get("row_count", -1)) == len(frame))
        manifest_path = manifest.get("outputs", manifest.get("output", {})).get("normalized_csv", "")
        if not manifest_path:
            manifest_path = manifest.get("outputs", manifest.get("output", {})).get("snapshot_csv", "")
        add_check(checks, "manifest_points_to_snapshot", manifest_path in {"", repo_relative(args.snapshot_csv)})
    if args.source_reconciliation:
        source_recon = pd.read_csv(args.source_reconciliation)
        add_check(checks, "source_reconciliation_passes", bool(source_recon["status"].eq("pass").all()))
    if args.schema_reconciliation:
        schema_recon = pd.read_csv(args.schema_reconciliation)
        add_check(checks, "schema_reconciliation_passes", bool(schema_recon["status"].eq("pass").all()))
    if args.failure_table:
        failure_table = pd.read_csv(args.failure_table)
        add_check(checks, "coverage_failure_table_empty", failure_table.empty, f"{len(failure_table)} failure rows")
    if args.plan_csv:
        plan = pd.read_csv(args.plan_csv, dtype=str).fillna("")
        add_check(checks, "planned_gene_family_coverage", planned_pairs_covered(frame, plan), "planned pairs must exist in snapshot")
    return checks


def numeric_columns_parse(frame: pd.DataFrame) -> bool:
    for column in NUMERIC_COLUMNS:
        if pd.to_numeric(frame[column], errors="coerce").isna().any():
            return False
    return True


def count_columns_integer(frame: pd.DataFrame) -> bool:
    for column in COUNT_COLUMNS:
        series = pd.to_numeric(frame[column], errors="coerce")
        if not (series.dropna() == series.dropna().round()).all():
            return False
    return True


def planned_pairs_covered(frame: pd.DataFrame, plan: pd.DataFrame) -> bool:
    if not {"endpoint_family"}.issubset(plan.columns):
        return False
    gene_column = "official_acmg_sf_v32_gene" if "official_acmg_sf_v32_gene" in plan.columns else "gene"
    if gene_column not in plan.columns:
        return False
    snapshot_gene_column = "official_acmg_sf_v32_gene" if "official_acmg_sf_v32_gene" in frame.columns else "gene"
    planned = {
        (str(row[gene_column]).strip().upper(), str(row["endpoint_family"]).strip().lower(), plan_row_inherited(row))
        for _, row in plan.iterrows()
        if str(row[gene_column]).strip() and str(row["endpoint_family"]).strip()
    }
    observed = {
        (str(row[snapshot_gene_column]).strip().upper(), str(row["endpoint_family"]).strip().lower())
        for _, row in frame.iterrows()
        if str(row[snapshot_gene_column]).strip() and str(row["endpoint_family"]).strip()
    }
    missing = [
        (gene, family)
        for gene, family, inherited_allowed in planned
        if not inherited_allowed and (gene, family) not in observed
    ]
    return not missing


def plan_row_inherited(row: Any) -> bool:
    values = [
        str(row.get("fresh_fetch_or_inherited", "")).strip().lower(),
        str(row.get("source_generation", "")).strip().lower(),
    ]
    return any(value in {"inherited", "allowed_inherited", "inherited_snapshot", "inherited_source"} for value in values)


def main() -> None:
    args = parse_args()
    frame = pd.read_csv(args.snapshot_csv, low_memory=False)
    checks = audit_snapshot(frame, args)
    failures = [row for row in checks if not row["passed"]]
    status = "PASS" if not failures else "FAIL"

    reconciliation = pd.DataFrame(checks)
    write_csv(args.reconciliation_out, reconciliation, ["check", "status", "passed", "detail"])
    payload = {
        "stage": "azphewas_snapshot_audit",
        "status": status,
        "snapshot_csv": repo_relative(args.snapshot_csv),
        "snapshot_sha256": sha256_file(args.snapshot_csv),
        "rows": int(len(frame)),
        "columns": list(frame.columns),
        "hard_fail_count": len(failures),
        "checks": checks,
        "inputs": {
            "manifest": repo_relative(args.manifest) if args.manifest else "",
            "source_reconciliation": repo_relative(args.source_reconciliation) if args.source_reconciliation else "",
            "schema_reconciliation": repo_relative(args.schema_reconciliation) if args.schema_reconciliation else "",
            "plan_csv": repo_relative(args.plan_csv) if args.plan_csv else "",
            "failure_table": repo_relative(args.failure_table) if args.failure_table else "",
        },
        "outputs": {"reconciliation_csv": repo_relative(args.reconciliation_out)},
    }
    write_json(args.audit_out, payload)
    if args.strict and failures:
        raise SystemExit(f"AZ PheWAS snapshot audit failed with {len(failures)} hard failures")


if __name__ == "__main__":
    main()
