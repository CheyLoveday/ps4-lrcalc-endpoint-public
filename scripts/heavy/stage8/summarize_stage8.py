#!/usr/bin/env python3
# ruff: noqa: E402
"""Stage 8 aggregator - emits S0-S7 + transparency_table from wide tables.

Reads `scored_variant_wide.csv` and `scored_burden_wide.csv` plus the
scoring-policies config, and emits 10 deterministic JSONs into the
summary directory.

Locked structure per `.dev/plans/2026-04-29_stage8_empirical_analysis_implementation.md`:

- S0 - primary headline (P_MLE, tier-change predicate, gates lock)
- S1 - predicate sensitivity (raw / clipped / tier_flip)
- S2 - policy sensitivity (8 alternatives)
- S3 - row-gate K x W grid
- S4 - denominator sensitivity (variant-level)
- S5 - ascertainment + ancestry strata
- S6 - anchor-family + placebo
- S7 - cross-phenotype consistency
- stage6_replay - row-level kernel replay audit
- transparency_table
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline.delta_EP_kernel import delta_EP_kernel, tier_from_ep
from scripts.pipeline_common import write_json

HEADLINE_FILTERS = [
    "filter_dyad_permissive",
    "filter_observed",
    "mask_meaningful_lr",
    "filter_target_gt1_MLE",
]

GROUP_KEYS_VARIANT = ["gene", "dyad", "variant_class"]
GROUP_KEYS_BURDEN = ["gene", "dyad", "scored_variant_class"]
PATHOGENIC_REGION_CLASSES_VARIANT = {"ptv", "missense_or_damaging_proxy"}
PATHOGENIC_REGION_CLASSES_BURDEN = {"ptv", "raredmg", "raredmg_mtr", "flexdmg", "flexnonsynmtr"}
POLICY_IDS = [
    "MLE", "MLE_CI_upper", "MLE_CI_lower", "MLE_x0.5", "MLE_x2",
    "anchor_chained", "anchor_clinvar_only", "anchor_canonical_only", "anchor_gene_pooled",
]
REPLAY_FLOAT_FIELDS = [
    "EP_p", "EP_f", "EP_p_clipped", "EP_f_clipped", "delta_EP_clipped",
]
REPLAY_INT_FIELDS = ["tier_p", "tier_f"]
REPLAY_BOOL_FIELDS = ["mask_clipped_disagree", "mask_tier_flip"]
EP_CLIP_CAP = 8.0
DISAGREEMENT_THRESHOLD = 1.0
PRIMARY_OUTCOME_ID = "tavtigian_tier_change"
PRIMARY_MASK_TEMPLATE = "mask_tier_flip_{policy}"
SECONDARY_OUTCOME_ID = "clipped_ep_displacement_ge_1"
COMMON_SUPPORT_POLICIES = (
    "MLE",
    "MLE_CI_upper",
    "MLE_CI_lower",
    "MLE_x0.5",
    "MLE_x2",
    "anchor_chained",
)


def _ensure_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    return df.reset_index(drop=True)


def cp_proportion_ci(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Clopper-Pearson CI for the proportion k/n. NaN if n=0."""
    if n == 0:
        return float("nan"), float("nan")
    from scipy import stats
    half = alpha / 2.0
    lo = stats.beta.ppf(half, k, n - k + 1) if k > 0 else 0.0
    up = stats.beta.ppf(1 - half, k + 1, n - k) if k < n else 1.0
    return float(lo), float(up)


def aggregate_disagreement(
    sub: pd.DataFrame, mask_col: str, lr_col: str = "abs_log10_LR_fold_MLE"
) -> dict[str, float | int]:
    n_admissible = len(sub)
    n_dis = int(sub[mask_col].fillna(False).sum()) if mask_col in sub.columns else 0
    frac = n_dis / n_admissible if n_admissible > 0 else float("nan")
    cp_lo, cp_up = cp_proportion_ci(n_dis, n_admissible)
    out = {
        "predicate": mask_col,
        "n_admissible": int(n_admissible),
        "n_disagree": n_dis,
        "fraction_disagree": frac,
        "fraction_CI_lower": cp_lo,
        "fraction_CI_upper": cp_up,
        "status": (
            "no_admissible_rows"
            if n_admissible == 0
            else "tested_zero_disagree"
            if n_dis == 0
            else "tested_with_disagreement"
        ),
    }
    if lr_col in sub.columns and n_dis > 0:
        dis_rows = sub[sub[mask_col].fillna(False)]
        magnitudes = dis_rows[lr_col].dropna()
        out["median_abs_log10_LR_fold"] = float(magnitudes.median()) if len(magnitudes) else float("nan")
        out["p95_abs_log10_LR_fold"] = float(magnitudes.quantile(0.95)) if len(magnitudes) else float("nan")
        out["max_abs_log10_LR_fold"] = float(magnitudes.max()) if len(magnitudes) else float("nan")
    return out


