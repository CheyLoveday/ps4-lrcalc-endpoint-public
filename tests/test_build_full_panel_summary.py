# ruff: noqa: E402
from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.build_full_panel_summary import domain_for, domain_rollup, summarize_frame


def base_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "gene": "LDLR",
        "dyad": "hyperlipidaemia",
        "az_mask": "ptv",
        "scored_variant_class": "ptv",
        "variant_class": "ptv",
        "filter_dyad_permissive": True,
        "filter_observed": True,
        "mask_meaningful_lr": True,
        "filter_target_gt1_MLE": True,
        "comparison_key": "LDLR|hyperlipidaemia|European|E780|ptv",
        "primary_prefix_rank": 0,
        "phenotype_id": "p1",
        "burden_cell_id": "b1",
        "mask_clipped_disagree_MLE": True,
        "mask_raw_disagree_MLE": True,
        "mask_tier_flip_MLE": False,
        "abs_log10_LR_fold_MLE": 1.25,
    }
    row.update(overrides)
    return row


def test_domain_for_tracks_clinical_domain() -> None:
    assert domain_for("BRCA1", "HBOC_breast") == "cancer_predisposition"
    assert domain_for("BRCA1", "BRCA1_HBOC_breast") == "cancer_predisposition"
    assert domain_for("MYH7", "HCM") == "cardiomyopathy_arrhythmia"
    assert domain_for("MYH7", "MYH7_HCM") == "cardiomyopathy_arrhythmia"
    assert domain_for("FBN1", "marfan") == "aortopathy_connective_tissue"
    assert domain_for("FBN1", "FBN1_thoracic_aortic_aneurysm") == "aortopathy_connective_tissue"
    assert domain_for("PTEN", "thyroid") == "multi_system_tumour_syndrome"
    assert domain_for("LDLR", "hyperlipidaemia") == "renal_metabolic_lipid"


def test_summarize_frame_dedupes_to_unique_clinical_comparison() -> None:
    df = pd.DataFrame(
        [
            base_row(phenotype_id="p1", primary_prefix_rank=0, mask_clipped_disagree_MLE=True),
            base_row(phenotype_id="p2", primary_prefix_rank=2, mask_clipped_disagree_MLE=False),
            base_row(
                comparison_key="LDLR|hyperlipidaemia|European|E78|ptv",
                phenotype_id="p3",
                primary_prefix_rank=0,
                mask_clipped_disagree_MLE=False,
                mask_tier_flip_MLE=True,
                abs_log10_LR_fold_MLE=0.5,
            ),
        ]
    )

    out = summarize_frame(df, granularity="burden")

    assert len(out) == 1
    row = out.iloc[0]
    assert row["variant_class_or_mask"] == "ptv"
    assert row["n_unique_comparisons"] == 2
    assert row["n_clipped_disagree"] == 1
    assert row["n_raw_disagree"] == 2
    assert row["n_tier_flip"] == 1


def test_domain_rollup_sums_counts() -> None:
    summary = pd.DataFrame(
        [
            {
                "domain": "renal_metabolic_lipid",
                "gene": "LDLR",
                "dyad": "hyperlipidaemia",
                "granularity": "burden",
                "variant_class_or_mask": "ptv",
                "n_unique_comparisons": 2,
                "n_clipped_disagree": 1,
                "fraction_clipped_disagree": 0.5,
                "n_raw_disagree": 2,
                "n_tier_flip": 1,
                "median_abs_log10_LR_fold": 0.8,
                "p95_abs_log10_LR_fold": 1.0,
                "max_abs_log10_LR_fold": 1.2,
            },
            {
                "domain": "renal_metabolic_lipid",
                "gene": "HNF1A",
                "dyad": "MODY_T2DM",
                "granularity": "burden",
                "variant_class_or_mask": "ptv",
                "n_unique_comparisons": 3,
                "n_clipped_disagree": 0,
                "fraction_clipped_disagree": 0.0,
                "n_raw_disagree": 1,
                "n_tier_flip": 0,
                "median_abs_log10_LR_fold": 0.2,
                "p95_abs_log10_LR_fold": 0.4,
                "max_abs_log10_LR_fold": 0.6,
            },
        ]
    )

    out = domain_rollup(summary)

    assert len(out) == 1
    row = out.iloc[0]
    assert row["n_genes"] == 2
    assert row["n_dyads"] == 2
    assert row["n_unique_comparisons"] == 5
    assert row["n_clipped_disagree"] == 1
    assert row["fraction_clipped_disagree"] == 0.2
