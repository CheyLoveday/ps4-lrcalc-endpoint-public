#!/usr/bin/env python3
"""Describe the numerical-hardening delta for the declared exact atlas.

The comparison intentionally preserves the historical calculation only inside
this audit: production scoring imports the shared stable fixed-boundary and
log-tail implementations.  The report records (rather than conceals) any
change in a support-point tier, a cell probability, or a manuscript-displayed
summary caused by the correction.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.special import betainc, betaincc

from scripts.heavy.failure_atlas_exact import (
    binomial_pmf,
    fixed_boundary_x,
    pi_boundary,
    plug_boundary_null,
    plug_boundary_x,
)
from scripts.pipeline.beta_tails import beta_log_lr
from scripts.pipeline.evidence_thresholds import tier_from_log_lr, tier_from_lr
from scripts.pipeline_common import sha256_file, write_json

EPS = np.finfo(float).tiny
PROBABILITY_FIELDS = (
    "pr_tier_discordant",
    "pr_tier_plug_gt_fixed",
    "pr_tier_plug_lt_fixed",
    "pr_positive_tier_discordant",
)


def legacy_fixed_boundary_x(x: float, n1: int, n2: int, n: int) -> float:
    """Pre-hardening quadratic evaluation, retained solely for the audit."""

    if x <= 0:
        raise ValueError("target OR threshold x must be positive")
    if np.isclose(x, 1.0):
        return n1 / (n1 + n2)
    a_coef = n * (x - 1.0)
    b_coef = -(x * (n1 + n) + n2 - n)
    c_coef = x * n1
    disc = b_coef * b_coef - 4.0 * a_coef * c_coef
    if disc < 0:
        raise ValueError(f"negative fixed-boundary discriminant: {disc}")
    root = (-b_coef - math.sqrt(disc)) / (2.0 * a_coef)
    if 0.0 <= root <= 1.0:
        return float(root)
    alternate = (-b_coef + math.sqrt(disc)) / (2.0 * a_coef)
    if 0.0 <= alternate <= 1.0:
        return float(alternate)
    raise ValueError(f"no admissible fixed-boundary root for {(x, n1, n2, n)}")


def legacy_log_lr(a: np.ndarray, n: int, p0: np.ndarray, px: np.ndarray) -> np.ndarray:
    alpha = a + 1.0
    beta = n - a + 1.0
    lower = np.clip(betainc(alpha, beta, p0), EPS, 1.0)
    upper = np.clip(betaincc(alpha, beta, px), EPS, 1.0)
    return np.log(upper) - np.log(lower)


def support_tier_delta(row: dict[str, str]) -> dict[str, Any]:
    n1 = int(row["N1"])
    n2 = int(row["N2"])
    n = int(row["n"])
    x = float(row["x"])
    a = np.arange(n + 1, dtype=np.float64)
    pi = pi_boundary(n1, n2)
    old_px = legacy_fixed_boundary_x(x, n1, n2, n)
    new_px = fixed_boundary_x(x, n1, n2, n)
    p0_fixed = np.full_like(a, pi)
    old_fixed_tier = tier_from_lr(
        np.exp(legacy_log_lr(a, n, p0_fixed, np.full_like(a, old_px)))
    )
    new_fixed_tier = tier_from_log_lr(
        beta_log_lr(a + 1.0, n - a + 1.0, np.full_like(a, new_px), p0_fixed)["log_lr"]
    )
    p0_plug = plug_boundary_null(n1, n2, n, a)
    px_plug = plug_boundary_x(x, n1, n2, n, a)
    old_plug_tier = tier_from_lr(np.exp(legacy_log_lr(a, n, p0_plug, px_plug)))
    new_plug_tier = tier_from_log_lr(
        beta_log_lr(a + 1.0, n - a + 1.0, px_plug, p0_plug)["log_lr"]
    )
    fixed_changed = old_fixed_tier != new_fixed_tier
    plug_changed = old_plug_tier != new_plug_tier
    truth = row["truth"]
    p_true = pi if truth == "null_pi" else new_px
    weights = binomial_pmf(n, p_true)
    return {
        "cell_id": row["cell_id"],
        "support_size": int(n + 1),
        "fixed_tier_changed_support_points": int(fixed_changed.sum()),
        "plug_tier_changed_support_points": int(plug_changed.sum()),
        "any_tier_changed_support_points": int((fixed_changed | plug_changed).sum()),
        "probability_mass_at_any_changed_support_point": float(weights[fixed_changed | plug_changed].sum()),
        "legacy_fixed_boundary": old_px,
        "hardened_fixed_boundary": new_px,
    }


def extrema(df: pd.DataFrame, field: str) -> dict[str, Any]:
    value = pd.to_numeric(df[field], errors="coerce")
    max_value = value.max()
    matched = df.loc[value.eq(max_value), ["cell_id", "N1", "N2", "n", "x", "truth"]]
    return {
        "value": float(max_value),
        "cells": json.loads(matched.to_json(orient="records")),
    }


def displayed_summary(df: pd.DataFrame) -> dict[str, Any]:
    discordance = pd.to_numeric(df["pr_tier_discordant"], errors="coerce")
    has_positive_sensitivity = "pr_positive_tier_discordant" in df
    positive = pd.to_numeric(df["pr_positive_tier_discordant"], errors="coerce") if has_positive_sensitivity else None
    return {
        "nonzero_signed_tier_discordance_cells": int((discordance > 0).sum()),
        "cells_ge_5_percent": int((discordance >= 0.05).sum()),
        "cells_ge_10_percent": int((discordance >= 0.10).sum()),
        "positive_evidence_only_discordance_cells": (
            int((positive > 0).sum()) if positive is not None else None
        ),
        "max_signed_tier_discordance": extrema(df, "pr_tier_discordant"),
        "max_upgrade_probability": extrema(df, "pr_tier_plug_gt_fixed"),
        "max_downgrade_probability": extrema(df, "pr_tier_plug_lt_fixed"),
    }


def compare_cells(before: pd.DataFrame, after: pd.DataFrame) -> dict[str, Any]:
    merged = before.merge(after, on="cell_id", suffixes=("_before", "_after"), validate="one_to_one")
    results: dict[str, Any] = {}
    for field in PROBABILITY_FIELDS:
        if f"{field}_before" not in merged or f"{field}_after" not in merged:
            continue
        delta = pd.to_numeric(merged[f"{field}_after"], errors="coerce") - pd.to_numeric(
            merged[f"{field}_before"], errors="coerce"
        )
        changed = delta.abs() > 1e-15
        samples = merged.loc[
            changed,
            ["cell_id", "N1_after", "N2_after", "n_after", "x_after", "truth_after"],
        ].copy()
        samples["delta"] = delta[changed]
        samples = samples.assign(_abs_delta=samples["delta"].abs()).sort_values(
            ["_abs_delta", "cell_id"], ascending=[False, True], kind="mergesort"
        )
        samples = samples.drop(columns="_abs_delta")
        results[field] = {
            "changed_cells": int(changed.sum()),
            "max_absolute_delta": float(delta.abs().max()),
            "sample": json.loads(samples.head(20).to_json(orient="records", double_precision=15)),
        }
    return results


def read_plan(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan-csv", required=True, type=Path)
    parser.add_argument("--before-csv", required=True, type=Path)
    parser.add_argument(
        "--before-reference",
        required=True,
        help="Stable non-local provenance label for the baseline CSV.",
    )
    parser.add_argument("--after-csv", required=True, type=Path)
    parser.add_argument("--before-source-commit", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    before = pd.read_csv(args.before_csv)
    after = pd.read_csv(args.after_csv)
    if len(before) != len(after):
        raise ValueError(f"row count changed: before={len(before)} after={len(after)}")
    plan_rows = read_plan(args.plan_csv)
    support = [support_tier_delta(row) for row in plan_rows]
    affected = [entry for entry in support if entry["any_tier_changed_support_points"]]
    report = {
        "schema_id": "exact_atlas_numerical_hardening_comparison_v1",
        "baseline": {
            "source_commit": args.before_source_commit,
            "exact_csv": args.before_reference,
            "sha256": sha256_file(args.before_csv),
        },
        "hardened": {
            "exact_csv": args.after_csv.as_posix(),
            "sha256": sha256_file(args.after_csv),
        },
        "support_point_tier_changes": {
            "cells_with_any_changed_support_point": len(affected),
            "fixed_tier_changed_support_points": sum(
                entry["fixed_tier_changed_support_points"] for entry in support
            ),
            "plug_tier_changed_support_points": sum(
                entry["plug_tier_changed_support_points"] for entry in support
            ),
            "any_tier_changed_support_points": sum(
                entry["any_tier_changed_support_points"] for entry in support
            ),
            "sample": affected[:50],
        },
        "cell_probability_changes": compare_cells(before, after),
        "extrema": {
            "before": displayed_summary(before),
            "after": displayed_summary(after),
        },
        "displayed_result_changes": {
            "before": displayed_summary(before),
            "after": displayed_summary(after),
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, report)
    print(
        json.dumps(
            {
                "status": "PASS",
                "changed_support_points": report["support_point_tier_changes"]["any_tier_changed_support_points"],
                "changed_probability_fields": {
                    key: value["changed_cells"]
                    for key, value in report["cell_probability_changes"].items()
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
