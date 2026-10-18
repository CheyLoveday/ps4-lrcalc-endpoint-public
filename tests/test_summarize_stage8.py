"""Unit tests for scripts/heavy/stage8/summarize_stage8.py.

Covers:

- Aggregation helper computes admissible/disagree counts and CP CI.
- S0 headline produces expected per-dyad totals on synthetic wide table.
- S6 placebo correctly partitions pathogenic-region vs synonymous rows.
- All 10 summary JSON keys emit (s0..s7 + transparency + stage6_replay).
"""
# ruff: noqa: E402
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.score_stage8 import policy_columns_for_row, score_cell
from scripts.heavy.stage8.summarize_stage8 import (
    HEADLINE_FILTERS,
    POLICY_IDS,
    aggregate_disagreement,
    cp_proportion_ci,
    s0_headline,
    s1_predicate,
    s2_policy,
    s6_anchor_placebo,
    s7_cross_phenotype,
    stage6_replay,
)


def test_cp_proportion_ci_zero_n_returns_nan() -> None:
    lo, up = cp_proportion_ci(0, 0)
    assert np.isnan(lo)
    assert np.isnan(up)


def test_cp_proportion_ci_brackets_phat() -> None:
    lo, up = cp_proportion_ci(4, 30)
    assert lo <= 4 / 30 <= up


def test_aggregate_disagreement_counts_correctly() -> None:
    df = pd.DataFrame({
        "mask_clipped_disagree_MLE": [True, False, True, False, False],
        "abs_log10_LR_fold_MLE": [2.0, np.nan, 3.0, np.nan, np.nan],
    })
    out = aggregate_disagreement(df, "mask_clipped_disagree_MLE")
    assert out["n_admissible"] == 5
    assert out["n_disagree"] == 2
    assert out["fraction_disagree"] == pytest.approx(0.4)
    assert "fraction_CI_lower" in out
    assert out["median_abs_log10_LR_fold"] == pytest.approx(2.5)


def test_aggregate_disagreement_empty_returns_zero_counts() -> None:
    df = pd.DataFrame({"mask_clipped_disagree_MLE": []})
    out = aggregate_disagreement(df, "mask_clipped_disagree_MLE")
    assert out["n_admissible"] == 0
    assert out["n_disagree"] == 0
    assert np.isnan(out["fraction_disagree"])


# ---------------------------------------------------------------------------
# S0 headline on synthetic frame
# ---------------------------------------------------------------------------


