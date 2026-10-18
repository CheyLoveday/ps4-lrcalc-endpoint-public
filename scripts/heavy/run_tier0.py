#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pandas as pd
from scipy.integrate import quad
from scipy.special import betainc, betaincc, betaln

from workpacks.ps4lr_profile_run.methods import (
    ci_dampened_or_boundary,
    fixed_boundary_p,
    log_partial_beta,
    ps4_llr,
    rowlands_p_boundary,
    tier_from_ps4_llr,
)


def _float_or_none(value: str) -> float | None:
    value = str(value).strip()
    if not value:
        return None
    return float(value)



def _printed_precision_tolerance(text: str, published: float) -> float:
    text = text.strip().lower()
    if published == 0.0:
        return 0.0
    mantissa = text.split('e', 1)[0]
    if 'e' in text:
        digits = [ch for ch in mantissa if ch.isdigit()]
        sigfigs = max(1, len(digits))
        exponent = math.floor(math.log10(abs(published)))
        last_place = 10.0 ** (exponent - sigfigs + 1)
        return 0.5 * last_place + 1e-12 * abs(published)
    if '.' in mantissa:
        decimals = len(mantissa.split('.', 1)[1])
        return 0.5 * (10.0 ** (-decimals)) + 1e-12 * abs(published)
    return 0.5 + 1e-12 * abs(published)


def _published_lr_check(computed: float, published_text: str) -> dict[str, Any]:
    published = _float_or_none(published_text)
    if published is None:
        return {
            "status": "NO_PUBLISHED_LR",
            "published_lr": None,
            "LR_C": computed,
            "abs_delta": None,
            "rel_delta": None,
            "tolerance_abs": None,
            "comparison_rule": "not_applicable",
        }
    abs_delta = abs(computed - published)
    rel_delta = abs_delta / max(abs(published), 1e-300)
    tolerance_abs = _printed_precision_tolerance(published_text, published)
    if rel_delta <= 1e-3:
        status = "PASS"
        rule = "relative_1e-3"
    elif abs_delta <= tolerance_abs:
        status = "PASS"
        rule = "printed_precision"
    else:
        status = "FAIL"
        rule = "failed"
    return {
        "status": status,
        "published_lr": published,
        "LR_C": computed,
        "abs_delta": abs_delta,
        "rel_delta": rel_delta,
        "tolerance_abs": tolerance_abs,
        "comparison_rule": rule,
    }

def _ci(value: str) -> float | None:
    value = str(value).strip().lower()
    if value in {"", "none", "nan"}:
        return None
    return float(value)


def _regularized_beta_interval(alpha: float, beta: float, lo: float, hi: float) -> float:
    if hi <= lo:
        return 0.0
    if lo <= 0.0 and hi >= 1.0:
        return 1.0
    if lo <= 0.0:
        return float(betainc(alpha, beta, hi))
    if hi >= 1.0:
        return float(betaincc(alpha, beta, lo))
    lower = float(betainc(alpha, beta, hi) - betainc(alpha, beta, lo))
    upper = float(betaincc(alpha, beta, lo) - betaincc(alpha, beta, hi))
    if lo > 0.5 and upper > 0.0:
        return upper
    if lower > 0.0:
        return lower
    return upper


def _partial_mass(a: float, b: float, lo: float, hi: float) -> float:
    if hi <= lo:
        return 0.0
    return math.exp(betaln(a + 1.0, b + 1.0)) * _regularized_beta_interval(a + 1.0, b + 1.0, lo, hi)


def _logit(p: float) -> float:
    if p <= 0.0:
        return float("-inf")
    if p >= 1.0:
        return float("inf")
    return math.log(p / (1.0 - p))


def _quad_mass(a: float, b: float, lo: float, hi: float) -> tuple[float, float]:
    if hi <= lo:
        return 0.0, 0.0
    log_norm = betaln(a + 1.0, b + 1.0)
    z_lo = _logit(lo)
    z_hi = _logit(hi)

    def integrand(z: float) -> float:
        if z >= 0:
            log1pexp = z + math.log1p(math.exp(-z))
        else:
            log1pexp = math.log1p(math.exp(z))
        log_p = z - log1pexp
        log_q = -log1pexp
        return math.exp((a + 1.0) * log_p + (b + 1.0) * log_q - log_norm)

    value, error = quad(integrand, z_lo, z_hi, epsrel=1e-11, epsabs=1e-14, limit=300)
    scale = math.exp(log_norm)
    return float(scale * value), float(scale * error)


