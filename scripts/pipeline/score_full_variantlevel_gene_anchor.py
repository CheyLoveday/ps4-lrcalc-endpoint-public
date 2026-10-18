from __future__ import annotations

"""Score every AZ PheWAS variant-level row at 0.5x, 1x, 2x of each gene's canonical anchor OR.

Canonical anchor OR per gene: lowest anchor_p within the ClinGen VCEP anchor panel
(runs/manuscript_derivation/clingen_vcep_anchor_panel.json). If a gene has multiple
curations, use the one with the lowest anchor_p. Deterministic and defensible.

Output: one flat CSV per row x 3 multipliers (0.5, 1.0, 2.0). No pre-filtering.

Scoring formulas reimplemented from analyze_azphewas_boundary_comparison.py.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.pipeline.beta_tails import beta_log_lr
from scripts.pipeline.fixed_boundary import fixed_boundary_p_vector as _shared_fixed_boundary_p_vector

EP_LOG_BASE = math.log(2.08)
MULTIPLIERS = (0.5, 1.0, 2.0)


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


def canonical_anchor_per_gene(panel_path: Path) -> dict[str, dict]:
    data = json.loads(panel_path.read_text())
    by_gene: dict[str, list[dict]] = {}
    for entry in data["entries"]:
        by_gene.setdefault(entry["gene"], []).append(entry)
    result: dict[str, dict] = {}
    for gene, entries in by_gene.items():
        scored = [e for e in entries if (e.get("anchor") or {}).get("anchor_p") is not None]
        if not scored:
            continue
        best = min(scored, key=lambda e: float(e["anchor"]["anchor_p"]))
        result[gene] = {
            "anchor_OR": float(best["anchor"]["anchor_OR"]),
            "anchor_p": float(best["anchor"]["anchor_p"]),
            "anchor_phenotype": best["anchor"].get("phenotype_clean"),
            "anchor_mondo": best.get("mondo_id"),
            "anchor_disease": best.get("clingen_disease"),
            "anchor_vcep_family": best.get("vcep_family"),
            "anchor_collapsing_model": best["anchor"].get("collapsing_model"),
            "anchor_ancestry": best["anchor"].get("ancestry"),
            "anchor_clingen_classification": best.get("clingen_classification"),
        }
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant-csv", default="artifacts/source/azphewas_gene_downloads/azphewas_all_genes_full_with_derived_counts.csv")
    ap.add_argument("--panel-json", default="runs/manuscript_derivation/clingen_vcep_anchor_panel.json")
    ap.add_argument("--out-csv", default="runs/manuscript_derivation/full_variantlevel_scored_0p5_1_2x_gene_anchor.csv")
    ap.add_argument("--anchor-summary", default="runs/manuscript_derivation/gene_canonical_anchor_for_scoring.json")
    args = ap.parse_args()

    variant_csv = Path(args.variant_csv)
    panel_json = Path(args.panel_json)
    out_csv = Path(args.out_csv)
    anchor_out = Path(args.anchor_summary)

    anchors = canonical_anchor_per_gene(panel_json)
    anchor_out.parent.mkdir(parents=True, exist_ok=True)
    anchor_out.write_text(json.dumps(anchors, indent=2, sort_keys=True) + "\n")
    print(f"Anchors picked for {len(anchors)} genes; saved {anchor_out}")

    df = pd.read_csv(variant_csv)
    print(f"Loaded variant table: {len(df):,} rows, {df['gene'].nunique()} genes")

    df = df[df["gene"].isin(anchors)].copy()
    print(f"Restricted to genes with anchors: {len(df):,} rows, {df['gene'].nunique()} genes")

    required = ["no_cases", "no_controls", "case_carriers", "control_carriers", "case_noncarriers", "control_noncarriers"]
    df = df.dropna(subset=required).copy()
    print(f"After dropping rows missing 2x2 cells: {len(df):,} rows")

    df["anchor_OR"] = df["gene"].map({g: v["anchor_OR"] for g, v in anchors.items()})
    df["anchor_p"] = df["gene"].map({g: v["anchor_p"] for g, v in anchors.items()})
    df["anchor_phenotype"] = df["gene"].map({g: v["anchor_phenotype"] for g, v in anchors.items()})
    df["anchor_mondo"] = df["gene"].map({g: v["anchor_mondo"] for g, v in anchors.items()})
    df["anchor_disease"] = df["gene"].map({g: v["anchor_disease"] for g, v in anchors.items()})
    df["anchor_vcep_family"] = df["gene"].map({g: v["anchor_vcep_family"] for g, v in anchors.items()})

    parts = []
    for mult in MULTIPLIERS:
        tmp = df.copy()
        tmp["multiplier"] = mult
        target = df["anchor_OR"] * mult
        scored_rows = []
        for target_val, subset in zip(target.unique(), []):
            pass
        for (anchor_or_val,), subset in df.groupby(["anchor_OR"], sort=False):
            subset = subset.copy()
            scored = score_target(subset, anchor_or_val * mult)
            scored["multiplier"] = mult
            scored["score_target_OR"] = anchor_or_val * mult
            scored_rows.append(scored)
        part = pd.concat(scored_rows, ignore_index=True)
        parts.append(part)
        print(f"  Scored multiplier {mult}x: {len(part):,} rows")

    all_scored = pd.concat(parts, ignore_index=True)
    print(f"Combined scored output: {len(all_scored):,} rows")

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    all_scored.to_csv(out_csv, index=False)
    print(f"Wrote {out_csv}")


if __name__ == "__main__":
    main()
