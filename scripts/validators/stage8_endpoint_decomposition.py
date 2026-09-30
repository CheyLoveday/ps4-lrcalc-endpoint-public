#!/usr/bin/env python3
# ruff: noqa: E402
from __future__ import annotations

import argparse
from collections import Counter
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.summarize_stage8 import POLICY_IDS, headline_base
from scripts.pipeline.delta_EP_kernel import _beta_lr_ep, delta_EP_kernel, tier_from_ep
from scripts.pipeline.evidence_thresholds import THRESHOLD_CONVENTION_ID
from scripts.pipeline_common import LN10, write_json

DEFAULT_RUNS = ("locked_dyad_stage8", "full_panel_stage8")
GRANULARITY_FILES = {
    "variant_level": "scored_variant_wide.csv",
    "class_burden": "scored_burden_wide.csv",
}
IDENTITY_COLS = (
    "gene",
    "dyad",
    "variant_id",
    "burden_cell_id",
    "variant_class",
    "scored_variant_class",
    "phenotype_id",
    "phenotype_name",
    "ancestry",
)


def _scalar(result: dict[str, np.ndarray], key: str) -> float:
    return float(np.asarray(result[key]).item())


def _combo_score(a: int, b: int, p_assoc: float, p_non: float) -> tuple[float, float]:
    log_lr, ep, _saturated = _beta_lr_ep(
        np.array([float(a)]),
        np.array([float(b)]),
        np.array([float(p_assoc)]),
        np.array([float(p_non)]),
    )
    return float(log_lr[0]), float(ep[0])


def _float_equal(actual: Any, expected: float, *, atol: float) -> bool:
    actual_f = float(actual) if actual is not None and not pd.isna(actual) else math.nan
    if math.isnan(actual_f) and math.isnan(expected):
        return True
    return bool(np.isclose(actual_f, expected, rtol=0.0, atol=atol, equal_nan=True))


def _truthy(value: Any) -> bool:
    if value is None or pd.isna(value):
        return False
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "t", "yes", "y"}
    return bool(value)


def _finite(value: float) -> bool:
    return math.isfinite(float(value))


def _median(values: list[float]) -> float | None:
    finite = [float(value) for value in values if _finite(value)]
    return float(np.median(finite)) if finite else None


def component_dominance(target_component: float, neutral_component: float, *, atol: float) -> str:
    if not (_finite(target_component) and _finite(neutral_component)):
        return "not_scoreable"
    target_abs = abs(target_component)
    neutral_abs = abs(neutral_component)
    if abs(target_abs - neutral_abs) <= atol:
        return "balanced"
    return "target_component" if target_abs > neutral_abs else "neutral_component"


def component_sign_relation(target_component: float, neutral_component: float, *, atol: float) -> str:
    if not (_finite(target_component) and _finite(neutral_component)):
        return "not_scoreable"
    target_zero = abs(target_component) <= atol
    neutral_zero = abs(neutral_component) <= atol
    if target_zero and neutral_zero:
        return "both_near_zero"
    if target_zero:
        return "neutral_only"
    if neutral_zero:
        return "target_only"
    return "same_direction" if np.sign(target_component) == np.sign(neutral_component) else "opposing_direction"


