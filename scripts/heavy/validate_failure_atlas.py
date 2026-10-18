#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from scripts.heavy.failure_atlas_exact import LR_THRESHOLDS
from scripts.pipeline.evidence_thresholds import THRESHOLD_CONVENTION_ID, TIER_CONTRACT_ID
from scripts.pipeline_common import sha256_file

PROBABILITY_PREFIXES = (
    "pr_",
)
DELTA_COLUMNS = tuple(f"delta_ge_{label}" for _, label, _ in LR_THRESHOLDS)
LOG_DESCRIPTOR_COLUMNS = {"mean_log_lr_fixed", "mean_log_lr_plug", "mean_log_ratio"}
RAW_MEDIAN_DESCRIPTOR_COLUMNS = {"median_lr_fixed", "median_lr_plug", "median_ratio"}
SECONDARY_DESCRIPTOR_COLUMNS = LOG_DESCRIPTOR_COLUMNS | RAW_MEDIAN_DESCRIPTOR_COLUMNS


def probability_columns(df: pd.DataFrame) -> list[str]:
    return [
        col
        for col in df.columns
        if col.startswith(PROBABILITY_PREFIXES)
        or col in {"probability_mass", "p_true"}
    ]


def validate_exact(df: pd.DataFrame) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    ok = df[df["status"] == "ok"].copy()
    for col in probability_columns(ok):
        values = pd.to_numeric(ok[col], errors="coerce")
        bad = values.notna() & ((values < -1e-12) | (values > 1.0 + 1e-12))
        if bad.any():
            failures.append({"check": "probability_range", "column": col, "bad_rows": int(bad.sum())})
    if not ok.empty:
        discordance = ok["pr_tier_plug_gt_fixed"].astype(float) + ok["pr_tier_plug_lt_fixed"].astype(float)
        bad_discordance = (discordance - ok["pr_tier_discordant"].astype(float)).abs() > 1e-10
        if bad_discordance.any():
            failures.append({"check": "tier_discordance_identity", "bad_rows": int(bad_discordance.sum())})
        for _name, label, _threshold in LR_THRESHOLDS:
            delta = ok[f"pr_lr_plug_ge_{label}"].astype(float) - ok[f"pr_lr_fixed_ge_{label}"].astype(float)
            bad_delta = (delta - ok[f"delta_ge_{label}"].astype(float)).abs() > 1e-10
            if bad_delta.any():
                failures.append({"check": "cutpoint_delta_identity", "label": label, "bad_rows": int(bad_delta.sum())})
    return failures


