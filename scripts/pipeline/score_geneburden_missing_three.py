from __future__ import annotations

"""Score MSH6, PMS2, TTN at 0.5x/1x/2x canonical anchor OR using gene-burden collapsing CSVs.

These three genes are not in the per-variant AZ PheWAS extract, only in the gene-burden
(per-phenotype × ancestry × collapsing-model) collapsing CSVs. We score them at that
granularity so the 15-gene scope is complete.

Output shape matches the per-variant scored CSV as closely as possible, with a
granularity='gene_burden' column so the two can be distinguished or concatenated.
"""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.pipeline.beta_tails import beta_log_lr
from scripts.pipeline.fixed_boundary import fixed_boundary_p_vector as _shared_fixed_boundary_p_vector

EP_LOG_BASE = math.log(2.08)
MULTIPLIERS = (0.5, 1.0, 2.0)

TARGET_GENES = ("MSH6", "PMS2", "TTN")


def fixed_boundary_p_vector(x: float, n1: np.ndarray, n2: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Compatibility alias for the shared fixed-boundary implementation."""

    return _shared_fixed_boundary_p_vector(x, n1, n2, n)


def beta_lr_ep(a: np.ndarray, b: np.ndarray, p_assoc: np.ndarray, p_non: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    tails = beta_log_lr(a + 1.0, b + 1.0, p_assoc, p_non)
    log_lr = tails["log_lr"]
    ep = log_lr / EP_LOG_BASE
    return log_lr, ep


def tier_from_ep(ep: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    labels = np.full(ep.shape, "vus", dtype=object)
    ranks = np.zeros(ep.shape, dtype=np.int8)
    labels[ep >= 1.0] = "supporting_path"; ranks[ep >= 1.0] = 1
    labels[ep >= 2.0] = "moderate_path"; ranks[ep >= 2.0] = 2
    labels[ep >= 4.0] = "strong_path"; ranks[ep >= 4.0] = 3
    labels[ep >= 8.0] = "very_strong_path"; ranks[ep >= 8.0] = 4
    labels[ep <= -1.0] = "supporting_benign"; ranks[ep <= -1.0] = -1
    labels[ep <= -2.0] = "moderate_benign"; ranks[ep <= -2.0] = -2
    labels[ep <= -4.0] = "strong_benign"; ranks[ep <= -4.0] = -3
    labels[ep <= -8.0] = "very_strong_benign"; ranks[ep <= -8.0] = -4
    return labels, ranks


def score_target(frame: pd.DataFrame, target_or: float) -> pd.DataFrame:
    n1 = frame["no_cases"].to_numpy(dtype=float)
    n2 = frame["no_controls"].to_numpy(dtype=float)
    a = frame["case_carriers"].to_numpy(dtype=float)
    b = frame["control_carriers"].to_numpy(dtype=float)
    c = frame["case_noncarriers"].to_numpy(dtype=float)
    d = frame["control_noncarriers"].to_numpy(dtype=float)
    n = a + b
    x = float(target_or)

    leaky_scoreable = (c + d) > 0.0
    p_leaky_assoc = np.full_like(c, np.nan, dtype=float)
    p_leaky_non = np.full_like(c, np.nan, dtype=float)
    np.divide(x * c, x * c + d, out=p_leaky_assoc, where=leaky_scoreable)
    np.divide(c, c + d, out=p_leaky_non, where=leaky_scoreable)
    p_leaky_assoc = np.clip(p_leaky_assoc, 0.0, 1.0)
    p_leaky_non = np.clip(p_leaky_non, 0.0, 1.0)
    p_fixed_assoc = fixed_boundary_p_vector(x, n1, n2, n)
    p_fixed_non = n1 / (n1 + n2)

    log_lr_leaky, ep_leaky = beta_lr_ep(a, b, p_leaky_assoc, p_leaky_non)
    log_lr_fixed, ep_fixed = beta_lr_ep(a, b, p_fixed_assoc, p_fixed_non)

    ep_leaky = np.where(leaky_scoreable, ep_leaky, np.nan)
    log_lr_leaky = np.where(leaky_scoreable, log_lr_leaky, np.nan)

    tier_leaky, rank_leaky = tier_from_ep(ep_leaky)
    tier_fixed, rank_fixed = tier_from_ep(ep_fixed)
    tier_leaky[~leaky_scoreable] = "unscoreable"
    delta_ep = ep_leaky - ep_fixed
    comparison_scoreable = leaky_scoreable & np.isfinite(delta_ep)

    geometry_k1 = a * d - b * c
    geometry_kx = a * d - x * b * c

    out = frame.copy()
    out["target_or"] = x
    out["plug_in_EP"] = ep_leaky
    out["fixed_margin_EP"] = ep_fixed
    out["delta_EP"] = delta_ep
    out["plug_in_logLR"] = log_lr_leaky
    out["fixed_margin_logLR"] = log_lr_fixed
    out["comparison_scoreable"] = comparison_scoreable
    out["tier_plug_in"] = tier_leaky
    out["tier_fixed_margin"] = tier_fixed
    out["tier_rank_plug_in"] = rank_leaky
    out["tier_rank_fixed_margin"] = rank_fixed
    out["tier_flip"] = comparison_scoreable & (tier_leaky != tier_fixed)
    out["tier_upgrade"] = comparison_scoreable & (rank_leaky > rank_fixed)
    out["tier_downgrade"] = comparison_scoreable & (rank_leaky < rank_fixed)
    out["geometry_K1"] = geometry_k1
    out["geometry_Kx"] = geometry_kx
    return out


def load_gene_burden(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df = df.rename(columns={
        "phenotype_name": "phenotype_name",
        "cases": "no_cases",
        "controls": "no_controls",
        "n_cases_with_qv": "case_carriers",
        "n_controls_with_qv": "control_carriers",
    })
    df["case_noncarriers"] = df["no_cases"] - df["case_carriers"]
    df["control_noncarriers"] = df["no_controls"] - df["control_carriers"]
    return df


def main() -> None:
    anchors_path = Path("runs/manuscript_derivation/gene_canonical_anchor_for_scoring.json")
    anchors = json.loads(anchors_path.read_text())

    all_parts: list[pd.DataFrame] = []
    for gene in TARGET_GENES:
        if gene not in anchors:
            print(f"[skip] {gene}: no canonical anchor")
            continue
        anchor_or = anchors[gene]["anchor_OR"]
        burden_path = Path(f"artifacts/source/azphewas_collapsing_csv/{gene}_binary_500kWGS_AZPheWAS.csv")
        if not burden_path.exists():
            print(f"[skip] {gene}: no burden CSV at {burden_path}")
            continue
        df = load_gene_burden(burden_path)
        required = ["no_cases", "no_controls", "case_carriers", "control_carriers", "case_noncarriers", "control_noncarriers"]
        df = df.dropna(subset=required).copy()
        df["anchor_OR"] = anchor_or
        df["anchor_p"] = anchors[gene]["anchor_p"]
        df["anchor_phenotype"] = anchors[gene]["anchor_phenotype"]
        df["anchor_mondo"] = anchors[gene]["anchor_mondo"]
        df["anchor_disease"] = anchors[gene]["anchor_disease"]
        df["anchor_vcep_family"] = anchors[gene]["anchor_vcep_family"]
        print(f"{gene}: {len(df):,} gene-burden rows; anchor_OR={anchor_or:.3f}")

        for mult in MULTIPLIERS:
            scored = score_target(df, anchor_or * mult)
            scored["multiplier"] = mult
            scored["score_target_OR"] = anchor_or * mult
            scored["granularity"] = "gene_burden"
            all_parts.append(scored)

    if not all_parts:
        raise SystemExit("No rows scored; nothing to write")

    combined = pd.concat(all_parts, ignore_index=True)
    out_path = Path("runs/manuscript_derivation/geneburden_scored_0p5_1_2x_msh6_pms2_ttn.csv")
    combined.to_csv(out_path, index=False)
    print(f"Wrote {out_path} with {len(combined):,} rows")

    # Quick stats
    scoreable = combined[combined["comparison_scoreable"] == True]
    print()
    print(f"Scoreable rows: {len(scoreable):,}")
    print(f"Tier flips (any EP): {int(scoreable['tier_flip'].sum()):,}")
    for m, sub in scoreable.groupby("multiplier"):
        flips = int(sub["tier_flip"].sum())
        rate = flips / len(sub) if len(sub) else 0
        print(f"  {m}x: {len(sub):,} rows, {flips:,} flips ({rate:.2%})")
    print()
    print("Tier flips by gene × multiplier:")
    pivot = scoreable.pivot_table(index="gene", columns="multiplier", values="tier_flip", aggfunc="sum", fill_value=0).astype(int)
    print(pivot.to_string())
    print()
    in_18 = scoreable[(scoreable["plug_in_EP"].between(1.0, 8.0)) & (scoreable["fixed_margin_EP"].between(1.0, 8.0))]
    print(f"Rows with both EPs in [1,8]: {len(in_18):,}; tier flips in that subset: {int(in_18['tier_flip'].sum()):,}")


if __name__ == "__main__":
    main()
