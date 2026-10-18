#!/usr/bin/env python3
# ruff: noqa: E402
from __future__ import annotations

import argparse
import math
from pathlib import Path
import re
import sys
from typing import Any

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline.delta_EP_kernel import delta_EP_kernel
from scripts.pipeline_common import LN10, write_json

DEFAULT_RUNS = ("locked_dyad_stage8", "full_panel_stage8")
GRANULARITY_FILES = {
    "variant_level": "scored_variant_wide.csv",
    "class_burden": "scored_burden_wide.csv",
}
REPLAY_FIELDS = ("EP_p", "EP_f", "log10_LR_p", "log10_LR_f")
METHOD_TARGET_PATTERN = re.compile(
    r"(^target_or_(?:p|f|plug|plugin|leaky|fixed|fixed_margin)_|"
    r"^target_or_.*_(?:p|f|plug|plugin|leaky|fixed|fixed_margin)$)"
)


def discover_policies(columns: pd.Index) -> list[str]:
    policies: list[str] = []
    for column in columns:
        if not column.startswith("target_or_"):
            continue
        policy = column.removeprefix("target_or_")
        required = [f"{field}_{policy}" for field in REPLAY_FIELDS]
        if all(item in columns for item in required):
            policies.append(policy)
    return sorted(set(policies))


def _float_equal(actual: Any, expected: float, *, atol: float) -> bool:
    actual_f = float(actual) if actual is not None and not pd.isna(actual) else math.nan
    if math.isnan(actual_f) and math.isnan(expected):
        return True
    return bool(np.isclose(actual_f, expected, rtol=0.0, atol=atol, equal_nan=True))


def _expected_values(row: pd.Series, policy: str) -> dict[str, float]:
    target = row.get(f"target_or_{policy}", math.nan)
    target_f = float(target) if target is not None and not pd.isna(target) else math.nan
    if not math.isfinite(target_f) or target_f <= 0.0:
        return {field: math.nan for field in REPLAY_FIELDS}

    result = delta_EP_kernel(
        int(row["a"]),
        int(row["b"]),
        int(row["N1"]),
        int(row["N2"]),
        target_f,
    )
    log_lr_p = float(np.asarray(result["plug_in_logLR"]).item())
    log_lr_f = float(np.asarray(result["fixed_logLR"]).item())
    return {
        "EP_p": float(np.asarray(result["plug_in_EP"]).item()),
        "EP_f": float(np.asarray(result["fixed_EP"]).item()),
        "log10_LR_p": log_lr_p / LN10 if math.isfinite(log_lr_p) else math.nan,
        "log10_LR_f": log_lr_f / LN10 if math.isfinite(log_lr_f) else math.nan,
    }