def decompose_row(row: pd.Series, policy: str, *, atol: float) -> dict[str, Any]:
    target = row.get(f"target_or_{policy}", math.nan)
    target_or = float(target) if target is not None and not pd.isna(target) else math.nan
    if not math.isfinite(target_or) or target_or <= 0.0:
        raise ValueError(f"row has invalid target_or_{policy}: {target!r}")

    a = int(row["a"])
    b = int(row["b"])
    result = delta_EP_kernel(a, b, int(row["N1"]), int(row["N2"]), target_or)

    s_pp_ep = _scalar(result, "plug_in_EP")
    s_ff_ep = _scalar(result, "fixed_EP")
    s_pp_log10 = _scalar(result, "plug_in_logLR") / LN10 if _finite(_scalar(result, "plug_in_logLR")) else math.nan
    s_ff_log10 = _scalar(result, "fixed_logLR") / LN10 if _finite(_scalar(result, "fixed_logLR")) else math.nan

    p_plug_target = _scalar(result, "p_plug_in_assoc")
    p_plug_neutral = _scalar(result, "p_plug_in_non")
    p_fixed_target = _scalar(result, "p_fixed_assoc")
    p_fixed_neutral = _scalar(result, "p_fixed_non")

    s_pf_log, s_pf_ep = _combo_score(a, b, p_plug_target, p_fixed_neutral)
    s_fp_log, s_fp_ep = _combo_score(a, b, p_fixed_target, p_plug_neutral)
    s_pf_log10 = s_pf_log / LN10 if _finite(s_pf_log) else math.nan
    s_fp_log10 = s_fp_log / LN10 if _finite(s_fp_log) else math.nan

    total_delta = s_pp_ep - s_ff_ep
    target_component = s_pf_ep - s_ff_ep
    neutral_component = s_pp_ep - s_pf_ep
    alternate_target_component = s_pp_ep - s_fp_ep
    alternate_neutral_component = s_fp_ep - s_ff_ep
    decomposition_residual = total_delta - target_component - neutral_component
    target_path_residual = target_component - alternate_target_component
    neutral_path_residual = neutral_component - alternate_neutral_component

    stored_delta = row.get(f"delta_EP_{policy}", math.nan)
    stored_delta_f = float(stored_delta) if stored_delta is not None and not pd.isna(stored_delta) else math.nan
    stored_ep_p = row.get(f"EP_p_{policy}", math.nan)
    stored_ep_f = row.get(f"EP_f_{policy}", math.nan)
    tier_implemented = int(tier_from_ep(np.asarray([s_pp_ep], dtype=float))[0])
    tier_fixed = int(tier_from_ep(np.asarray([s_ff_ep], dtype=float))[0])
    tier_delta = tier_implemented - tier_fixed
    stored_tier_flip = _truthy(row.get(f"mask_tier_flip_{policy}", False))

    identity = {col: row[col] for col in IDENTITY_COLS if col in row.index and pd.notna(row[col])}
    record: dict[str, Any] = {
        "source_row_index": int(row.name),
        "policy": policy,
        "identity": identity,
        "a": a,
        "b": b,
        "c": int(row["c"]),
        "d": int(row["d"]),
        "N1": int(row["N1"]),
        "N2": int(row["N2"]),
        "target_or": target_or,
        "S_PP_EP": s_pp_ep,
        "S_PF_EP": s_pf_ep,
        "S_FP_EP": s_fp_ep,
        "S_FF_EP": s_ff_ep,
        "S_PP_log10_LR": s_pp_log10,
        "S_PF_log10_LR": s_pf_log10,
        "S_FP_log10_LR": s_fp_log10,
        "S_FF_log10_LR": s_ff_log10,
        "total_delta_EP": total_delta,
        "target_component_EP": target_component,
        "neutral_component_EP": neutral_component,
        "alternate_target_component_EP": alternate_target_component,
        "alternate_neutral_component_EP": alternate_neutral_component,
        "decomposition_residual_EP": decomposition_residual,
        "target_path_residual_EP": target_path_residual,
        "neutral_path_residual_EP": neutral_path_residual,
        "stored_delta_EP": stored_delta_f,
        "stored_clipped_disagree": _truthy(row.get(f"mask_clipped_disagree_{policy}", False)),
        "tier_implemented": tier_implemented,
        "tier_fixed": tier_fixed,
        "tier_delta": tier_delta,
        "stored_tier_flip": stored_tier_flip,
        "stored_tier_flip_matches_computed": stored_tier_flip == (tier_delta != 0),
        "component_dominance": component_dominance(target_component, neutral_component, atol=atol),
        "component_sign_relation": component_sign_relation(target_component, neutral_component, atol=atol),
        "stored_EP_p_matches_S_PP": _float_equal(stored_ep_p, s_pp_ep, atol=atol),
        "stored_EP_f_matches_S_FF": _float_equal(stored_ep_f, s_ff_ep, atol=atol),
        "stored_delta_matches_decomposition": _float_equal(stored_delta_f, total_delta, atol=atol),
    }
    record["identity_key"] = "|".join(str(identity.get(col, "")) for col in IDENTITY_COLS)
    return record


def flatten_record_for_csv(run_name: str, granularity: str, record: dict[str, Any]) -> dict[str, Any]:
    row = {
        "run": run_name,
        "granularity": granularity,
        "source_row_index": record["source_row_index"],
        "policy": record["policy"],
    }
    row.update(record["identity"])
    for key, value in record.items():
        if key in {"identity", "identity_key", "source_row_index", "policy"}:
            continue
        row[key] = value
    return row


