#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.pipeline_common import load_json, write_json


GRID_LABELS = {
    "balanced": "Grid A",
    "imbalanced": "Grid B",
}
TRUTH_LABELS = {
    "alt_fixed": "alternative",
    "null_pi": "null",
    "paired": "paired",
}
THRESHOLDS = [
    ("supporting", "2_08", 2.08),
    ("moderate", "4_3", 4.3),
    ("strong", "18_7", 18.7),
    ("very_strong", "350", 350.0),
]


def wilson_bounds(successes: int, trials: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if trials <= 0:
        return float("nan"), float("nan")
    k = min(max(int(successes), 0), int(trials))
    n = int(trials)
    phat = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (phat + z2 / (2.0 * n)) / denom
    half_width = z * math.sqrt((phat * (1.0 - phat) + z2 / (4.0 * n)) / n) / denom
    return float(max(0.0, center - half_width)), float(min(1.0, center + half_width))


def ci_bounds(value: float, trials: int) -> tuple[float, float]:
    successes = int(round(float(value) * int(trials)))
    return wilson_bounds(successes, int(trials))


def ci_value_text(value: float) -> str:
    if 0.0 < abs(value) < 0.001:
        return f"{value:.6f}"
    return f"{value:.3f}"


def ci_text(value: float, trials: int) -> str:
    lo, hi = ci_bounds(value, trials)
    return f"[{ci_value_text(lo)}, {ci_value_text(hi)}]"


def grid_label(grid_id: str) -> str:
    return GRID_LABELS.get(grid_id, grid_id)


def threshold_label(name: str) -> str:
    return name.replace("_", " ")


def scalar_row(
    row: pd.Series,
    *,
    value_col: str,
    se_col: str | None = None,
    truth: str | None = None,
    include_median_ratio: bool = True,
) -> dict[str, object]:
    truth_value = truth if truth is not None else str(row["truth"])
    payload: dict[str, object] = {
        "grid_id": str(row["grid_id"]),
        "grid_label": grid_label(str(row["grid_id"])),
        "N1": int(row["N1"]),
        "N2": int(row["N2"]),
        "n": int(row["n"]),
        "x": float(row["x"]),
        "truth": truth_value,
        "truth_label": TRUTH_LABELS.get(truth_value, truth_value),
        "value": float(row[value_col]),
    }
    if include_median_ratio and "median_ratio" in row:
        payload["median_ratio"] = float(row["median_ratio"])
        payload["median_ratio_truth"] = truth_value
    if include_median_ratio and "median_ratio_alt" in row:
        payload["median_ratio"] = float(row["median_ratio_alt"])
        payload["median_ratio_truth"] = "alt_fixed"
    if se_col is not None:
        if "reps" not in row:
            raise KeyError("Wilson CI output requires a reps column")
        payload["se"] = float(row[se_col])
        payload["ci95"] = ci_text(float(row[value_col]), int(row["reps"]))
        payload["ci95_method"] = "Wilson score"
    return payload


def nearest_cell(df: pd.DataFrame, *, grid_id: str, truth: str, n: int, x_target: float) -> pd.Series:
    subset = df[(df["grid_id"] == grid_id) & (df["truth"] == truth) & (df["n"] == n)].copy()
    if subset.empty:
        raise KeyError(f"missing cell for {grid_id=} {truth=} {n=}")
    subset["distance"] = (subset["x"] - x_target).abs()
    return subset.sort_values(["distance", "x"]).iloc[0]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sweep-csv", required=True)
    parser.add_argument("--sweep-manifest", required=True)
    parser.add_argument("--decision-out", required=True)
    parser.add_argument("--metrics-dir", required=True)
    args = parser.parse_args()

    sweep_df = pd.read_csv(args.sweep_csv)
    manifest = load_json(args.sweep_manifest)
    metrics_dir = Path(args.metrics_dir)
    metrics_dir.mkdir(parents=True, exist_ok=True)
    Path(args.decision_out).parent.mkdir(parents=True, exist_ok=True)

    sweep_df["log2_median_ratio"] = np.log2(np.clip(sweep_df["median_ratio"], 2.0 ** -20, 2.0 ** 20))

    alt = (
        sweep_df[sweep_df["truth"] == "alt_fixed"][
            [
                "grid_id",
                "N1",
                "N2",
                "n",
                "x",
                "reps",
                "median_ratio",
                "pr_tier_plug_gt_fixed",
                "se_pr_tier_plug_gt_fixed",
            ]
        ]
        .rename(
            columns={
                "median_ratio": "median_ratio_alt",
                "pr_tier_plug_gt_fixed": "u_alt",
                "se_pr_tier_plug_gt_fixed": "se_u_alt",
            }
        )
        .reset_index(drop=True)
    )
    null = (
        sweep_df[sweep_df["truth"] == "null_pi"][
            ["grid_id", "N1", "N2", "n", "x", "reps", "pr_tier_plug_gt_fixed", "se_pr_tier_plug_gt_fixed"]
        ]
        .rename(
            columns={
                "pr_tier_plug_gt_fixed": "u_null",
                "se_pr_tier_plug_gt_fixed": "se_u_null",
            }
        )
        .reset_index(drop=True)
    )
    decision = alt.merge(null, on=["grid_id", "N1", "N2", "n", "x", "reps"])
    decision["net_lambda1"] = decision["u_alt"] - decision["u_null"]
    decision["net_lambda10"] = decision["u_alt"] - 10.0 * decision["u_null"]
    decision["se_net_lambda1"] = np.sqrt(decision["se_u_alt"] ** 2 + decision["se_u_null"] ** 2)
    decision.sort_values(["grid_id", "x", "n"]).to_csv(args.decision_out, index=False)

    params = {
        "reps": int(manifest["reps"]),
        "seed": int(manifest["seed"]),
        "n_value_count": int(manifest["grid_shape"]["n_values"]),
        "x_value_count": int(manifest["grid_shape"]["x_values"]),
        "cells_per_grid_truth": int(manifest["grid_shape"]["cells_per_grid_truth"]),
        "grid_count": int(manifest["grid_shape"]["grid_count"]),
        "truth_count": int(manifest["grid_shape"]["truth_count"]),
        "total_cells": int(manifest["grid_shape"]["total_cells"]),
        "gridA_N1": int(manifest["grids"][0]["N1"]),
        "gridA_N2": int(manifest["grids"][0]["N2"]),
        "gridB_N1": int(manifest["grids"][1]["N1"]),
        "gridB_N2": int(manifest["grids"][1]["N2"]),
        "supporting_cutpoint": 2.08,
        "moderate_cutpoint": 4.3,
        "strong_cutpoint": 18.7,
        "vstrong_cutpoint": 350.0,
    }
    write_json(metrics_dir / "params.json", params)

    top_u_alt = alt.sort_values("u_alt", ascending=False).head(5)
    top_u_null = decision.sort_values("u_null", ascending=False).head(5)

    tier_summary = {
        "top_u_alt_rows": [
            scalar_row(row, value_col="u_alt", se_col="se_u_alt", truth="alt_fixed")
            for _, row in top_u_alt.iterrows()
        ],
        "maxima_by_cutpoint": {},
        "example_gridA_n103_x2": scalar_row(
            nearest_cell(sweep_df, grid_id="balanced", truth="alt_fixed", n=103, x_target=2.0),
            value_col="pr_tier_plug_gt_fixed",
            se_col="se_pr_tier_plug_gt_fixed",
        ),
        "overall_max": scalar_row(
            alt.sort_values("u_alt", ascending=False).iloc[0],
            value_col="u_alt",
            se_col="se_u_alt",
            truth="alt_fixed",
        ),
    }
    for threshold_name, label, threshold_value in THRESHOLDS:
        value_col = f"pr_upgrade_ge_{label}"
        se_col = f"se_pr_upgrade_ge_{label}"
        row = sweep_df[sweep_df["truth"] == "alt_fixed"].sort_values(value_col, ascending=False).iloc[0]
        payload = scalar_row(row, value_col=value_col, se_col=se_col)
        payload["cutpoint_name"] = threshold_name
        payload["cutpoint_value"] = threshold_value
        payload["cutpoint_label"] = threshold_label(threshold_name)
        tier_summary["maxima_by_cutpoint"][threshold_name] = payload
    write_json(metrics_dir / "tier_distortion_summary.json", tier_summary)

    null_summary = {
        "top_u_null_rows": [
            scalar_row(
                row,
                value_col="u_null",
                se_col="se_u_null",
                truth="null_pi",
                include_median_ratio=False,
            )
            for _, row in top_u_null.iterrows()
        ],
        "maxima_by_cutpoint": {},
        "overall_max": scalar_row(
            decision.sort_values("u_null", ascending=False).iloc[0],
            value_col="u_null",
            se_col="se_u_null",
            truth="null_pi",
            include_median_ratio=False,
        ),
    }
    for threshold_name, label, threshold_value in THRESHOLDS:
        value_col = f"pr_upgrade_ge_{label}"
        se_col = f"se_pr_upgrade_ge_{label}"
        row = sweep_df[sweep_df["truth"] == "null_pi"].sort_values(value_col, ascending=False).iloc[0]
        payload = scalar_row(row, value_col=value_col, se_col=se_col)
        payload["cutpoint_name"] = threshold_name
        payload["cutpoint_value"] = threshold_value
        payload["cutpoint_label"] = threshold_label(threshold_name)
        null_summary["maxima_by_cutpoint"][threshold_name] = payload
    write_json(metrics_dir / "null_side_summary.json", null_summary)

    geometry_example_a = nearest_cell(sweep_df, grid_id="balanced", truth="alt_fixed", n=103, x_target=2.0)
    geometry_example_b = nearest_cell(sweep_df, grid_id="imbalanced", truth="alt_fixed", n=103, x_target=2.0)
    alt_mask = sweep_df["truth"] == "alt_fixed"
    lr_geometry = {
        "median_ratio_min": float(sweep_df.loc[alt_mask, "median_ratio"].min()),
        "median_ratio_max": float(sweep_df.loc[alt_mask, "median_ratio"].max()),
        "log2_median_ratio_max": float(sweep_df.loc[alt_mask, "log2_median_ratio"].max()),
        "log2_median_ratio_min": float(sweep_df.loc[alt_mask, "log2_median_ratio"].min()),
        "example_gridA_n103_x2": {
            **scalar_row(geometry_example_a, value_col="pr_tier_plug_gt_fixed", se_col="se_pr_tier_plug_gt_fixed"),
            "median_ratio": float(geometry_example_a["median_ratio"]),
            "log2_median_ratio": float(geometry_example_a["log2_median_ratio"]),
        },
        "example_gridB_n103_x2": {
            **scalar_row(geometry_example_b, value_col="pr_tier_plug_gt_fixed", se_col="se_pr_tier_plug_gt_fixed"),
            "median_ratio": float(geometry_example_b["median_ratio"]),
            "log2_median_ratio": float(geometry_example_b["log2_median_ratio"]),
        },
    }
    write_json(metrics_dir / "lr_geometry_summary.json", lr_geometry)

    net_example = decision[(decision["grid_id"] == "balanced") & (decision["n"] == 103)].copy()
    net_example["distance"] = (net_example["x"] - 2.0).abs()
    net_example_row = net_example.sort_values(["distance", "x"]).iloc[0]
    net_negative = decision[decision["net_lambda1"] < 0.0]
    net_summary = {
        "overall_max": {
            **scalar_row(
                decision.sort_values("net_lambda1", ascending=False).iloc[0],
                value_col="net_lambda1",
                se_col="se_net_lambda1",
                truth="paired",
                include_median_ratio=False,
            ),
            "u_alt": float(decision.sort_values("net_lambda1", ascending=False).iloc[0]["u_alt"]),
            "u_null": float(decision.sort_values("net_lambda1", ascending=False).iloc[0]["u_null"]),
        },
        "example_gridA_n103_x2": {
            **scalar_row(
                net_example_row,
                value_col="net_lambda1",
                se_col="se_net_lambda1",
                truth="paired",
                include_median_ratio=False,
            ),
            "u_alt": float(net_example_row["u_alt"]),
            "u_null": float(net_example_row["u_null"]),
            "net_lambda10": float(net_example_row["net_lambda10"]),
        },
        "zero_cell_count": int((decision["net_lambda1"] == 0.0).sum()),
        "zero_cell_share": float((decision["net_lambda1"] == 0.0).mean()),
        "negative_cell_count": int((decision["net_lambda1"] < 0.0).sum()),
        "negative_cell_share": float((decision["net_lambda1"] < 0.0).mean()),
        "most_negative": float(decision["net_lambda1"].min()),
        "rows": int(len(decision)),
    }
    if not net_negative.empty:
        net_summary["most_negative_cell"] = {
            **scalar_row(
                net_negative.sort_values("net_lambda1").iloc[0],
                value_col="net_lambda1",
                se_col="se_net_lambda1",
                truth="paired",
                include_median_ratio=False,
            ),
            "u_alt": float(net_negative.sort_values("net_lambda1").iloc[0]["u_alt"]),
            "u_null": float(net_negative.sort_values("net_lambda1").iloc[0]["u_null"]),
        }
    write_json(metrics_dir / "net_distortion_summary.json", net_summary)

    alt_control = (
        sweep_df[
            (sweep_df["truth"] == "alt_fixed")
            & (sweep_df["x"] <= 1.25)
            & (sweep_df["n"] >= 30)
            & (sweep_df["pr_tier_plug_gt_fixed"] == 0.0)
            & (sweep_df["pr_upgrade_ge_4_3"] == 0.0)
        ]
        .assign(control_score=lambda frame: np.abs(np.log2(frame["median_ratio"])))
        .sort_values("control_score")
        .iloc[0]
    )
    alt_hot = (
        sweep_df[sweep_df["truth"] == "alt_fixed"]
        .merge(decision[["grid_id", "n", "x", "net_lambda1"]], on=["grid_id", "n", "x"])
        .query("x <= 4.5")
        .sort_values("net_lambda1", ascending=False)
        .iloc[0]
    )
    null_hot = (
        sweep_df[(sweep_df["truth"] == "null_pi") & (sweep_df["grid_id"] == "imbalanced")]
        .sort_values("pr_tier_plug_gt_fixed", ascending=False)
        .iloc[0]
    )
    replicate_summary = {
        "seed": 20260410,
        "reps_per_cell": 30000,
        "alt_control": scalar_row(alt_control, value_col="pr_tier_plug_gt_fixed", se_col="se_pr_tier_plug_gt_fixed"),
        "alt_hot": scalar_row(alt_hot, value_col="pr_tier_plug_gt_fixed", se_col="se_pr_tier_plug_gt_fixed"),
        "null_hot": scalar_row(null_hot, value_col="pr_tier_plug_gt_fixed", se_col="se_pr_tier_plug_gt_fixed"),
    }
    write_json(metrics_dir / "replicate_divergence_summary.json", replicate_summary)

    pi = sweep_df["N1"] / (sweep_df["N1"] + sweep_df["N2"])
    n_total = sweep_df["N1"] + sweep_df["N2"]
    residual = sweep_df["mean_leak"] + (sweep_df["mean_a"] - sweep_df["n"] * pi) / (n_total - sweep_df["n"])
    leak_summary = {
        "max_abs_residual": float(np.abs(residual).max()),
        "mean_residual": float(residual.mean()),
    }
    write_json(metrics_dir / "leak_residual_summary.json", leak_summary)

    def ranked_rows(
        sort_col: str,
        value_col: str,
        se_col: str,
        *,
        truth: str,
        include_median_ratio: bool = True,
    ) -> list[dict[str, object]]:
        frame = decision.sort_values(sort_col, ascending=False).head(12)
        rows: list[dict[str, object]] = []
        for _, row in frame.iterrows():
            payload = scalar_row(
                row,
                value_col=value_col,
                se_col=se_col,
                truth=truth,
                include_median_ratio=include_median_ratio,
            )
            payload["u_alt"] = float(row["u_alt"])
            payload["u_null"] = float(row["u_null"])
            payload["net_lambda1"] = float(row["net_lambda1"])
            rows.append(payload)
        return rows

    worst_regimes = {
        "alt_top12": ranked_rows("u_alt", "u_alt", "se_u_alt", truth="alt_fixed"),
        "null_top12": ranked_rows("u_null", "u_null", "se_u_null", truth="null_pi"),
        "net_top12": ranked_rows(
            "net_lambda1", "net_lambda1", "se_net_lambda1", truth="paired"
        ),
    }
    write_json(metrics_dir / "worst_regimes_summary.json", worst_regimes)


if __name__ == "__main__":
    main()
