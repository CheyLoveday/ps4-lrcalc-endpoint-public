#!/usr/bin/env python3
# ruff: noqa: E402
"""Build clean Stage 8 clinical assay result tables.

This is the human-facing reporting layer over the scored wide CSVs. It keeps
the clinical unit as gene-disease dyad and exposes target policy as an explicit
axis, so anchored and row-MLE results are not conflated.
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

from scripts.heavy.stage8.build_full_panel_summary import domain_for, finite_metric
from scripts.heavy.stage8.summarize_stage8 import primary_comparison_rows
from scripts.pipeline_common import load_json, write_json

POLICIES: tuple[str, ...] = (
    "anchor_chained",
    "anchor_canonical_only",
    "anchor_gene_pooled",
    "anchor_clinvar_only",
    "MLE",
    "MLE_CI_lower",
    "MLE_CI_upper",
    "MLE_x0.5",
    "MLE_x2",
)
ANCHOR_POLICIES = {
    "anchor_chained",
    "anchor_canonical_only",
    "anchor_gene_pooled",
    "anchor_clinvar_only",
}
QUALITY_GATES: tuple[str, ...] = (
    "filter_dyad_permissive",
    "filter_observed",
    "mask_meaningful_lr",
)
LOG10_2_08 = float(np.log10(2.08))


def passed(value: object) -> bool:
    return False if pd.isna(value) else bool(value)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant-wide", required=True, type=Path)
    parser.add_argument("--burden-wide", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    return parser.parse_args()


def stable_join(values: pd.Series) -> str:
    items = sorted({
        str(v)
        for v in values.dropna().tolist()
        if str(v) and str(v).lower() != "nan"
    })
    return "|".join(items)


def policy_base(df: pd.DataFrame, policy: str, *, dedup_rule: str = "post_quality") -> pd.DataFrame:
    target_col = f"filter_target_gt1_{policy}"
    required = [*QUALITY_GATES, target_col]
    missing = [col for col in required if col not in df.columns]
    if missing:
        return df.iloc[0:0].copy()
    base = df.copy()
    for col in QUALITY_GATES:
        base = base[base[col].fillna(False)]
    if dedup_rule == "post_quality":
        selected = primary_comparison_rows(base)
        return selected[selected[target_col].fillna(False)]
    if dedup_rule == "post_policy":
        selected = base[base[target_col].fillna(False)]
        return primary_comparison_rows(selected)
    if dedup_rule == "static_pre_gate":
        if "is_primary_comparison" not in base.columns:
            return base.iloc[0:0].copy()
        return base[base["is_primary_comparison"].fillna(False) & base[target_col].fillna(False)].copy()
    raise ValueError(f"unknown dedup_rule: {dedup_rule}")


def quality_base(df: pd.DataFrame) -> pd.DataFrame:
    missing = [col for col in QUALITY_GATES if col not in df.columns]
    if missing:
        return df.iloc[0:0].copy()
    base = df.copy()
    for col in QUALITY_GATES:
        base = base[base[col].fillna(False)]
    return base


def class_column(df: pd.DataFrame, granularity: str) -> str:
    if granularity == "variant" and "consequence_class" in df.columns:
        return "consequence_class"
    if granularity == "variant" and "variant_class" in df.columns:
        return "variant_class"
    if granularity == "burden" and "az_mask" in df.columns:
        return "az_mask"
    return "scored_variant_class"


def summarize_subset(sub: pd.DataFrame, policy: str) -> dict[str, object]:
    n = len(sub)
    clipped_col = f"mask_clipped_disagree_{policy}"
    raw_col = f"mask_raw_disagree_{policy}"
    tier_col = f"mask_tier_flip_{policy}"
    lr_col = f"abs_log10_LR_fold_{policy}"
    n_clipped = int(sub[clipped_col].fillna(False).sum()) if clipped_col in sub.columns else 0
    n_raw = int(sub[raw_col].fillna(False).sum()) if raw_col in sub.columns else 0
    n_tier = int(sub[tier_col].fillna(False).sum()) if tier_col in sub.columns else 0
    return {
        "n_unique_comparisons": n,
        "n_clipped_disagree": n_clipped,
        "fraction_clipped_disagree": n_clipped / n if n else float("nan"),
        "n_raw_disagree": n_raw,
        "fraction_raw_disagree": n_raw / n if n else float("nan"),
        "n_tier_flip": n_tier,
        "fraction_tier_flip": n_tier / n if n else float("nan"),
        "median_abs_log10_LR_fold": finite_metric(sub[lr_col], "median") if lr_col in sub.columns else float("nan"),
        "p95_abs_log10_LR_fold": finite_metric(sub[lr_col], "p95") if lr_col in sub.columns else float("nan"),
        "max_abs_log10_LR_fold": finite_metric(sub[lr_col], "max") if lr_col in sub.columns else float("nan"),
    }


def log_target_ratio(row: object, policy: str) -> float:
    target = getattr(row, f"target_or_{policy}", np.nan)
    or_hat = getattr(row, "OR_hat", np.nan)
    if pd.isna(target) or pd.isna(or_hat) or target <= 0 or or_hat <= 0:
        return float("nan")
    return float(np.log(float(target) / float(or_hat)))


def log_target_ratio_bin(value: float) -> str:
    if pd.isna(value):
        return "target_ratio_unavailable"
    if value <= -np.log(2):
        return "target_much_less_than_OR_hat"
    if value < -np.log(1.1):
        return "target_less_than_OR_hat"
    if value <= np.log(1.1):
        return "target_approx_OR_hat"
    if value < np.log(2):
        return "target_greater_than_OR_hat"
    return "target_much_greater_than_OR_hat"


def sign_label(value: object) -> str:
    if pd.isna(value):
        return "no_directional_difference"
    value_f = float(value)
    if value_f > 0:
        return "positive"
    if value_f < 0:
        return "negative"
    return "zero"


def plugin_direction(delta_ep: object) -> str:
    if pd.isna(delta_ep):
        return "no_directional_difference"
    delta_f = float(delta_ep)
    if delta_f > 0:
        return "plugin_more_pathogenic"
    if delta_f < 0:
        return "plugin_more_against_pathogenic"
    return "no_directional_difference"


def predicate_divergence_status(row: object, policy: str) -> str:
    raw = bool(getattr(row, f"mask_raw_disagree_{policy}", False))
    clipped = bool(getattr(row, f"mask_clipped_disagree_{policy}", False))
    tier = bool(getattr(row, f"mask_tier_flip_{policy}", False))
    if tier:
        return "tier_flip"
    if clipped:
        return "clipped_disagreement"
    if raw:
        return "raw_only_disagreement"
    return "no_raw_or_clipped_disagreement"


def display_log10_fold(value: object) -> str:
    if pd.isna(value):
        return ""
    value_f = float(value)
    if value_f > 50:
        return ">50"
    if value_f < -50:
        return "<-50"
    return f"{value_f:.6g}"


def target_source(policy: str) -> str:
    if policy == "MLE":
        return "row_or_hat"
    if policy.startswith("MLE_"):
        return "row_or_hat_sensitivity"
    if policy == "anchor_clinvar_only":
        return "clinvar_plp_carrier_anchor"
    if policy == "anchor_canonical_only":
        return "canonical_pathogenic_class_anchor"
    if policy == "anchor_gene_pooled":
        return "gene_pooled_pathogenic_region_anchor"
    if policy == "anchor_chained":
        return "dataset_derived_pathogenic_region_anchor"
    return "unknown"


def repo_relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def analysis_status_metadata(output_dir: Path) -> dict[str, object]:
    run_root = output_dir.parent.parent
    contract_path = run_root.parent / "audit" / "panel32_input_contract.json"
    if not contract_path.exists():
        return {
            "analysis_status": "unknown_input_contract",
            "panel_scope": run_root.name,
            "allowed_use": "not_locked_until_input_contract_is_available",
            "input_contract": None,
            "full_panel_stage8_scoring_ready": False,
            "full_panel_stage8_scoring_blockers": ["panel32_input_contract.json not found"],
        }

    contract = load_json(contract_path)
    ready = bool(contract.get("full_panel_stage8_scoring_ready", False))
    blockers = list(contract.get("full_panel_stage8_scoring_blockers", []))
    if ready:
        status = "locked_full_panel_assay"
        allowed_use = "manuscript_facing_empirical_assay_table"
    else:
        status = "candidate_panel_qa"
        allowed_use = "qa_and_method_hardening_only_not_locked_full_panel_conclusion"
    return {
        "analysis_status": status,
        "panel_scope": run_root.name,
        "allowed_use": allowed_use,
        "input_contract": repo_relative(contract_path),
        "full_panel_stage8_scoring_ready": ready,
        "full_panel_stage8_scoring_blockers": blockers,
    }


def dyad_summary_for_frame(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for policy in POLICIES:
        base = policy_base(df, policy)
        if base.empty:
            continue
        for (gene, dyad), sub in base.groupby(["gene", "dyad"], dropna=False):
            gene_s = str(gene)
            dyad_s = str(dyad)
            rows.append(
                {
                    "domain": domain_for(gene_s, dyad_s),
                    "gene": gene_s,
                    "dyad": dyad_s,
                    "granularity": granularity,
                    "target_policy": policy,
                    "target_source": target_source(policy),
                    "dedup_rule": "post_quality",
                    **summarize_subset(sub, policy),
                }
            )
    return pd.DataFrame(rows).sort_values(
        ["target_policy", "granularity", "domain", "gene", "dyad"]
    ).reset_index(drop=True)


def class_summary_for_frame(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    cls_col = class_column(df, granularity)
    rows: list[dict[str, object]] = []
    for policy in POLICIES:
        base = policy_base(df, policy)
        if base.empty:
            continue
        group_cols = ["gene", "dyad", cls_col]
        for key, sub in base.groupby(group_cols, dropna=False):
            gene, dyad, cls = key
            gene_s = str(gene)
            dyad_s = str(dyad)
            rows.append(
                {
                    "domain": domain_for(gene_s, dyad_s),
                    "gene": gene_s,
                    "dyad": dyad_s,
                    "granularity": granularity,
                    "target_policy": policy,
                    "target_source": target_source(policy),
                    "dedup_rule": "post_quality",
                    "variant_class_or_mask": str(cls),
                    "class_definition_source": stable_join(sub.get("class_definition_source", pd.Series(dtype=object))),
                    **summarize_subset(sub, policy),
                }
            )
    return pd.DataFrame(rows).sort_values(
        ["target_policy", "granularity", "domain", "gene", "dyad", "variant_class_or_mask"]
    ).reset_index(drop=True)


def crossing_examples_for_frame(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    cls_col = class_column(df, granularity)
    rows: list[dict[str, object]] = []
    for policy in POLICIES:
        base = policy_base(df, policy)
        mask_col = f"mask_clipped_disagree_{policy}"
        if base.empty or mask_col not in base.columns:
            continue
        crossings = base[base[mask_col].fillna(False)].copy()
        for row in crossings.itertuples(index=False):
            gene = str(row.gene)
            dyad = str(row.dyad)
            entity_id = (
                str(row.variant_id)
                if granularity == "variant" and hasattr(row, "variant_id")
                else str(getattr(row, "burden_cell_id", ""))
            )
            log_ratio = log_target_ratio(row, policy)
            delta_raw = getattr(row, f"delta_EP_{policy}", np.nan)
            delta_clipped = getattr(row, f"delta_EP_clipped_{policy}", np.nan)
            raw_log10_fold = getattr(row, f"log10_LR_fold_{policy}", np.nan)
            clipped_log10_fold = (
                float(delta_clipped) * LOG10_2_08
                if not pd.isna(delta_clipped)
                else float("nan")
            )
            rows.append(
                {
                    "domain": domain_for(gene, dyad),
                    "gene": gene,
                    "dyad": dyad,
                    "granularity": granularity,
                    "target_policy": policy,
                    "target_source": target_source(policy),
                    "dedup_rule": "post_quality",
                    "entity_id": entity_id,
                    "variant_name": getattr(row, "variant_name", ""),
                    "phenotype_name": getattr(row, "phenotype_name", ""),
                    "ancestry": getattr(row, "ancestry", ""),
                    "variant_class_or_mask": getattr(row, cls_col),
                    "legacy_variant_class": getattr(row, "legacy_variant_class", ""),
                    "class_definition_source": getattr(row, "class_definition_source", ""),
                    "clinvar_status": getattr(row, "clinvar_status", ""),
                    "a": row.a,
                    "b": row.b,
                    "N1": row.N1,
                    "N2": row.N2,
                    "OR_hat": getattr(row, "OR_hat", np.nan),
                    "target_or": getattr(row, f"target_or_{policy}", np.nan),
                    "anchor_priority_used": getattr(row, "anchor_priority_used", ""),
                    "anchor_mask_union_method": getattr(row, "anchor_mask_union_method", ""),
                    "EP_plugin": getattr(row, f"EP_p_{policy}", np.nan),
                    "EP_fixed": getattr(row, f"EP_f_{policy}", np.nan),
                    "EP_plugin_clipped": getattr(row, f"EP_p_clipped_{policy}", np.nan),
                    "EP_fixed_clipped": getattr(row, f"EP_f_clipped_{policy}", np.nan),
                    "delta_EP_raw": delta_raw,
                    "delta_EP_clipped": delta_clipped,
                    "delta_EP_sign_raw": sign_label(delta_raw),
                    "delta_EP_sign_clipped": sign_label(delta_clipped),
                    "plugin_more_extreme_direction": plugin_direction(delta_clipped),
                    "raw_vs_clipped_status": predicate_divergence_status(row, policy),
                    "log_target_ratio": log_ratio,
                    "log_target_ratio_bin": log_target_ratio_bin(log_ratio),
                    "tier_plugin": getattr(row, f"tier_p_{policy}", np.nan),
                    "tier_fixed": getattr(row, f"tier_f_{policy}", np.nan),
                    "log10_LR_fold_raw": raw_log10_fold,
                    "abs_log10_LR_fold_raw": abs(raw_log10_fold) if not pd.isna(raw_log10_fold) else float("nan"),
                    "log10_LR_fold_clipped": clipped_log10_fold,
                    "abs_log10_LR_fold_clipped": abs(clipped_log10_fold) if not pd.isna(clipped_log10_fold) else float("nan"),
                    "raw_log10_LR_fold_display": display_log10_fold(raw_log10_fold),
                }
            )
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["abs_delta_EP_clipped"] = out["delta_EP_clipped"].abs()
    return out.sort_values(
        ["target_policy", "granularity", "abs_delta_EP_clipped", "gene", "dyad"],
        ascending=[True, True, False, True, True],
    ).reset_index(drop=True)


def chain_audit_for_frame(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    cls_col = class_column(df, granularity)
    rows: list[dict[str, object]] = []
    for (gene, dyad), sub in df.groupby(["gene", "dyad"], dropna=False):
        gene_s = str(gene)
        dyad_s = str(dyad)
        row = {
            "domain": domain_for(gene_s, dyad_s),
            "gene": gene_s,
            "dyad": dyad_s,
            "granularity": granularity,
            "n_rows": len(sub),
            "n_phenotype_ids": int(sub["phenotype_id"].nunique()) if "phenotype_id" in sub.columns else 0,
            "n_clinical_comparison_codes": int(sub["clinical_comparison_code"].nunique()) if "clinical_comparison_code" in sub.columns else 0,
            "n_ancestries": int(sub["ancestry"].nunique()) if "ancestry" in sub.columns else 0,
            "variant_class_or_mask_values": stable_join(sub[cls_col]),
            "class_definition_sources": stable_join(sub["class_definition_source"]) if "class_definition_source" in sub.columns else "",
            "clinvar_status_values": stable_join(sub["clinvar_status"]) if "clinvar_status" in sub.columns else "",
            "clinvar_composition_status": stable_join(sub["clinvar_composition_status"]) if "clinvar_composition_status" in sub.columns else "",
            "anchor_priority_values": stable_join(sub["anchor_priority_used"]) if "anchor_priority_used" in sub.columns else "",
            "anchor_union_methods": stable_join(sub["anchor_mask_union_method"]) if "anchor_mask_union_method" in sub.columns else "",
        }
        for policy in ("anchor_chained", "MLE"):
            col = f"filter_target_gt1_{policy}"
            row[f"n_target_positive_{policy}"] = int(sub[col].fillna(False).sum()) if col in sub.columns else 0
        rows.append(row)
    return pd.DataFrame(rows).sort_values(["granularity", "domain", "gene", "dyad"]).reset_index(drop=True)


def direction_summary_for_frame(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for policy in POLICIES:
        base = policy_base(df, policy)
        if base.empty:
            continue
        records: list[dict[str, object]] = []
        for row in base.itertuples(index=False):
            log_ratio = log_target_ratio(row, policy)
            delta_raw = getattr(row, f"delta_EP_{policy}", np.nan)
            delta_clipped = getattr(row, f"delta_EP_clipped_{policy}", np.nan)
            records.append(
                {
                    "log_target_ratio": log_ratio,
                    "log_target_ratio_bin": log_target_ratio_bin(log_ratio),
                    "delta_raw": delta_raw,
                    "delta_clipped": delta_clipped,
                    "delta_clipped_positive": not pd.isna(delta_clipped) and float(delta_clipped) > 0,
                    "delta_clipped_negative": not pd.isna(delta_clipped) and float(delta_clipped) < 0,
                    "raw_disagree": bool(getattr(row, f"mask_raw_disagree_{policy}", False)),
                    "clipped_disagree": bool(getattr(row, f"mask_clipped_disagree_{policy}", False)),
                    "tier_flip": bool(getattr(row, f"mask_tier_flip_{policy}", False)),
                }
            )
        frame = pd.DataFrame(records)
        for ratio_bin, sub in frame.groupby("log_target_ratio_bin", dropna=False):
            rows.append(
                {
                    "granularity": granularity,
                    "target_policy": policy,
                    "target_source": target_source(policy),
                    "dedup_rule": "post_quality",
                    "log_target_ratio_bin": ratio_bin,
                    "n_scoreable": len(sub),
                    "n_raw_disagree": int(sub["raw_disagree"].sum()),
                    "n_clipped_disagree": int(sub["clipped_disagree"].sum()),
                    "n_tier_flip": int(sub["tier_flip"].sum()),
                    "n_delta_positive": int(sub["delta_clipped_positive"].sum()),
                    "n_delta_negative": int(sub["delta_clipped_negative"].sum()),
                    "median_delta_EP": finite_metric(sub["delta_clipped"], "median"),
                    "median_log_target_ratio": finite_metric(sub["log_target_ratio"], "median"),
                }
            )
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(
        ["target_policy", "granularity", "log_target_ratio_bin"]
    ).reset_index(drop=True)


def dedup_sensitivity_for_frame(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for policy in POLICIES:
        for dedup_rule in ("static_pre_gate", "post_quality", "post_policy"):
            base = policy_base(df, policy, dedup_rule=dedup_rule)
            rows.append(
                {
                    "granularity": granularity,
                    "target_policy": policy,
                    "target_source": target_source(policy),
                    "dedup_rule": dedup_rule,
                    **summarize_subset(base, policy),
                }
            )
    return pd.DataFrame(rows).sort_values(
        ["target_policy", "granularity", "dedup_rule"]
    ).reset_index(drop=True)


def failed_gate_reasons(row: pd.Series, policy: str) -> tuple[str, str, str]:
    quality_reasons: list[str] = []
    if "filter_observed" in row and not passed(row["filter_observed"]):
        quality_reasons.append("observed")
    if "filter_finite" in row and not passed(row["filter_finite"]):
        quality_reasons.append("finite")
    if "filter_carrier_floor" in row and not passed(row["filter_carrier_floor"]):
        quality_reasons.append("carrier_floor")
    if "filter_lr_stable" in row and not passed(row["filter_lr_stable"]):
        quality_reasons.append("lr_stable")
    if "mask_meaningful_lr" in row and not passed(row["mask_meaningful_lr"]) and not quality_reasons:
        quality_reasons.append("meaningful_lr")

    target_reasons: list[str] = []
    target_col = f"target_or_{policy}"
    target_gate = f"filter_target_gt1_{policy}"
    target = row.get(target_col, np.nan)
    if target_col in row and pd.isna(target):
        target_reasons.append("target_unavailable")
    elif target_col in row and not pd.isna(target) and float(target) <= 1:
        target_reasons.append("target_or_le_1")
    elif target_gate in row and not passed(row[target_gate]):
        target_reasons.append("target_gate_false")

    if quality_reasons and target_reasons:
        failure_class = "failed_quality_and_target_gate"
    elif quality_reasons:
        failure_class = "failed_non_policy_quality_gate"
    elif target_reasons:
        failure_class = "failed_target_policy_gate"
    else:
        failure_class = "static_primary_not_failed_or_missing"
    return failure_class, ";".join(quality_reasons), ";".join(target_reasons)


def dedup_diagnostic_for_frame(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    if "comparison_key" not in df.columns or "is_primary_comparison" not in df.columns:
        return pd.DataFrame()
    rows: list[dict[str, object]] = []
    static_rows = df[df["is_primary_comparison"].fillna(False)].copy()
    static_by_key = static_rows.drop_duplicates("comparison_key", keep="first").set_index("comparison_key")
    for policy in POLICIES:
        target_col = f"filter_target_gt1_{policy}"
        if target_col not in df.columns:
            continue
        post_quality = policy_base(df, policy, dedup_rule="post_quality")
        post_policy = policy_base(df, policy, dedup_rule="post_policy")
        selected_by_rule = {
            "post_quality": post_quality.set_index("comparison_key", drop=False),
            "post_policy": post_policy.set_index("comparison_key", drop=False),
        }
        for rule, selected in selected_by_rule.items():
            for comparison_key, replacement in selected.iterrows():
                if comparison_key not in static_by_key.index:
                    continue
                static = static_by_key.loc[comparison_key]
                if str(static.get("phenotype_id", "")) == str(replacement.get("phenotype_id", "")):
                    continue
                failure_class, quality_reasons, target_reasons = failed_gate_reasons(static, policy)
                rows.append(
                    {
                        "granularity": granularity,
                        "target_policy": policy,
                        "dedup_rule": rule,
                        "comparison_key": comparison_key,
                        "gene": replacement.get("gene", ""),
                        "dyad": replacement.get("dyad", ""),
                        "primary_source_replaced_after_gate": True,
                        "static_primary_prefix": static.get("phenotype_prefix", ""),
                        "static_primary_phenotype_id": static.get("phenotype_id", ""),
                        "static_primary_phenotype_name": static.get("phenotype_name", ""),
                        "replacement_prefix": replacement.get("phenotype_prefix", ""),
                        "replacement_phenotype_id": replacement.get("phenotype_id", ""),
                        "replacement_phenotype_name": replacement.get("phenotype_name", ""),
                        "primary_source_failed_gate_class": failure_class,
                        "primary_source_failed_quality_reasons": quality_reasons,
                        "primary_source_failed_target_reasons": target_reasons,
                        "replacement_reason": (
                            "highest_priority_after_quality_gates"
                            if rule == "post_quality"
                            else "highest_priority_after_quality_and_target_policy_gates"
                        ),
                    }
                )
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(
        ["target_policy", "granularity", "dedup_rule", "gene", "dyad", "comparison_key"]
    ).reset_index(drop=True)


def overview_payload(
    dyad_summary: pd.DataFrame,
    class_summary: pd.DataFrame,
    crossing_examples: pd.DataFrame,
    chain_audit: pd.DataFrame,
    direction_summary: pd.DataFrame,
    dedup_sensitivity: pd.DataFrame,
    dedup_diagnostic: pd.DataFrame,
    output_dir: Path,
) -> dict[str, object]:
    totals: dict[str, dict[str, object]] = {}
    for (granularity, policy), sub in dyad_summary.groupby(["granularity", "target_policy"], dropna=False):
        n = int(sub["n_unique_comparisons"].sum())
        d = int(sub["n_clipped_disagree"].sum())
        totals[f"{granularity}/{policy}"] = {
            "n_unique_comparisons": n,
            "n_clipped_disagree": d,
            "fraction_clipped_disagree": d / n if n else float("nan"),
        }
    return {
        "schema_id": "stage8_clinical_assay_tables_v1",
        "unit": "gene_disease_dyad",
        **analysis_status_metadata(output_dir),
        "default_dedup_rule": "post_quality",
        "dedup_rule_definition": (
            "apply dyad/observed/LR-quality gates, select highest-priority eligible "
            "ascertainment source per clinical comparison, then apply policy target gate"
        ),
        "target_policy_axis": list(POLICIES),
        "tables": {
            "dyad_summary": str(output_dir / "clinical_assay_dyad_summary.csv"),
            "class_summary": str(output_dir / "clinical_assay_class_summary.csv"),
            "crossing_examples": str(output_dir / "clinical_assay_crossing_examples.csv"),
            "chain_audit": str(output_dir / "clinical_assay_chain_audit.csv"),
            "direction_summary": str(output_dir / "clinical_assay_direction_summary.csv"),
            "dedup_sensitivity": str(output_dir / "clinical_assay_dedup_sensitivity.csv"),
            "dedup_diagnostic": str(output_dir / "clinical_assay_dedup_diagnostic.csv"),
        },
        "n_dyad_summary_rows": len(dyad_summary),
        "n_class_summary_rows": len(class_summary),
        "n_crossing_examples": len(crossing_examples),
        "n_chain_audit_rows": len(chain_audit),
        "n_direction_summary_rows": len(direction_summary),
        "n_dedup_sensitivity_rows": len(dedup_sensitivity),
        "n_dedup_diagnostic_rows": len(dedup_diagnostic),
        "policy_collapse_status": policy_collapse_status(dedup_sensitivity),
        "totals_by_granularity_policy": totals,
    }


def policy_collapse_status(dedup_sensitivity: pd.DataFrame) -> dict[str, object]:
    default = dedup_sensitivity[dedup_sensitivity["dedup_rule"].eq("post_quality")]
    key_cols = ["granularity", "target_policy"]
    totals = default.groupby(key_cols, dropna=False)[
        ["n_unique_comparisons", "n_clipped_disagree", "n_raw_disagree", "n_tier_flip"]
    ].sum()

    def equal(policy_a: str, policy_b: str) -> bool:
        for granularity in default["granularity"].dropna().unique():
            key_a = (granularity, policy_a)
            key_b = (granularity, policy_b)
            if key_a not in totals.index or key_b not in totals.index:
                return False
            if not totals.loc[key_a].equals(totals.loc[key_b]):
                return False
        return True

    eq_canonical = equal("anchor_chained", "anchor_canonical_only")
    eq_gene = equal("anchor_chained", "anchor_gene_pooled")
    eq_clinvar = equal("anchor_chained", "anchor_clinvar_only")

    has_clinvar_policy = (
        ("anchor_clinvar_only" in default["target_policy"].astype(str).unique())
        and (
            int(
                default[default["target_policy"].eq("anchor_clinvar_only")][
                    "n_unique_comparisons"
                ].sum()
            )
            > 0
        )
    )

    reasons: list[str] = []
    if not has_clinvar_policy:
        reasons.append("clinvar_carrier_table_unavailable_or_not_estimable")
    if eq_canonical and eq_gene:
        reasons.append("canonical_pool_equals_gene_pool_for_current_estimable_dyads")

    return {
        "anchor_chained_eq_canonical_only": eq_canonical,
        "anchor_chained_eq_gene_pooled": eq_gene,
        "anchor_chained_eq_clinvar_only": eq_clinvar,
        "reason": reasons,
    }


def main() -> None:
    args = parse_args()
    variant = pd.read_csv(args.variant_wide, low_memory=False)
    burden = pd.read_csv(args.burden_wide, low_memory=False)

    dyad_summary = pd.concat(
        [
            dyad_summary_for_frame(burden, "burden"),
            dyad_summary_for_frame(variant, "variant"),
        ],
        ignore_index=True,
    )
    class_summary = pd.concat(
        [
            class_summary_for_frame(burden, "burden"),
            class_summary_for_frame(variant, "variant"),
        ],
        ignore_index=True,
    )
    crossing_examples = pd.concat(
        [
            crossing_examples_for_frame(burden, "burden"),
            crossing_examples_for_frame(variant, "variant"),
        ],
        ignore_index=True,
    )
    chain_audit = pd.concat(
        [
            chain_audit_for_frame(burden, "burden"),
            chain_audit_for_frame(variant, "variant"),
        ],
        ignore_index=True,
    )
    direction_summary = pd.concat(
        [
            direction_summary_for_frame(burden, "burden"),
            direction_summary_for_frame(variant, "variant"),
        ],
        ignore_index=True,
    )
    dedup_sensitivity = pd.concat(
        [
            dedup_sensitivity_for_frame(burden, "burden"),
            dedup_sensitivity_for_frame(variant, "variant"),
        ],
        ignore_index=True,
    )
    dedup_diagnostic = pd.concat(
        [
            dedup_diagnostic_for_frame(burden, "burden"),
            dedup_diagnostic_for_frame(variant, "variant"),
        ],
        ignore_index=True,
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    dyad_summary.to_csv(args.output_dir / "clinical_assay_dyad_summary.csv", index=False)
    class_summary.to_csv(args.output_dir / "clinical_assay_class_summary.csv", index=False)
    crossing_examples.to_csv(args.output_dir / "clinical_assay_crossing_examples.csv", index=False)
    chain_audit.to_csv(args.output_dir / "clinical_assay_chain_audit.csv", index=False)
    direction_summary.to_csv(args.output_dir / "clinical_assay_direction_summary.csv", index=False)
    dedup_sensitivity.to_csv(args.output_dir / "clinical_assay_dedup_sensitivity.csv", index=False)
    dedup_diagnostic.to_csv(args.output_dir / "clinical_assay_dedup_diagnostic.csv", index=False)
    write_json(
        args.output_dir / "clinical_assay_tables_manifest.json",
        overview_payload(
            dyad_summary,
            class_summary,
            crossing_examples,
            chain_audit,
            direction_summary,
            dedup_sensitivity,
            dedup_diagnostic,
            args.output_dir,
        ),
    )


if __name__ == "__main__":
    main()