def summarize_records(records: list[dict[str, Any]], *, atol: float) -> dict[str, Any]:
    clipped = [record for record in records if record["stored_clipped_disagree"]]
    tier_flips = [record for record in records if record["stored_tier_flip"]]
    finite = [
        record for record in records
        if _finite(record["total_delta_EP"])
        and _finite(record["target_component_EP"])
        and _finite(record["neutral_component_EP"])
    ]
    residual_failures = [
        record for record in finite
        if abs(record["decomposition_residual_EP"]) > atol
        or abs(record["target_path_residual_EP"]) > atol
        or abs(record["neutral_path_residual_EP"]) > atol
    ]
    stored_mismatches = [
        record for record in records
        if not (
            record["stored_EP_p_matches_S_PP"]
            and record["stored_EP_f_matches_S_FF"]
            and record["stored_delta_matches_decomposition"]
        )
    ]
    tier_mismatches = [
        record for record in records if not record["stored_tier_flip_matches_computed"]
    ]
    return {
        "row_count": len(records),
        "finite_decomposition_count": len(finite),
        "stored_clipped_disagree_count": len(clipped),
        "stored_tier_flip_count": len(tier_flips),
        "decomposition_identity_failure_count": len(residual_failures),
        "stored_value_mismatch_count": len(stored_mismatches),
        "stored_tier_flip_mismatch_count": len(tier_mismatches),
        "dominance_counts_all": dict(Counter(record["component_dominance"] for record in records)),
        "dominance_counts_clipped_disagree": dict(Counter(record["component_dominance"] for record in clipped)),
        "dominance_counts_tier_flip": dict(
            Counter(record["component_dominance"] for record in tier_flips)
        ),
        "sign_relation_counts_all": dict(Counter(record["component_sign_relation"] for record in records)),
        "sign_relation_counts_clipped_disagree": dict(Counter(record["component_sign_relation"] for record in clipped)),
        "sign_relation_counts_tier_flip": dict(
            Counter(record["component_sign_relation"] for record in tier_flips)
        ),
        "median_abs_total_delta_EP_clipped_disagree": _median([abs(record["total_delta_EP"]) for record in clipped]),
        "median_abs_target_component_EP_clipped_disagree": _median(
            [abs(record["target_component_EP"]) for record in clipped]
        ),
        "median_abs_neutral_component_EP_clipped_disagree": _median(
            [abs(record["neutral_component_EP"]) for record in clipped]
        ),
        "median_abs_total_delta_EP_tier_flip": _median(
            [abs(record["total_delta_EP"]) for record in tier_flips]
        ),
        "median_abs_target_component_EP_tier_flip": _median(
            [abs(record["target_component_EP"]) for record in tier_flips]
        ),
        "median_abs_neutral_component_EP_tier_flip": _median(
            [abs(record["neutral_component_EP"]) for record in tier_flips]
        ),
        "sample_identity_failures": [
            {
                "source_row_index": int(record["source_row_index"]),
                "policy": record["policy"],
                "identity": record["identity"],
                "decomposition_residual_EP": record["decomposition_residual_EP"],
                "target_path_residual_EP": record["target_path_residual_EP"],
                "neutral_path_residual_EP": record["neutral_path_residual_EP"],
            }
            for record in residual_failures[:10]
        ],
        "sample_stored_value_mismatches": [
            {
                "source_row_index": int(record["source_row_index"]),
                "policy": record["policy"],
                "identity": record["identity"],
                "stored_EP_p_matches_S_PP": record["stored_EP_p_matches_S_PP"],
                "stored_EP_f_matches_S_FF": record["stored_EP_f_matches_S_FF"],
                "stored_delta_matches_decomposition": record["stored_delta_matches_decomposition"],
            }
            for record in stored_mismatches[:10]
        ],
        "sample_stored_tier_flip_mismatches": [
            {
                "source_row_index": int(record["source_row_index"]),
                "policy": record["policy"],
                "identity": record["identity"],
                "stored_tier_flip": record["stored_tier_flip"],
                "tier_delta": record["tier_delta"],
            }
            for record in tier_mismatches[:10]
        ],
    }