def _make_wide_table() -> pd.DataFrame:
    """Synthetic wide table covering all S0 admissibility branches."""
    rows = [
        # Admissible BRCA1 PTV, no disagreement
        {
            "gene": "BRCA1", "dyad": "BRCA1_HBOC_breast", "variant_class": "ptv",
            "scored_variant_class": "ptv", "ancestry": "European",
            "variant_id": "v1", "burden_cell_id": "BRCA1|BRCA1_HBOC_breast|European|ptv",
            "filter_dyad_permissive": True, "filter_observed": True,
            "mask_meaningful_lr": True, "filter_target_gt1_MLE": True,
            "mask_clipped_disagree_MLE": False, "mask_raw_disagree_MLE": False,
            "mask_tier_flip_MLE": False, "abs_log10_LR_fold_MLE": 0.001,
            "sign_clipped_MLE": 0,
            "filter_target_gt1_anchor_chained": True,
            "mask_clipped_disagree_anchor_chained": False,
            "mask_tier_flip_anchor_chained": False,
            "abs_log10_LR_fold_anchor_chained": 0.001,
            "anchor_priority_used": "canonical",
            "filter_clinvar_classified": False, "filter_clinvar_plp": False,
            "filter_clinvar_lb_b": False,
            "a_plus_b": 20, "log10_LR_CI_width_OR_hat": 0.5,
            "filter_finite": True,
            "bin_carrier": "[16,50]", "bin_case_carrier_fraction": "[0.0,0.01)",
            "filter_ascertainment_Union": True,
            "filter_ascertainment_hospital": False,
            "filter_ascertainment_registry": False,
            "filter_ascertainment_selfreport": False,
        },
        # Admissible MYH7 syn with disagreement
        {
            "gene": "MYH7", "dyad": "MYH7_cardiomyopathy", "variant_class": "syn",
            "scored_variant_class": "syn", "ancestry": "European",
            "variant_id": "v2", "burden_cell_id": "MYH7|MYH7_cardiomyopathy|European|syn",
            "filter_dyad_permissive": True, "filter_observed": True,
            "mask_meaningful_lr": True, "filter_target_gt1_MLE": True,
            "mask_clipped_disagree_MLE": True, "mask_raw_disagree_MLE": True,
            "mask_tier_flip_MLE": True, "abs_log10_LR_fold_MLE": 1.5,
            "sign_clipped_MLE": 1,
            "filter_target_gt1_anchor_chained": True,
            "mask_clipped_disagree_anchor_chained": False,
            "mask_tier_flip_anchor_chained": False,
            "abs_log10_LR_fold_anchor_chained": 0.05,
            "anchor_priority_used": "gene_pooled",
            "filter_clinvar_classified": False, "filter_clinvar_plp": False,
            "filter_clinvar_lb_b": False,
            "a_plus_b": 50000, "log10_LR_CI_width_OR_hat": 0.05,
            "filter_finite": True,
            "bin_carrier": "[201,inf]", "bin_case_carrier_fraction": "[0.2,1.001)",
            "filter_ascertainment_Union": False,
            "filter_ascertainment_hospital": True,
            "filter_ascertainment_registry": False,
            "filter_ascertainment_selfreport": False,
        },
        # Non-admissible (target_or_MLE <= 1)
        {
            "gene": "BRCA1", "dyad": "BRCA1_HBOC_breast", "variant_class": "raredmg",
            "scored_variant_class": "raredmg", "ancestry": "European",
            "variant_id": "v3", "burden_cell_id": "BRCA1|BRCA1_HBOC_breast|European|raredmg",
            "filter_dyad_permissive": True, "filter_observed": True,
            "mask_meaningful_lr": True, "filter_target_gt1_MLE": False,
            "mask_clipped_disagree_MLE": False, "mask_raw_disagree_MLE": False,
            "mask_tier_flip_MLE": False, "abs_log10_LR_fold_MLE": np.nan,
            "sign_clipped_MLE": 0,
            "filter_target_gt1_anchor_chained": True,
            "mask_clipped_disagree_anchor_chained": False,
            "mask_tier_flip_anchor_chained": False,
            "abs_log10_LR_fold_anchor_chained": 0.0,
            "anchor_priority_used": "canonical",
            "filter_clinvar_classified": False, "filter_clinvar_plp": False,
            "filter_clinvar_lb_b": False,
            "a_plus_b": 5, "log10_LR_CI_width_OR_hat": 0.8,
            "filter_finite": True,
            "bin_carrier": "[3,5]", "bin_case_carrier_fraction": "[0.0,0.01)",
            "filter_ascertainment_Union": True,
            "filter_ascertainment_hospital": False,
            "filter_ascertainment_registry": False,
            "filter_ascertainment_selfreport": False,
        },
    ]
    return pd.DataFrame(rows)


def _make_replay_ready_wide_table() -> pd.DataFrame:
    """Minimal complete Stage 8 wide table for summary CLI replay tests."""
    row = {
        "gene": "MYH7",
        "dyad": "MYH7_cardiomyopathy",
        "variant_class": "syn",
        "scored_variant_class": "syn",
        "ancestry": "European",
        "variant_id": "v-replay",
        "burden_cell_id": "MYH7|MYH7_cardiomyopathy|European|syn",
        "a": 5,
        "b": 2,
        "N1": 1000,
        "N2": 9000,
        "c": 995,
        "d": 8998,
        "a_plus_b": 7,
        "filter_dyad_permissive": True,
        "filter_observed": True,
        "filter_finite": True,
        "filter_carrier_floor": True,
        "filter_lr_stable": True,
        "mask_meaningful_lr": True,
        "filter_clinvar_classified": False,
        "filter_clinvar_plp": False,
        "filter_clinvar_lb_b": False,
        "filter_synonymous_placebo": True,
        "filter_ascertainment_Union": True,
        "filter_ascertainment_hospital": False,
        "filter_ascertainment_registry": False,
        "filter_ascertainment_selfreport": False,
        "bin_carrier": "[6,15]",
        "bin_case_carrier_fraction": "[0.0,0.01)",
        "log10_LR_CI_width_OR_hat": 0.5,
        "sign_clipped_MLE": 0,
        "anchor_priority_used": "canonical",
    }
    for policy_id in POLICY_IDS:
        target_or = 4.0
        score = score_cell(
            row["a"], row["b"], row["N1"], row["N2"], target_or=target_or
        )
        for key, value in policy_columns_for_row(
            row["a_plus_b"],
            target_or,
            score,
            cap=8.0,
            threshold=1.0,
        ).items():
            row[f"{key}_{policy_id}"] = value
    row["case_carrier_fraction"] = row["a"] / row["N1"]
    row["control_carrier_fraction"] = row["b"] / row["N2"]
    return pd.DataFrame([row])


