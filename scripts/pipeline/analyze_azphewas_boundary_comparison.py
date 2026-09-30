#!/usr/bin/env python3
"""Compare leaky and fixed PS4-LR boundaries on the full AZ PheWAS export."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import tempfile
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from scripts.pipeline.beta_tails import beta_log_lr
from scripts.pipeline.fixed_boundary import fixed_boundary_p_vector as _shared_fixed_boundary_p_vector

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "ps4lr-matplotlib-cache"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = (
    REPO_ROOT
    / "artifacts"
    / "source"
    / "azphewas_gene_downloads"
    / "azphewas_all_genes_full_with_derived_counts.csv"
)
DEFAULT_OUTPUT_ROOT = REPO_ROOT / "runs" / "azphewas_boundary_comparison"
DEFAULT_TARGET_ORS = [1.2, 1.5, 2.0, 3.0, 4.0, 5.0, 7.5, 10.0, 15.0, 20.0, 30.0, 50.0, 100.0]
EP_LOG_BASE = math.log(2.08)

TARGET_LABELS = {
    5.0: "supporting_or5",
    10.0: "moderate_or10",
    20.0: "strong_or20",
}

TIER_LABEL_TO_RANK = {
    "unscoreable": np.nan,
    "very_strong_benign": -4,
    "strong_benign": -3,
    "moderate_benign": -2,
    "supporting_benign": -1,
    "vus": 0,
    "supporting_path": 1,
    "moderate_path": 2,
    "strong_path": 3,
    "very_strong_path": 4,
}

REQUIRED_COLUMNS = {
    "gene",
    "variant_name",
    "consequence_type",
    "cdna_change",
    "aa_change",
    "phenotype_name",
    "phenotype_id",
    "category_short_name",
    "ancestry",
    "pvalue",
    "odds_ratio",
    "odds_ratio_lci",
    "odds_ratio_uci",
    "no_cases",
    "no_controls",
    "case_carriers",
    "control_carriers",
    "case_noncarriers",
    "control_noncarriers",
    "case_carrier_fraction",
    "control_carrier_fraction",
    "is_missense",
    "strict_sparse_control_acute",
    "case_fraction_ge_1pct",
    "case_fraction_ge_3pct",
    "case_fraction_ge_10pct",
    "case_fraction_bucket",
}

BASE_COLUMNS = [
    "source_row",
    "row_id",
    "gene",
    "variant_name",
    "consequence_type",
    "consequence_scope",
    "cdna_change",
    "aa_change",
    "phenotype_id",
    "phenotype_name",
    "category_short_name",
    "ancestry",
    "pvalue",
    "odds_ratio",
    "odds_ratio_lci",
    "odds_ratio_uci",
    "no_cases",
    "no_controls",
    "case_carriers",
    "control_carriers",
    "case_noncarriers",
    "control_noncarriers",
    "n_total_carriers",
    "case_carrier_bin",
    "control_carrier_bin",
    "total_carrier_bin",
    "lr_landscape_zone",
    "case_carrier_fraction",
    "control_carrier_fraction",
    "case_fraction_bucket",
    "strict_sparse_control_acute",
    "case_fraction_ge_1pct",
    "case_fraction_ge_3pct",
    "case_fraction_ge_10pct",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--run-id", default="full_target_or_sensitivity")
    parser.add_argument("--target-or", type=float, action="append", dest="target_ors")
    parser.add_argument("--top-n", type=int, default=1000)
    parser.add_argument("--no-copy-input", action="store_true")
    return parser.parse_args()


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [json_value(v) for v in value]
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (np.floating, float)):
        out = float(value)
        return out if math.isfinite(out) else None
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(json_value(payload), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def repo_relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def target_label(target_or: float) -> str:
    return TARGET_LABELS.get(float(target_or), f"or{target_or:g}")


def signed_regime(values: np.ndarray, *, positive: str, zero: str, negative: str) -> np.ndarray:
    return np.select(
        [values > 0.0, values < 0.0, values == 0.0],
        [positive, negative, zero],
        default="not_finite",
    )


def bernoulli_kl(q: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Vectorized D(q || p), with exact endpoint conventions."""
    q = np.asarray(q, dtype=float)
    p = np.asarray(p, dtype=float)
    out = np.full(np.broadcast_shapes(q.shape, p.shape), np.nan, dtype=float)
    q_b = np.broadcast_to(q, out.shape)
    p_b = np.broadcast_to(p, out.shape)
    valid = np.isfinite(q_b) & np.isfinite(p_b) & (q_b >= 0.0) & (q_b <= 1.0) & (p_b >= 0.0) & (p_b <= 1.0)
    if not np.any(valid):
        return out

    term1 = np.zeros(out.shape, dtype=float)
    term2 = np.zeros(out.shape, dtype=float)
    q_pos = valid & (q_b > 0.0)
    one_minus_q_pos = valid & (q_b < 1.0)

    finite_term1 = q_pos & (p_b > 0.0)
    term1[finite_term1] = q_b[finite_term1] * np.log(q_b[finite_term1] / p_b[finite_term1])
    term1[q_pos & (p_b == 0.0)] = np.inf

    finite_term2 = one_minus_q_pos & (p_b < 1.0)
    term2[finite_term2] = (1.0 - q_b[finite_term2]) * np.log(
        (1.0 - q_b[finite_term2]) / (1.0 - p_b[finite_term2])
    )
    term2[one_minus_q_pos & (p_b == 1.0)] = np.inf

    out[valid] = term1[valid] + term2[valid]
    return out


def kl_to_interval(q: np.ndarray, lower: np.ndarray | float, upper: np.ndarray | float) -> np.ndarray:
    lower_b = np.broadcast_to(np.asarray(lower, dtype=float), q.shape)
    upper_b = np.broadcast_to(np.asarray(upper, dtype=float), q.shape)
    nearest = np.where(q < lower_b, lower_b, np.where(q > upper_b, upper_b, q))
    return bernoulli_kl(q, nearest)


def format_float(value: float, digits: int = 4) -> str:
    if not math.isfinite(float(value)):
        return str(value)
    return f"{float(value):.{digits}g}"


