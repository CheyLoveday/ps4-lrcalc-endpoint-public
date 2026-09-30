#!/usr/bin/env python3
from __future__ import annotations

import argparse
from collections.abc import Iterable
import csv
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from scipy.special import gammaln

from scripts.pipeline.beta_tails import beta_log_lr, exp_log_lr
from scripts.pipeline.evidence_thresholds import (
    PATHOGENIC_LR_CUTPOINTS,
    THRESHOLD_CONVENTION_ID,
    TIER_BOUNDARY_CONVENTION,
    TIER_CONTRACT_ID,
    tier_from_log_lr,
)
from scripts.pipeline.fixed_boundary import fixed_boundary_x as _shared_fixed_boundary_x
from scripts.pipeline_common import sha256_file

LR_THRESHOLDS: tuple[tuple[str, str, float], ...] = tuple(
    (name, label, value)
    for name, label, value in zip(
        ("supporting", "moderate", "strong", "very_strong"),
        ("2_08", "4_3", "18_7", "350"),
        PATHOGENIC_LR_CUTPOINTS,
        strict=True,
    )
)
TRUTH_LABELS = {"null_pi", "alt_fixed"}
OUTPUT_COLUMNS = [
    "cell_id",
    "grid_id",
    "N1",
    "N2",
    "n",
    "x",
    "truth",
    "tier_contract_id",
    "status",
    "unsupported_reason",
    "support_size",
    "p_true",
    "probability_mass",
    "mean_a",
    "mean_leak",
    "score_z",
    "mean_log_lr_fixed",
    "mean_log_lr_plug",
    "mean_log_ratio",
    "median_lr_fixed",
    "median_lr_plug",
    "median_ratio",
    "pr_lr_plug_gt_fixed",
    "pr_tier_plug_gt_fixed",
    "pr_tier_plug_lt_fixed",
    "pr_tier_discordant",
    "pr_positive_tier_discordant",
    "mean_tier_diff",
]
for _name, _label, _threshold in LR_THRESHOLDS:
    OUTPUT_COLUMNS.extend(
        [
            f"pr_lr_fixed_ge_{_label}",
            f"pr_lr_plug_ge_{_label}",
            f"delta_ge_{_label}",
            f"pr_upgrade_ge_{_label}",
            f"pr_downgrade_ge_{_label}",
        ]
    )


def pi_boundary(n1: int, n2: int) -> float:
    return n1 / (n1 + n2)


def fixed_boundary_x(x: float, n1: int, n2: int, n: int) -> float:
    return _shared_fixed_boundary_x(x, n1, n2, n)


def plug_boundary_null(n1: int, n2: int, n: int, a: np.ndarray) -> np.ndarray:
    return (n1 - a) / (n1 + n2 - n)


def plug_boundary_x(x: float, n1: int, n2: int, n: int, a: np.ndarray) -> np.ndarray:
    numerator = x * (n1 - a)
    denominator = x * (n1 - a) + n2 - n + a
    return numerator / denominator


def log_lr_from_boundaries(
    a: np.ndarray, n: int, p0: np.ndarray, px: np.ndarray
) -> np.ndarray:
    """Stable log-LR for fixed endpoint boundaries.

    ``p0`` is the null/non-associated boundary and ``px`` the associated
    boundary.  Tiers must be calculated from this quantity directly.
    """

    alpha = a + 1.0
    beta = n - a + 1.0
    return beta_log_lr(alpha, beta, px, p0)["log_lr"]


def lr_from_boundaries(a: np.ndarray, n: int, p0: np.ndarray, px: np.ndarray) -> np.ndarray:
    """Compatibility LR view; use :func:`log_lr_from_boundaries` for tiers."""

    return exp_log_lr(log_lr_from_boundaries(a, n, p0, px))


def binomial_pmf(n: int, p: float) -> np.ndarray:
    a = np.arange(n + 1, dtype=np.float64)
    if p < 0.0 or p > 1.0 or not math.isfinite(p):
        raise ValueError(f"invalid binomial probability: {p}")
    if p == 0.0:
        weights = np.zeros(n + 1, dtype=np.float64)
        weights[0] = 1.0
        return weights
    if p == 1.0:
        weights = np.zeros(n + 1, dtype=np.float64)
        weights[-1] = 1.0
        return weights
    log_weights = (
        gammaln(n + 1)
        - gammaln(a + 1)
        - gammaln(n - a + 1)
        + a * math.log(p)
        + (n - a) * math.log1p(-p)
    )
    weights = np.exp(log_weights)
    return weights / weights.sum()


def weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    finite = np.isfinite(values) & np.isfinite(weights) & (weights >= 0)
    if not finite.any():
        return float("nan")
    order = np.argsort(values[finite])
    sorted_values = values[finite][order]
    sorted_weights = weights[finite][order]
    cdf = np.cumsum(sorted_weights)
    if cdf[-1] <= 0:
        return float("nan")
    cdf = cdf / cdf[-1]
    return float(sorted_values[np.searchsorted(cdf, q, side="left")])


def probability(weights: np.ndarray, mask: np.ndarray) -> float:
    return float(weights[np.asarray(mask, dtype=bool)].sum())


def finite_float(value: Any, default: float = float("nan")) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return parsed if math.isfinite(parsed) else default


def _unsupported_row(row: dict[str, Any], reason: str) -> dict[str, Any]:
    payload = {column: "" for column in OUTPUT_COLUMNS}
    payload.update(
        {
            "cell_id": row.get("cell_id", ""),
            "grid_id": row.get("grid_id", ""),
            "N1": row.get("N1", ""),
            "N2": row.get("N2", ""),
            "n": row.get("n", ""),
            "x": row.get("x", ""),
            "truth": row.get("truth", ""),
            "tier_contract_id": TIER_CONTRACT_ID,
            "status": "unsupported",
            "unsupported_reason": reason,
        }
    )
    return payload


def score_cell(row: dict[str, Any]) -> dict[str, Any]:
    try:
        n1 = int(row["N1"])
        n2 = int(row["N2"])
        n = int(row["n"])
        x = float(row["x"])
        truth = str(row["truth"])
    except (KeyError, TypeError, ValueError) as exc:
        return _unsupported_row(row, f"malformed_cell:{exc}")

    if truth not in TRUTH_LABELS:
        return _unsupported_row(row, f"unsupported_truth:{truth}")
    if n < 0 or n1 <= 0 or n2 <= 0 or x <= 0:
        return _unsupported_row(row, "nonpositive_axis_value")
    if n > min(n1, n2):
        return _unsupported_row(row, "n_exceeds_case_or_control_total")

    a = np.arange(n + 1, dtype=np.float64)
    pi = pi_boundary(n1, n2)
    try:
        p_alt = fixed_boundary_x(x, n1, n2, n)
    except ValueError as exc:
        return _unsupported_row(row, f"fixed_endpoint_error:{exc}")
    p_true = pi if truth == "null_pi" else p_alt
    weights = binomial_pmf(n, p_true)

    p0_fixed = np.full_like(a, pi, dtype=np.float64)
    px_fixed = np.full_like(a, p_alt, dtype=np.float64)
    p0_plug = plug_boundary_null(n1, n2, n, a)
    px_plug = plug_boundary_x(x, n1, n2, n, a)
    endpoint_ok = (
        np.isfinite(p0_plug)
        & np.isfinite(px_plug)
        & (p0_plug >= 0.0)
        & (p0_plug <= 1.0)
        & (px_plug >= 0.0)
        & (px_plug <= 1.0)
    )
    if not bool(endpoint_ok.all()):
        return _unsupported_row(row, "endpoint_out_of_unit_interval")

    log_lr_fixed = log_lr_from_boundaries(a, n, p0_fixed, px_fixed)
    log_lr_plug = log_lr_from_boundaries(a, n, p0_plug, px_plug)
    lr_fixed = exp_log_lr(log_lr_fixed)
    lr_plug = exp_log_lr(log_lr_plug)
    log_ratio = log_lr_plug - log_lr_fixed
    tier_fixed = tier_from_log_lr(log_lr_fixed)
    tier_plug = tier_from_log_lr(log_lr_plug)
    tier_diff = tier_plug - tier_fixed
    ratio = exp_log_lr(log_ratio)
    leak = p0_plug - pi
    score = a - n * pi
    variance = n * pi * (1.0 - pi)
    score_z = (n * p_true - n * pi) / math.sqrt(variance) if variance > 0 else float("nan")

    payload: dict[str, Any] = {
        "cell_id": row.get("cell_id", ""),
        "grid_id": row.get("grid_id", ""),
        "N1": n1,
        "N2": n2,
        "n": n,
        "x": x,
        "truth": truth,
        "tier_contract_id": TIER_CONTRACT_ID,
        "status": "ok",
        "unsupported_reason": "",
        "support_size": int(n + 1),
        "p_true": float(p_true),
        "probability_mass": float(weights.sum()),
        "mean_a": float(np.dot(weights, a)),
        "mean_leak": float(np.dot(weights, leak)),
        "score_z": float(score_z),
        "mean_log_lr_fixed": float(np.dot(weights, log_lr_fixed)),
        "mean_log_lr_plug": float(np.dot(weights, log_lr_plug)),
        "mean_log_ratio": float(np.dot(weights, log_ratio)),
        "median_lr_fixed": float(exp_log_lr(weighted_quantile(log_lr_fixed, weights, 0.5))),
        "median_lr_plug": float(exp_log_lr(weighted_quantile(log_lr_plug, weights, 0.5))),
        "median_ratio": float(exp_log_lr(weighted_quantile(log_ratio, weights, 0.5))),
        "pr_lr_plug_gt_fixed": probability(weights, log_lr_plug > log_lr_fixed),
        "pr_tier_plug_gt_fixed": probability(weights, tier_diff > 0),
        "pr_tier_plug_lt_fixed": probability(weights, tier_diff < 0),
        "pr_tier_discordant": probability(weights, tier_diff != 0),
        # This sensitivity is a strict subset of signed-tier disagreement:
        # retain events where either formulation assigns a positive evidence
        # tier, rather than treating negative-tier movement as positive evidence.
        "pr_positive_tier_discordant": probability(
            weights, (tier_diff != 0) & ((tier_fixed > 0) | (tier_plug > 0))
        ),
        "mean_tier_diff": float(np.dot(weights, tier_diff)),
    }
    for _name, label, threshold in LR_THRESHOLDS:
        log_threshold = math.log(threshold)
        fixed_hit = log_lr_fixed >= log_threshold
        plug_hit = log_lr_plug >= log_threshold
        upgrade = plug_hit & ~fixed_hit
        downgrade = ~plug_hit & fixed_hit
        pr_fixed = probability(weights, fixed_hit)
        pr_plug = probability(weights, plug_hit)
        payload[f"pr_lr_fixed_ge_{label}"] = pr_fixed
        payload[f"pr_lr_plug_ge_{label}"] = pr_plug
        payload[f"delta_ge_{label}"] = pr_plug - pr_fixed
        payload[f"pr_upgrade_ge_{label}"] = probability(weights, upgrade)
        payload[f"pr_downgrade_ge_{label}"] = probability(weights, downgrade)
    return payload