def test_s0_headline_partitions_by_dyad_and_class() -> None:
    wide = _make_wide_table()
    out = s0_headline(wide, wide)
    assert "by_granularity" in out
    assert "variant_level" in out["by_granularity"]
    assert "class_burden" in out["by_granularity"]
    # __total__ should report 2 admissible (PTV + syn passed all gates)
    total = out["by_granularity"]["variant_level"]["__total__"]
    assert total["n_admissible"] == 2
    assert total["n_disagree"] == 1
    assert total["fraction_disagree"] == 0.5


def test_s0_headline_filter_set_matches_locked() -> None:
    out = s0_headline(_make_wide_table(), _make_wide_table())
    assert set(out["headline_filters"]) == set(HEADLINE_FILTERS)
    assert out["policy"] == "P_MLE"
    assert out["predicate"] == "mask_tier_flip_MLE"
    assert out["outcome_id"] == "tavtigian_tier_change"
    assert out["counting_unit"] == "unique_clinical_comparison"


def test_s0_headline_dedupes_to_primary_comparison_after_gates() -> None:
    wide = pd.DataFrame(
        [
            {
                "gene": "MYH7",
                "dyad": "MYH7_cardiomyopathy",
                "variant_class": "raredmg",
                "scored_variant_class": "raredmg",
                "ancestry": "European",
                "variant_id": "v1",
                "phenotype_id": "p-union",
                "comparison_key": "MYH7|MYH7_cardiomyopathy|European|raredmg|v1|I42",
                "primary_prefix_rank": 0,
                "filter_dyad_permissive": True,
                "filter_observed": True,
                "mask_meaningful_lr": True,
                "filter_target_gt1_MLE": True,
                "mask_clipped_disagree_MLE": False,
                "abs_log10_LR_fold_MLE": 0.0,
            },
            {
                "gene": "MYH7",
                "dyad": "MYH7_cardiomyopathy",
                "variant_class": "raredmg",
                "scored_variant_class": "raredmg",
                "ancestry": "European",
                "variant_id": "v1",
                "phenotype_id": "p-hospital",
                "comparison_key": "MYH7|MYH7_cardiomyopathy|European|raredmg|v1|I42",
                "primary_prefix_rank": 1,
                "filter_dyad_permissive": True,
                "filter_observed": True,
                "mask_meaningful_lr": True,
                "filter_target_gt1_MLE": True,
                "mask_clipped_disagree_MLE": True,
                "abs_log10_LR_fold_MLE": 2.0,
            },
        ]
    )

    out = s0_headline(wide, wide)
    total = out["by_granularity"]["variant_level"]["__total__"]
    assert total["n_admissible"] == 1
    assert total["n_disagree"] == 0
    assert total["row_count_before_primary_dedup"] == 2


def test_s1_predicate_reports_three_predicates_side_by_side() -> None:
    out = s1_predicate(_make_wide_table(), _make_wide_table())
    total = out["by_granularity"]["variant_level"]["__total__"]
    assert "raw_disagree" in total
    assert "clipped_disagree" in total
    assert "tier_flip" in total
    # Synthetic: 1/2 raw, 1/2 clipped, 1/2 tier_flip
    assert total["raw_disagree"]["n_disagree"] == 1
    assert total["clipped_disagree"]["n_disagree"] == 1
    assert total["tier_flip"]["n_disagree"] == 1


def test_s2_policy_uses_tier_changes_and_emits_common_support() -> None:
    wide = _make_replay_ready_wide_table()
    out = s2_policy(wide, wide)

    mle = out["by_granularity"]["variant_level"]["MLE"]
    common = out["common_support"]["variant_level"]
    assert out["outcome_id"] == "tavtigian_tier_change"
    assert mle["predicate"] == "mask_tier_flip_MLE"
    assert common["n_admissible"] == 1
    assert common["by_policy"]["MLE"]["predicate"] == "mask_tier_flip_MLE"