def quantity(value: Any, source_file: Path, unit: str | None = None) -> dict[str, Any]:
    payload = {
        "value": value,
        "display": f"{value:,}" if isinstance(value, int) else format_float(float(value)),
        "source_file": repo_relative(source_file),
    }
    if unit:
        payload["unit"] = unit
    return payload


def consequence_scope(consequence: Any) -> str:
    text = str(consequence)
    lof_terms = (
        "frameshift_variant",
        "stop_gained",
        "splice_acceptor_variant",
        "splice_donor_variant",
        "start_lost",
    )
    if any(term in text for term in lof_terms):
        return "predicted_lof_splice_disrupting"
    if "missense_variant" in text:
        return "missense"
    return "other_consequence"


def add_lr_landscape_columns(frame: pd.DataFrame) -> pd.DataFrame:
    a = frame["case_carriers"]
    b = frame["control_carriers"]
    n = frame["n_total_carriers"]

    frame["case_carrier_bin"] = np.select(
        [
            a.eq(0),
            a.between(1, 2),
            a.between(3, 8),
            a.between(9, 50),
            a.between(51, 500),
            a.gt(500),
        ],
        ["a0", "a1_2", "a3_8", "a9_50", "a51_500", "a_gt500"],
        default="a_unknown",
    )
    frame["control_carrier_bin"] = np.select(
        [
            b.eq(0),
            b.between(1, 5),
            b.between(6, 50),
            b.between(51, 500),
            b.gt(500),
        ],
        ["b0", "b1_5", "b6_50", "b51_500", "b_gt500"],
        default="b_unknown",
    )
    frame["total_carrier_bin"] = np.select(
        [
            n.eq(0),
            n.between(1, 2),
            n.between(3, 8),
            n.between(9, 50),
            n.between(51, 500),
            n.gt(500),
        ],
        ["n0", "n1_2", "n3_8", "n9_50", "n51_500", "n_gt500"],
        default="n_unknown",
    )

    saturated = (frame["case_noncarriers"] + frame["control_noncarriers"]).eq(0)
    frame["lr_landscape_zone"] = np.select(
        [
            saturated,
            a.between(3, 8) & b.le(5),
            a.between(9, 50) & b.le(5),
            a.between(1, 2) & b.le(5),
            frame["case_fraction_ge_10pct"].astype(bool),
            frame["case_fraction_ge_3pct"].astype(bool),
            b.le(5),
            n.between(1, 50),
            n.gt(500),
        ],
        [
            "saturated_all_subjects_carriers",
            "sparse_a3_8_b0_5",
            "sparse_a9_50_b0_5",
            "sparse_a1_2_b0_5",
            "case_fraction_ge_10pct",
            "case_fraction_3_to_10pct",
            "sparse_control_other",
            "low_total_carrier_count",
            "common_or_high_carrier_count",
        ],
        default="other_empirical_count_geometry",
    )
    return frame


