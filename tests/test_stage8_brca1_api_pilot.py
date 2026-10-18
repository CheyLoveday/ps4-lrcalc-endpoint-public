# ruff: noqa: E402
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8 import brca1_api_pilot as pilot


def _variant_row(
    *,
    variant_name: str,
    consequence: str,
    phenotype: str,
    cases: int = 100,
    controls: int = 1000,
    case_carriers: int = 1,
    control_carriers: int = 1,
) -> dict[str, object]:
    return {
        "gene": "BRCA1",
        "ancestry": "European",
        "variant_id": f"vid-{variant_name}",
        "variant_name": variant_name,
        "consequence_type": consequence,
        "phenotype_name": phenotype,
        "pvalue": "0.01",
        "no_cases": cases,
        "no_controls": controls,
        "no_ab_cases": case_carriers,
        "no_bb_cases": 0,
        "no_ab_controls": control_carriers,
        "no_bb_controls": 0,
    }


def test_clinvar_bucket_normalization() -> None:
    assert pilot.normalize_clinvar_bucket("Pathogenic") == "P/LP"
    assert pilot.normalize_clinvar_bucket("Likely pathogenic, low penetrance") == "P/LP"
    assert pilot.normalize_clinvar_bucket("Benign/Likely benign") == "B/LB"
    assert pilot.normalize_clinvar_bucket("Uncertain significance") == "VUS"
    assert pilot.normalize_clinvar_bucket("Conflicting classifications of pathogenicity") == "conflicting"
    assert pilot.normalize_clinvar_bucket("risk factor") == "other"


def test_brca1_pipeline_keeps_all_clinvar_buckets_and_scores_by_class() -> None:
    breast = "20001#1002#breast cancer"
    ovarian = "20001#1039#ovarian cancer"
    variant_level = pd.DataFrame(
        [
            _variant_row(
                variant_name="17-100-A-T",
                consequence="missense_variant",
                phenotype=breast,
                case_carriers=5,
                control_carriers=1,
            ),
            _variant_row(
                variant_name="17-101-G-A",
                consequence="synonymous_variant",
                phenotype=breast,
                case_carriers=1,
                control_carriers=10,
            ),
            _variant_row(
                variant_name="17-102-C-G",
                consequence="stop_gained",
                phenotype=breast,
                case_carriers=4,
                control_carriers=0,
            ),
            _variant_row(
                variant_name="17-103-T-C",
                consequence="splice_region_variant",
                phenotype=ovarian,
                case_carriers=2,
                control_carriers=4,
            ),
        ]
    )
    panel = pd.DataFrame(
        [
            {
                "gene": "BRCA1",
                "chrom": "17",
                "pos": 100,
                "ref": "A",
                "alt": "T",
                "clinvar_variation_id": "100",
                "clinvar_accession_version": "VCV000000100.1",
                "clinical_significance": "Pathogenic",
                "clinvar_bucket": "P/LP",
                "review_status": "criteria provided",
                "trait_names": "Hereditary breast ovarian cancer",
                "canonical_spdi": "NC_000017.11:99:A:T",
            },
            {
                "gene": "BRCA1",
                "chrom": "17",
                "pos": 101,
                "ref": "G",
                "alt": "A",
                "clinvar_variation_id": "101",
                "clinvar_accession_version": "VCV000000101.1",
                "clinical_significance": "Benign",
                "clinvar_bucket": "B/LB",
                "review_status": "criteria provided",
                "trait_names": "not specified",
                "canonical_spdi": "NC_000017.11:100:G:A",
            },
            {
                "gene": "BRCA1",
                "chrom": "17",
                "pos": 102,
                "ref": "C",
                "alt": "G",
                "clinvar_variation_id": "102",
                "clinvar_accession_version": "VCV000000102.1",
                "clinical_significance": "Likely pathogenic",
                "clinvar_bucket": "P/LP",
                "review_status": "reviewed by expert panel",
                "trait_names": "Hereditary breast ovarian cancer",
                "canonical_spdi": "NC_000017.11:101:C:G",
            },
        ]
    )
    row_universe = pd.DataFrame(
        [
            {
                "gene": "BRCA1",
                "ancestry": "European",
                "az_mask": "ptv",
                "dyad_phenotype": breast,
                "phenotype_id": "20001#1002",
                "OR_hat": 4.0,
                "CI_lo": 2.0,
                "CI_hi": 8.0,
                "p": 0.001,
                "a": 10,
                "b": 2,
                "N1": 100,
                "N2": 1000,
            },
            {
                "gene": "BRCA1",
                "ancestry": "European",
                "az_mask": "raredmg",
                "dyad_phenotype": breast,
                "phenotype_id": "20001#1002",
                "OR_hat": 3.0,
                "CI_lo": 1.4,
                "CI_hi": 7.0,
                "p": 0.004,
                "a": 8,
                "b": 5,
                "N1": 100,
                "N2": 1000,
            },
            {
                "gene": "BRCA1",
                "ancestry": "European",
                "az_mask": "UR",
                "dyad_phenotype": ovarian,
                "phenotype_id": "20001#1039",
                "OR_hat": 2.0,
                "CI_lo": 1.1,
                "CI_hi": 5.0,
                "p": 0.02,
                "a": 3,
                "b": 5,
                "N1": 100,
                "N2": 1000,
            },
        ]
    )
    lock = {"admissible_phenotype_labels": [breast, ovarian]}

    membership = pilot.build_variant_membership(variant_level, panel)
    anchors = pilot.choose_class_anchors(row_universe, lock)
    calibration = pilot.build_calibration(
        anchors=anchors,
        membership=membership,
        variant_level=variant_level,
        min_plp_variants=1,
    )
    scored = pilot.score_variants(
        membership=membership,
        calibration=calibration,
        variant_level=variant_level,
    )

    assert set(membership["clinvar_bucket"]) == {"P/LP", "B/LB", "no_entry"}
    assert membership["variant_name"].nunique() == 4
    assert set(membership["az_variant_class"]) == {"raredmg", "syn", "ptv", "UR"}

    by_class = calibration.set_index("az_variant_class")
    assert by_class.loc["raredmg", "target_or_policy"] == "ClinVar_PLP_variant_row_sum_AZ_approx"
    assert by_class.loc["ptv", "target_or_policy"] == "ClinVar_PLP_variant_row_sum_AZ_approx"
    assert by_class.loc["syn", "target_or_policy"] == "null_control_x1"
    assert by_class.loc["syn", "x_g"] == 1.0

    assert scored["variant_name"].nunique() == 4
    assert set(scored["target_or_multiplier"]) == {0.5, 1.0, 2.0}
    assert scored.groupby("variant_name")["target_or_multiplier"].nunique().eq(3).all()
    assert scored["comparison_scoreable"].any()
    assert not np.isclose(by_class.loc["raredmg", "x_g"], by_class.loc["ptv", "x_g"])
