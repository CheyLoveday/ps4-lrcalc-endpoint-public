#!/usr/bin/env python3
# ruff: noqa: E402
"""Stage 8 anchor target computation.

Per `(gene, ancestry, phenotype_id, dyad)` tuple, computes three candidate
dataset-derived anchor targets (priority 1 ClinVar P/LP, priority 2 canonical
pathogenic class, priority 3 gene-pooled) under the data-unavailable-only
fallback rule. Emits `anchor_targets.csv` with the chained anchor and
the per-priority anchors as separate columns.

Locked per `.dev/plans/2026-04-29_stage8_empirical_analysis_implementation.md`:

- K_clinvar_anchor = K_canonical_anchor = K_gene_pooled_anchor = 10
- BRCA1 canonical = [ptv]; MYH7 canonical = [raredmg]
- Anchor pool: BRCA1 = [ptv, raredmg]; MYH7 = [raredmg]
- Pool excludes synonymous and ClinVar-B/LB
- Fallback rule: data-unavailable-only (NEVER fall through because OR <= 1)
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.score_stage8 import assign_dyad_to_phenotype
from scripts.pipeline_common import write_json

MUTUALLY_EXCLUSIVE_SUM_CLASSES: frozenset[str] = frozenset({
    "ptv",
    "raredmg",
    "syn",
})

# Fallback copy of config/stage8/dyads.yaml for direct unit tests. Production
# callers should pass --dyads so scorer and anchor computation share one config.
DEFAULT_DYADS: dict[str, dict] = {
    "BRCA1": {
        "HBOC_breast": {
            "icd_patterns": ["C50", "Block C50-C50", "D05", "Z853"],
            "self_report_codes": ["20001#1002"],
        },
        "HBOC_ovarian": {
            "icd_patterns": ["C56", "C57", "Block C56-C56"],
            "self_report_codes": ["20001#1039"],
        },
    },
    "MYH7": {
        "cardiomyopathy": {
            "icd_patterns": ["I42", "Block I30-I52"],
            "self_report_codes": [],
        },
    },
}


def assign_dyad(gene: str, phenotype_name: str | None) -> str | None:
    """Assign the locked dyad given (gene, phenotype_name)."""
    return assign_dyad_to_phenotype(gene, phenotype_name, DEFAULT_DYADS)


def load_phenotype_name_map(variant_level_path: Path) -> dict[str, str]:
    """Build phenotype_id -> phenotype_name lookup from variant-level data."""
    vl = pd.read_csv(variant_level_path, usecols=["phenotype_id", "phenotype_name"], low_memory=False)
    return vl.drop_duplicates("phenotype_id").set_index("phenotype_id")["phenotype_name"].to_dict()


def anchor_tuple_key(
    gene: object,
    ancestry: object,
    phenotype_id: object,
    dyad: object,
) -> tuple[str, str, str, str]:
    return (str(gene), str(ancestry), str(phenotype_id), str(dyad))


def load_clinvar_carrier_lookup(path: Path | None) -> dict[tuple[str, str, str, str], pd.DataFrame]:
    """Load optional ClinVar P/LP carrier-count rows keyed like anchor targets.

    Expected CSV/TSV columns:
    `gene, ancestry, phenotype_id, dyad, a, b, N1, N2`.
    Optional `c, d` columns are ignored and recomputed from N1/N2 after pooling.
    This keeps the ClinVar source explicit rather than silently fabricating
    priority-1 anchors from incomplete annotation.
    """
    if path is None:
        return {}
    sep = "\t" if path.suffix.lower() in {".tsv", ".tab"} else ","
    frame = pd.read_csv(path, sep=sep)
    required = {"gene", "ancestry", "phenotype_id", "dyad", "a", "b", "N1", "N2"}
    missing = required.difference(frame.columns)
    if missing:
        raise SystemExit(
            f"{path} missing required ClinVar carrier columns: {sorted(missing)}"
        )
    lookup: dict[tuple[str, str, str, str], pd.DataFrame] = {}
    for key, group in frame.groupby(["gene", "ancestry", "phenotype_id", "dyad"], dropna=False):
        lookup[anchor_tuple_key(*key)] = group.copy()
    return lookup


def safe_or(a: float, b: float, c: float, d: float) -> float:
    """Vectorised-friendly point-estimate OR with NaN at degenerate cells."""
    if a is None or pd.isna(a) or pd.isna(b) or pd.isna(c) or pd.isna(d):
        return np.nan
    if b == 0 or c == 0:
        return np.nan
    return float((a * d) / (b * c))


def gate_finite(a: float, b: float, c: float, d: float) -> bool:
    return all(x >= 1 for x in [a, b, c, d])


def mask_union_method_for_classes(classes: list[str]) -> str:
    """Return the permitted carrier-union method for a class list.

    Stage 8 never silently sums overlapping AZ masks for anchors. Single masks
    are safe; the simple consequence-like masks below are treated as mutually
    exclusive. Broader masks such as UR/URmtr/flexnonsynmtr require a
    precomputed union table before they can be pooled.
    """
    unique = list(dict.fromkeys(str(c) for c in classes if str(c)))
    if len(unique) <= 1:
        return "single_mask"
    if set(unique).issubset(MUTUALLY_EXCLUSIVE_SUM_CLASSES):
        return "mutually_exclusive_sum"
    return "not_estimable_overlapping_masks"


def pool_burden_rows(rows: pd.DataFrame) -> dict[str, float]:
    """Pool burden rows by summing carrier counts.

    All rows assumed to share the same N1, N2 (cohort scope). Callers must
    guard overlapping-mask pools before this function is used.
    """
    if len(rows) == 0:
        return {"a": 0.0, "b": 0.0, "c": np.nan, "d": np.nan, "N1": np.nan, "N2": np.nan}
    a = rows["a"].sum()
    b = rows["b"].sum()
    # N1, N2 are cohort scope - take max in case rows have minor differences from snapshot artefacts.
    n1 = rows["N1"].max()
    n2 = rows["N2"].max()
    c = n1 - a
    d = n2 - b
    return {"a": float(a), "b": float(b), "c": float(c), "d": float(d), "N1": float(n1), "N2": float(n2)}


def compute_per_phenotype_anchors(
    burden_rows: pd.DataFrame,
    canonical_classes: list[str],
    pool_classes: list[str],
    excluded_pool_classes: list[str],
    k_clinvar: int,
    k_canonical: int,
    k_gene_pooled: int,
    clinvar_carriers: pd.DataFrame | None = None,
) -> dict[str, float | str]:
    """Compute the three candidate anchors for one (gene, ancestry, phenotype_id, dyad) tuple.

    Returns a dict with: x_g_clinvar, n_clinvar_plp_carriers,
                          x_g_canonical, n_canonical_carriers,
                          x_g_gene_pooled, n_gene_pooled_carriers,
                          target_or_anchor, anchor_priority_used.
    """
    out: dict[str, float | str] = {
        "x_g_clinvar": np.nan,
        "n_clinvar_plp_carriers": 0,
        "clinvar_carrier_union_method": "not_provided",
        "x_g_canonical": np.nan,
        "n_canonical_carriers": 0,
        "x_g_gene_pooled": np.nan,
        "n_gene_pooled_carriers": 0,
        "target_or_anchor": np.nan,
        "anchor_priority_used": "none",
        "canonical_mask_union_method": mask_union_method_for_classes(canonical_classes),
        "gene_pooled_mask_union_method": mask_union_method_for_classes(pool_classes),
        "anchor_mask_union_method": "none",
    }

    # Priority 1: ClinVar P/LP carriers. Only available if a ClinVar
    # carrier-count table is provided AND the sum is >= K_clinvar.
    if clinvar_carriers is not None:
        out["clinvar_carrier_union_method"] = "no_matching_rows"
    if clinvar_carriers is not None and len(clinvar_carriers) > 0:
        plp = clinvar_carriers
        if "carrier_union_method" in plp.columns:
            methods = sorted({
                str(v) for v in plp["carrier_union_method"].dropna().astype(str)
                if str(v)
            })
            out["clinvar_carrier_union_method"] = (
                "|".join(methods) if methods else "unknown"
            )
        else:
            out["clinvar_carrier_union_method"] = "unknown"
        a_plp = float(plp["a"].sum())
        b_plp = float(plp["b"].sum())
        n1 = float(plp["N1"].max()) if len(plp) > 0 else np.nan
        n2 = float(plp["N2"].max()) if len(plp) > 0 else np.nan
        c_plp = n1 - a_plp
        d_plp = n2 - b_plp
        n_plp = a_plp + b_plp
        out["n_clinvar_plp_carriers"] = int(n_plp)
        if n_plp >= k_clinvar and gate_finite(a_plp, b_plp, c_plp, d_plp):
            out["x_g_clinvar"] = safe_or(a_plp, b_plp, c_plp, d_plp)

    # Priority 2: canonical pathogenic class burden.
    if out["canonical_mask_union_method"] != "not_estimable_overlapping_masks":
        canonical_rows = burden_rows[burden_rows["scored_variant_class"].isin(canonical_classes)]
        pooled_canon = pool_burden_rows(canonical_rows)
        n_canon = pooled_canon["a"] + pooled_canon["b"]
        out["n_canonical_carriers"] = int(n_canon)
        if (
            n_canon >= k_canonical
            and gate_finite(pooled_canon["a"], pooled_canon["b"], pooled_canon["c"], pooled_canon["d"])
        ):
            out["x_g_canonical"] = safe_or(
                pooled_canon["a"], pooled_canon["b"], pooled_canon["c"], pooled_canon["d"]
            )

    # Priority 3: gene-pooled (anchor pool minus exclusions).
    pool_classes_after_exclusion = [
        cls for cls in pool_classes if cls not in set(excluded_pool_classes)
    ]
    out["gene_pooled_mask_union_method"] = mask_union_method_for_classes(
        pool_classes_after_exclusion
    )
    if out["gene_pooled_mask_union_method"] != "not_estimable_overlapping_masks":
        pool_rows = burden_rows[
            burden_rows["scored_variant_class"].isin(pool_classes_after_exclusion)
        ]
        pooled_gene = pool_burden_rows(pool_rows)
        n_gene = pooled_gene["a"] + pooled_gene["b"]
        out["n_gene_pooled_carriers"] = int(n_gene)
        if (
            n_gene >= k_gene_pooled
            and gate_finite(pooled_gene["a"], pooled_gene["b"], pooled_gene["c"], pooled_gene["d"])
        ):
            out["x_g_gene_pooled"] = safe_or(
                pooled_gene["a"], pooled_gene["b"], pooled_gene["c"], pooled_gene["d"]
            )

    # Chained fallback by data-availability only.
    if not pd.isna(out["x_g_clinvar"]):
        out["target_or_anchor"] = out["x_g_clinvar"]
        out["anchor_priority_used"] = "clinvar"
        out["anchor_mask_union_method"] = "precomputed_union_mask"
    elif not pd.isna(out["x_g_canonical"]):
        out["target_or_anchor"] = out["x_g_canonical"]
        out["anchor_priority_used"] = "canonical"
        out["anchor_mask_union_method"] = out["canonical_mask_union_method"]
    elif not pd.isna(out["x_g_gene_pooled"]):
        out["target_or_anchor"] = out["x_g_gene_pooled"]
        out["anchor_priority_used"] = "gene_pooled"
        out["anchor_mask_union_method"] = out["gene_pooled_mask_union_method"]

    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--row-universe", type=Path, required=True,
                        help="Path to az_row_universe_frozen.csv")
    parser.add_argument("--variant-level", type=Path, required=True,
                        help="Path to variant_level.csv (for phenotype_name lookup)")
    parser.add_argument("--anchor-policy", type=Path, required=True,
                        help="Path to anchor_policy.yaml")
    parser.add_argument("--dyads", type=Path, default=None,
                        help="Optional dyads.yaml; defaults to built-in locked dyads for tests")
    parser.add_argument("--clinvar-carriers", type=Path, default=None,
                        help="Optional CSV/TSV of ClinVar P/LP carrier-count rows")
    parser.add_argument("--output", type=Path, required=True,
                        help="Output anchor_targets.csv path")
    parser.add_argument("--manifest", type=Path, default=None,
                        help="Optional manifest JSON output")
    args = parser.parse_args()

    policy = yaml.safe_load(args.anchor_policy.read_text(encoding="utf-8"))
    dyads_cfg = (
        yaml.safe_load(args.dyads.read_text(encoding="utf-8"))
        if args.dyads is not None
        else DEFAULT_DYADS
    )
    canonical_map: dict[str, dict[str, list[str]]] = policy["canonical_anchor_classes"]
    pool_map: dict[str, list[str]] = policy["anchor_pool_classes"]
    excluded_pool: list[str] = policy.get("exclude_from_anchor_pool", {}).get("variant_class", [])
    k_clinvar = int(policy["K_clinvar_anchor"])
    k_canonical = int(policy["K_canonical_anchor"])
    k_gene_pooled = int(policy["K_gene_pooled_anchor"])
    clinvar_lookup = load_clinvar_carrier_lookup(args.clinvar_carriers)
    clinvar_table_provided = args.clinvar_carriers is not None

    # Load AZ data.
    row = pd.read_csv(args.row_universe)
    ph_map = load_phenotype_name_map(args.variant_level)
    if "phenotype_name" in row.columns:
        row["phenotype_name"] = row["phenotype_name"].fillna(
            row["phenotype_id"].map(ph_map)
        )
    elif "dyad_phenotype" in row.columns:
        mapped_phenotype = row["phenotype_id"].map(ph_map)
        dyad_phenotype = row["dyad_phenotype"]
        row["phenotype_name"] = dyad_phenotype.where(
            dyad_phenotype.astype(str).str.contains("#", regex=False),
            mapped_phenotype,
        ).fillna(
            mapped_phenotype
        )
    else:
        row["phenotype_name"] = row["phenotype_id"].map(ph_map)
    row["dyad"] = [
        assign_dyad_to_phenotype(g, n, dyads_cfg)
        for g, n in zip(row["gene"], row["phenotype_name"], strict=False)
    ]

    # Filter to genes with declared canonical classes.
    target_genes = set(canonical_map.keys())
    row = row[row["gene"].isin(target_genes) & row["dyad"].notna()].copy()
    anchor_key_universe = {
        anchor_tuple_key(g, a, p, d)
        for g, a, p, d in row[["gene", "ancestry", "phenotype_id", "dyad"]]
        .drop_duplicates()
        .itertuples(index=False, name=None)
    }
    clinvar_carrier_key_universe = set(clinvar_lookup.keys())
    matched_clinvar_carrier_keys = anchor_key_universe & clinvar_carrier_key_universe
    unmatched_clinvar_carrier_keys = clinvar_carrier_key_universe - anchor_key_universe

    # Per (gene, ancestry, phenotype_id, dyad), compute three anchors.
    results: list[dict[str, str | float | int]] = []
    grouped = row.groupby(["gene", "ancestry", "phenotype_id", "dyad"], dropna=False)
    for (gene, ancestry, phenotype_id, dyad), group in grouped:
        # Determine canonical classes for this dyad.
        dyad_short = dyad.replace(f"{gene}_", "") if dyad and dyad.startswith(f"{gene}_") else dyad
        # Map dyad short name to canonical_anchor_classes key. Try exact match first,
        # then fall back to general key.
        canonical_for_dyad: list[str] = []
        if gene in canonical_map:
            cm = canonical_map[gene]
            # Try the dyad short form first.
            for k, v in cm.items():
                if k == dyad_short or k in dyad:
                    canonical_for_dyad = v
                    break
            if not canonical_for_dyad:
                # Use the first key as default for this gene (covers MYH7 cardiomyopathy_broad/HCM/DCM).
                canonical_for_dyad = next(iter(cm.values()))

        pool_for_gene = pool_map.get(gene, [])

        carrier_key = anchor_tuple_key(gene, ancestry, phenotype_id, dyad)
        clinvar_rows = clinvar_lookup.get(carrier_key)
        if clinvar_table_provided and clinvar_rows is None:
            clinvar_rows = pd.DataFrame(
                columns=["a", "b", "N1", "N2", "carrier_union_method"]
            )

        anchor = compute_per_phenotype_anchors(
            burden_rows=group,
            canonical_classes=canonical_for_dyad,
            pool_classes=pool_for_gene,
            excluded_pool_classes=excluded_pool,
            k_clinvar=k_clinvar,
            k_canonical=k_canonical,
            k_gene_pooled=k_gene_pooled,
            clinvar_carriers=clinvar_rows,
        )
        # Get a representative phenotype_name for this tuple.
        phenotype_name = group["phenotype_name"].iloc[0] if len(group) else None
        results.append({
            "gene": gene,
            "ancestry": ancestry,
            "phenotype_id": phenotype_id,
            "phenotype_name": phenotype_name,
            "dyad": dyad,
            **anchor,
        })

    out_df = pd.DataFrame(results)
    out_df["clinvar_carrier_table_provided"] = bool(clinvar_table_provided)
    if not clinvar_table_provided:
        out_df["clinvar_anchor_status"] = "not_estimable_no_clinvar_carrier_table"
    else:
        out_df["clinvar_anchor_status"] = np.where(
            out_df["x_g_clinvar"].notna(),
            "estimable",
            np.where(
                out_df["n_clinvar_plp_carriers"].fillna(0).astype(int) == 0,
                "not_estimable_no_matching_clinvar_carriers",
                "not_estimable_below_K_or_degenerate",
            ),
        )
    # Stable sort for deterministic output.
    out_df = out_df.sort_values(["gene", "dyad", "ancestry", "phenotype_id"]).reset_index(drop=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(args.output, index=False)

    if args.manifest:
        manifest = {
            "row_universe": str(args.row_universe),
            "variant_level": str(args.variant_level),
            "anchor_policy": str(args.anchor_policy),
            "dyads": str(args.dyads) if args.dyads is not None else "DEFAULT_DYADS",
            "clinvar_carriers": str(args.clinvar_carriers) if args.clinvar_carriers is not None else None,
            "n_clinvar_carrier_keys_total": len(clinvar_carrier_key_universe),
            "n_clinvar_carrier_keys_matched": len(matched_clinvar_carrier_keys),
            "n_clinvar_carrier_keys_unmatched": len(unmatched_clinvar_carrier_keys),
            "unmatched_clinvar_carrier_keys_sample": [
                list(key) for key in sorted(unmatched_clinvar_carrier_keys)[:20]
            ],
            "n_rows_out": len(out_df),
            "by_gene_dyad": {f"{g}/{d}": int(n) for (g, d), n in out_df.groupby(["gene","dyad"]).size().items()},
            "anchor_priority_distribution": {k: int(v) for k, v in out_df["anchor_priority_used"].value_counts().items()},
        }
        write_json(args.manifest, manifest)


if __name__ == "__main__":
    main()
