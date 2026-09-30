# ruff: noqa: E402
from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.build_clinical_assay_tables import (
    analysis_status_metadata,
    chain_audit_for_frame,
    crossing_examples_for_frame,
    dedup_diagnostic_for_frame,
    dedup_sensitivity_for_frame,
    dyad_summary_for_frame,
    policy_base,
    policy_collapse_status,
)


def assay_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "gene": "MYBPC3",
        "dyad": "MYBPC3_HCM",
        "variant_id": "v1",
        "variant_name": "11-1-G-A",
        "phenotype_id": "p1",
        "phenotype_name": "Union#I421#Obstructive hypertrophic cardiomyopathy",
        "clinical_comparison_code": "I421",
        "ancestry": "European",
        "consequence_class": "missense_or_damaging_proxy",
        "legacy_variant_class": "raredmg",
        "class_definition_source": "vep_consequence_only",
        "clinvar_status": "no_entry",
        "filter_dyad_permissive": True,
        "filter_observed": True,
        "mask_meaningful_lr": True,
        "comparison_key": "MYBPC3|MYBPC3_HCM|European|missense_or_damaging_proxy|v1|I421",
        "primary_prefix_rank": 0,
        "is_primary_comparison": True,
        "phenotype_prefix": "Union",
        "a": 5,
        "b": 47,
        "N1": 322,
        "N2": 118700,
        "OR_hat": 39.8,
        "filter_finite": True,
        "filter_carrier_floor": True,
        "filter_lr_stable": True,
        "filter_target_gt1_anchor_chained": True,
        "target_or_anchor_chained": 260.0,
        "delta_EP_anchor_chained": -1.03,
        "mask_clipped_disagree_anchor_chained": True,
        "mask_raw_disagree_anchor_chained": True,
        "mask_tier_flip_anchor_chained": False,
        "abs_log10_LR_fold_anchor_chained": 0.33,
        "delta_EP_clipped_anchor_chained": -1.03,
        "EP_p_anchor_chained": 5.39,
        "EP_f_anchor_chained": 6.42,
        "EP_p_clipped_anchor_chained": 5.39,
        "EP_f_clipped_anchor_chained": 6.42,
        "tier_p_anchor_chained": 3,
        "tier_f_anchor_chained": 3,
        "log10_LR_fold_anchor_chained": -0.33,
        "anchor_priority_used": "canonical",
        "anchor_mask_union_method": "single_mask",
    }
    row.update(overrides)
    return row


def test_dyad_summary_treats_target_policy_as_explicit_axis() -> None:
    df = pd.DataFrame([assay_row()])

    out = dyad_summary_for_frame(df, "variant")

    row = out[out["target_policy"].eq("anchor_chained")].iloc[0]
    assert row["target_source"] == "dataset_derived_pathogenic_region_anchor"
    assert row["n_unique_comparisons"] == 1
    assert row["n_clipped_disagree"] == 1


def test_crossing_examples_include_anchor_chain_columns() -> None:
    df = pd.DataFrame([assay_row()])

    out = crossing_examples_for_frame(df, "variant")

    row = out[out["target_policy"].eq("anchor_chained")].iloc[0]
    assert row["target_or"] == 260.0
    assert row["anchor_priority_used"] == "canonical"
    assert row["anchor_mask_union_method"] == "single_mask"
    assert row["delta_EP_clipped"] == -1.03
    assert row["plugin_more_extreme_direction"] == "plugin_more_against_pathogenic"
    assert row["raw_vs_clipped_status"] == "clipped_disagreement"
    assert row["log10_LR_fold_clipped"] < 0


def test_chain_audit_reports_visible_assay_chain() -> None:
    df = pd.DataFrame([assay_row()])

    out = chain_audit_for_frame(df, "variant")

    row = out.iloc[0]
    assert row["n_phenotype_ids"] == 1
    assert row["variant_class_or_mask_values"] == "missense_or_damaging_proxy"
    assert row["class_definition_sources"] == "vep_consequence_only"
    assert row["anchor_priority_values"] == "canonical"