def _score_cell(row: dict[str, str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    a = int(row["a"])
    b = int(row["b"])
    c = int(row["c"])
    d = int(row["d"])
    N1 = a + c
    N2 = b + d
    n = a + b
    assoc_or = float(row["association_target_or"])
    non_or = float(row["nonassociation_boundary_or"])
    ci_percent = _ci(row["ci_dampening"])

    assoc_or_eff = ci_dampened_or_boundary(a, b, c, d, assoc_or, ci_percent, "assoc")
    non_or_eff = ci_dampened_or_boundary(a, b, c, d, non_or, ci_percent, "nonassoc")

    p_c_assoc = rowlands_p_boundary(c, d, assoc_or_eff)
    p_c_non = rowlands_p_boundary(c, d, non_or_eff)
    p_d_assoc = fixed_boundary_p(assoc_or_eff, N1, N2, n)
    p_d_non = fixed_boundary_p(non_or_eff, N1, N2, n)

    intervals = {
        "C_assoc": (p_c_assoc, 1.0),
        "C_non": (0.0, p_c_non),
        "D_assoc": (p_d_assoc, 1.0),
        "D_non": (0.0, p_d_non),
    }
    logs = {name: log_partial_beta(a, b, lo, hi) for name, (lo, hi) in intervals.items()}
    masses = {name: _partial_mass(a, b, lo, hi) for name, (lo, hi) in intervals.items()}

    log_lr_c = logs["C_assoc"] - logs["C_non"]
    log_lr_d = logs["D_assoc"] - logs["D_non"]
    lr_c = math.exp(log_lr_c) if log_lr_c < 709 else float("inf")
    lr_d = math.exp(log_lr_d) if log_lr_d < 709 else float("inf")
    ps4_c = ps4_llr(log_lr_c)
    ps4_d = ps4_llr(log_lr_d)

    result: dict[str, Any] = {
        **row,
        "N1": N1,
        "N2": N2,
        "n": n,
        "association_or_effective": assoc_or_eff,
        "nonassociation_or_effective": non_or_eff,
        "p_C_assoc": p_c_assoc,
        "p_C_non": p_c_non,
        "p_D_assoc": p_d_assoc,
        "p_D_non": p_d_non,
        "logLR_C": log_lr_c,
        "logLR_D": log_lr_d,
        "LR_C": lr_c,
        "LR_D": lr_d,
        "PS4_LLR_C": ps4_c,
        "PS4_LLR_D": ps4_d,
        "tier_C": tier_from_ps4_llr(ps4_c),
        "tier_D": tier_from_ps4_llr(ps4_d),
        "occupancy_expected_C": masses["C_assoc"] + masses["C_non"],
        "occupancy_expected_D": masses["D_assoc"] + masses["D_non"],
        "delta_logLR": log_lr_c - log_lr_d,
        "delta_PS4_LLR": ps4_c - ps4_d,
        "tier_flip": tier_from_ps4_llr(ps4_c) != tier_from_ps4_llr(ps4_d),
    }

    quad_rows: list[dict[str, Any]] = []
    for name, (lo, hi) in intervals.items():
        beta_mass = masses[name]
        quad_value, quad_error = _quad_mass(a, b, lo, hi)
        abs_delta = abs(beta_mass - quad_value)
        rel_delta = abs_delta / max(abs(quad_value), 1e-300)
        quad_rows.append(
            {
                "cell_id": row["cell_id"],
                "interval": name,
                "lo": lo,
                "hi": hi,
                "beta_mass": beta_mass,
                "quad_mass": quad_value,
                "quad_error": quad_error,
                "abs_delta": abs_delta,
                "rel_delta": rel_delta,
            }
        )
    return result, quad_rows


def run_tier0(cells_path: Path, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(cells_path.open("r", encoding="utf-8")))
    if not rows:
        raise SystemExit(f"no cells in {cells_path}")

    scored: list[dict[str, Any]] = []
    quad_rows: list[dict[str, Any]] = []
    validation_rows: list[dict[str, Any]] = []
    errors: list[str] = []

    for row in rows:
        result, quad = _score_cell(row)
        scored.append(result)
        quad_rows.extend(quad)
        check = _published_lr_check(result["LR_C"], row.get("published_lr", ""))
        status = check["status"]
        if status == "FAIL":
            errors.append(
                f"{row['cell_id']}: LR_C {result['LR_C']} vs published {check['published_lr']} "
                f"rel_delta {check['rel_delta']} tolerance_abs {check['tolerance_abs']}"
            )
        validation_rows.append({"cell_id": row["cell_id"], **check})

    max_quad_rel = max((item["rel_delta"] for item in quad_rows), default=0.0)
    if max_quad_rel > 1e-8:
        errors.append(f"beta/quadrature max rel delta {max_quad_rel} exceeds 1e-8")

    scored_df = pd.DataFrame(scored)
    scored_df.to_csv(out_dir / "rowlands_reproduction.csv", index=False)
    scored_df.to_parquet(out_dir / "rowlands_reproduction.parquet", index=False)
    pd.DataFrame(validation_rows).to_csv(out_dir / "rowlands_validation.csv", index=False)
    pd.DataFrame(quad_rows).to_csv(out_dir / "integration_validation.csv", index=False)

    validation_payload = {
        "status": "PASS" if not errors else "FAIL",
        "cell_count": len(scored),
        "published_lr_checked_count": sum(1 for row in validation_rows if row["status"] in {"PASS", "FAIL"}),
        "missing_published_lr_count": sum(1 for row in validation_rows if row["status"] == "NO_PUBLISHED_LR"),
        "max_quad_rel_delta": max_quad_rel,
        "errors": errors,
    }
    (out_dir / "rowlands_validation.json").write_text(json.dumps(validation_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out_dir / "integration_validation.json").write_text(json.dumps({"max_rel_delta": max_quad_rel, "rows": quad_rows}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out_dir / "rowlands_summary.md").write_text(
        "# Tier 0 Rowlands reproduction summary\n\n"
        f"Status: {validation_payload['status']}\n\n"
        f"Rows scored: {len(scored)}\n\n"
        f"Published LR checks: {validation_payload['published_lr_checked_count']}\n\n"
        f"Missing published LR values: {validation_payload['missing_published_lr_count']}\n\n"
        f"Max beta/quadrature relative delta: {max_quad_rel:.6g}\n",
        encoding="utf-8",
    )
    return validation_payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Tier 0 Rowlands published-cell reproduction.")
    parser.add_argument("--cells", type=Path, default=Path("artifacts/source/rowlands_2024/rowlands_published_cells.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("runs/tier0"))
    args = parser.parse_args()
    payload = run_tier0(args.cells, args.out_dir)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