def score_plan_rows(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return [score_cell(row) for row in rows]


def read_rows(path: Path, *, max_cells: int | None = None) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return rows[:max_cells] if max_cells is not None else rows


def write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in OUTPUT_COLUMNS})


def build_manifest(plan_csv: Path, out_csv: Path, rows: list[dict[str, Any]]) -> dict[str, Any]:
    ok_rows = sum(row.get("status") == "ok" for row in rows)
    unsupported_rows = len(rows) - ok_rows
    return {
        "schema_id": "failure_atlas_exact_v1",
        "method": "exact_finite_sum_carrier_conditional_binomial",
        "plan_csv": plan_csv.as_posix(),
        "plan_sha256": sha256_file(plan_csv),
        "out_csv": out_csv.as_posix(),
        "out_sha256": sha256_file(out_csv),
        "rows": len(rows),
        "ok_rows": ok_rows,
        "unsupported_rows": unsupported_rows,
        "truth_labels": sorted(TRUTH_LABELS),
        "threshold_convention_id": THRESHOLD_CONVENTION_ID,
        "tier_contract_id": TIER_CONTRACT_ID,
        "tier_cutpoint_convention": TIER_BOUNDARY_CONVENTION,
        "thresholds": [{"name": name, "label": label, "value": value} for name, label, value in LR_THRESHOLDS],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score a Stage 6 exact failure-space atlas plan.")
    parser.add_argument("--plan-csv", required=True)
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--manifest-out", required=True)
    parser.add_argument("--max-cells", type=int)
    args = parser.parse_args()

    plan_csv = Path(args.plan_csv)
    out_csv = Path(args.out_csv)
    rows = score_plan_rows(read_rows(plan_csv, max_cells=args.max_cells))
    write_rows(out_csv, rows)
    manifest = build_manifest(plan_csv, out_csv, rows)
    Path(args.manifest_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.manifest_out).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
