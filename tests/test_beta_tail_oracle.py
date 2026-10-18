from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import pytest
from scipy.special import betainc, betaincc

from scripts.validators.beta_tail_oracle import audit_stage8, beta_tail_logs


def test_beta_tail_logs_match_scipy_when_tails_are_finite() -> None:
    alpha = 6
    beta = 4
    p_assoc = 0.4
    p_non = 0.2

    logs = beta_tail_logs(alpha, beta, p_assoc, p_non)

    assert logs["log_numerator_tail"] == pytest.approx(math.log(betaincc(alpha, beta, p_assoc)))
    assert logs["log_denominator_tail"] == pytest.approx(math.log(betainc(alpha, beta, p_non)))


def test_beta_tail_logs_recover_one_tail_underflow() -> None:
    # Real Stage 8-like row where scipy.betaincc underflows to 0.0 but the
    # integer-binomial identity still gives a finite log-tail.
    alpha = 5573
    beta = 48062
    p_assoc = 0.7797190286810883
    p_non = 19882 / (19882 + 152698)

    assert betaincc(alpha, beta, p_assoc) == 0.0

    logs = beta_tail_logs(alpha, beta, p_assoc, p_non)

    assert math.isfinite(logs["log_numerator_tail"])
    assert logs["log_numerator_tail"] < math.log(1e-300)
    assert logs["log_denominator_tail"] == pytest.approx(math.log(betainc(alpha, beta, p_non)))


def test_stage8_beta_tail_audit_reports_single_tail_underflow_without_hard_fail(
    tmp_path: Path,
) -> None:
    stage8_root = tmp_path / "stage8"
    run_root = stage8_root / "locked_dyad_stage8"
    run_root.mkdir(parents=True)

    row = {
        "gene": "LDLR",
        "dyad": "LDLR_coronary_artery_disease",
        "variant_id": "underflow-row",
        "variant_class": "syn",
        "scored_variant_class": "syn",
        "phenotype_id": "phe-1",
        "phenotype_name": "41202#I25#Chronic ischaemic heart disease",
        "ancestry": "European",
        "a": 5572,
        "b": 48061,
        "c": 19882,
        "d": 152698,
        "N1": 25454,
        "N2": 200759,
        "target_or_MLE_x2": 1.780826,
        "EP_p_MLE_x2": -967.268533,
        "EP_f_MLE_x2": -967.268533,
        "EP_p_clipped_MLE_x2": -8.0,
        "EP_f_clipped_MLE_x2": -8.0,
        "delta_EP_clipped_MLE_x2": 0.0,
        "log10_LR_p_MLE_x2": -307.652656,
        "log10_LR_f_MLE_x2": -307.652656,
        "log10_LR_fold_MLE_x2": 0.0,
        "abs_log10_LR_fold_MLE_x2": 0.0,
        "mask_clipped_disagree_MLE_x2": False,
        "tier_p_MLE_x2": -4,
        "tier_f_MLE_x2": -4,
        "mask_tier_flip_MLE_x2": False,
        "saturated_p_MLE_x2": False,
        "saturated_f_MLE_x2": False,
        "filter_observed": True,
        "filter_target_gt1_MLE_x2": True,
    }
    pd.DataFrame([row]).to_csv(run_root / "scored_variant_wide.csv", index=False)

    report = audit_stage8(
        stage8_root=stage8_root,
        runs=("locked_dyad_stage8",),
        top_extreme_per_policy=0,
        extreme_fold_threshold=50.0,
        ep_clip_cap=8.0,
        disagreement_threshold=1.0,
        log10_fold_tolerance=1e-6,
    )

    assert report["status"] == "PASS"
    assert report["hard_fail_count"] == 0
    assert report["summary"]["single_tail_underflow_records"] == 1
    assert report["summary"]["censored_or_mismatched_fold_records"] == 1
    assert report["summary"]["censored_or_mismatched_stored_disagreement_records"] == 0
    assert report["summary"]["tier_or_tier_change_mismatch_records"] == 0
    assert report["primary_outcome"] == "tavtigian_tier_change"
    assert report["records"][0]["underflow"]["plugin_single_tail"] is True
