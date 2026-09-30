#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

from scripts.pipeline.evidence_thresholds import THRESHOLD_CONVENTION_ID, TIER_CONTRACT_ID
from scripts.pipeline_common import sha256_file

THRESHOLDS = (0.0, 0.001, 0.01, 0.05, 0.10)


def group_summary(df: pd.DataFrame, columns: list[str]) -> list[dict[str, Any]]:
    grouped = []
    for keys, sub in df.groupby(columns, dropna=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        payload = {column: key for column, key in zip(columns, keys)}
        payload.update(
            {
                "rows": int(len(sub)),
                "nonzero_discordance_cells": int((sub["pr_tier_discordant"] > 0).sum()),
                "cells_ge_0_01": int((sub["pr_tier_discordant"] >= 0.01).sum()),
                "cells_ge_0_05": int((sub["pr_tier_discordant"] >= 0.05).sum()),
                "cells_ge_0_10": int((sub["pr_tier_discordant"] >= 0.10).sum()),
                "max_tier_discordance": float(sub["pr_tier_discordant"].max()),
                "positive_tier_discordance_cells": int(
                    (sub["pr_positive_tier_discordant"] > 0).sum()
                ),
                "max_positive_tier_discordance": float(
                    sub["pr_positive_tier_discordant"].max()
                ),
                "max_upgrade_probability": float(sub["pr_tier_plug_gt_fixed"].max()),
                "max_downgrade_probability": float(sub["pr_tier_plug_lt_fixed"].max()),
            }
        )
        grouped.append(payload)
    return sorted(grouped, key=lambda row: tuple(str(row[column]) for column in columns))


def validate_summary_inputs(df: pd.DataFrame) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    probability_cols = [col for col in df.columns if col.startswith("pr_") or col == "probability_mass"]
    for col in probability_cols:
        bad = (df[col] < -1e-10) | (df[col] > 1.0 + 1e-10)
        if bad.any():
            failures.append({"check": "probability_range", "column": col, "bad_rows": int(bad.sum())})
    identity = (df["pr_tier_plug_gt_fixed"] + df["pr_tier_plug_lt_fixed"] - df["pr_tier_discordant"]).abs()
    if (identity > 1e-10).any():
        failures.append({"check": "tier_discordance_identity", "bad_rows": int((identity > 1e-10).sum())})
    positive_exceeds_any = (
        df["pr_positive_tier_discordant"] - df["pr_tier_discordant"] > 1e-10
    )
    if positive_exceeds_any.any():
        failures.append(
            {
                "check": "positive_tier_discordance_subset",
                "bad_rows": int(positive_exceeds_any.sum()),
            }
        )
    if (df["status"] != "ok").any():
        failures.append({"check": "unsupported_or_failed_rows_present", "bad_rows": int((df["status"] != "ok").sum())})
    return failures


def top_cells(df: pd.DataFrame, *, top_n: int) -> list[dict[str, Any]]:
    columns = [
        "cell_id",
        "grid_id",
        "N1",
        "N2",
        "n",
        "x",
        "truth",
        "pr_tier_discordant",
        "pr_positive_tier_discordant",
        "pr_tier_plug_gt_fixed",
        "pr_tier_plug_lt_fixed",
        "mean_log_ratio",
        "median_ratio",
    ]
    ordered = df.sort_values("pr_tier_discordant", ascending=False).head(top_n)
    return json.loads(ordered[columns].to_json(orient="records"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize a Stage 6 exact failure-space atlas output.")
    parser.add_argument("--exact-csv", required=True)
    parser.add_argument("--exact-manifest", default="")
    parser.add_argument("--out-json", required=True)
    parser.add_argument("--validation-json", default="")
    parser.add_argument("--top-n", type=int, default=20)
    args = parser.parse_args()

    exact_path = Path(args.exact_csv)
    df = pd.read_csv(exact_path)
    exact_manifest_path = Path(args.exact_manifest) if args.exact_manifest else None
    exact_manifest = (
        json.loads(exact_manifest_path.read_text(encoding="utf-8"))
        if exact_manifest_path
        else None
    )
    numeric_cols = [
        "N1",
        "N2",
        "n",
        "x",
        "probability_mass",
        "pr_tier_plug_gt_fixed",
        "pr_tier_plug_lt_fixed",
        "pr_tier_discordant",
        "pr_positive_tier_discordant",
        "mean_log_ratio",
        "median_ratio",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    failures = validate_summary_inputs(df)
    validation = None
    if args.validation_json:
        validation_path = Path(args.validation_json)
        validation = json.loads(validation_path.read_text(encoding="utf-8"))
        if validation.get("status") != "PASS":
            failures.append({"check": "validation_status", "status": validation.get("status")})

    nonzero = df[df["pr_tier_discordant"] > 0]
    report = {
        "schema_id": "failure_atlas_summary_v1",
        "status": "PASS" if not failures else "FAIL",
        "hard_failures": failures,
        "source": {
            "exact_csv": exact_path.as_posix(),
            "exact_sha256": sha256_file(exact_path),
            "exact_manifest": exact_manifest_path.as_posix() if exact_manifest_path else None,
            "exact_manifest_sha256": sha256_file(exact_manifest_path) if exact_manifest_path else None,
            "validation_json": args.validation_json or None,
        },
        "threshold_convention_id": THRESHOLD_CONVENTION_ID,
        "tier_contract_id": TIER_CONTRACT_ID,
        "thresholds": exact_manifest.get("thresholds") if exact_manifest else None,
        "rows": int(len(df)),
        "ok_rows": int((df["status"] == "ok").sum()),
        "unsupported_rows": int((df["status"] != "ok").sum()),
        "axis_cardinality": {
            "grid_id": int(df["grid_id"].nunique()),
            "truth": int(df["truth"].nunique()),
            "n": int(df["n"].nunique()),
            "x": int(df["x"].nunique()),
        },
        "threshold_counts": {
            f"cells_ge_{str(threshold).replace('.', '_')}": int((df["pr_tier_discordant"] >= threshold).sum())
            for threshold in THRESHOLDS
        },
        "direction_summary": {
            "nonzero_discordance_cells": int(len(nonzero)),
            "zero_discordance_cells": int((df["pr_tier_discordant"] == 0).sum()),
            "cells_with_upgrade_probability": int((df["pr_tier_plug_gt_fixed"] > 0).sum()),
            "cells_with_downgrade_probability": int((df["pr_tier_plug_lt_fixed"] > 0).sum()),
            "cells_with_both_upgrade_and_downgrade_probability": int(
                ((df["pr_tier_plug_gt_fixed"] > 0) & (df["pr_tier_plug_lt_fixed"] > 0)).sum()
            ),
            "positive_tier_discordance_cells": int(
                (df["pr_positive_tier_discordant"] > 0).sum()
            ),
            "max_tier_discordance": float(df["pr_tier_discordant"].max()),
            "max_positive_tier_discordance": float(
                df["pr_positive_tier_discordant"].max()
            ),
            "max_upgrade_probability": float(df["pr_tier_plug_gt_fixed"].max()),
            "max_downgrade_probability": float(df["pr_tier_plug_lt_fixed"].max()),
        },
        "by_truth": group_summary(df, ["truth"]),
        "by_grid": group_summary(df, ["grid_id"]),
        "by_grid_truth": group_summary(df, ["grid_id", "truth"]),
        "top_cells": top_cells(df, top_n=args.top_n),
        "validation_soft_warning_count": len(validation.get("soft_warnings", [])) if validation else None,
    }
    out = Path(args.out_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "rows": report["rows"], "hard_failures": failures}, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