def comparison_ranked(df: pd.DataFrame) -> pd.DataFrame:
    if "comparison_key" not in df.columns:
        return df.copy()
    sort_cols = [
        col for col in [
            "comparison_key",
            "primary_prefix_rank",
            "phenotype_id",
            "variant_id",
            "burden_cell_id",
        ]
        if col in df.columns
    ]
    if not sort_cols:
        return df.copy()
    return df.sort_values(sort_cols, kind="mergesort")


def primary_comparison_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Select one source row per clinical comparison from the supplied rows.

    This enforces the Stage 8 primary counting unit without deleting row-level
    transparency outputs from the scored wide tables.
    """
    if "comparison_key" not in df.columns:
        out = df.copy()
        out.attrs["row_count_before_primary_dedup"] = len(out)
        return out
    ranked = comparison_ranked(df)
    primary = ranked.groupby("comparison_key", dropna=False).head(1).copy()
    primary.attrs["row_count_before_primary_dedup"] = len(df)
    return primary


def add_counting_metadata(payload: dict, primary_rows: pd.DataFrame) -> dict:
    payload["counting_unit"] = "unique_clinical_comparison"
    payload["row_count_before_primary_dedup"] = int(
        primary_rows.attrs.get("row_count_before_primary_dedup", len(primary_rows))
    )
    return payload


def quality_base(df: pd.DataFrame, *, unique_comparison: bool = True) -> pd.DataFrame:
    """Apply shared quality gates before any target-policy eligibility gate."""
    base = df.copy()
    for field in ["filter_dyad_permissive", "filter_observed", "mask_meaningful_lr"]:
        base = base[base[field].fillna(False)]
    return primary_comparison_rows(base) if unique_comparison else base


def headline_base(
    df: pd.DataFrame,
    *,
    target_col: str = "filter_target_gt1_MLE",
    unique_comparison: bool = True,
    dedup_rule: str = "post_quality",
) -> pd.DataFrame:
    """Return the default clinical-comparison analysis base.

    `post_quality` is the locked default: apply dyad/observed/LR-quality gates,
    choose the highest-priority eligible ascertainment source, then apply the
    policy-specific target gate. `post_policy` is retained for sensitivity
    analyses because it allows target-gate failures to change the selected
    ascertainment source.
    """
    if dedup_rule not in {"post_quality", "post_policy"}:
        raise ValueError(f"unknown dedup_rule: {dedup_rule}")
    base = quality_base(df, unique_comparison=False)
    if unique_comparison and dedup_rule == "post_quality":
        base = primary_comparison_rows(base)
        base = base[base[target_col].fillna(False)]
    else:
        base = base[base[target_col].fillna(False)]
        if unique_comparison:
            base = primary_comparison_rows(base)
    return base


def s0_headline(variant_wide: pd.DataFrame, burden_wide: pd.DataFrame) -> dict:
    out = {
        "definition": (
            "S0 clinical-empirical headline: after filter_dyad_permissive AND filter_observed "
            "AND mask_meaningful_lr, select the highest-priority eligible ascertainment source "
            "per clinical comparison, then apply filter_target_gt1_MLE; "
            "scored under P_MLE, fraction with mask_tier_flip_MLE = T."
        ),
        "headline_filters": HEADLINE_FILTERS,
        "counting_unit": "unique_clinical_comparison",
        "dedup_rule": "post_quality",
        "outcome_id": PRIMARY_OUTCOME_ID,
        "predicate": "mask_tier_flip_MLE",
        "secondary_outcome_id": SECONDARY_OUTCOME_ID,
        "policy": "P_MLE",
        "by_granularity": {},
    }
    for label, df, group_keys in (
        ("variant_level", variant_wide, GROUP_KEYS_VARIANT),
        ("class_burden", burden_wide, GROUP_KEYS_BURDEN),
    ):
        admissible = headline_base(df)
        per_dyad: dict[str, dict] = {}
        for keys, sub in admissible.groupby(group_keys, dropna=False):
            label_key = "/".join(str(k) for k in keys)
            per_dyad[label_key] = add_counting_metadata(
                aggregate_disagreement(sub, "mask_tier_flip_MLE"),
                sub,
            )
        # Total across all dyads
        per_dyad["__total__"] = add_counting_metadata(
            aggregate_disagreement(admissible, "mask_tier_flip_MLE"),
            admissible,
        )
        out["by_granularity"][label] = per_dyad
    return out


def s1_predicate(variant_wide: pd.DataFrame, burden_wide: pd.DataFrame) -> dict:
    out = {
        "definition": "S1 predicate sensitivity: same unique-comparison row gates and policy as S0; report raw / clipped / tier_flip side-by-side.",
        "counting_unit": "unique_clinical_comparison",
        "by_granularity": {},
    }
    for label, df, group_keys in (
        ("variant_level", variant_wide, GROUP_KEYS_VARIANT),
        ("class_burden", burden_wide, GROUP_KEYS_BURDEN),
    ):
        admissible = headline_base(df)
        per_dyad: dict[str, dict] = {}
        for keys, sub in admissible.groupby(group_keys, dropna=False):
            label_key = "/".join(str(k) for k in keys)
            per_dyad[label_key] = {
                "raw_disagree": add_counting_metadata(
                    aggregate_disagreement(sub, "mask_raw_disagree_MLE"), sub
                ),
                "clipped_disagree": add_counting_metadata(
                    aggregate_disagreement(sub, "mask_clipped_disagree_MLE"), sub
                ),
                "tier_flip": add_counting_metadata(
                    aggregate_disagreement(sub, "mask_tier_flip_MLE"), sub
                ),
            }
        per_dyad["__total__"] = {
            "raw_disagree": add_counting_metadata(
                aggregate_disagreement(admissible, "mask_raw_disagree_MLE"), admissible
            ),
            "clipped_disagree": add_counting_metadata(
                aggregate_disagreement(admissible, "mask_clipped_disagree_MLE"), admissible
            ),
            "tier_flip": add_counting_metadata(
                aggregate_disagreement(admissible, "mask_tier_flip_MLE"), admissible
            ),
        }
        out["by_granularity"][label] = per_dyad
    return out


def s2_policy(variant_wide: pd.DataFrame, burden_wide: pd.DataFrame) -> dict:
    policies = ["MLE", "MLE_CI_upper", "MLE_CI_lower", "MLE_x0.5", "MLE_x2",
                "anchor_chained", "anchor_clinvar_only", "anchor_canonical_only", "anchor_gene_pooled"]
    out = {
        "definition": "S2 policy sensitivity: same unique-comparison base row gates as S0; each policy uses its own filter_target_gt1_{P}.",
        "counting_unit": "unique_clinical_comparison",
        "outcome_id": PRIMARY_OUTCOME_ID,
        "predicate_template": PRIMARY_MASK_TEMPLATE,
        "common_support_policies": list(COMMON_SUPPORT_POLICIES),
        "by_granularity": {},
        "common_support": {},
    }
    for label, df in (("variant_level", variant_wide), ("class_burden", burden_wide)):
        per_policy: dict[str, dict] = {}
        for pid in policies:
            tgt_col = f"filter_target_gt1_{pid}"
            mask_col = PRIMARY_MASK_TEMPLATE.format(policy=pid)
            if tgt_col not in df.columns or mask_col not in df.columns:
                per_policy[pid] = {"error": f"missing columns {tgt_col} or {mask_col}"}
                continue
            base = headline_base(df, target_col=tgt_col)
            agg = aggregate_disagreement(base, mask_col, lr_col=f"abs_log10_LR_fold_{pid}")
            agg = add_counting_metadata(agg, base)
            # Anchor priority distribution if applicable
            if pid.startswith("anchor") and "anchor_priority_used" in base.columns:
                agg["anchor_priority_distribution"] = {
                    k: int(v) for k, v in base["anchor_priority_used"].value_counts().items()
                }
            if pid == "anchor_clinvar_only" and "clinvar_anchor_status" in df.columns:
                agg["clinvar_anchor_status_distribution"] = {
                    str(k): int(v)
                    for k, v in df["clinvar_anchor_status"].value_counts(dropna=False).items()
                }
                has_clinvar_anchor = (
                    bool(df["x_g_clinvar"].notna().any())
                    if "x_g_clinvar" in df.columns
                    else False
                )
                if not has_clinvar_anchor:
                    agg["estimability_status"] = "not_estimable_no_clinvar_anchor"
            per_policy[pid] = agg
        out["by_granularity"][label] = per_policy

        common = quality_base(df)
        missing = [
            field
            for policy in COMMON_SUPPORT_POLICIES
            for field in (
                f"filter_target_gt1_{policy}",
                PRIMARY_MASK_TEMPLATE.format(policy=policy),
            )
            if field not in common.columns
        ]
        if missing:
            out["common_support"][label] = {"error": f"missing columns: {sorted(set(missing))}"}
            continue
        eligibility = np.logical_and.reduce(
            [
                common[f"filter_target_gt1_{policy}"].fillna(False).to_numpy(dtype=bool)
                for policy in COMMON_SUPPORT_POLICIES
            ]
        )
        paired = common.loc[eligibility].copy()
        out["common_support"][label] = {
            "definition": (
                "Unique clinical comparisons passing the shared quality gates and every "
                "listed target-policy eligibility gate."
            ),
            "n_admissible": len(paired),
            "by_policy": {
                policy: add_counting_metadata(
                    aggregate_disagreement(
                        paired,
                        PRIMARY_MASK_TEMPLATE.format(policy=policy),
                        lr_col=f"abs_log10_LR_fold_{policy}",
                    ),
                    paired,
                )
                for policy in COMMON_SUPPORT_POLICIES
            },
        }
    return out


def s3_row_gates(variant_wide: pd.DataFrame, burden_wide: pd.DataFrame) -> dict:
    """Vary K_carrier and W_max under the primary P_MLE tier-change outcome."""
    K_options = [1, 3, 5, 10]
    W_options = [2.0, 4.0, 6.0, float("inf")]
    out = {
        "definition": "S3 row-gate sensitivity: vary K_carrier x W_max grid; P_MLE + tier-change predicate.",
        "outcome_id": PRIMARY_OUTCOME_ID,
        "by_granularity": {},
    }
    for label, df in (("variant_level", variant_wide), ("class_burden", burden_wide)):
        grid: dict[str, dict] = {}
        base = df[df["filter_dyad_permissive"].fillna(False) & df["filter_observed"].fillna(False)
                   & df["filter_finite"].fillna(False) & df["filter_target_gt1_MLE"].fillna(False)].copy()
        for K in K_options:
            for W in W_options:
                k_pass = base["a_plus_b"] >= K
                w_pass = (
                    (base["log10_LR_CI_width_OR_hat"] <= W) if float("inf") != W
                    else pd.Series([True] * len(base), index=base.index)
                )
                cell = base[k_pass & w_pass]
                W_label = "inf" if float("inf") == W else str(W)
                grid[f"K={K}/W={W_label}"] = aggregate_disagreement(cell, "mask_tier_flip_MLE")
        out["by_granularity"][label] = grid
    return out


def s4_denominator(variant_wide: pd.DataFrame) -> dict:
    """ClinVar-stratified denominator, variant-level only."""
    out = {
        "definition": "S4 denominator sensitivity (variant-level only): unique-comparison admissible / classified / P-LP / VUS / LB-B.",
        "counting_unit": "unique_clinical_comparison",
        "denominators": {},
    }
    base = headline_base(variant_wide)
    out["denominators"]["among_admissible"] = add_counting_metadata(
        aggregate_disagreement(base, "mask_tier_flip_MLE"),
        base,
    )
    if "filter_clinvar_classified" in base.columns:
        sub = base[base["filter_clinvar_classified"].fillna(False)]
        out["denominators"]["among_clinvar_classified"] = add_counting_metadata(
            aggregate_disagreement(sub, "mask_tier_flip_MLE"),
            sub,
        )
    if "filter_clinvar_plp" in base.columns:
        sub = base[base["filter_clinvar_plp"].fillna(False)]
        out["denominators"]["among_clinvar_plp"] = add_counting_metadata(
            aggregate_disagreement(sub, "mask_tier_flip_MLE"),
            sub,
        )
    if "filter_clinvar_vus" in base.columns:
        sub = base[base["filter_clinvar_vus"].fillna(False)]
        out["denominators"]["among_clinvar_vus"] = add_counting_metadata(
            aggregate_disagreement(sub, "mask_tier_flip_MLE"),
            sub,
        )
    if "filter_clinvar_lb_b" in base.columns:
        sub = base[base["filter_clinvar_lb_b"].fillna(False)]
        out["denominators"]["among_clinvar_lb_b"] = add_counting_metadata(
            aggregate_disagreement(sub, "mask_tier_flip_MLE"),
            sub,
        )
    return out


def s5_strata(variant_wide: pd.DataFrame, burden_wide: pd.DataFrame) -> dict:
    out = {
        "definition": "S5 ancestry + ascertainment strata under unique-comparison S0 gates.",
        "counting_unit": "unique_clinical_comparison",
        "by_granularity": {},
    }
    for label, df in (("variant_level", variant_wide), ("class_burden", burden_wide)):
        base = headline_base(df)
        strata: dict[str, dict] = {}
        # Ancestry
        ancestry_strata: dict[str, dict] = {}
        for anc, sub in base.groupby("ancestry", dropna=False):
            ancestry_strata[str(anc)] = add_counting_metadata(
                aggregate_disagreement(sub, "mask_tier_flip_MLE"),
                sub,
            )
        strata["ancestry"] = ancestry_strata
        # Ascertainment prefix
        ascert_strata: dict[str, dict] = {}
        for anc_col, label_short in (
            ("filter_ascertainment_Union", "Union"),
            ("filter_ascertainment_hospital", "hospital"),
            ("filter_ascertainment_registry", "registry"),
            ("filter_ascertainment_selfreport", "selfreport"),
        ):
            if anc_col in base.columns:
                sub = base[base[anc_col].fillna(False)]
                ascert_strata[label_short] = add_counting_metadata(
                    aggregate_disagreement(sub, "mask_tier_flip_MLE"),
                    sub,
                )
        strata["ascertainment"] = ascert_strata
        out["by_granularity"][label] = strata
    return out


def s6_anchor_placebo(variant_wide: pd.DataFrame, burden_wide: pd.DataFrame) -> dict:
    out = {
        "definition": "S6 anchor-family + placebo: pathogenic-region vs synonymous vs ClinVar-LB/B vs ClinVar-P/LP under each anchor policy and unique-comparison gates.",
        "counting_unit": "unique_clinical_comparison",
        "by_granularity": {},
    }
    anchor_policies = ["anchor_chained", "anchor_clinvar_only", "anchor_canonical_only", "anchor_gene_pooled"]
    for label, df in (("variant_level", variant_wide), ("class_burden", burden_wide)):
        has_consequence_class = label == "variant_level" and "consequence_class" in df.columns
        cls_col = "consequence_class" if has_consequence_class else (
            "variant_class" if "variant_class" in df.columns else "scored_variant_class"
        )
        pathogenic_classes = (
            PATHOGENIC_REGION_CLASSES_VARIANT
            if has_consequence_class
            else {"ptv", "raredmg"}
            if label == "variant_level"
            else PATHOGENIC_REGION_CLASSES_BURDEN
        )
        synonymous_class = "synonymous" if has_consequence_class else "syn"
        per_policy: dict[str, dict] = {}
        for pid in anchor_policies:
            target_col = f"filter_target_gt1_{pid}"
            mask_col = PRIMARY_MASK_TEMPLATE.format(policy=pid)
            if target_col not in df.columns or mask_col not in df.columns:
                continue
            base = headline_base(df, target_col=target_col)
            partition: dict[str, dict] = {}
            sub = base[base[cls_col].isin(pathogenic_classes)]
            partition["pathogenic_region_classes"] = add_counting_metadata(
                aggregate_disagreement(
                    sub, mask_col, lr_col=f"abs_log10_LR_fold_{pid}"
                ),
                sub,
            )
            sub = base[base[cls_col] == synonymous_class]
            partition["synonymous"] = add_counting_metadata(
                aggregate_disagreement(
                    sub, mask_col, lr_col=f"abs_log10_LR_fold_{pid}"
                ),
                sub,
            )
            if "filter_clinvar_lb_b" in base.columns:
                sub = base[base["filter_clinvar_lb_b"].fillna(False)]
                partition["clinvar_lb_b"] = add_counting_metadata(
                    aggregate_disagreement(
                        sub, mask_col, lr_col=f"abs_log10_LR_fold_{pid}"
                    ),
                    sub,
                )
            if "filter_clinvar_plp" in base.columns:
                sub = base[base["filter_clinvar_plp"].fillna(False)]
                partition["clinvar_plp"] = add_counting_metadata(
                    aggregate_disagreement(
                        sub, mask_col, lr_col=f"abs_log10_LR_fold_{pid}"
                    ),
                    sub,
                )
            if "filter_clinvar_vus" in base.columns:
                sub = base[base["filter_clinvar_vus"].fillna(False)]
                partition["clinvar_vus"] = add_counting_metadata(
                    aggregate_disagreement(
                        sub, mask_col, lr_col=f"abs_log10_LR_fold_{pid}"
                    ),
                    sub,
                )
            if "anchor_priority_used" in base.columns:
                partition["anchor_priority_distribution"] = {
                    k: int(v) for k, v in base["anchor_priority_used"].value_counts().items()
                }
            if pid == "anchor_clinvar_only" and "clinvar_anchor_status" in df.columns:
                partition["clinvar_anchor_status_distribution"] = {
                    str(k): int(v)
                    for k, v in df["clinvar_anchor_status"].value_counts(dropna=False).items()
                }
                has_clinvar_anchor = (
                    bool(df["x_g_clinvar"].notna().any())
                    if "x_g_clinvar" in df.columns
                    else False
                )
                if not has_clinvar_anchor:
                    partition["estimability_status"] = "not_estimable_no_clinvar_anchor"
            per_policy[pid] = partition
        out["by_granularity"][label] = per_policy
    return out


def s7_cross_phenotype(variant_wide: pd.DataFrame, burden_wide: pd.DataFrame) -> dict:
    out = {
        "definition": "S7 cross-phenotype consistency: per (variant_id|burden_key, gene, ancestry, variant_class, dyad), aggregate across phenotypes.",
        "by_granularity": {},
    }
    for label, df, key_col in (
        ("variant_level", variant_wide, "variant_id"),
        ("class_burden", burden_wide, "burden_cell_id"),
    ):
        if key_col not in df.columns:
            out["by_granularity"][label] = {"error": f"missing key {key_col}"}
            continue
        admissible = df.copy()
        for f in HEADLINE_FILTERS:
            admissible = admissible[admissible[f].fillna(False)]
        cls_col = "variant_class" if "variant_class" in df.columns else "scored_variant_class"
        rows: list[dict] = []
        keys = [key_col, "gene", "ancestry", cls_col, "dyad"]
        for k, sub in admissible.groupby(keys, dropna=False):
            n_pheno = len(sub)
            n_score = sub["mask_meaningful_lr"].sum()
            n_clipped = int(sub["mask_clipped_disagree_MLE"].fillna(False).sum())
            n_tier = int(sub["mask_tier_flip_MLE"].fillna(False).sum())
            sign_concord = sub["sign_clipped_MLE"].dropna()
            direction_concordance = (
                float((sign_concord == sign_concord.mode().iloc[0]).mean())
                if len(sign_concord) > 0 and sign_concord.nunique() > 0
                else float("nan")
            )
            max_lr = float(sub["abs_log10_LR_fold_MLE"].max()) if "abs_log10_LR_fold_MLE" in sub.columns else float("nan")
            entry = dict(zip(keys, k, strict=False))
            entry.update({
                "n_phenotypes_tested": int(n_pheno),
                "n_phenotypes_scoreable": int(n_score),
                "n_clipped_disagree": n_clipped,
                "fraction_clipped_disagree_across_phenotypes": (n_clipped / n_pheno) if n_pheno else float("nan"),
                "n_tier_flip": n_tier,
                "fraction_tier_flip_across_phenotypes": (n_tier / n_pheno) if n_pheno else float("nan"),
                "direction_concordance": direction_concordance,
                "max_abs_log10_LR_fold": max_lr if not pd.isna(max_lr) else None,
            })
            # Convert NaN keys to strings for JSON
            for k_ in list(entry.keys()):
                v = entry[k_]
                if isinstance(v, float) and pd.isna(v):
                    entry[k_] = None
            rows.append(entry)
        out["by_granularity"][label] = {"rows": rows}
    return out


def _float_equal(actual: object, expected: float, *, atol: float = 1e-9) -> bool:
    actual_f = float(actual) if actual is not None and not pd.isna(actual) else np.nan
    if np.isnan(actual_f) and np.isnan(expected):
        return True
    return bool(np.isclose(actual_f, expected, rtol=0.0, atol=atol, equal_nan=True))


def _expected_replay_values(row: pd.Series, policy_id: str) -> dict[str, float | int | bool]:
    target = row.get(f"target_or_{policy_id}", np.nan)
    target_f = float(target) if target is not None and not pd.isna(target) else np.nan
    a_plus_b = int(row["a_plus_b"]) if "a_plus_b" in row and not pd.isna(row["a_plus_b"]) else int(row["a"] + row["b"])

    if not np.isfinite(target_f) or target_f <= 0:
        return {
            "EP_p": np.nan,
            "EP_f": np.nan,
            "EP_p_clipped": np.nan,
            "EP_f_clipped": np.nan,
            "delta_EP_clipped": np.nan,
            "tier_p": 0,
            "tier_f": 0,
            "mask_clipped_disagree": False,
            "mask_tier_flip": False,
        }

    res = delta_EP_kernel(
        int(row["a"]),
        int(row["b"]),
        int(row["N1"]),
        int(row["N2"]),
        target_f,
    )
    ep_p = float(np.asarray(res["plug_in_EP"]).item())
    ep_f = float(np.asarray(res["fixed_EP"]).item())
    tier_p = int(tier_from_ep(np.array([ep_p]))[0])
    tier_f = int(tier_from_ep(np.array([ep_f]))[0])

    scoreable = np.isfinite(ep_p) and np.isfinite(ep_f) and a_plus_b >= 1
    if scoreable:
        ep_p_c = float(np.clip(ep_p, -EP_CLIP_CAP, EP_CLIP_CAP))
        ep_f_c = float(np.clip(ep_f, -EP_CLIP_CAP, EP_CLIP_CAP))
        delta_ep_c = ep_p_c - ep_f_c
        mask_clipped = abs(delta_ep_c) >= DISAGREEMENT_THRESHOLD
        mask_tier = tier_p != tier_f
    else:
        ep_p_c = ep_f_c = delta_ep_c = np.nan
        mask_clipped = False
        mask_tier = False

    return {
        "EP_p": ep_p,
        "EP_f": ep_f,
        "EP_p_clipped": ep_p_c,
        "EP_f_clipped": ep_f_c,
        "delta_EP_clipped": delta_ep_c,
        "tier_p": tier_p,
        "tier_f": tier_f,
        "mask_clipped_disagree": bool(mask_clipped),
        "mask_tier_flip": bool(mask_tier),
    }


def replay_stage8_kernel_for_frame(df: pd.DataFrame, label: str) -> dict:  # noqa: C901
    """Replay the canonical kernel against every Stage 8 wide-table row.

    This is the Stage 8 G1b row-level replay: the wide-table columns must
    equal a fresh call to the shared Stage 6/8 `delta_EP_kernel` at the same
    `(a, b, N1, N2, target_or_policy)` coordinate.
    """
    required = {"a", "b", "c", "d", "N1", "N2"}
    missing = sorted(required - set(df.columns))
    if missing:
        return {
            "status": "FAIL",
            "granularity": label,
            "row_count": len(df),
            "hard_failures": [f"missing required replay columns: {', '.join(missing)}"],
        }

    field_mismatch_counts = dict.fromkeys(
        [*REPLAY_FLOAT_FIELDS, *REPLAY_INT_FIELDS, *REPLAY_BOOL_FIELDS],
        0,
    )
    sample_mismatches: list[dict] = []
    missing_policy_columns: list[str] = []
    count_identity_failures = 0
    replayed_policy_cells = 0

    for row_idx, row in df.iterrows():
        if int(row["N1"]) - int(row["a"]) != int(row["c"]):
            count_identity_failures += 1
        if int(row["N2"]) - int(row["b"]) != int(row["d"]):
            count_identity_failures += 1

        for policy_id in POLICY_IDS:
            needed_cols = [
                f"target_or_{policy_id}",
                *[f"{field}_{policy_id}" for field in REPLAY_FLOAT_FIELDS],
                *[f"{field}_{policy_id}" for field in REPLAY_INT_FIELDS],
                *[f"{field}_{policy_id}" for field in REPLAY_BOOL_FIELDS],
            ]
            absent = [col for col in needed_cols if col not in df.columns]
            if absent:
                missing_policy_columns.extend(absent)
                continue

            replayed_policy_cells += 1
            expected = _expected_replay_values(row, policy_id)
            for field in REPLAY_FLOAT_FIELDS:
                col = f"{field}_{policy_id}"
                if not _float_equal(row[col], float(expected[field])):
                    field_mismatch_counts[field] += 1
                    if len(sample_mismatches) < 10:
                        sample_mismatches.append({
                            "row_index": int(row_idx),
                            "policy": policy_id,
                            "field": field,
                            "actual": None if pd.isna(row[col]) else float(row[col]),
                            "expected": None if pd.isna(expected[field]) else float(expected[field]),
                        })
            for field in REPLAY_INT_FIELDS:
                col = f"{field}_{policy_id}"
                actual = int(row[col]) if not pd.isna(row[col]) else None
                expected_int = int(expected[field])
                if actual != expected_int:
                    field_mismatch_counts[field] += 1
                    if len(sample_mismatches) < 10:
                        sample_mismatches.append({
                            "row_index": int(row_idx),
                            "policy": policy_id,
                            "field": field,
                            "actual": actual,
                            "expected": expected_int,
                        })
            for field in REPLAY_BOOL_FIELDS:
                col = f"{field}_{policy_id}"
                actual = bool(row[col]) if not pd.isna(row[col]) else False
                expected_bool = bool(expected[field])
                if actual != expected_bool:
                    field_mismatch_counts[field] += 1
                    if len(sample_mismatches) < 10:
                        sample_mismatches.append({
                            "row_index": int(row_idx),
                            "policy": policy_id,
                            "field": field,
                            "actual": actual,
                            "expected": expected_bool,
                        })

    missing_policy_columns = sorted(set(missing_policy_columns))
    mismatch_total = int(sum(field_mismatch_counts.values()))
    hard_failures = []
    if missing_policy_columns:
        hard_failures.append(
            "missing policy replay columns: " + ", ".join(missing_policy_columns[:10])
            + ("" if len(missing_policy_columns) <= 10 else f"; plus {len(missing_policy_columns) - 10} more")
        )
    if count_identity_failures:
        hard_failures.append(f"count identity failures: {count_identity_failures}")
    if mismatch_total:
        hard_failures.append(f"kernel replay mismatches: {mismatch_total}")

    return {
        "status": "PASS" if not hard_failures else "FAIL",
        "granularity": label,
        "row_count": len(df),
        "policy_ids": POLICY_IDS,
        "replayed_policy_cells": int(replayed_policy_cells),
        "count_identity_failures": int(count_identity_failures),
        "field_mismatch_counts": field_mismatch_counts,
        "mismatch_total": mismatch_total,
        "sample_mismatches": sample_mismatches,
        "hard_failures": hard_failures,
    }


def stage6_replay(variant_wide: pd.DataFrame, burden_wide: pd.DataFrame) -> dict:
    by_granularity = {
        "variant_level": replay_stage8_kernel_for_frame(variant_wide, "variant_level"),
        "class_burden": replay_stage8_kernel_for_frame(burden_wide, "class_burden"),
    }
    hard_failures = [
        failure
        for payload in by_granularity.values()
        for failure in payload.get("hard_failures", [])
    ]
    return {
        "schema_id": "stage8_kernel_replay_v1",
        "definition": (
            "Stage 6 <-> Stage 8 row-level kernel replay sanity check: "
            "freshly recompute the shared delta_EP_kernel at each Stage 8 "
            "wide-table row/policy coordinate and compare stored EP, clipped "
            "EP, tier, clipped-disagreement, and tier-flip fields."
        ),
        "status": "PASS" if not hard_failures else "FAIL",
        "hard_fail_count": len(hard_failures),
        "hard_failures": hard_failures,
        "comparison_fields": [*REPLAY_FLOAT_FIELDS, *REPLAY_INT_FIELDS, *REPLAY_BOOL_FIELDS],
        "by_granularity": by_granularity,
        "aggregate_atlas_sanity": {
            "status": "not_run",
            "reason": "Matched-bin aggregate atlas comparison is interpretive, not a Stage 8 gating assertion.",
        },
    }


def transparency_table(variant_wide: pd.DataFrame, burden_wide: pd.DataFrame) -> dict:
    """Concise dump of non-headline (filter, policy, predicate) cells.

    Includes the row-gate sensitivities, transparency-only policy disagreements,
    and stratified case-fraction breakdowns.
    """
    out: dict = {
        "definition": "Transparency table: full Cartesian (policy x filter_combo x stratum) for reviewer-asks.",
        "by_granularity": {},
    }
    for label, df in (("variant_level", variant_wide), ("class_burden", burden_wide)):
        per_label: dict = {}
        # Per-policy (all 9) under headline gates
        per_label["per_policy_under_headline_gates"] = {}
        for pid in ["MLE", "MLE_CI_upper", "MLE_CI_lower", "MLE_x0.5", "MLE_x2",
                    "anchor_chained", "anchor_clinvar_only", "anchor_canonical_only", "anchor_gene_pooled"]:
            target_col = f"filter_target_gt1_{pid}"
            mask_col = PRIMARY_MASK_TEMPLATE.format(policy=pid)
            if target_col not in df.columns or mask_col not in df.columns:
                continue
            base = df.copy()
            for f in ["filter_dyad_permissive", "filter_observed", "mask_meaningful_lr"]:
                base = base[base[f].fillna(False)]
            base = base[base[target_col].fillna(False)]
            per_label["per_policy_under_headline_gates"][pid] = aggregate_disagreement(
                base, mask_col, lr_col=f"abs_log10_LR_fold_{pid}"
            )
        # By case-fraction bin
        admissible = df.copy()
        for f in HEADLINE_FILTERS:
            admissible = admissible[admissible[f].fillna(False)]
        cf_dict: dict = {}
        if "bin_case_carrier_fraction" in admissible.columns:
            for b, sub in admissible.groupby("bin_case_carrier_fraction"):
                cf_dict[str(b)] = aggregate_disagreement(sub, "mask_tier_flip_MLE")
        per_label["by_case_carrier_fraction_bin"] = cf_dict
        out["by_granularity"][label] = per_label
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant-wide", type=Path, required=True)
    parser.add_argument("--burden-wide", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--atlas", type=Path, default=None,
                        help="Optional Stage 6 atlas for stage6_replay sanity check")
    args = parser.parse_args()

    vw = pd.read_csv(args.variant_wide, low_memory=False)
    bw = pd.read_csv(args.burden_wide, low_memory=False)

    args.output_dir.mkdir(parents=True, exist_ok=True)

    write_json(args.output_dir / "s0_headline.json", s0_headline(vw, bw))
    write_json(args.output_dir / "s1_predicate.json", s1_predicate(vw, bw))
    write_json(args.output_dir / "s2_policy.json", s2_policy(vw, bw))
    write_json(args.output_dir / "s3_row_gates.json", s3_row_gates(vw, bw))
    write_json(args.output_dir / "s4_denominator.json", s4_denominator(vw))
    write_json(args.output_dir / "s5_strata.json", s5_strata(vw, bw))
    write_json(args.output_dir / "s6_anchor_placebo.json", s6_anchor_placebo(vw, bw))
    write_json(args.output_dir / "s7_cross_phenotype.json", s7_cross_phenotype(vw, bw))
    write_json(args.output_dir / "stage6_replay.json", stage6_replay(vw, bw))
    write_json(args.output_dir / "transparency_table.json", transparency_table(vw, bw))


if __name__ == "__main__":
    main()