def test_policy_base_default_dedups_after_quality_before_target_gate() -> None:
    df = pd.DataFrame(
        [
            assay_row(
                phenotype_id="p-union",
                phenotype_prefix="Union",
                primary_prefix_rank=0,
                is_primary_comparison=True,
                filter_target_gt1_anchor_chained=False,
                target_or_anchor_chained=0.8,
            ),
            assay_row(
                phenotype_id="p-hospital",
                phenotype_prefix="41202",
                primary_prefix_rank=1,
                is_primary_comparison=False,
                filter_target_gt1_anchor_chained=True,
                target_or_anchor_chained=260.0,
            ),
        ]
    )

    default = policy_base(df, "anchor_chained")
    post_policy = policy_base(df, "anchor_chained", dedup_rule="post_policy")

    assert len(default) == 0
    assert len(post_policy) == 1
    assert post_policy["phenotype_id"].iloc[0] == "p-hospital"


def test_dedup_diagnostic_splits_quality_from_target_gate_replacement() -> None:
    df = pd.DataFrame(
        [
            assay_row(
                phenotype_id="p-union",
                phenotype_prefix="Union",
                primary_prefix_rank=0,
                is_primary_comparison=True,
                filter_target_gt1_anchor_chained=False,
                target_or_anchor_chained=0.8,
            ),
            assay_row(
                phenotype_id="p-hospital",
                phenotype_prefix="41202",
                primary_prefix_rank=1,
                is_primary_comparison=False,
                filter_target_gt1_anchor_chained=True,
                target_or_anchor_chained=260.0,
            ),
        ]
    )

    diag = dedup_diagnostic_for_frame(df, "variant")

    post_policy = diag[diag["dedup_rule"].eq("post_policy")].iloc[0]
    assert post_policy["primary_source_failed_gate_class"] == "failed_target_policy_gate"
    assert post_policy["primary_source_failed_target_reasons"] == "target_or_le_1"


def test_dedup_sensitivity_reports_static_post_quality_and_post_policy() -> None:
    df = pd.DataFrame([assay_row()])

    out = dedup_sensitivity_for_frame(df, "variant")

    assert set(out["dedup_rule"]) == {"static_pre_gate", "post_quality", "post_policy"}


def test_analysis_status_metadata_marks_unready_panel_as_candidate_qa(tmp_path: Path) -> None:
    output_dir = tmp_path / "runs" / "stage8-panel32" / "full_panel_stage8" / "summary" / "clinical_assay_tables"
    contract = tmp_path / "runs" / "stage8-panel32" / "audit" / "panel32_input_contract.json"
    contract.parent.mkdir(parents=True)
    contract.write_text(
        """
{
  "full_panel_stage8_scoring_ready": false,
  "full_panel_stage8_scoring_blockers": ["phenotype lock pending"]
}
""".strip(),
        encoding="utf-8",
    )

    out = analysis_status_metadata(output_dir)

    assert out["analysis_status"] == "candidate_panel_qa"
    assert out["allowed_use"] == "qa_and_method_hardening_only_not_locked_full_panel_conclusion"
    assert out["full_panel_stage8_scoring_blockers"] == ["phenotype lock pending"]


def test_policy_collapse_status_reasons_are_conditional() -> None:
    df = pd.DataFrame(
        [
            {
                "target_policy": "anchor_chained",
                "granularity": "variant",
                "dedup_rule": "post_quality",
                "n_unique_comparisons": 10,
                "n_clipped_disagree": 1,
                "n_raw_disagree": 2,
                "n_tier_flip": 1,
            },
            {
                "target_policy": "anchor_canonical_only",
                "granularity": "variant",
                "dedup_rule": "post_quality",
                "n_unique_comparisons": 10,
                "n_clipped_disagree": 1,
                "n_raw_disagree": 2,
                "n_tier_flip": 1,
            },
            {
                "target_policy": "anchor_gene_pooled",
                "granularity": "variant",
                "dedup_rule": "post_quality",
                "n_unique_comparisons": 10,
                "n_clipped_disagree": 1,
                "n_raw_disagree": 2,
                "n_tier_flip": 1,
            },
            {
                "target_policy": "anchor_clinvar_only",
                "granularity": "variant",
                "dedup_rule": "post_quality",
                "n_unique_comparisons": 7,
                "n_clipped_disagree": 0,
                "n_raw_disagree": 1,
                "n_tier_flip": 0,
            },
        ]
    )
    out = policy_collapse_status(df)
    assert out["anchor_chained_eq_clinvar_only"] is False
    assert out["reason"] == ["canonical_pool_equals_gene_pool_for_current_estimable_dyads"]
