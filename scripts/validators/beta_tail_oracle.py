#!/usr/bin/env python3
"""Stage 8 beta-tail underflow/censoring audit.

This module is an audit gate, not the production likelihood-ratio evaluator.
It uses stable log-space beta/binomial tail calculations only to decide whether
double-precision clipping changes stored Stage 8 tier-change or clipped
evidence-point-displacement classifications, or censors raw LR-fold
magnitudes in audited rows.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.special import betainc, betaincc, gammaln

from scripts.pipeline.delta_EP_kernel import (
    EP_LOG_BASE,
    EPS,
    _fixed_boundary_p_vector,
    tier_from_ep,
)
from scripts.pipeline.evidence_thresholds import THRESHOLD_CONVENTION_ID
from scripts.pipeline_common import LN10, write_json

POLICY_PREFIX = "target_or_"
DEFAULT_RUNS = ("locked_dyad_stage8", "full_panel_stage8")
GRANULARITY_FILES = {
    "variant_level": "scored_variant_wide.csv",
    "class_burden": "scored_burden_wide.csv",
}


def _log_binom_pmf(k: int, n: int, p: float) -> float:
    if k < 0 or k > n:
        return -math.inf
    if p <= 0.0:
        return 0.0 if k == 0 else -math.inf
    if p >= 1.0:
        return 0.0 if k == n else -math.inf
    return float(
        gammaln(n + 1)
        - gammaln(k + 1)
        - gammaln(n - k + 1)
        + k * math.log(p)
        + (n - k) * math.log1p(-p)
    )


def _sum_tail_from_mode_edge(
    *,
    start: int,
    stop: int,
    first_logpmf: float,
    ratio_step: Any,
    rel_tol: float = 1e-15,
) -> float:
    if first_logpmf == -math.inf:
        return -math.inf
    total = 1.0
    term = 1.0
    index = start
    while index != stop:
        ratio = ratio_step(index)
        term *= ratio
        if term == 0.0 or term < total * rel_tol:
            break
        total += term
        index += -1 if stop < start else 1
    return first_logpmf + math.log(total)


def log_binom_cdf_left(k: int, n: int, p: float) -> float:
    """Log P[X <= k] for integer-binomial tails, stable in far-left tails."""
    if k < 0:
        return -math.inf
    if k >= n:
        return 0.0
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return -math.inf
    mean = n * p
    if k >= mean:
        # Not a small left tail; the probability is near one and not a
        # publication-risk underflow case for this audit.
        return 0.0
    first = _log_binom_pmf(k, n, p)
    return _sum_tail_from_mode_edge(
        start=k,
        stop=0,
        first_logpmf=first,
        ratio_step=lambda j: (j / (n - j + 1.0)) * ((1.0 - p) / p),
    )


def log_binom_sf_right(k: int, n: int, p: float) -> float:
    """Log P[X >= k] for integer-binomial tails, stable in far-right tails."""
    if k <= 0:
        return 0.0
    if k > n:
        return -math.inf
    if p <= 0.0:
        return -math.inf
    if p >= 1.0:
        return 0.0
    mean = n * p
    if k <= mean:
        return 0.0
    first = _log_binom_pmf(k, n, p)
    return _sum_tail_from_mode_edge(
        start=k,
        stop=n,
        first_logpmf=first,
        ratio_step=lambda j: ((n - j) / (j + 1.0)) * (p / (1.0 - p)),
    )


def beta_tail_logs(alpha: int, beta: int, p_assoc: float, p_non: float) -> dict[str, float]:
    """Return log beta numerator/denominator tails via a binomial identity.

    For integer alpha/beta, with Y ~ Binomial(alpha + beta - 1, p):
    - numerator tail: betaincc(alpha, beta, p_assoc) = P[Y <= alpha - 1]
    - denominator tail: betainc(alpha, beta, p_non) = P[Y >= alpha]

    The fallback recurrences are for underflow/censoring audit rows. This is
    not a general-purpose replacement for the production LR scorer.
    """
    n = alpha + beta - 1
    upper_raw = float(betaincc(alpha, beta, p_assoc))
    lower_raw = float(betainc(alpha, beta, p_non))
    log_upper = (
        math.log(upper_raw)
        if math.isfinite(upper_raw) and upper_raw > 0.0
        else log_binom_cdf_left(alpha - 1, n, float(p_assoc))
    )
    log_lower = (
        math.log(lower_raw)
        if math.isfinite(lower_raw) and lower_raw > 0.0
        else log_binom_sf_right(alpha, n, float(p_non))
    )
    return {
        "log_numerator_tail": log_upper,
        "log_denominator_tail": log_lower,
    }


def _safe_log_lr(log_upper: float, log_lower: float) -> float:
    if math.isinf(log_upper) and math.isinf(log_lower) and log_upper < 0 and log_lower < 0:
        return math.nan
    return log_upper - log_lower


def _fixed_boundary_p_scalar(x: float, n1: int, n2: int, n: int) -> float:
    return float(_fixed_boundary_p_vector(float(x), float(n1), float(n2), np.array([float(n)]))[0])


def _tail_bounds(
    *,
    a: int,
    b: int,
    c: int,
    d: int,
    n1: int,
    n2: int,
    target_or: float,
    method: str,
) -> tuple[float, float] | None:
    if not math.isfinite(target_or) or target_or <= 0.0:
        return None
    if method == "plugin":
        if c + d <= 0:
            return None
        p_assoc = target_or * c / (target_or * c + d)
        p_non = c / (c + d)
        return float(np.clip(p_assoc, 0.0, 1.0)), float(np.clip(p_non, 0.0, 1.0))
    if method == "fixed":
        return _fixed_boundary_p_scalar(target_or, n1, n2, a + b), n1 / (n1 + n2)
    raise ValueError(f"unknown method: {method}")


def oracle_method_score(
    *,
    a: int,
    b: int,
    c: int,
    d: int,
    n1: int,
    n2: int,
    target_or: float,
    method: str,
) -> dict[str, Any]:
    bounds = _tail_bounds(a=a, b=b, c=c, d=d, n1=n1, n2=n2, target_or=target_or, method=method)
    if bounds is None:
        return {"scoreable": False}
    p_assoc, p_non = bounds
    alpha = int(a) + 1
    beta = int(b) + 1
    logs = beta_tail_logs(alpha, beta, p_assoc, p_non)
    log_lr = _safe_log_lr(logs["log_numerator_tail"], logs["log_denominator_tail"])
    upper_raw = float(betaincc(alpha, beta, p_assoc))
    lower_raw = float(betainc(alpha, beta, p_non))
    upper_underflow = upper_raw <= EPS
    lower_underflow = lower_raw <= EPS
    return {
        "scoreable": True,
        "p_assoc": p_assoc,
        "p_non": p_non,
        "log_numerator_tail": logs["log_numerator_tail"],
        "log_denominator_tail": logs["log_denominator_tail"],
        "log10_numerator_tail": logs["log_numerator_tail"] / LN10,
        "log10_denominator_tail": logs["log_denominator_tail"] / LN10,
        "log_lr": log_lr,
        "log10_lr": log_lr / LN10 if not math.isnan(log_lr) else math.nan,
        "ep": log_lr / EP_LOG_BASE if not math.isnan(log_lr) else math.nan,
        "double_upper_underflow": bool(upper_underflow),
        "double_lower_underflow": bool(lower_underflow),
        "double_single_tail_underflow": bool(upper_underflow ^ lower_underflow),
        "double_double_tail_underflow": bool(upper_underflow and lower_underflow),
    }


def discover_policies(columns: pd.Index) -> list[str]:
    policies: list[str] = []
    for column in columns:
        if not column.startswith(POLICY_PREFIX):
            continue
        policy = column.removeprefix(POLICY_PREFIX)
        required = [f"EP_p_{policy}", f"EP_f_{policy}", f"log10_LR_fold_{policy}"]
        if all(item in columns for item in required):
            policies.append(policy)
    return sorted(set(policies))


def _truthy(series: pd.Series) -> pd.Series:
    return series.fillna(False).astype(bool)


def scipy_underflow_flags(df: pd.DataFrame, policy: str) -> pd.DataFrame:
    x = pd.to_numeric(df[f"target_or_{policy}"], errors="coerce").to_numpy(dtype=float)
    a = pd.to_numeric(df["a"], errors="coerce").to_numpy(dtype=float)
    b = pd.to_numeric(df["b"], errors="coerce").to_numpy(dtype=float)
    n1 = pd.to_numeric(df["N1"], errors="coerce").to_numpy(dtype=float)
    n2 = pd.to_numeric(df["N2"], errors="coerce").to_numpy(dtype=float)
    c = pd.to_numeric(df["c"], errors="coerce").to_numpy(dtype=float)
    d = pd.to_numeric(df["d"], errors="coerce").to_numpy(dtype=float)
    n = a + b

    scoreable = (c + d) > 0.0
    p_plugin_assoc = np.full(len(df), np.nan)
    p_plugin_non = np.full(len(df), np.nan)
    finite_x = np.isfinite(x) & (x > 0.0)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        x_c = x * c
        np.divide(x_c, x_c + d, out=p_plugin_assoc, where=scoreable & finite_x)
        np.divide(c, c + d, out=p_plugin_non, where=scoreable)
    p_plugin_assoc = np.clip(p_plugin_assoc, 0.0, 1.0)
    p_plugin_non = np.clip(p_plugin_non, 0.0, 1.0)

    p_fixed_assoc = np.full(len(df), np.nan)
    for i in np.where(finite_x)[0]:
        p_fixed_assoc[i] = _fixed_boundary_p_scalar(float(x[i]), int(n1[i]), int(n2[i]), int(n[i]))
    p_fixed_non = n1 / (n1 + n2)

    alpha = a + 1.0
    beta = b + 1.0
    out: dict[str, np.ndarray] = {}
    for label, p_assoc, p_non in (
        ("plugin", p_plugin_assoc, p_plugin_non),
        ("fixed", p_fixed_assoc, p_fixed_non),
    ):
        upper = betaincc(alpha, beta, p_assoc)
        lower = betainc(alpha, beta, p_non)
        upper_under = upper <= EPS
        lower_under = lower <= EPS
        out[f"{label}_single_tail_underflow"] = upper_under ^ lower_under
        out[f"{label}_double_tail_underflow"] = upper_under & lower_under
    return pd.DataFrame(out, index=df.index)


def selected_indices(
    df: pd.DataFrame,
    policy: str,
    *,
    top_extreme_per_policy: int,
    extreme_fold_threshold: float,
) -> dict[int, set[str]]:
    reasons: dict[int, set[str]] = {}

    def add(indices: pd.Index | np.ndarray, reason: str) -> None:
        for idx in indices:
            reasons.setdefault(int(idx), set()).add(reason)

    target = pd.to_numeric(df[f"target_or_{policy}"], errors="coerce")
    valid = _truthy(df.get("filter_observed", pd.Series(True, index=df.index))) & target.gt(0) & target.notna()
    if f"filter_target_gt1_{policy}" in df.columns:
        valid &= _truthy(df[f"filter_target_gt1_{policy}"])

    mask_col = f"mask_clipped_disagree_{policy}"
    if mask_col in df.columns:
        add(df.index[valid & _truthy(df[mask_col])], "stored_clipped_disagreement")
    tier_col = f"mask_tier_flip_{policy}"
    if tier_col in df.columns:
        add(df.index[valid & _truthy(df[tier_col])], "stored_tier_change")

    for sat_col in (f"saturated_p_{policy}", f"saturated_f_{policy}"):
        if sat_col in df.columns:
            add(df.index[valid & _truthy(df[sat_col])], sat_col)

    fold_col = f"abs_log10_LR_fold_{policy}"
    if fold_col in df.columns:
        folds = pd.to_numeric(df.loc[valid, fold_col], errors="coerce").dropna()
        add(folds[folds >= extreme_fold_threshold].index, f"abs_log10_LR_fold_ge_{extreme_fold_threshold:g}")
        if top_extreme_per_policy > 0:
            add(folds.sort_values(ascending=False).head(top_extreme_per_policy).index, "top_abs_log10_LR_fold")

    underflow = scipy_underflow_flags(df.loc[valid].copy(), policy)
    any_single = underflow.filter(like="_single_tail_underflow").any(axis=1)
    any_double = underflow.filter(like="_double_tail_underflow").any(axis=1)
    add(any_single[any_single].index, "double_precision_single_tail_underflow")
    add(any_double[any_double].index, "double_precision_double_tail_underflow")
    return reasons


def _clip_ep(value: float, cap: float) -> float:
    if math.isnan(value):
        return math.nan
    return float(np.clip(value, -cap, cap))


def _finite_or_none(value: Any) -> float | int | bool | str | None:
    if value is None:
        return None
    if isinstance(value, bool | int | str):
        return value
    try:
        out = float(value)
    except (TypeError, ValueError):
        return str(value)
    if math.isnan(out):
        return None
    if out == math.inf:
        return "Infinity"
    if out == -math.inf:
        return "-Infinity"
    return out


def _bool_value(value: Any) -> bool:
    if value is None or pd.isna(value):
        return False
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "t", "yes", "y"}
    return bool(value)


def audit_record(
    row: pd.Series,
    *,
    row_index: int,
    run_name: str,
    granularity: str,
    policy: str,
    reasons: set[str],
    ep_clip_cap: float,
    disagreement_threshold: float,
    log10_fold_tolerance: float,
    ) -> dict[str, Any]:
    target_or = float(row[f"target_or_{policy}"])
    counts = {name: int(row[name]) for name in ("a", "b", "c", "d", "N1", "N2")}
    oracle_counts = {
        "a": counts["a"],
        "b": counts["b"],
        "c": counts["c"],
        "d": counts["d"],
        "n1": counts["N1"],
        "n2": counts["N2"],
    }
    plugin = oracle_method_score(target_or=target_or, method="plugin", **oracle_counts)
    fixed = oracle_method_score(target_or=target_or, method="fixed", **oracle_counts)

    plugin_ep = float(plugin.get("ep", math.nan))
    fixed_ep = float(fixed.get("ep", math.nan))
    oracle_plugin_clipped = _clip_ep(plugin_ep, ep_clip_cap)
    oracle_fixed_clipped = _clip_ep(fixed_ep, ep_clip_cap)
    oracle_delta_clipped = oracle_plugin_clipped - oracle_fixed_clipped
    oracle_mask = bool(
        row["a"] + row["b"] >= 1
        and not math.isnan(oracle_delta_clipped)
        and abs(oracle_delta_clipped) >= disagreement_threshold
    )
    oracle_plugin_tier = int(tier_from_ep(np.asarray([plugin_ep], dtype=float))[0])
    oracle_fixed_tier = int(tier_from_ep(np.asarray([fixed_ep], dtype=float))[0])
    oracle_tier_flip = oracle_plugin_tier != oracle_fixed_tier

    stored_mask = _bool_value(row.get(f"mask_clipped_disagree_{policy}", False))
    stored_tier_flip = _bool_value(row.get(f"mask_tier_flip_{policy}", False))
    stored_plugin_tier = int(row.get(f"tier_p_{policy}", 0))
    stored_fixed_tier = int(row.get(f"tier_f_{policy}", 0))
    stored_fold = float(row.get(f"log10_LR_fold_{policy}", math.nan))
    oracle_fold = float(plugin.get("log10_lr", math.nan)) - float(fixed.get("log10_lr", math.nan))
    fold_delta = math.nan if math.isnan(oracle_fold) else stored_fold - oracle_fold
    fold_censored = (
        bool(plugin.get("double_single_tail_underflow", False))
        or bool(fixed.get("double_single_tail_underflow", False))
        or (not math.isnan(fold_delta) and abs(fold_delta) > log10_fold_tolerance)
        or (math.isnan(oracle_fold) and math.isfinite(stored_fold))
    )

    identity_cols = [
        "gene",
        "dyad",
        "variant_id",
        "variant_class",
        "scored_variant_class",
        "phenotype_id",
        "phenotype_name",
        "ancestry",
        "burden_cell_id",
        "row_id",
    ]
    identity = {col: row[col] for col in identity_cols if col in row.index and pd.notna(row[col])}

    return {
        "run": run_name,
        "granularity": granularity,
        "row_index": row_index,
        "policy": policy,
        "selection_reasons": sorted(reasons),
        "identity": identity,
        "counts": counts,
        "target_or": target_or,
        "stored": {
            "EP_p": _finite_or_none(row.get(f"EP_p_{policy}")),
            "EP_f": _finite_or_none(row.get(f"EP_f_{policy}")),
            "log10_LR_p": _finite_or_none(row.get(f"log10_LR_p_{policy}")),
            "log10_LR_f": _finite_or_none(row.get(f"log10_LR_f_{policy}")),
            "log10_LR_fold": _finite_or_none(stored_fold),
            "mask_clipped_disagree": stored_mask,
            "tier_p": stored_plugin_tier,
            "tier_f": stored_fixed_tier,
            "mask_tier_flip": stored_tier_flip,
        },
        "oracle": {
            "EP_p": _finite_or_none(plugin_ep),
            "EP_f": _finite_or_none(fixed_ep),
            "log10_LR_p": _finite_or_none(plugin.get("log10_lr")),
            "log10_LR_f": _finite_or_none(fixed.get("log10_lr")),
            "log10_LR_fold": _finite_or_none(oracle_fold),
            "delta_EP_clipped": _finite_or_none(oracle_delta_clipped),
            "mask_clipped_disagree": oracle_mask,
            "tier_p": oracle_plugin_tier,
            "tier_f": oracle_fixed_tier,
            "mask_tier_flip": oracle_tier_flip,
        },
        "underflow": {
            "plugin_single_tail": bool(plugin.get("double_single_tail_underflow", False)),
            "fixed_single_tail": bool(fixed.get("double_single_tail_underflow", False)),
            "plugin_double_tail": bool(plugin.get("double_double_tail_underflow", False)),
            "fixed_double_tail": bool(fixed.get("double_double_tail_underflow", False)),
        },
        "stored_vs_oracle": {
            "mask_clipped_disagree_mismatch": stored_mask != oracle_mask,
            "tier_p_mismatch": stored_plugin_tier != oracle_plugin_tier,
            "tier_f_mismatch": stored_fixed_tier != oracle_fixed_tier,
            "mask_tier_flip_mismatch": stored_tier_flip != oracle_tier_flip,
            "log10_LR_fold_delta": _finite_or_none(fold_delta),
            "fold_censored_or_mismatched": fold_censored,
        },
    }


def audit_stage8(
    *,
    stage8_root: Path,
    runs: tuple[str, ...],
    top_extreme_per_policy: int,
    extreme_fold_threshold: float,
    ep_clip_cap: float,
    disagreement_threshold: float,
    log10_fold_tolerance: float,
) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    policy_count = 0
    scanned_rows = 0
    for run_name in runs:
        run_root = stage8_root / run_name
        for granularity, filename in GRANULARITY_FILES.items():
            path = run_root / filename
            if not path.exists():
                continue
            df = pd.read_csv(path, low_memory=False)
            scanned_rows += len(df)
            for policy in discover_policies(df.columns):
                policy_count += 1
                selection = selected_indices(
                    df,
                    policy,
                    top_extreme_per_policy=top_extreme_per_policy,
                    extreme_fold_threshold=extreme_fold_threshold,
                )
                for row_index, reasons in sorted(selection.items()):
                    records.append(
                        audit_record(
                            df.loc[row_index],
                            row_index=row_index,
                            run_name=run_name,
                            granularity=granularity,
                            policy=policy,
                            reasons=reasons,
                            ep_clip_cap=ep_clip_cap,
                            disagreement_threshold=disagreement_threshold,
                            log10_fold_tolerance=log10_fold_tolerance,
                        )
                    )

    mask_mismatches = [
        record for record in records
        if record["stored_vs_oracle"]["mask_clipped_disagree_mismatch"]
    ]
    tier_mismatches = [
        record
        for record in records
        if record["stored_vs_oracle"]["mask_tier_flip_mismatch"]
        or record["stored_vs_oracle"]["tier_p_mismatch"]
        or record["stored_vs_oracle"]["tier_f_mismatch"]
    ]
    censored = [
        record for record in records
        if record["stored_vs_oracle"]["fold_censored_or_mismatched"]
    ]
    censored_disagreements = [
        record for record in censored
        if record["stored"]["mask_clipped_disagree"]
    ]
    single_tail = [
        record for record in records
        if record["underflow"]["plugin_single_tail"] or record["underflow"]["fixed_single_tail"]
    ]
    double_tail = [
        record for record in records
        if record["underflow"]["plugin_double_tail"] or record["underflow"]["fixed_double_tail"]
    ]

    hard_failures: list[str] = []
    if mask_mismatches:
        hard_failures.append(
            f"log-space oracle changed clipped-disagreement classification for {len(mask_mismatches)} audited rows"
        )
    if tier_mismatches:
        hard_failures.append(
            f"log-space oracle changed tier assignment or tier-change classification "
            f"for {len(tier_mismatches)} audited rows"
        )
    if censored_disagreements:
        hard_failures.append(
            f"single-tail/log-fold censoring affects {len(censored_disagreements)} stored clipped-disagreement rows"
        )

    advisories: list[str] = []
    if censored:
        advisories.append(
            f"{len(censored)} audited rows have censored or mismatched raw log10-LR-fold magnitudes; "
            "do not interpret raw fold extrema without this audit context"
        )

    return {
        "schema_id": "beta_tail_oracle_audit_v2",
        "status": "PASS" if not hard_failures else "FAIL",
        "audit_scope": (
            "Underflow/censoring audit only. This report checks whether "
            "double-precision beta-tail clipping changes audited Stage 8 "
            "tier-change or clipped evidence-point-displacement classifications, or censors raw LR-fold "
            "magnitudes; it is not the production LR evaluator."
        ),
        "hard_fail_count": len(hard_failures),
        "hard_failures": hard_failures,
        "advisory_count": len(advisories),
        "advisories": advisories,
        "stage8_root": stage8_root.as_posix(),
        "runs": list(runs),
        "primary_outcome": "tavtigian_tier_change",
        "threshold_convention_id": THRESHOLD_CONVENTION_ID,
        "selection_policy": {
            "all_stored_tier_changes": True,
            "all_stored_clipped_disagreements": True,
            "all_double_precision_single_tail_underflow_rows": True,
            "all_double_precision_double_tail_underflow_rows": True,
            "top_extreme_per_policy": top_extreme_per_policy,
            "extreme_fold_threshold_log10": extreme_fold_threshold,
        },
        "summary": {
            "scanned_rows": scanned_rows,
            "scanned_policy_tables": policy_count,
            "audited_records": len(records),
            "single_tail_underflow_records": len(single_tail),
            "double_tail_underflow_records": len(double_tail),
            "censored_or_mismatched_fold_records": len(censored),
            "censored_or_mismatched_stored_disagreement_records": len(censored_disagreements),
            "mask_clipped_disagree_mismatch_records": len(mask_mismatches),
            "tier_or_tier_change_mismatch_records": len(tier_mismatches),
        },
        "records": records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit beta-tail clipping against log-space beta/binomial tails.")
    parser.add_argument("--stage8-root", type=Path, default=Path("runs/stage8-panel32"))
    parser.add_argument("--run", action="append", default=[], help="Stage 8 run directory name. Repeatable.")
    parser.add_argument("--top-extreme-per-policy", type=int, default=25)
    parser.add_argument("--extreme-fold-threshold", type=float, default=50.0)
    parser.add_argument("--ep-clip-cap", type=float, default=8.0)
    parser.add_argument("--disagreement-threshold", type=float, default=1.0)
    parser.add_argument("--log10-fold-tolerance", type=float, default=1e-6)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    report = audit_stage8(
        stage8_root=args.stage8_root,
        runs=tuple(args.run) if args.run else DEFAULT_RUNS,
        top_extreme_per_policy=args.top_extreme_per_policy,
        extreme_fold_threshold=args.extreme_fold_threshold,
        ep_clip_cap=args.ep_clip_cap,
        disagreement_threshold=args.disagreement_threshold,
        log10_fold_tolerance=args.log10_fold_tolerance,
    )
    write_json(args.out, report)
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
