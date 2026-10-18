#!/usr/bin/env python3
"""Rank AZ PheWAS collapsing-CSV cells by mechanism-predicted ΔEP magnitude.

Consumes the gene-centric collapsing CSV in either AZ portal-download schema
(columns Phenotype, Ancestry, Collapsing model, Odds ratio, P value, No.
cases, No. cases with QV, No. controls, No. controls with QV, etc.) or
API-derived snake_case schema, normalizes the columns, and scores each cell on:

  - mechanism_target_or      : row's reported OR (x)
  - mechanism_ladder         : closest ladder position in the locked baseline
  - baseline_median_deltaEP  : median ΔEP across the gene's rows at that ladder
  - baseline_extreme_share   : share of rows with |ΔEP|>=2 at that ladder
  - cell_informativeness     : carrier-count weight, proof-derived
  - targeting_score          : |baseline_median_deltaEP| * cell_informativeness *
                               1/p_value   (log-scaled), higher = better anchor
  - proof_tier               : PS4-aligned strength tier from ladder position

Top-K cells per (model, ancestry) are flagged as proof-targeted anchors.
Useful for picking the 1x target OR *before* running the full regime
decomposition — we preferentially target cells the mechanism predicts will
show largest plug-in vs fixed-margin divergence.

Usage:
    uv run python scripts/target_azphewas_cells_by_mechanism.py \\
        --portal-csv uploads/BRCA2_binary_...AZ_PheWAS_Portal.csv \\
        --gene BRCA2 \\
        --baseline-csv artifacts/source/azphewas_boundary_comparison/geometry_bridge_relative_likelihood_full/metrics/summary_by_target_or_and_gene.csv \\
        --output runs/manuscript_derivation/brca2_targeted_cells.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

LADDER = [1.2, 1.5, 2.0, 3.0, 4.0, 5.0, 7.5, 10.0, 15.0, 20.0, 30.0, 50.0, 100.0]

# PS4 tier bands keyed to ClinGen-style OR cutoffs (applied to ladder positions)
PROOF_TIERS = [
    (100.0, "PS4_vvstrong"),
    (20.0, "PS4_vstrong"),
    (10.0, "PS4_vstrong"),
    (5.0, "PS4_strong"),
    (3.0, "PS4_moderate"),
    (2.0, "PS4_supporting"),
    (1.0, "below_PS4"),
]

CANONICAL_COLUMN_ALIASES = {
    "phenotype": ("phenotype", "Phenotype", "phenotype_name"),
    "ancestry": ("ancestry", "Ancestry"),
    "collapsing_model": ("collapsing_model", "Collapsing model"),
    "category": ("category", "Phenotypic category", "category_name"),
    "p_value": ("p_value", "P value"),
    "odds_ratio": ("odds_ratio", "Odds ratio"),
    "n_cases": ("n_cases", "No. cases", "cases"),
    "n_controls": ("n_controls", "No. controls", "controls"),
    "cases_qv": ("cases_qv", "No. cases with QV", "n_cases_with_qv"),
    "controls_qv": ("controls_qv", "No. controls with QV", "n_controls_with_qv"),
    "case_freq": ("case_freq", "Proportion cases with QV", "case_frequency"),
    "control_freq": (
        "control_freq",
        "Proportion controls with QV",
        "control_frequency",
    ),
    "or_lci": ("or_lci", "Odds ratio LCI", "odds_ratio_lci"),
    "or_uci": ("or_uci", "Odds ratio UCI", "odds_ratio_uci"),
    "n_total": ("n_total", "No. samples", "samples"),
}

REQUIRED_SCORING_COLUMNS = (
    "phenotype",
    "ancestry",
    "collapsing_model",
    "category",
    "p_value",
    "odds_ratio",
    "n_cases",
    "n_controls",
    "cases_qv",
    "controls_qv",
)


def closest_ladder(x: float) -> float:
    return min(LADDER, key=lambda y: abs(y - x))


def proof_tier(ladder_or: float) -> str:
    for threshold, label in PROOF_TIERS:
        if ladder_or >= threshold:
            return label
    return "below_PS4"


def cell_informativeness(a_cases: int, a_ctrls: int, n_cases: int, n_ctrls: int) -> float:
    """Weight reflecting the refutation's mechanism: the cell is informative when
    both case-carriers and control-carriers are non-degenerate AND the case
    carrier fraction exceeds the control carrier fraction by a material margin.
    Degenerate cells (a_cases<2 or a_ctrls<2) are down-weighted because the
    beta interval A(r,s) collapses and the plug-in vs fixed-margin gap is
    dominated by noise, not by the algebraic boundary.
    """
    if a_cases < 2 or a_ctrls < 2 or n_cases < 10 or n_ctrls < 10:
        return 0.0
    f_cases = a_cases / n_cases
    f_ctrls = a_ctrls / n_ctrls
    if f_cases <= f_ctrls:
        return 0.0
    # Log-scale asymmetry weight, bounded to [0, ~5]
    asymmetry = math.log1p((f_cases - f_ctrls) / max(f_ctrls, 1e-6))
    volume = math.log1p(min(a_cases, 200))  # saturates by a_cases=200
    return asymmetry * volume


def normalize_columns(rows: list[dict]) -> list[dict]:
    """Map portal Title Case and API snake_case headers to canonical names."""
    normalized_rows: list[dict] = []
    for row_index, row in enumerate(rows, start=1):
        normalized = dict(row)
        for canonical, aliases in CANONICAL_COLUMN_ALIASES.items():
            present = [(alias, row.get(alias, "")) for alias in aliases if alias in row]
            nonempty = [(alias, value) for alias, value in present if value not in (None, "")]
            if not nonempty:
                continue
            values = {str(value) for _, value in nonempty}
            if len(values) > 1:
                aliases_seen = ", ".join(alias for alias, _ in nonempty)
                raise ValueError(
                    f"Conflicting values for canonical column {canonical!r} "
                    f"on row {row_index}: {aliases_seen}"
                )
            normalized[canonical] = str(nonempty[0][1])
        normalized_rows.append(normalized)

    if normalized_rows:
        missing = [
            column for column in REQUIRED_SCORING_COLUMNS if column not in normalized_rows[0]
        ]
        if missing:
            raise ValueError(
                "Missing required AZ PheWAS columns after schema normalization: "
                + ", ".join(missing)
            )
    return normalized_rows


def read_baseline_regimes(path: Path, gene: str) -> dict[float, dict]:
    out: dict[float, dict] = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if row["gene"] != gene:
                continue
            t = float(row["target_or"])
            out[t] = {
                "median_delta_EP": float(row["median_delta_EP"]),
                "extreme_share": float(row["abs_delta_ge_2_ep_share"]),
                "tier_flip_share": float(row["tier_flip_share"]),
                "tier_upgrade_count": int(row["tier_upgrade_count"]),
                "tier_downgrade_count": int(row["tier_downgrade_count"]),
                "rows": int(row["rows"]),
            }
    return out


def safe_float(v: str) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def safe_int(v: str) -> int | None:
    try:
        return int(float(v)) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def score_rows(portal_rows: list[dict], baseline: dict[float, dict]) -> list[dict]:
    scored: list[dict] = []
    for r in portal_rows:
        x = safe_float(r.get("odds_ratio", ""))
        p = safe_float(r.get("p_value", ""))
        a_cases = safe_int(r.get("cases_qv", ""))
        a_ctrls = safe_int(r.get("controls_qv", ""))
        n_cases = safe_int(r.get("n_cases", ""))
        n_ctrls = safe_int(r.get("n_controls", ""))
        if None in (x, p, a_cases, a_ctrls, n_cases, n_ctrls):
            continue
        if x <= 1.0 or p >= 1.0:
            continue
        ladder = closest_ladder(x)
        regime = baseline.get(ladder)
        if regime is None:
            continue
        info = cell_informativeness(a_cases, a_ctrls, n_cases, n_ctrls)
        if info == 0.0:
            continue
        # Targeting score: magnitude of baseline divergence x cell informativeness
        # x evidence weight (-log10 p). The ΔEP term is absolute because the
        # paper's claim is bidirectional (over- or under-call relative to
        # fixed-margin).
        targeting = abs(regime["median_delta_EP"]) * info * (-math.log10(p))
        scored.append({
            "phenotype": r.get("phenotype", ""),
            "ancestry": r.get("ancestry", ""),
            "collapsing_model": r.get("collapsing_model", ""),
            "category": r.get("category", ""),
            "portal_OR": x,
            "portal_pvalue": p,
            "portal_OR_LCI": safe_float(r.get("or_lci", "")),
            "portal_OR_UCI": safe_float(r.get("or_uci", "")),
            "cases_QV": a_cases,
            "controls_QV": a_ctrls,
            "n_cases": n_cases,
            "n_controls": n_ctrls,
            "case_carrier_frac": a_cases / n_cases,
            "control_carrier_frac": a_ctrls / n_ctrls,
            "mechanism_ladder": ladder,
            "proof_tier": proof_tier(ladder),
            "baseline_median_deltaEP": regime["median_delta_EP"],
            "baseline_extreme_share": regime["extreme_share"],
            "baseline_tier_flip_share": regime["tier_flip_share"],
            "baseline_flip_upgrade_count": regime["tier_upgrade_count"],
            "baseline_flip_downgrade_count": regime["tier_downgrade_count"],
            "cell_informativeness": info,
            "targeting_score": targeting,
        })
    scored.sort(key=lambda r: r["targeting_score"], reverse=True)
    return scored


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--portal-csv", type=Path, required=True)
    p.add_argument("--gene", required=True)
    p.add_argument("--baseline-csv", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--top-k-per-model", type=int, default=5)
    p.add_argument("--summary-json", type=Path, default=None)
    return p.parse_args()


def main() -> int:
    args = parse_args()
    with open(args.portal_csv, newline="") as f:
        portal = normalize_columns(list(csv.DictReader(f)))
    baseline = read_baseline_regimes(args.baseline_csv, args.gene)
    if not baseline:
        raise SystemExit(f"No baseline rows for gene={args.gene} in {args.baseline_csv}")
    scored = score_rows(portal, baseline)

    # Top-K per (collapsing_model, ancestry)
    from collections import defaultdict
    by_key: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in scored:
        by_key[(r["collapsing_model"], r["ancestry"])].append(r)
    top_rows: list[dict] = []
    for (m, a), rows in by_key.items():
        top_rows.extend(rows[: args.top_k_per_model])
    top_rows.sort(key=lambda r: r["targeting_score"], reverse=True)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(top_rows[0].keys()) if top_rows else []
    with open(args.output, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(top_rows)
    print(f"Wrote {len(top_rows)} proof-targeted cells to {args.output}")
    print(f"  (from {len(scored)} scoreable / {len(portal)} total portal rows)")

    if args.summary_json:
        overall_top = top_rows[:10]
        payload = {
            "gene": args.gene,
            "portal_csv": str(args.portal_csv),
            "baseline_csv": str(args.baseline_csv),
            "total_portal_rows": len(portal),
            "scoreable_cells": len(scored),
            "top_proof_targeted_cells_overall": overall_top,
            "top_anchor_per_model_per_ancestry": {
                f"{m}|{a}": rows[0] for (m, a), rows in by_key.items() if rows
            },
        }
        args.summary_json.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n"
        )
        print(f"Wrote summary to {args.summary_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