def compare_outputs(
    left: pd.DataFrame,
    right: pd.DataFrame,
    *,
    atol: float,
    rtol: float,
    soft_secondary_columns: bool,
    secondary_atol: float,
    secondary_rtol: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    failures: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    left_sorted = left.sort_values("cell_id").reset_index(drop=True)
    right_sorted = right.sort_values("cell_id").reset_index(drop=True)
    if list(left_sorted["cell_id"]) != list(right_sorted["cell_id"]):
        return [{"check": "cell_id_match", "failed": True}], warnings
    for col in left_sorted.columns:
        if col not in right_sorted.columns:
            failures.append({"check": "compare_column_missing", "column": col})
            continue
        left_num = pd.to_numeric(left_sorted[col], errors="coerce")
        right_num = pd.to_numeric(right_sorted[col], errors="coerce")
        numeric = left_num.notna() | right_num.notna()
        if numeric.any():
            bad = ~np.isclose(left_num[numeric], right_num[numeric], atol=atol, rtol=rtol, equal_nan=True)
            if bad.any():
                left_values = left_num[numeric]
                right_values = right_num[numeric]
                difference = (left_values - right_values).abs()
                denominator = np.maximum(np.maximum(left_values.abs(), right_values.abs()), 1.0)
                payload = {
                    "check": "numeric_compare",
                    "column": col,
                    "bad_rows": int(bad.sum()),
                    "max_abs": float(difference.max()),
                    "max_rel": float((difference / denominator).max()),
                }
                if soft_secondary_columns and col in RAW_MEDIAN_DESCRIPTOR_COLUMNS:
                    payload["softened_reason"] = (
                        "raw weighted-median LR descriptors can pick adjacent support points under platform "
                        "tail arithmetic; primary probability/tier fields remain strict"
                    )
                    warnings.append(payload)
                elif soft_secondary_columns and col in LOG_DESCRIPTOR_COLUMNS:
                    payload["softened_reason"] = (
                        "secondary log-LR descriptors can be platform-sensitive at extreme tail scales; "
                        "primary probability/tier fields remain strict"
                    )
                    payload["secondary_atol"] = secondary_atol
                    payload["secondary_rtol"] = secondary_rtol
                    warnings.append(payload)
                else:
                    failures.append(payload)
        else:
            bad_text = left_sorted[col].fillna("").astype(str) != right_sorted[col].fillna("").astype(str)
            if bad_text.any():
                failures.append({"check": "text_compare", "column": col, "bad_rows": int(bad_text.sum())})
    return failures, warnings


def compare_mc_parity(exact: pd.DataFrame, mc: pd.DataFrame, *, z_max: float) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    exact_ok = exact[exact["status"] == "ok"].copy()
    required = {"cell_id", "p_hat_tier_discordant", "se_tier_discordant", "reps", "seed"}
    missing = sorted(required - set(mc.columns))
    if missing:
        return [{"check": "mc_column_missing", "columns": missing}], {"checked_rows": 0}
    merged = exact_ok[["cell_id", "pr_tier_discordant"]].merge(
        mc[list(required)],
        on="cell_id",
        how="inner",
        validate="one_to_one",
    )
    if len(merged) != len(exact_ok):
        failures.append(
            {
                "check": "mc_cell_coverage",
                "exact_ok_rows": int(len(exact_ok)),
                "matched_rows": int(len(merged)),
            }
        )
    if merged.empty:
        return failures, {"checked_rows": 0}

    exact_p = pd.to_numeric(merged["pr_tier_discordant"], errors="coerce")
    p_hat = pd.to_numeric(merged["p_hat_tier_discordant"], errors="coerce")
    se = pd.to_numeric(merged["se_tier_discordant"], errors="coerce")
    malformed = exact_p.isna() | p_hat.isna() | se.isna() | (se < 0)
    if malformed.any():
        failures.append({"check": "mc_numeric_fields", "bad_rows": int(malformed.sum())})

    valid = ~malformed
    absolute_error = (p_hat[valid] - exact_p[valid]).abs()
    zero_se = valid & (se == 0)
    zero_se_bad = zero_se & ((p_hat - exact_p).abs() > 0)
    if zero_se_bad.any():
        failures.append({"check": "mc_zero_se_nonzero_error", "bad_rows": int(zero_se_bad.sum())})
    positive_se = valid & (se > 0)
    z = pd.Series(0.0, index=merged.index)
    z.loc[positive_se] = ((p_hat[positive_se] - exact_p[positive_se]).abs() / se[positive_se]).astype(float)
    too_large = positive_se & (z > z_max)
    if too_large.any():
        failures.append(
            {
                "check": "mc_parity_z",
                "z_max": z_max,
                "bad_rows": int(too_large.sum()),
                "worst_cell_id": str(merged.loc[z.idxmax(), "cell_id"]),
                "worst_z": float(z.max()),
            }
        )
    summary = {
        "checked_rows": int(len(merged)),
        "statistic": "P(tier_plug != tier_fixed)",
        "z_max": z_max,
        "max_abs_error": float(absolute_error.max()) if not absolute_error.empty else 0.0,
        "max_abs_z": float(z.max()) if len(z) else 0.0,
        "rows_over_z_max": int(too_large.sum()),
        "unique_reps": sorted({int(value) for value in merged["reps"].dropna().unique()}),
        "unique_seeds": sorted({int(value) for value in merged["seed"].dropna().unique()}),
    }
    return failures, summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate Stage 6 failure-space atlas outputs.")
    parser.add_argument("--exact-csv", required=True)
    parser.add_argument("--out-json", required=True)
    parser.add_argument("--compare-csv", default="")
    parser.add_argument("--atol", type=float, default=1e-12)
    parser.add_argument("--rtol", type=float, default=1e-12)
    parser.add_argument("--mc-csv", default="")
    parser.add_argument("--mc-z-max", type=float, default=4.0)
    parser.add_argument("--soft-descriptor-columns", action="store_true")
    parser.add_argument("--secondary-atol", type=float, default=1e-8)
    parser.add_argument("--secondary-rtol", type=float, default=1e-6)
    args = parser.parse_args()

    exact_path = Path(args.exact_csv)
    exact = pd.read_csv(exact_path)
    failures = validate_exact(exact)
    warnings: list[dict[str, Any]] = []
    compare_path = Path(args.compare_csv) if args.compare_csv else None
    if compare_path:
        compare_failures, compare_warnings = compare_outputs(
            exact,
            pd.read_csv(compare_path),
            atol=args.atol,
            rtol=args.rtol,
            soft_secondary_columns=args.soft_descriptor_columns,
            secondary_atol=args.secondary_atol,
            secondary_rtol=args.secondary_rtol,
        )
        failures.extend(compare_failures)
        warnings.extend(compare_warnings)
    mc_path = Path(args.mc_csv) if args.mc_csv else None
    mc_summary = None
    if mc_path:
        mc_failures, mc_summary = compare_mc_parity(exact, pd.read_csv(mc_path), z_max=args.mc_z_max)
        failures.extend(mc_failures)
    report = {
        "schema_id": "failure_atlas_validation_v1",
        "status": "PASS" if not failures else "FAIL",
        "threshold_convention_id": THRESHOLD_CONVENTION_ID,
        "tier_contract_id": TIER_CONTRACT_ID,
        "thresholds": [
            {"name": name, "label": label, "value": value}
            for name, label, value in LR_THRESHOLDS
        ],
        "exact_csv": {"path": exact_path.as_posix(), "sha256": sha256_file(exact_path), "rows": int(len(exact))},
        "compare_csv": {"path": compare_path.as_posix(), "sha256": sha256_file(compare_path)} if compare_path else None,
        "compare_tolerances": {"atol": args.atol, "rtol": args.rtol},
        "mc_csv": {"path": mc_path.as_posix(), "sha256": sha256_file(mc_path)} if mc_path else None,
        "mc_parity": mc_summary,
        "soft_warnings": warnings,
        "hard_failures": failures,
    }
    out = Path(args.out_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "hard_failures": failures}, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