def audit_frame(  # noqa: C901
    df: pd.DataFrame,
    *,
    run_name: str,
    granularity: str,
    atol: float,
) -> dict[str, Any]:
    required_count_cols = {"a", "b", "c", "d", "N1", "N2"}
    missing_count_cols = sorted(required_count_cols - set(df.columns))
    suspicious_targets = sorted(
        col for col in df.columns if col.startswith("target_or_") and METHOD_TARGET_PATTERN.search(col)
    )
    policies = discover_policies(df.columns)

    by_policy: dict[str, Any] = {}
    sample_mismatches: list[dict[str, Any]] = []
    total_mismatches = 0
    replayed_cells = 0

    if not missing_count_cols:
        for policy in policies:
            field_mismatch_counts = dict.fromkeys(REPLAY_FIELDS, 0)
            target_col = f"target_or_{policy}"
            nonmissing_targets = 0
            positive_targets = 0
            for row_index, row in df.iterrows():
                target = row.get(target_col, math.nan)
                if target is not None and not pd.isna(target):
                    nonmissing_targets += 1
                    if float(target) > 0.0:
                        positive_targets += 1
                expected = _expected_values(row, policy)
                replayed_cells += 1
                for field in REPLAY_FIELDS:
                    actual = row.get(f"{field}_{policy}", math.nan)
                    if not _float_equal(actual, expected[field], atol=atol):
                        field_mismatch_counts[field] += 1
                        total_mismatches += 1
                        if len(sample_mismatches) < 20:
                            sample_mismatches.append(
                                {
                                    "run": run_name,
                                    "granularity": granularity,
                                    "row_index": int(row_index),
                                    "policy": policy,
                                    "field": field,
                                    "target_column": target_col,
                                    "actual": None if pd.isna(actual) else float(actual),
                                    "expected": None if pd.isna(expected[field]) else float(expected[field]),
                                }
                            )
            by_policy[policy] = {
                "target_column": target_col,
                "row_count": int(len(df)),
                "target_nonmissing_count": int(nonmissing_targets),
                "target_positive_count": int(positive_targets),
                "replayed_cells": int(len(df)),
                "field_mismatch_counts": field_mismatch_counts,
                "mismatch_total": int(sum(field_mismatch_counts.values())),
                "invariant": (
                    "EP_p, EP_f, log10_LR_p, and log10_LR_f replay from the "
                    f"same scalar {target_col}."
                ),
            }

    hard_failures: list[str] = []
    if missing_count_cols:
        hard_failures.append(
            f"{run_name}/{granularity} missing count columns: {', '.join(missing_count_cols)}"
        )
    if suspicious_targets:
        hard_failures.append(
            f"{run_name}/{granularity} has method-specific target columns: "
            + ", ".join(suspicious_targets)
        )
    if not policies:
        hard_failures.append(f"{run_name}/{granularity} has no discoverable target policies")
    if total_mismatches:
        hard_failures.append(
            f"{run_name}/{granularity} has {total_mismatches} same-target replay mismatches"
        )

    return {
        "status": "PASS" if not hard_failures else "FAIL",
        "run": run_name,
        "granularity": granularity,
        "row_count": int(len(df)),
        "policies": policies,
        "missing_count_columns": missing_count_cols,
        "method_specific_target_columns": suspicious_targets,
        "replayed_policy_cells": int(replayed_cells),
        "mismatch_total": int(total_mismatches),
        "sample_mismatches": sample_mismatches,
        "hard_failures": hard_failures,
        "by_policy": by_policy,
    }


def audit_stage8_target_policy_invariant(
    *,
    stage8_root: Path,
    runs: tuple[str, ...],
    atol: float,
) -> dict[str, Any]:
    by_run: dict[str, Any] = {}
    hard_failures: list[str] = []
    scanned_tables = 0
    replayed_cells = 0
    mismatch_total = 0
    method_specific_target_columns: list[str] = []

    for run_name in runs:
        run_root = stage8_root / run_name
        by_run[run_name] = {}
        for granularity, filename in GRANULARITY_FILES.items():
            path = run_root / filename
            if not path.exists():
                continue
            df = pd.read_csv(path, low_memory=False)
            scanned_tables += 1
            table_report = audit_frame(
                df,
                run_name=run_name,
                granularity=granularity,
                atol=atol,
            )
            by_run[run_name][granularity] = table_report
            replayed_cells += int(table_report["replayed_policy_cells"])
            mismatch_total += int(table_report["mismatch_total"])
            method_specific_target_columns.extend(table_report["method_specific_target_columns"])
            hard_failures.extend(table_report["hard_failures"])

    if scanned_tables == 0:
        hard_failures.append(f"no Stage 8 scored wide tables found under {stage8_root}")

    return {
        "schema_id": "stage8_target_policy_invariant_v1",
        "status": "PASS" if not hard_failures else "FAIL",
        "hard_fail_count": len(hard_failures),
        "hard_failures": hard_failures,
        "stage8_root": stage8_root.as_posix(),
        "runs": list(runs),
        "invariant": (
            "For every discovered target-OR policy, stored plug-in and fixed-margin "
            "method outputs must replay from the same target_or_{policy} scalar; "
            "method-specific target columns are forbidden."
        ),
        "summary": {
            "scanned_tables": int(scanned_tables),
            "replayed_policy_cells": int(replayed_cells),
            "mismatch_total": int(mismatch_total),
            "method_specific_target_column_count": int(len(set(method_specific_target_columns))),
        },
        "by_run": by_run,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit Stage 8 same-target policy invariant.")
    parser.add_argument("--stage8-root", type=Path, default=Path("runs/stage8-panel32"))
    parser.add_argument("--run", action="append", default=[], help="Stage 8 run directory name. Repeatable.")
    parser.add_argument("--atol", type=float, default=1e-9)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    report = audit_stage8_target_policy_invariant(
        stage8_root=args.stage8_root,
        runs=tuple(args.run) if args.run else DEFAULT_RUNS,
        atol=args.atol,
    )
    write_json(args.out, report)
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
