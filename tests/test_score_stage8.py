"""Unit tests for scripts/heavy/stage8/score_stage8.py.

Covers:

- Variant-class consequence-type mapping (PTV / raredmg / syn / other).
- Dyad-permissive matcher pulls correct phenotypes per gene.
- Carrier-bin and case-fraction-bin assignment.
- `score_cell` returns NaN for invalid target_or; finite values otherwise.
- `policy_columns_for_row` produces expected mask values on a known cell.
- `attach_filters_and_estimators` populates the locked filter columns.
- `score_burden_granularity` end-to-end on a synthetic frame produces a
  wide table with expected columns and at least one admissible row under
  the locked S0 gates.
"""
# ruff: noqa: E402
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.score_stage8 import (
    POLICY_IDS,
    assign_consequence_class,
    assign_dyad_to_phenotype,
    assign_variant_class,
    attach_filters_and_estimators,
    carrier_bin,
    case_frac_bin,
    comparison_code,
    compute_targets_per_policy,
    load_clinvar_status_map,
    normalize_clinvar_status,
    policy_columns_for_row,
    primary_prefix_rank,
    score_burden_granularity,
    score_cell,
    score_variant_granularity,
)

# ---------------------------------------------------------------------------
# Variant-class mapping
# ---------------------------------------------------------------------------


def test_assign_variant_class_recognises_ptv() -> None:
    assert assign_variant_class("frameshift_variant") == "ptv"
    assert assign_variant_class("stop_gained") == "ptv"
    assert assign_variant_class("splice_acceptor_variant") == "ptv"


def test_assign_variant_class_recognises_raredmg() -> None:
    assert assign_variant_class("missense_variant") == "raredmg"
    assert assign_variant_class("conservative_inframe_deletion") == "raredmg"
    assert assign_variant_class("splice_region_variant") == "raredmg"


def test_assign_variant_class_recognises_syn() -> None:
    assert assign_variant_class("synonymous_variant") == "syn"


def test_assign_variant_class_combined_takes_highest_priority() -> None:
    """missense&splice_region -> raredmg (both raredmg-eligible);
    stop_gained&splice_region -> ptv (PTV outranks raredmg)."""
    assert assign_variant_class("missense_variant&splice_region_variant") == "raredmg"
    assert assign_variant_class("stop_gained&splice_region_variant") == "ptv"


def test_assign_variant_class_unknown_returns_other() -> None:
    assert assign_variant_class("intron_variant") == "other"
    assert assign_variant_class(None) == "other"


def test_assign_consequence_class_uses_variant_level_vocabulary() -> None:
    assert assign_consequence_class("stop_gained") == "ptv"
    assert assign_consequence_class("missense_variant") == "missense_or_damaging_proxy"
    assert assign_consequence_class("synonymous_variant") == "synonymous"
    assert assign_consequence_class("intron_variant") == "other"


# ---------------------------------------------------------------------------
# Dyad assignment
# ---------------------------------------------------------------------------