def test_s6_placebo_partitions_pathogenic_vs_synonymous() -> None:
    out = s6_anchor_placebo(_make_wide_table(), _make_wide_table())
    chained = out["by_granularity"]["variant_level"]["anchor_chained"]
    # PTV is in pathogenic-region; syn is synonymous
    assert chained["pathogenic_region_classes"]["n_admissible"] >= 1
    assert chained["synonymous"]["n_admissible"] >= 1
    # Synthetic anchor disagreement is False everywhere -> 0 disagree
    assert chained["pathogenic_region_classes"]["n_disagree"] == 0
    assert chained["synonymous"]["n_disagree"] == 0


def test_s7_burden_aggregates_across_phenotypes_by_burden_cell_id() -> None:
    burden = pd.DataFrame([
        {
            "burden_cell_id": "MYH7|MYH7_cardiomyopathy|European|syn",
            "gene": "MYH7",
            "dyad": "MYH7_cardiomyopathy",
            "scored_variant_class": "syn",
            "ancestry": "European",
            "filter_dyad_permissive": True,
            "filter_observed": True,
            "mask_meaningful_lr": True,
            "filter_target_gt1_MLE": True,
            "mask_clipped_disagree_MLE": True,
            "mask_tier_flip_MLE": True,
            "sign_clipped_MLE": 1,
            "abs_log10_LR_fold_MLE": 2.0,
        },
        {
            "burden_cell_id": "MYH7|MYH7_cardiomyopathy|European|syn",
            "gene": "MYH7",
            "dyad": "MYH7_cardiomyopathy",
            "scored_variant_class": "syn",
            "ancestry": "European",
            "filter_dyad_permissive": True,
            "filter_observed": True,
            "mask_meaningful_lr": True,
            "filter_target_gt1_MLE": True,
            "mask_clipped_disagree_MLE": False,
            "mask_tier_flip_MLE": False,
            "sign_clipped_MLE": 1,
            "abs_log10_LR_fold_MLE": 0.5,
        },
    ])
    variant = _make_wide_table()
    out = s7_cross_phenotype(variant, burden)
    rows = out["by_granularity"]["class_burden"]["rows"]
    assert len(rows) == 1
    assert rows[0]["n_phenotypes_tested"] == 2
    assert rows[0]["n_clipped_disagree"] == 1
    assert rows[0]["fraction_clipped_disagree_across_phenotypes"] == 0.5


def test_stage6_replay_recomputes_stored_kernel_columns() -> None:
    wide = _make_replay_ready_wide_table()
    out = stage6_replay(wide, wide)
    assert out["status"] == "PASS"
    assert out["hard_fail_count"] == 0
    assert out["by_granularity"]["variant_level"]["replayed_policy_cells"] == len(POLICY_IDS)
    assert out["by_granularity"]["variant_level"]["mismatch_total"] == 0


def test_summarize_emits_all_ten_outputs(tmp_path: Path) -> None:
    """End-to-end: wide tables in, 10 JSONs out."""
    wide = _make_replay_ready_wide_table()
    variant_path = tmp_path / "scored_variant_wide.csv"
    burden_path = tmp_path / "scored_burden_wide.csv"
    out_dir = tmp_path / "summary"
    wide.to_csv(variant_path, index=False)
    wide.to_csv(burden_path, index=False)

    # Invoke main via subprocess to mimic CLI use.
    import subprocess
    result = subprocess.run(
        ["uv", "run", "python", "scripts/heavy/stage8/summarize_stage8.py",
         "--variant-wide", str(variant_path),
         "--burden-wide", str(burden_path),
         "--output-dir", str(out_dir)],
        capture_output=True, text=True, cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0, result.stderr

    expected_files = [
        "s0_headline.json", "s1_predicate.json", "s2_policy.json",
        "s3_row_gates.json", "s4_denominator.json", "s5_strata.json",
        "s6_anchor_placebo.json", "s7_cross_phenotype.json",
        "stage6_replay.json", "transparency_table.json",
    ]
    for fname in expected_files:
        f = out_dir / fname
        assert f.exists(), f"missing {fname}"
        # Confirm parseable JSON
        json.loads(f.read_text())
    replay = json.loads((out_dir / "stage6_replay.json").read_text())
    assert replay["status"] == "PASS"