def load_source(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    missing = sorted(REQUIRED_COLUMNS - set(frame.columns))
    if missing:
        raise ValueError(f"AZ PheWAS derived CSV missing required columns: {missing}")

    frame = frame.copy()
    frame["source_row"] = np.arange(len(frame), dtype=np.int64)
    frame["row_id"] = (
        frame["gene"].astype(str)
        + ":"
        + frame["variant_name"].astype(str)
        + ":"
        + frame["phenotype_id"].astype(str)
        + ":"
        + frame["ancestry"].astype(str)
    )
    frame["n_total_carriers"] = frame["case_carriers"].astype(np.int64) + frame["control_carriers"].astype(np.int64)
    frame["consequence_scope"] = frame["consequence_type"].map(consequence_scope)
    frame = add_lr_landscape_columns(frame)
    return frame


def fixed_boundary_p_vector(target_or: float, n1: np.ndarray, n2: np.ndarray, n: np.ndarray) -> np.ndarray:
    return _shared_fixed_boundary_p_vector(float(target_or), n1, n2, n)


def tier_from_ep(ep: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    labels = np.full(ep.shape, "vus", dtype=object)
    ranks = np.zeros(ep.shape, dtype=np.int8)

    labels[ep >= 1.0] = "supporting_path"
    ranks[ep >= 1.0] = 1
    labels[ep >= 2.0] = "moderate_path"
    ranks[ep >= 2.0] = 2
    labels[ep >= 4.0] = "strong_path"
    ranks[ep >= 4.0] = 3
    labels[ep >= 8.0] = "very_strong_path"
    ranks[ep >= 8.0] = 4

    labels[ep <= -1.0] = "supporting_benign"
    ranks[ep <= -1.0] = -1
    labels[ep <= -2.0] = "moderate_benign"
    ranks[ep <= -2.0] = -2
    labels[ep <= -4.0] = "strong_benign"
    ranks[ep <= -4.0] = -3
    labels[ep <= -8.0] = "very_strong_benign"
    ranks[ep <= -8.0] = -4
    return labels, ranks


def beta_lr_ep(
    a: np.ndarray,
    b: np.ndarray,
    p_assoc: np.ndarray,
    p_non: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    tails = beta_log_lr(a + 1.0, b + 1.0, p_assoc, p_non)
    log_lr = tails["log_lr"]
    ep = log_lr / EP_LOG_BASE
    return log_lr, ep


def score_target(frame: pd.DataFrame, target_or: float) -> pd.DataFrame:
    n1 = frame["no_cases"].to_numpy(dtype=float)
    n2 = frame["no_controls"].to_numpy(dtype=float)
    a = frame["case_carriers"].to_numpy(dtype=float)
    b = frame["control_carriers"].to_numpy(dtype=float)
    c = frame["case_noncarriers"].to_numpy(dtype=float)
    d = frame["control_noncarriers"].to_numpy(dtype=float)
    n = a + b

    x = float(target_or)
    q_observed = np.full_like(n, np.nan, dtype=float)
    np.divide(a, n, out=q_observed, where=n > 0.0)
    geometry_k1 = a * d - b * c
    geometry_kx = a * d - x * b * c

    leaky_scoreable = (c + d) > 0.0
    p_leaky_assoc = np.full_like(c, np.nan, dtype=float)
    p_leaky_non = np.full_like(c, np.nan, dtype=float)
    np.divide(x * c, x * c + d, out=p_leaky_assoc, where=leaky_scoreable)
    np.divide(c, c + d, out=p_leaky_non, where=leaky_scoreable)
    p_leaky_assoc = np.clip(p_leaky_assoc, 0.0, 1.0)
    p_leaky_non = np.clip(p_leaky_non, 0.0, 1.0)
    p_fixed_assoc = fixed_boundary_p_vector(x, n1, n2, n)
    p_fixed_non = n1 / (n1 + n2)

    kl_leaky_assoc_interval = kl_to_interval(q_observed, p_leaky_assoc, 1.0)
    kl_leaky_nonassoc_interval = kl_to_interval(q_observed, 0.0, p_leaky_non)
    kl_fixed_assoc_interval = kl_to_interval(q_observed, p_fixed_assoc, 1.0)
    kl_fixed_nonassoc_interval = kl_to_interval(q_observed, 0.0, p_fixed_non)
    kl_proxy_log_lr_leaky = n * (kl_leaky_nonassoc_interval - kl_leaky_assoc_interval)
    kl_proxy_log_lr_fixed = n * (kl_fixed_nonassoc_interval - kl_fixed_assoc_interval)
    kl_proxy_delta_log_lr = kl_proxy_log_lr_leaky - kl_proxy_log_lr_fixed

    log_lr_leaky, ep_leaky = beta_lr_ep(a, b, p_leaky_assoc, p_leaky_non)
    log_lr_fixed, ep_fixed = beta_lr_ep(a, b, p_fixed_assoc, p_fixed_non)
    tier_leaky, rank_leaky = tier_from_ep(ep_leaky)
    tier_fixed, rank_fixed = tier_from_ep(ep_fixed)
    tier_leaky[~leaky_scoreable] = "unscoreable"
    delta_log_lr = log_lr_leaky - log_lr_fixed
    delta_ep = ep_leaky - ep_fixed
    comparison_scoreable = leaky_scoreable & np.isfinite(delta_ep)

    out = frame[BASE_COLUMNS].copy()
    out.insert(1, "target_or", x)
    out.insert(2, "target_label", target_label(x))
    out["method_c_scoreable"] = leaky_scoreable
    out["method_d_scoreable"] = True
    out["comparison_scoreable"] = comparison_scoreable
    out["unscoreable_reason"] = np.where(leaky_scoreable, "", "all_subjects_are_carriers")
    out["p_leaky_assoc"] = p_leaky_assoc
    out["p_fixed_assoc"] = p_fixed_assoc
    out["p_leaky_nonassoc"] = p_leaky_non
    out["p_fixed_nonassoc"] = p_fixed_non
    out["assoc_boundary_shift_leaky_minus_fixed"] = p_leaky_assoc - p_fixed_assoc
    out["nonassoc_boundary_shift_leaky_minus_fixed"] = p_leaky_non - p_fixed_non
    out["q_observed"] = q_observed
    out["geometry_K1"] = geometry_k1
    out["geometry_Kx"] = geometry_kx
    out["carrier_mass_n"] = n
    out["geometry_null_regime"] = signed_regime(
        geometry_k1,
        positive="K1_positive_q_above_null",
        zero="K1_zero_on_null",
        negative="K1_negative_q_below_null",
    )
    out["geometry_target_regime"] = signed_regime(
        geometry_kx,
        positive="Kx_positive_q_above_target",
        zero="Kx_zero_on_target",
        negative="Kx_negative_q_below_target",
    )
    out["observed_above_method_c_null"] = geometry_k1 > 0.0
    out["observed_above_method_d_null"] = geometry_k1 > 0.0
    out["observed_above_method_c_target"] = geometry_kx > 0.0
    out["observed_above_method_d_target"] = geometry_kx > 0.0
    out["kl_to_method_c_assoc_interval"] = kl_leaky_assoc_interval
    out["kl_to_method_c_nonassoc_interval"] = kl_leaky_nonassoc_interval
    out["kl_to_method_d_assoc_interval"] = kl_fixed_assoc_interval
    out["kl_to_method_d_nonassoc_interval"] = kl_fixed_nonassoc_interval
    out["logR_method_c_assoc_boundary"] = -n * bernoulli_kl(q_observed, p_leaky_assoc)
    out["logR_method_c_nonassoc_boundary"] = -n * bernoulli_kl(q_observed, p_leaky_non)
    out["logR_method_d_assoc_boundary"] = -n * bernoulli_kl(q_observed, p_fixed_assoc)
    out["logR_method_d_nonassoc_boundary"] = -n * bernoulli_kl(q_observed, p_fixed_non)
    out["kl_proxy_logLR_leaky"] = kl_proxy_log_lr_leaky
    out["kl_proxy_logLR_fixed"] = kl_proxy_log_lr_fixed
    out["kl_proxy_delta_logLR_leaky_minus_fixed"] = kl_proxy_delta_log_lr
    out["kl_proxy_delta_EP_leaky_minus_fixed"] = kl_proxy_delta_log_lr / EP_LOG_BASE
    out["logLR_leaky"] = log_lr_leaky
    out["logLR_fixed"] = log_lr_fixed
    out["EP_leaky"] = ep_leaky
    out["EP_fixed"] = ep_fixed
    out["delta_logLR_leaky_minus_fixed"] = delta_log_lr
    out["abs_delta_logLR"] = np.abs(delta_log_lr)
    out["delta_EP_from_logLR"] = delta_log_lr / EP_LOG_BASE
    out["abs_delta_EP_from_logLR"] = np.abs(delta_log_lr) / EP_LOG_BASE
    out["delta_EP_leaky_minus_fixed"] = delta_ep
    out["abs_delta_EP"] = np.abs(delta_ep)
    out["tier_leaky"] = tier_leaky
    out["tier_fixed"] = tier_fixed
    out["tier_rank_leaky"] = rank_leaky
    out["tier_rank_fixed"] = rank_fixed
    out["tier_rank_shift_leaky_minus_fixed"] = rank_leaky - rank_fixed
    out["tier_flip"] = comparison_scoreable & (tier_leaky != tier_fixed)
    out["tier_upgrade"] = comparison_scoreable & (rank_leaky > rank_fixed)
    out["tier_downgrade"] = comparison_scoreable & (rank_leaky < rank_fixed)
    out["direction"] = np.where(out["odds_ratio"] > 1.0, "enrichment", "depletion_or_null")
    return out


def summary_record(group: pd.DataFrame) -> dict[str, Any]:
    delta = pd.to_numeric(group["delta_EP_leaky_minus_fixed"], errors="coerce")
    abs_delta = pd.to_numeric(group["abs_delta_EP"], errors="coerce")
    delta_log_lr = pd.to_numeric(
        group.get("delta_logLR_leaky_minus_fixed", pd.Series(np.nan, index=group.index)),
        errors="coerce",
    )
    abs_delta_log_lr = pd.to_numeric(
        group.get("abs_delta_logLR", pd.Series(np.nan, index=group.index)),
        errors="coerce",
    )
    kl_proxy_delta_ep = pd.to_numeric(
        group.get("kl_proxy_delta_EP_leaky_minus_fixed", pd.Series(np.nan, index=group.index)),
        errors="coerce",
    )
    rank_shift = pd.to_numeric(group["tier_rank_shift_leaky_minus_fixed"], errors="coerce")
    comparison_scoreable = group.get("comparison_scoreable", delta.notna()).astype(bool)
    scoreable_delta = delta[comparison_scoreable]
    scoreable_abs_delta = abs_delta[comparison_scoreable]
    scoreable_delta_log_lr = delta_log_lr[comparison_scoreable]
    scoreable_abs_delta_log_lr = abs_delta_log_lr[comparison_scoreable]
    scoreable_kl_proxy_delta_ep = kl_proxy_delta_ep[comparison_scoreable]
    scoreable_rank_shift = rank_shift[comparison_scoreable]
    scoreable_group = group[comparison_scoreable]
    scoreable_rows = int(comparison_scoreable.sum())
    method_c_scoreable = group.get("method_c_scoreable", pd.Series(True, index=group.index)).astype(bool)
    unscoreable_method_c_rows = int((~method_c_scoreable).sum())

    def safe_float(value: Any) -> float:
        out = float(value) if pd.notna(value) else float("nan")
        return out

    if scoreable_rows:
        median_delta = safe_float(scoreable_delta.median())
        mean_delta = safe_float(scoreable_delta.mean())
        p05_delta = safe_float(scoreable_delta.quantile(0.05))
        p95_delta = safe_float(scoreable_delta.quantile(0.95))
        max_delta = safe_float(scoreable_delta.max())
        min_delta = safe_float(scoreable_delta.min())
        max_abs_delta = safe_float(scoreable_abs_delta.max())
        median_delta_log_lr = safe_float(scoreable_delta_log_lr.median())
        mean_delta_log_lr = safe_float(scoreable_delta_log_lr.mean())
        max_abs_delta_log_lr = safe_float(scoreable_abs_delta_log_lr.max())
        finite_kl_proxy_delta_ep = scoreable_kl_proxy_delta_ep[np.isfinite(scoreable_kl_proxy_delta_ep)]
        median_kl_proxy_delta_ep = (
            safe_float(finite_kl_proxy_delta_ep.median()) if len(finite_kl_proxy_delta_ep) else float("nan")
        )
        mean_kl_proxy_delta_ep = (
            safe_float(finite_kl_proxy_delta_ep.mean()) if len(finite_kl_proxy_delta_ep) else float("nan")
        )
        proxy_finite = np.isfinite(scoreable_kl_proxy_delta_ep) & np.isfinite(scoreable_delta)
        proxy_nonzero = proxy_finite & (scoreable_kl_proxy_delta_ep != 0.0) & (scoreable_delta != 0.0)
        kl_proxy_sign_agreement_share = (
            float((np.sign(scoreable_kl_proxy_delta_ep[proxy_nonzero]) == np.sign(scoreable_delta[proxy_nonzero])).mean())
            if bool(proxy_nonzero.any())
            else float("nan")
        )
        share_gt = float((scoreable_delta > 0).mean())
        share_lt = float((scoreable_delta < 0).mean())
        tier_flip_count = int(scoreable_group["tier_flip"].sum())
        tier_flip_share = float(tier_flip_count / scoreable_rows)
        tier_upgrade_count = int((scoreable_rank_shift > 0).sum())
        tier_downgrade_count = int((scoreable_rank_shift < 0).sum())
        abs_delta_ge_0_5_count = int((scoreable_abs_delta >= 0.5).sum())
        abs_delta_ge_1_count = int((scoreable_abs_delta >= 1.0).sum())
        abs_delta_ge_2_count = int((scoreable_abs_delta >= 2.0).sum())
        abs_delta_ge_4_count = int((scoreable_abs_delta >= 4.0).sum())
        abs_delta_ge_0_5_share = float(abs_delta_ge_0_5_count / scoreable_rows)
        abs_delta_ge_1_share = float(abs_delta_ge_1_count / scoreable_rows)
        abs_delta_ge_2_share = float(abs_delta_ge_2_count / scoreable_rows)
        abs_delta_ge_4_share = float(abs_delta_ge_4_count / scoreable_rows)
    else:
        median_delta = mean_delta = p05_delta = p95_delta = max_delta = min_delta = max_abs_delta = float("nan")
        median_delta_log_lr = mean_delta_log_lr = max_abs_delta_log_lr = float("nan")
        median_kl_proxy_delta_ep = mean_kl_proxy_delta_ep = kl_proxy_sign_agreement_share = float("nan")
        share_gt = share_lt = tier_flip_share = float("nan")
        tier_flip_count = tier_upgrade_count = tier_downgrade_count = 0
        abs_delta_ge_0_5_count = abs_delta_ge_1_count = abs_delta_ge_2_count = abs_delta_ge_4_count = 0
        abs_delta_ge_0_5_share = abs_delta_ge_1_share = abs_delta_ge_2_share = abs_delta_ge_4_share = float("nan")

    return {
        "rows": int(len(group)),
        "comparison_scoreable_rows": scoreable_rows,
        "method_c_unscoreable_rows": unscoreable_method_c_rows,
        "unique_variants": int(group[["gene", "variant_name"]].drop_duplicates().shape[0]),
        "unique_phenotypes": int(group["phenotype_id"].nunique()),
        "median_delta_EP": median_delta,
        "mean_delta_EP": mean_delta,
        "p05_delta_EP": p05_delta,
        "p95_delta_EP": p95_delta,
        "max_delta_EP": max_delta,
        "min_delta_EP": min_delta,
        "max_abs_delta_EP": max_abs_delta,
        "median_delta_logLR": median_delta_log_lr,
        "mean_delta_logLR": mean_delta_log_lr,
        "max_abs_delta_logLR": max_abs_delta_log_lr,
        "median_kl_proxy_delta_EP": median_kl_proxy_delta_ep,
        "mean_kl_proxy_delta_EP": mean_kl_proxy_delta_ep,
        "kl_proxy_sign_agreement_share": kl_proxy_sign_agreement_share,
        "share_leaky_gt_fixed_EP": share_gt,
        "share_leaky_lt_fixed_EP": share_lt,
        "tier_flip_count": tier_flip_count,
        "tier_flip_share": tier_flip_share,
        "tier_upgrade_count": tier_upgrade_count,
        "tier_downgrade_count": tier_downgrade_count,
        "abs_delta_ge_0_5_ep_count": abs_delta_ge_0_5_count,
        "abs_delta_ge_0_5_ep_share": abs_delta_ge_0_5_share,
        "abs_delta_ge_1_ep_count": abs_delta_ge_1_count,
        "abs_delta_ge_1_ep_share": abs_delta_ge_1_share,
        "abs_delta_ge_2_ep_count": abs_delta_ge_2_count,
        "abs_delta_ge_2_ep_share": abs_delta_ge_2_share,
        "abs_delta_ge_4_ep_count": abs_delta_ge_4_count,
        "abs_delta_ge_4_ep_share": abs_delta_ge_4_share,
    }


def summarize_by(scored: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for keys, group in scored.groupby(group_cols, dropna=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        rows.append({**dict(zip(group_cols, keys, strict=True)), **summary_record(group)})
    return pd.DataFrame(rows)


def summarize_scopes(scored: pd.DataFrame) -> pd.DataFrame:
    scopes = {
        "all_rows": pd.Series(True, index=scored.index),
        "enrichment_direction": scored["odds_ratio"] > 1.0,
        "strict_sparse_control_acute": scored["strict_sparse_control_acute"].astype(bool),
        "missense": scored["consequence_scope"].eq("missense"),
        "predicted_lof_splice_disrupting": scored["consequence_scope"].eq("predicted_lof_splice_disrupting"),
        "case_fraction_ge_3pct": scored["case_fraction_ge_3pct"].astype(bool),
        "case_fraction_ge_10pct": scored["case_fraction_ge_10pct"].astype(bool),
    }
    rows: list[dict[str, Any]] = []
    for scope, mask in scopes.items():
        subset = scored[mask]
        if subset.empty:
            continue
        rows.append({"scope": scope, **summary_record(subset)})
    return pd.DataFrame(rows)


def tier_distribution(scored: pd.DataFrame) -> pd.DataFrame:
    long = scored.melt(
        id_vars=["target_or", "target_label", "row_id"],
        value_vars=["tier_leaky", "tier_fixed"],
        var_name="method",
        value_name="ps4lr_tier",
    )
    long["method"] = long["method"].map({"tier_leaky": "leaky", "tier_fixed": "fixed"})
    long["tier_rank"] = long["ps4lr_tier"].map(TIER_LABEL_TO_RANK)
    return (
        long.groupby(["target_or", "target_label", "method", "ps4lr_tier", "tier_rank"], dropna=False)
        .agg(rows=("row_id", "size"))
        .reset_index()
        .sort_values(["target_or", "method", "tier_rank"])
    )


def append_or_write(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = not path.exists()
    frame.to_csv(path, mode="a", index=False, header=header)


def write_manifest(path: Path, input_path: Path, frame: pd.DataFrame, target_ors: list[float]) -> dict[str, Any]:
    manifest = {
        "generated_at_utc": utc_now(),
        "dataset": "AZ PheWAS full 35-gene export with derived carrier-count cells",
        "source_path": str(input_path),
        "source_sha256": sha256_file(input_path),
        "source_rows": int(len(frame)),
        "target_ors": target_ors,
        "target_or_note": (
            "PS4-LRCalc requires a user-supplied target odds ratio. This run fans out "
            "every AZ PheWAS association row across the supplied target OR grid."
        ),
        "count_interpretation": (
            "N1=no_cases, N2=no_controls, a=case_carriers, b=control_carriers, "
            "c=case_noncarriers, d=control_noncarriers."
        ),
        "analysis_population_note": (
            "All rows in the derived full export are scored. Strict sparse-control, "
            "missense, predicted LoF/splice-disrupting, and case-fraction regimes are "
            "reported as stratifications, not inclusion filters."
        ),
        "method_c_unscoreable_note": (
            "Rows with c+d=0 have every case and every control carrying the variant. "
            "The leaky Rowlands boundary p=x*c/(x*c+d) and p0=c/(c+d) is undefined "
            "for those rows, so they are retained but excluded from Method C/D comparison summaries."
        ),
        "method_c_unscoreable_rows_per_target": int(
            ((frame["case_noncarriers"] + frame["control_noncarriers"]) == 0).sum()
        ),
        "geometry_columns_note": (
            "Each scored output includes theorem-aligned row geometry: "
            "K1=a*d-b*c, Kx=a*d-x*b*c, carrier_mass_n=a+b, and the induced "
            "null/target crossing regimes. Evidence-point deltas remain derived "
            "from the beta-integral log-LR scorer and log(2.08) scaling."
        ),
        "relative_likelihood_proxy_note": (
            "Each scored output also includes KL/relative-likelihood proxy columns "
            "based on R(p)=exp(-m*D(q||p)), where q=a/(a+b) and m=a+b. These "
            "columns summarize distance from the row MLE to each Method C/D "
            "interval and are not used to replace the exact interval-area score."
        ),
        "validation_layer": "computation-backed row-wise real-data analysis",
        "rows_by_ancestry": frame["ancestry"].value_counts(dropna=False).to_dict(),
        "rows_by_consequence_scope": frame["consequence_scope"].value_counts(dropna=False).to_dict(),
        "rows_by_lr_landscape_zone": frame["lr_landscape_zone"].value_counts(dropna=False).to_dict(),
        "genes": int(frame["gene"].nunique()),
        "variants": int(frame[["gene", "variant_name"]].drop_duplicates().shape[0]),
        "phenotypes": int(frame["phenotype_id"].nunique()),
        "ancestries": int(frame["ancestry"].nunique()),
    }
    write_json(path, manifest)
    return manifest


def plot_target_summary(summary: pd.DataFrame, figures_dir: Path) -> None:
    figures_dir.mkdir(parents=True, exist_ok=True)
    ordered = summary.sort_values("target_or")
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    ax.plot(ordered["target_or"], ordered["median_delta_EP"], marker="o", label="median")
    ax.plot(ordered["target_or"], ordered["p95_delta_EP"], marker="o", label="p95")
    ax.plot(ordered["target_or"], ordered["p05_delta_EP"], marker="o", label="p05")
    ax.axhline(0.0, color="#222222", linewidth=1)
    ax.set_xscale("log")
    ax.set_xlabel("PS4-LRCalc target OR input")
    ax.set_ylabel("EP(leaky) - EP(fixed)")
    ax.set_title("AZ PheWAS target-OR sensitivity")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(figures_dir / "target_or_delta_ep_summary.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    ax.plot(ordered["target_or"], ordered["tier_flip_share"], marker="o", color="#9a3412")
    ax.set_xscale("log")
    ax.set_xlabel("PS4-LRCalc target OR input")
    ax.set_ylabel("Share with Method C/D tier flip")
    ax.set_title("AZ PheWAS observed-row tier-flip share by target OR")
    fig.tight_layout()
    fig.savefig(figures_dir / "target_or_tier_flip_share.png", dpi=180)
    plt.close(fig)


def markdown_table(frame: pd.DataFrame, *, floatfmt: str = ".6g", max_rows: int | None = None) -> str:
    shown = frame.head(max_rows) if max_rows else frame
    try:
        return shown.to_markdown(index=False, floatfmt=floatfmt)
    except Exception:
        return shown.to_string(index=False)


def write_summary_markdown(
    path: Path,
    manifest: dict[str, Any],
    target_summary: pd.DataFrame,
    scope_summary: pd.DataFrame,
    gene_summary: pd.DataFrame,
    ancestry_summary: pd.DataFrame,
    consequence_summary: pd.DataFrame,
    lr_landscape_summary: pd.DataFrame,
    count_bin_summary: pd.DataFrame,
    geometry_summary: pd.DataFrame,
    top_delta: pd.DataFrame,
    tier_flips: pd.DataFrame,
) -> None:
    lines = [
        "# AZ PheWAS Boundary Comparison",
        "",
        "## Scope",
        "",
        "This run scores the full AZ PheWAS 35-gene export under the PS4-LRCalc",
        "leaky boundary (Method C) and the fixed-margin quadratic boundary (Method D).",
        "Every association row is fanned out across the target-OR grid. Sparse-control,",
        "missense, predicted LoF/splice-disrupting, ancestry, gene, and case-fraction",
        "views are stratifications, not primary inclusion filters.",
        "",
        "The target OR is the calculator input `x`, not an inferred true disease effect.",
        "AZ PheWAS association labels are not interpreted as clinical truth here; the",
        "main object is the empirical LR count landscape induced by separate phenotype",
        "and ancestry rows.",
        "",
        "## Dataset",
        "",
        f"- Source SHA256: `{manifest['source_sha256']}`",
        f"- Source rows: {manifest['source_rows']}",
        f"- Target ORs scored: {', '.join(str(x).rstrip('0').rstrip('.') for x in manifest['target_ors'])}",
        f"- Target-OR score records emitted: {manifest['source_rows'] * len(manifest['target_ors'])}",
        f"- Genes: {manifest['genes']}",
        f"- Unique variants: {manifest['variants']}",
        f"- Unique phenotype ids: {manifest['phenotypes']}",
        f"- Ancestry strata: {manifest['ancestries']}",
        f"- Method C unscoreable saturated rows per target: {manifest['method_c_unscoreable_rows_per_target']}",
        "- Count convention: `N1=no_cases`, `N2=no_controls`, `a=case_carriers`, `b=control_carriers`.",
        "",
        "## Target OR Summary",
        "",
        markdown_table(target_summary, floatfmt=".6g"),
        "",
        "## Theorem Geometry Regimes",
        "",
        "The geometry columns are computed directly from each 2x2 row:",
        "`K1 = a*d - b*c` for the null boundary and `Kx = a*d - x*b*c` for",
        "the target boundary. Evidence-point rows still come from the beta-integral",
        "log-LR scorer; EP is `logLR / log(2.08)`.",
        "",
        "The KL proxy columns use the row MLE `q = a/(a+b)` and relative likelihood",
        "`R(p) = exp(-m D(q || p))`. They are screening and interpretation aids;",
        "they do not replace the exact interval-area score.",
        "",
        markdown_table(
            geometry_summary.sort_values(
                ["target_or", "geometry_null_regime", "geometry_target_regime"]
            ).head(80),
            floatfmt=".6g",
        ),
        "",
        "## Scope Summary",
        "",
        markdown_table(scope_summary, floatfmt=".6g"),
        "",
        "## Top Gene/Target Cells By Tier-Flip Share",
        "",
        markdown_table(
            gene_summary.sort_values(["tier_flip_share", "max_abs_delta_EP"], ascending=False).head(30),
            floatfmt=".6g",
        ),
        "",
        "## Ancestry Summary",
        "",
        markdown_table(ancestry_summary, floatfmt=".6g", max_rows=40),
        "",
        "## Consequence-Scope Summary",
        "",
        markdown_table(consequence_summary, floatfmt=".6g"),
        "",
        "## LR Landscape Zone Summary",
        "",
        markdown_table(
            lr_landscape_summary[lr_landscape_summary["target_or"].isin([5.0, 10.0, 20.0])],
            floatfmt=".6g",
        ),
        "",
        "## Top Count-Bin Landscape Cells",
        "",
        markdown_table(
            count_bin_summary.sort_values(
                ["abs_delta_ge_1_ep_count", "tier_flip_count", "rows"],
                ascending=False,
            ).head(40),
            floatfmt=".6g",
        ),
        "",
        "## Largest Absolute EP Shifts",
        "",
        markdown_table(
            top_delta[
                [
                    "target_or",
                    "gene",
                    "variant_name",
                    "consequence_type",
                    "phenotype_name",
                    "ancestry",
                    "case_carriers",
                    "control_carriers",
                    "geometry_K1",
                    "geometry_Kx",
                    "geometry_null_regime",
                    "geometry_target_regime",
                    "odds_ratio",
                    "delta_logLR_leaky_minus_fixed",
                    "abs_delta_logLR",
                    "kl_proxy_delta_logLR_leaky_minus_fixed",
                    "kl_proxy_delta_EP_leaky_minus_fixed",
                    "EP_leaky",
                    "EP_fixed",
                    "delta_EP_leaky_minus_fixed",
                    "abs_delta_EP",
                    "tier_leaky",
                    "tier_fixed",
                ]
            ],
            floatfmt=".6g",
            max_rows=30,
        ),
        "",
        "## Tier-Flip Examples",
        "",
        markdown_table(
            tier_flips[
                [
                    "target_or",
                    "gene",
                    "variant_name",
                    "consequence_type",
                    "phenotype_name",
                    "ancestry",
                    "case_carriers",
                    "control_carriers",
                    "geometry_K1",
                    "geometry_Kx",
                    "geometry_null_regime",
                    "geometry_target_regime",
                    "odds_ratio",
                    "EP_leaky",
                    "EP_fixed",
                    "tier_leaky",
                    "tier_fixed",
                    "tier_rank_shift_leaky_minus_fixed",
                ]
            ],
            floatfmt=".6g",
            max_rows=30,
        )
        if not tier_flips.empty
        else "No observed-row Method C/D tier flips were found.",
        "",
        "## Interpretation Guardrail",
        "",
        "AZ PheWAS rows are broad phenotype-association rows, not curated clinical PS4",
        "oracle labels. They are useful for stress-testing the boundary construction",
        "across many genes, phenotypes, ancestries, consequence types, and target OR",
        "inputs. ClinVar/pathogenicity and phenotype relevance overlays are required",
        "before promoting individual AZ rows as clinical examples. Phenotype rows are",
        "kept separate; carrier counts must not be summed across phenotype rows because",
        "that would double-count overlapping participants.",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    args = parse_args()
    input_path = args.input
    if not input_path.exists():
        raise FileNotFoundError(input_path)
    target_ors = args.target_ors or DEFAULT_TARGET_ORS

    run_root = args.output_root / args.run_id
    inputs_dir = run_root / "inputs"
    analysis_dir = run_root / "analysis"
    score_dir = analysis_dir / "scores_by_target"
    metrics_dir = run_root / "metrics"
    figures_dir = run_root / "figures"
    quantities_dir = run_root / "quantities"
    audit_dir = run_root / "audit"
    reporter_dir = run_root / "reporter"
    document_dir = run_root / "document"
    for directory in [inputs_dir, analysis_dir, score_dir, metrics_dir, figures_dir, quantities_dir, audit_dir, reporter_dir, document_dir]:
        directory.mkdir(parents=True, exist_ok=True)

    source = load_source(input_path)
    if not args.no_copy_input:
        shutil.copy2(input_path, inputs_dir / input_path.name)
    manifest = write_manifest(inputs_dir / "azphewas_boundary_manifest.json", input_path, source, target_ors)

    for csv_path in [
        metrics_dir / "summary_by_target_or.csv",
        metrics_dir / "summary_by_target_or_and_scope.csv",
        metrics_dir / "summary_by_target_or_and_gene.csv",
        metrics_dir / "summary_by_target_or_and_ancestry.csv",
        metrics_dir / "summary_by_target_or_and_consequence_scope.csv",
        metrics_dir / "summary_by_target_or_and_lr_landscape_zone.csv",
        metrics_dir / "summary_by_target_or_and_count_bins.csv",
        metrics_dir / "summary_by_target_or_and_geometry_regime.csv",
        metrics_dir / "ps4lr_tier_distribution_by_target.csv",
    ]:
        if csv_path.exists():
            csv_path.unlink()

    top_delta_parts: list[pd.DataFrame] = []
    flip_parts: list[pd.DataFrame] = []
    target_summaries: list[pd.DataFrame] = []

    for target_or in target_ors:
        scored = score_target(source, target_or)
        score_path = score_dir / f"target_or_{target_or:g}.parquet"
        scored.to_parquet(score_path, index=False)

        target_summary = summarize_by(scored, ["target_or", "target_label"])
        target_summaries.append(target_summary)
        append_or_write(metrics_dir / "summary_by_target_or.csv", target_summary)

        scope_summary = summarize_scopes(scored)
        scope_summary.insert(0, "target_label", target_label(target_or))
        scope_summary.insert(0, "target_or", float(target_or))
        append_or_write(metrics_dir / "summary_by_target_or_and_scope.csv", scope_summary)

        append_or_write(metrics_dir / "summary_by_target_or_and_gene.csv", summarize_by(scored, ["target_or", "target_label", "gene"]))
        append_or_write(metrics_dir / "summary_by_target_or_and_ancestry.csv", summarize_by(scored, ["target_or", "target_label", "ancestry"]))
        append_or_write(
            metrics_dir / "summary_by_target_or_and_consequence_scope.csv",
            summarize_by(scored, ["target_or", "target_label", "consequence_scope"]),
        )
        append_or_write(
            metrics_dir / "summary_by_target_or_and_lr_landscape_zone.csv",
            summarize_by(scored, ["target_or", "target_label", "lr_landscape_zone"]),
        )
        append_or_write(
            metrics_dir / "summary_by_target_or_and_count_bins.csv",
            summarize_by(
                scored,
                [
                    "target_or",
                    "target_label",
                    "case_carrier_bin",
                    "control_carrier_bin",
                    "total_carrier_bin",
                    "case_fraction_bucket",
                ],
            ),
        )
        append_or_write(
            metrics_dir / "summary_by_target_or_and_geometry_regime.csv",
            summarize_by(
                scored,
                [
                    "target_or",
                    "target_label",
                    "geometry_null_regime",
                    "geometry_target_regime",
                ],
            ),
        )
        append_or_write(metrics_dir / "ps4lr_tier_distribution_by_target.csv", tier_distribution(scored))

        top_delta_parts.append(scored.nlargest(args.top_n, "abs_delta_EP"))
        flips = scored[scored["tier_flip"]].copy()
        if not flips.empty:
            flip_parts.append(flips.nlargest(args.top_n, "abs_delta_EP"))

    target_summary_all = pd.concat(target_summaries, ignore_index=True)
    top_delta = pd.concat(top_delta_parts, ignore_index=True).nlargest(args.top_n, "abs_delta_EP")
    top_delta.to_csv(analysis_dir / "top_abs_delta_ep_rows.csv", index=False)

    if flip_parts:
        tier_flips = pd.concat(flip_parts, ignore_index=True).nlargest(args.top_n, "abs_delta_EP")
    else:
        tier_flips = pd.DataFrame(columns=top_delta.columns)
    tier_flips.to_csv(analysis_dir / "tier_flip_rows.csv", index=False)

    gene_summary = pd.read_csv(metrics_dir / "summary_by_target_or_and_gene.csv")
    ancestry_summary = pd.read_csv(metrics_dir / "summary_by_target_or_and_ancestry.csv")
    consequence_summary = pd.read_csv(metrics_dir / "summary_by_target_or_and_consequence_scope.csv")
    lr_landscape_summary = pd.read_csv(metrics_dir / "summary_by_target_or_and_lr_landscape_zone.csv")
    count_bin_summary = pd.read_csv(metrics_dir / "summary_by_target_or_and_count_bins.csv")
    geometry_summary = pd.read_csv(metrics_dir / "summary_by_target_or_and_geometry_regime.csv")
    scope_summary_all = pd.read_csv(metrics_dir / "summary_by_target_or_and_scope.csv")

    plot_target_summary(target_summary_all, figures_dir)

    quantities = {
        "azphewas_rows_total": quantity(int(len(source)), metrics_dir / "summary_by_target_or.csv", "rows"),
        "azphewas_target_or_records_total": quantity(int(len(source) * len(target_ors)), metrics_dir / "summary_by_target_or.csv", "records"),
        "azphewas_comparison_scoreable_rows_per_target": quantity(
            int(target_summary_all["comparison_scoreable_rows"].iloc[0]),
            metrics_dir / "summary_by_target_or.csv",
            "rows",
        ),
        "azphewas_method_c_unscoreable_rows_per_target": quantity(
            int(target_summary_all["method_c_unscoreable_rows"].iloc[0]),
            metrics_dir / "summary_by_target_or.csv",
            "rows",
        ),
        "azphewas_genes": quantity(int(source["gene"].nunique()), inputs_dir / "azphewas_boundary_manifest.json", "genes"),
        "azphewas_variants": quantity(int(source[["gene", "variant_name"]].drop_duplicates().shape[0]), inputs_dir / "azphewas_boundary_manifest.json", "variants"),
        "azphewas_phenotypes": quantity(int(source["phenotype_id"].nunique()), inputs_dir / "azphewas_boundary_manifest.json", "phenotypes"),
        "azphewas_tier_flip_records_total": quantity(int(len(tier_flips)), analysis_dir / "tier_flip_rows.csv", "records"),
        "azphewas_max_abs_delta_ep": quantity(float(top_delta["abs_delta_EP"].max()), analysis_dir / "top_abs_delta_ep_rows.csv", "evidence_points"),
    }
    for _, row in target_summary_all.iterrows():
        label = str(row["target_label"])
        quantities[f"azphewas_{label}_tier_flip_count"] = quantity(int(row["tier_flip_count"]), metrics_dir / "summary_by_target_or.csv", "rows")
        quantities[f"azphewas_{label}_abs_delta_ge_1_ep_count"] = quantity(
            int(row["abs_delta_ge_1_ep_count"]),
            metrics_dir / "summary_by_target_or.csv",
            "rows",
        )
        quantities[f"azphewas_{label}_median_delta_ep"] = quantity(float(row["median_delta_EP"]), metrics_dir / "summary_by_target_or.csv", "evidence_points")
        quantities[f"azphewas_{label}_max_abs_delta_ep"] = quantity(float(row["max_abs_delta_EP"]), metrics_dir / "summary_by_target_or.csv", "evidence_points")
    write_json(quantities_dir / "quantities.json", quantities)

    write_json(
        audit_dir / "analysis_audit.json",
        {
            "generated_at_utc": utc_now(),
            "score_dir": str(score_dir),
            "target_ors": target_ors,
            "source_rows": int(len(source)),
            "target_or_records": int(len(source) * len(target_ors)),
            "comparison_scoreable_rows_per_target": int(target_summary_all["comparison_scoreable_rows"].iloc[0]),
            "method_c_unscoreable_rows_per_target": int(target_summary_all["method_c_unscoreable_rows"].iloc[0]),
            "top_delta_path": str(analysis_dir / "top_abs_delta_ep_rows.csv"),
            "tier_flip_path": str(analysis_dir / "tier_flip_rows.csv"),
            "lr_landscape_summary_path": str(metrics_dir / "summary_by_target_or_and_lr_landscape_zone.csv"),
            "count_bin_summary_path": str(metrics_dir / "summary_by_target_or_and_count_bins.csv"),
            "geometry_summary_path": str(metrics_dir / "summary_by_target_or_and_geometry_regime.csv"),
            "validation_layer": "computation-backed row-wise real-data analysis",
        },
    )

    write_summary_markdown(
        analysis_dir / "boundary_comparison_summary.md",
        manifest,
        target_summary_all,
        scope_summary_all,
        gene_summary,
        ancestry_summary,
        consequence_summary,
        lr_landscape_summary,
        count_bin_summary,
        geometry_summary,
        top_delta,
        tier_flips,
    )

    print(f"wrote run to {run_root}")


if __name__ == "__main__":
    main()