def audit_table(
    df: pd.DataFrame,
    *,
    run_name: str,
    granularity: str,
    atol: float,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    hard_failures: list[str] = []
    by_policy: dict[str, Any] = {}
    csv_rows: list[dict[str, Any]] = []

    for policy in POLICY_IDS:
        target_col = f"filter_target_gt1_{policy}"
        if target_col not in df.columns or f"target_or_{policy}" not in df.columns:
            continue
        try:
            base = headline_base(df, target_col=target_col)
        except KeyError as exc:
            hard_failures.append(f"{run_name}/{granularity}/{policy} missing headline-base column: {exc}")
            continue

        records: list[dict[str, Any]] = []
        for _idx, row in base.iterrows():
            try:
                record = decompose_row(row, policy, atol=atol)
            except (ValueError, KeyError) as exc:
                hard_failures.append(f"{run_name}/{granularity}/{policy} row {int(row.name)}: {exc}")
                continue
            records.append(record)
            csv_rows.append(flatten_record_for_csv(run_name, granularity, record))

        summary = summarize_records(records, atol=atol)
        by_policy[policy] = summary
        if summary["decomposition_identity_failure_count"]:
            hard_failures.append(
                f"{run_name}/{granularity}/{policy} has "
                f"{summary['decomposition_identity_failure_count']} decomposition identity failures"
            )
        if summary["stored_value_mismatch_count"]:
            hard_failures.append(
                f"{run_name}/{granularity}/{policy} has "
                f"{summary['stored_value_mismatch_count']} stored value mismatches"
            )
        if summary["stored_tier_flip_mismatch_count"]:
            hard_failures.append(
                f"{run_name}/{granularity}/{policy} has "
                f"{summary['stored_tier_flip_mismatch_count']} stored tier-flip mismatches"
            )

    if not by_policy:
        hard_failures.append(f"{run_name}/{granularity} has no decomposable policies")

    return {
        "status": "PASS" if not hard_failures else "FAIL",
        "run": run_name,
        "granularity": granularity,
        "row_count": int(len(df)),
        "policies": sorted(by_policy),
        "hard_failures": hard_failures,
        "by_policy": by_policy,
    }, csv_rows


def audit_stage8_endpoint_decomposition(
    *,
    stage8_root: Path,
    runs: tuple[str, ...],
    atol: float,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    by_run: dict[str, Any] = {}
    csv_rows: list[dict[str, Any]] = []
    hard_failures: list[str] = []
    scanned_tables = 0

    for run_name in runs:
        by_run[run_name] = {}
        run_root = stage8_root / run_name
        for granularity, filename in GRANULARITY_FILES.items():
            path = run_root / filename
            if not path.exists():
                continue
            df = pd.read_csv(path, low_memory=False)
            scanned_tables += 1
            table_report, table_rows = audit_table(
                df,
                run_name=run_name,
                granularity=granularity,
                atol=atol,
            )
            by_run[run_name][granularity] = table_report
            csv_rows.extend(table_rows)
            hard_failures.extend(table_report["hard_failures"])

    if scanned_tables == 0:
        hard_failures.append(f"no Stage 8 scored wide tables found under {stage8_root}")

    return {
        "schema_id": "stage8_endpoint_decomposition_v1",
        "status": "PASS" if not hard_failures else "FAIL",
        "hard_fail_count": len(hard_failures),
        "hard_failures": hard_failures,
        "stage8_root": stage8_root.as_posix(),
        "runs": list(runs),
        "decomposition_convention": {
            "primary_outcome": "stored_tier_flip",
            "threshold_convention_id": THRESHOLD_CONVENTION_ID,
            "letters": "first letter = target boundary; second letter = neutral/comparator boundary",
            "P": "plug-in/leaky endpoint",
            "F": "fixed-margin endpoint",
            "S_PP": "plug-in target and plug-in neutral; current leaky score",
            "S_PF": "plug-in target and fixed neutral",
            "S_FP": "fixed target and plug-in neutral",
            "S_FF": "fixed target and fixed neutral; current fixed score",
            "target_component_EP": "S_PF - S_FF, equivalently S_PP - S_FP",
            "neutral_component_EP": "S_PP - S_PF, equivalently S_FP - S_FF",
            "total_delta_EP": "S_PP - S_FF = target_component_EP + neutral_component_EP",
        },
        "summary": {
            "scanned_tables": int(scanned_tables),
            "decomposed_rows": int(len(csv_rows)),
            "stored_clipped_disagree_rows": int(
                sum(1 for row in csv_rows if _truthy(row.get("stored_clipped_disagree")))
            ),
            "stored_tier_flip_rows": int(
                sum(1 for row in csv_rows if _truthy(row.get("stored_tier_flip")))
            ),
        },
        "by_run": by_run,
    }, csv_rows


def write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(path, index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit Stage 8 four-way endpoint decomposition.")
    parser.add_argument("--stage8-root", type=Path, default=Path("runs/stage8-panel32"))
    parser.add_argument("--run", action="append", default=[], help="Stage 8 run directory name. Repeatable.")
    parser.add_argument("--atol", type=float, default=1e-9)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rows-out", type=Path, default=None)
    args = parser.parse_args()

    report, rows = audit_stage8_endpoint_decomposition(
        stage8_root=args.stage8_root,
        runs=tuple(args.run) if args.run else DEFAULT_RUNS,
        atol=args.atol,
    )
    rows_out = args.rows_out or args.out.with_name("endpoint_decomposition_rows.csv")
    report["rows_csv"] = rows_out.as_posix()
    write_rows(rows_out, rows)
    write_json(args.out, report)
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