@pytest.fixture
def dyads_cfg() -> dict:
    return {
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


def test_dyad_matches_brca1_breast_via_icd(dyads_cfg: dict) -> None:
    assert (
        assign_dyad_to_phenotype("BRCA1", "Union#C50#Malignant neoplasm of breast", dyads_cfg)
        == "BRCA1_HBOC_breast"
    )
    assert (
        assign_dyad_to_phenotype("BRCA1", "41202#C502#Upper-inner quadrant", dyads_cfg)
        == "BRCA1_HBOC_breast"
    )


def test_dyad_matches_brca1_ovarian_via_icd(dyads_cfg: dict) -> None:
    assert (
        assign_dyad_to_phenotype("BRCA1", "Union#C56#Malignant neoplasm of ovary", dyads_cfg)
        == "BRCA1_HBOC_ovarian"
    )


def test_dyad_matches_self_report_breast(dyads_cfg: dict) -> None:
    assert (
        assign_dyad_to_phenotype("BRCA1", "20001#1002#breast cancer", dyads_cfg)
        == "BRCA1_HBOC_breast"
    )


def test_dyad_does_not_match_unqualified_self_report_codes() -> None:
    cfg = {
        "LDLR": {
            "coronary_artery_disease": {
                "icd_patterns": ["I20"],
                "self_report_codes": ["1074"],
            },
        },
    }
    assert (
        assign_dyad_to_phenotype("LDLR", "20002#1074#angina", cfg)
        is None
    )
    assert (
        assign_dyad_to_phenotype("LDLR", "20001#1074#acute myeloid leukaemia", cfg)
        is None
    )


def test_dyad_supports_source_qualified_self_report_codes() -> None:
    cfg = {
        "LDLR": {
            "coronary_artery_disease": {
                "icd_patterns": [],
                "self_report_codes": ["20002#1074"],
            },
        },
    }
    assert (
        assign_dyad_to_phenotype("LDLR", "20002#1074#angina", cfg)
        == "LDLR_coronary_artery_disease"
    )
    assert (
        assign_dyad_to_phenotype("LDLR", "20001#1074#acute myeloid leukaemia", cfg)
        is None
    )


def test_dyad_respects_excluded_icd_patterns() -> None:
    cfg = {
        "LDLR": {
            "coronary_artery_disease": {
                "icd_patterns": ["I25"],
                "exclude_icd_patterns": ["I252"],
                "self_report_codes": [],
            },
        },
    }
    assert (
        assign_dyad_to_phenotype("LDLR", "Union#I251#Atherosclerotic heart disease", cfg)
        == "LDLR_coronary_artery_disease"
    )
    assert assign_dyad_to_phenotype("LDLR", "Union#I252#Old myocardial infarction", cfg) is None


def test_dyad_matches_myh7_cardiomyopathy(dyads_cfg: dict) -> None:
    assert (
        assign_dyad_to_phenotype("MYH7", "Union#I420#Dilated cardiomyopathy", dyads_cfg)
        == "MYH7_cardiomyopathy"
    )
    assert (
        assign_dyad_to_phenotype("MYH7", "41202#Block I30-I52#Other forms", dyads_cfg)
        == "MYH7_cardiomyopathy"
    )
    assert (
        assign_dyad_to_phenotype(
            "MYH7",
            "131339#Source of report of I42 (Cardiomyopathy)",
            dyads_cfg,
        )
        == "MYH7_cardiomyopathy"
    )


def test_dyad_returns_none_for_unrelated_phenotype(dyads_cfg: dict) -> None:
    assert assign_dyad_to_phenotype("BRCA1", "41202#K76#Liver disease", dyads_cfg) is None
    assert assign_dyad_to_phenotype("MYH7", "Union#C50#Breast", dyads_cfg) is None
    assert assign_dyad_to_phenotype("OTHER_GENE", "Union#C50#Breast", dyads_cfg) is None


# ---------------------------------------------------------------------------
# Bin assignment
# ---------------------------------------------------------------------------


def test_carrier_bin_canonical_edges() -> None:
    assert carrier_bin(1) == "[1,2]"
    assert carrier_bin(3) == "[3,5]"
    assert carrier_bin(6) == "[6,15]"
    assert carrier_bin(50) == "[16,50]"
    assert carrier_bin(201) == "[201,inf]"
    assert carrier_bin(1_000_000) == "[201,inf]"


def test_case_frac_bin_canonical_edges() -> None:
    assert case_frac_bin(0.005) == "[0.0,0.01)"
    assert case_frac_bin(0.05) == "[0.05,0.2)"
    assert case_frac_bin(0.999) == "[0.2,1.001)"
    assert case_frac_bin(np.nan) == "none"


def test_unique_comparison_helpers_rank_and_source_qualify_codes() -> None:
    assert primary_prefix_rank("Union") < primary_prefix_rank("41202")
    assert primary_prefix_rank("41202") < primary_prefix_rank("20002")
    assert comparison_code("20002", "1074") == "20002#1074"
    assert comparison_code("41202", "I42") == "I42"


# ---------------------------------------------------------------------------
# score_cell + policy_columns_for_row
# ---------------------------------------------------------------------------


def test_score_cell_with_invalid_target_returns_nan() -> None:
    out = score_cell(5, 5, 1000, 10000, target_or=np.nan)
    assert np.isnan(out["EP_p"])
    assert np.isnan(out["EP_f"])
    assert out["tier_p"] == 0


def test_score_cell_with_zero_target_returns_nan() -> None:
    out = score_cell(5, 5, 1000, 10000, target_or=0.0)
    assert np.isnan(out["EP_p"])


def test_score_cell_emits_log10_lr_correctly() -> None:
    """Verify log10_LR is emitted (not natural log) by checking it equals
    plug_in_logLR / ln(10)."""
    from scripts.pipeline.delta_EP_kernel import delta_EP_kernel
    from scripts.pipeline_common import LN10

    target_or = 4.0
    res = delta_EP_kernel(5, 5, 1000, 10000, target_or)
    expected_log10_p = float(np.asarray(res["plug_in_logLR"]).item()) / LN10

    out = score_cell(5, 5, 1000, 10000, target_or=target_or)
    assert out["log10_LR_p"] == pytest.approx(expected_log10_p, rel=1e-9)


def test_policy_columns_target_gt1_gate() -> None:
    """target_or > 1 -> filter_target_gt1 = True; <= 1 -> False."""
    score_above = {
        "EP_p": 5.0, "EP_f": 4.0, "log10_LR_p": 1.5, "log10_LR_f": 1.2,
        "tier_p": 3, "tier_f": 3, "saturated_p": False, "saturated_f": False,
    }
    cols_above = policy_columns_for_row(
        a_plus_b=10, target_or=4.0, score=score_above, cap=8.0, threshold=1.0
    )
    assert cols_above["filter_target_gt1"] is True

    cols_below = policy_columns_for_row(
        a_plus_b=10, target_or=0.5, score=score_above, cap=8.0, threshold=1.0
    )
    assert cols_below["filter_target_gt1"] is False


def test_policy_columns_clipped_disagreement() -> None:
    score = {
        "EP_p": 11.0, "EP_f": 6.0, "log10_LR_p": 4.0, "log10_LR_f": 2.5,
        "tier_p": 4, "tier_f": 3, "saturated_p": False, "saturated_f": False,
    }
    cols = policy_columns_for_row(
        a_plus_b=100, target_or=4.0, score=score, cap=8.0, threshold=1.0
    )
    assert cols["EP_p_clipped"] == 8.0
    assert cols["EP_f_clipped"] == 6.0
    assert cols["delta_EP_clipped"] == pytest.approx(2.0)
    assert cols["mask_clipped_disagree"] is True
    assert cols["mask_raw_disagree"] is True
    assert cols["mask_tier_flip"] is True


def test_policy_columns_unscoreable_returns_false_masks() -> None:
    score = {
        "EP_p": np.nan, "EP_f": 6.0, "log10_LR_p": np.nan, "log10_LR_f": 2.5,
        "tier_p": 0, "tier_f": 3, "saturated_p": False, "saturated_f": False,
    }
    cols = policy_columns_for_row(
        a_plus_b=10, target_or=4.0, score=score, cap=8.0, threshold=1.0
    )
    assert cols["mask_clipped_disagree"] is False
    assert cols["mask_raw_disagree"] is False
    assert cols["mask_tier_flip"] is False


# ---------------------------------------------------------------------------
# attach_filters_and_estimators
# ---------------------------------------------------------------------------


def test_attach_filters_populates_meaningful_lr_gate() -> None:
    """A row with adequate counts and tight LR CI passes mask_meaningful_lr."""
    df = pd.DataFrame([
        {
            "gene": "BRCA1", "ancestry": "European",
            "phenotype_id": "p1", "dyad": "BRCA1_HBOC_breast",
            "phenotype_name": "Union#C50#Breast",
            "a": 50, "b": 50, "c": 1000, "d": 10000, "N1": 1050, "N2": 10050,
        },
        {
            "gene": "BRCA1", "ancestry": "European",
            "phenotype_id": "p2", "dyad": "BRCA1_HBOC_breast",
            "phenotype_name": "Union#C50#Breast",
            "a": 1, "b": 1, "c": 100, "d": 1000, "N1": 101, "N2": 1001,
        },
    ])
    out = attach_filters_and_estimators(df, k_carrier=3, w_max=4.0)
    # First row: high counts, narrow CI -> meaningful_lr True.
    assert bool(out.iloc[0]["mask_meaningful_lr"]) is True
    # Second row: a+b = 2 < K_carrier = 3 -> meaningful_lr False.
    assert bool(out.iloc[1]["mask_meaningful_lr"]) is False
    assert out.iloc[0]["OR_hat_conservative_cp_lower"] == out.iloc[0]["OR_hat_CP_lower"]
    assert out.iloc[0]["OR_hat_conservative_cp_upper"] == out.iloc[0]["OR_hat_CP_upper"]
    assert out.iloc[0]["OR_hat_interval_method"] == "conservative_cp_endpoint_combination"
    assert bool(out.iloc[0]["OR_hat_interval_is_conditional_exact"]) is False
    assert (
        out.iloc[0]["log10_OR_conservative_cp_width_OR_hat"]
        == out.iloc[0]["log10_LR_CI_width_OR_hat"]
    )
    assert (
        out.iloc[0]["log10_LR_CI_width_OR_hat_method"]
        == "width of conservative CP_endpoint_lower/CP_endpoint_upper OR bounds on log10(OR) scale"
    )


# ---------------------------------------------------------------------------
# ClinVar status normalization
# ---------------------------------------------------------------------------


def test_normalize_clinvar_status_accepts_bucket_and_significance_labels() -> None:
    assert normalize_clinvar_status("P/LP") == "P/LP"
    assert normalize_clinvar_status("Pathogenic/Likely pathogenic") == "P/LP"
    assert normalize_clinvar_status("B/LB") == "B/LB"
    assert normalize_clinvar_status("Likely benign") == "B/LB"
    assert normalize_clinvar_status("Uncertain significance") == "VUS"
    assert normalize_clinvar_status("Conflicting classifications of pathogenicity") == "VUS"
    assert normalize_clinvar_status(np.nan) == "no_entry"


def test_load_clinvar_status_map_accepts_legacy_bucket_csv(tmp_path: Path) -> None:
    path = tmp_path / "membership.csv"
    pd.DataFrame(
        [
            {"variant_id": "v1", "clinvar_bucket": "P/LP"},
            {"variant_id": "v2", "clinvar_bucket": "B/LB"},
            {"variant_id": "v3", "clinvar_bucket": "VUS"},
        ]
    ).to_csv(path, index=False)
    out = load_clinvar_status_map(path)
    assert out == {"v1": "P/LP", "v2": "B/LB", "v3": "VUS"}


# ---------------------------------------------------------------------------
# Score-granularity end-to-end (synthetic)
# ---------------------------------------------------------------------------


@pytest.fixture
def policies_cfg() -> dict:
    return {
        "gates": {
            "K_carrier": 3,
            "W_max": 4.0,
            "ep_clip_cap": 8.0,
            "disagreement_threshold": 1.0,
        },
    }


def test_score_burden_end_to_end_on_synthetic_frame(
    dyads_cfg: dict, policies_cfg: dict
) -> None:
    row_universe = pd.DataFrame([
        {
            "row_id": 1, "gene": "BRCA1", "mechanism_class": "LoF",
            "az_mask": "ptv", "scored_variant_class": "ptv",
            "dyad_phenotype": "HBOC", "phenotype_id": "p1",
            "ancestry": "European", "sex_stratum": "all",
            "a": 6, "b": 14, "c": 10218, "d": 215292, "N1": 10224, "N2": 215306,
            "OR_hat": 9.03,
        },
        {
            "row_id": 2, "gene": "BRCA1", "mechanism_class": "missense",
            "az_mask": "raredmg", "scored_variant_class": "raredmg",
            "dyad_phenotype": "HBOC", "phenotype_id": "p1",
            "ancestry": "European", "sex_stratum": "all",
            "a": 7, "b": 39, "c": 10215, "d": 215250, "N1": 10222, "N2": 215289,
            "OR_hat": 3.78,
        },
    ])
    anchor_targets = pd.DataFrame([
        {
            "gene": "BRCA1", "ancestry": "European", "phenotype_id": "p1",
            "dyad": "BRCA1_HBOC_breast",
            "x_g_clinvar": np.nan, "n_clinvar_plp_carriers": 0,
            "x_g_canonical": 9.03, "n_canonical_carriers": 20,
            "x_g_gene_pooled": 5.17, "n_gene_pooled_carriers": 66,
            "target_or_anchor": 9.03, "anchor_priority_used": "canonical",
        },
    ])
    phenotype_name_map = {"p1": "20001#1002#breast cancer"}

    out = score_burden_granularity(
        row_universe, anchor_targets, dyads_cfg, policies_cfg, phenotype_name_map
    )
    assert len(out) == 2
    assert "burden_cell_id" in out.columns
    assert out["burden_cell_id"].nunique() == 2
    # All rows admissible under headline gates.
    admissible = (
        out["filter_dyad_permissive"] & out["filter_observed"]
        & out["mask_meaningful_lr"] & out["filter_target_gt1_MLE"]
    )
    assert int(admissible.sum()) == 2
    # All 9 policies emit columns.
    for pid in POLICY_IDS:
        for sub in ("EP_p", "EP_f", "mask_clipped_disagree", "log10_LR_fold",
                    "filter_target_gt1"):
            assert f"{sub}_{pid}" in out.columns, f"missing {sub}_{pid}"
    # Anchor priority recorded.
    assert (out["anchor_priority_used"] == "canonical").all()


def test_score_variant_end_to_end_on_synthetic_frame(
    dyads_cfg: dict, policies_cfg: dict
) -> None:
    variant_level = pd.DataFrame([
        {
            "variant_id": "v1", "gene": "BRCA1",
            "phenotype_id": "p1", "phenotype_name": "20001#1002#breast cancer",
            "ancestry": "European", "consequence_type": "stop_gained",
            "no_ab_cases": 5, "no_bb_cases": 1, "no_ab_controls": 14, "no_bb_controls": 0,
            "no_cases": 10000, "no_controls": 215000,
        },
        {
            "variant_id": "v2", "gene": "MYH7",
            "phenotype_id": "p2", "phenotype_name": "Union#I42#Cardiomyopathy",
            "ancestry": "European", "consequence_type": "missense_variant",
            "no_ab_cases": 9, "no_bb_cases": 0, "no_ab_controls": 998, "no_bb_controls": 0,
            "no_cases": 1207, "no_controls": 248519,
        },
    ])
    anchor_targets = pd.DataFrame([
        {
            "gene": "BRCA1", "ancestry": "European", "phenotype_id": "p1",
            "dyad": "BRCA1_HBOC_breast",
            "x_g_clinvar": np.nan, "x_g_canonical": 9.03, "x_g_gene_pooled": 5.17,
            "target_or_anchor": 9.03, "anchor_priority_used": "canonical",
            "n_clinvar_plp_carriers": 0, "n_canonical_carriers": 20,
            "n_gene_pooled_carriers": 66,
        },
        {
            "gene": "MYH7", "ancestry": "European", "phenotype_id": "p2",
            "dyad": "MYH7_cardiomyopathy",
            "x_g_clinvar": np.nan, "x_g_canonical": 2.6, "x_g_gene_pooled": 2.6,
            "target_or_anchor": 2.6, "anchor_priority_used": "canonical",
            "n_clinvar_plp_carriers": 0, "n_canonical_carriers": 1209,
            "n_gene_pooled_carriers": 1209,
        },
    ])

    out = score_variant_granularity(
        variant_level,
        anchor_targets,
        dyads_cfg,
        policies_cfg,
        clinvar_status_map={"v1": "P/LP", "v2": "B/LB"},
    )
    assert len(out) == 2
    assert "consequence_class" in out.columns
    assert "class_definition_source" in out.columns
    classes = sorted(out["consequence_class"].tolist())
    assert classes == ["missense_or_damaging_proxy", "ptv"]
    assert set(out["class_definition_source"]) == {"vep_consequence_only"}
    assert set(out["legacy_variant_class"]) == {"ptv", "raredmg"}
    # Both rows have target_or_MLE > 1 (large OR_hat in synthetic).
    assert int(out["filter_target_gt1_MLE"].sum()) == 2
    assert out.loc[out["variant_id"] == "v1", "filter_clinvar_plp"].iloc[0]
    assert out.loc[out["variant_id"] == "v2", "filter_clinvar_lb_b"].iloc[0]
    assert out["anchor_row_found"].all()


def test_score_variant_marks_missing_anchor_rows_explicitly(
    dyads_cfg: dict, policies_cfg: dict
) -> None:
    variant_level = pd.DataFrame([
        {
            "variant_id": "v1", "gene": "BRCA1",
            "phenotype_id": "p_missing", "phenotype_name": "20001#1002#breast cancer",
            "ancestry": "European", "consequence_type": "stop_gained",
            "no_ab_cases": 5, "no_bb_cases": 1, "no_ab_controls": 14, "no_bb_controls": 0,
            "no_cases": 10000, "no_controls": 215000,
        },
    ])
    anchor_targets = pd.DataFrame([
        {
            "gene": "BRCA1", "ancestry": "European", "phenotype_id": "p_other",
            "dyad": "BRCA1_HBOC_breast",
            "x_g_clinvar": np.nan, "x_g_canonical": 9.03, "x_g_gene_pooled": 5.17,
            "target_or_anchor": 9.03, "anchor_priority_used": "canonical",
            "clinvar_anchor_status": "not_estimable_no_matching_clinvar_carriers",
        },
    ])
    out = score_variant_granularity(
        variant_level,
        anchor_targets,
        dyads_cfg,
        policies_cfg,
        clinvar_status_map={"v1": "P/LP"},
    )
    assert len(out) == 1
    assert not bool(out.loc[0, "anchor_row_found"])
    assert out.loc[0, "clinvar_anchor_status"] == "no_anchor_row_for_phenotype_id"
    assert out.loc[0, "clinvar_carrier_union_method"] == "no_anchor_row_for_phenotype_id"


def test_compute_targets_per_policy_returns_nine_keys() -> None:
    targets = compute_targets_per_policy(
        or_hat=9.0, or_lower=2.0, or_upper=20.0,
        target_or_anchor_chained=4.0, target_or_anchor_clinvar=np.nan,
        target_or_anchor_canonical=4.0, target_or_anchor_gene_pooled=3.5,
    )
    assert set(targets.keys()) == {
        "MLE", "MLE_CI_upper", "MLE_CI_lower",
        "MLE_x0.5", "MLE_x2",
        "anchor_chained", "anchor_clinvar_only",
        "anchor_canonical_only", "anchor_gene_pooled",
    }
    assert targets["MLE"] == 9.0
    assert targets["MLE_x0.5"] == 4.5
    assert targets["MLE_x2"] == 18.0
    assert targets["anchor_chained"] == 4.0
    assert np.isnan(targets["anchor_clinvar_only"])


def test_scoring_policy_config_uses_anchor_priority_vocabulary() -> None:
    config_path = REPO_ROOT / "config/stage8/scoring_policies.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    transparency = config["transparency_only"]
    anchor_rows = [
        row for row in transparency
        if row["id"].startswith("P_anchor_") and row["id"] != "P_anchor_chained"
    ]
    assert anchor_rows
    assert {row["target_source"] for row in anchor_rows} == {"anchor_priority_only"}
    assert all("priority" in row for row in anchor_rows)
    assert all("tier" not in row for row in anchor_rows)
