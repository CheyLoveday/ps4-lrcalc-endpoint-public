# ruff: noqa: E402
from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.build_clinvar_anchor_carriers import build_clinvar_plp_carriers
from scripts.heavy.stage8.score_stage8 import load_clinvar_status_map


def test_build_clinvar_plp_carriers_aggregates_unique_variant_rows(tmp_path: Path) -> None:
    variant_level = pd.DataFrame(
        [
            {
                "gene": "BRCA1",
                "ancestry": "European",
                "phenotype_id": "p1",
                "phenotype_name": "Union#C50#Breast cancer",
                "variant_id": "v1",
                "variant_name": "17-100-A-G",
                "no_ab_cases": 2,
                "no_bb_cases": 0,
                "no_ab_controls": 1,
                "no_bb_controls": 0,
                "no_cases": 1000,
                "no_controls": 10000,
                "pvalue": 0.01,
            },
            # Duplicate variant row for same phenotype; should be deduped.
            {
                "gene": "BRCA1",
                "ancestry": "European",
                "phenotype_id": "p1",
                "phenotype_name": "Union#C50#Breast cancer",
                "variant_id": "v1",
                "variant_name": "17-100-A-G",
                "no_ab_cases": 2,
                "no_bb_cases": 0,
                "no_ab_controls": 1,
                "no_bb_controls": 0,
                "no_cases": 1000,
                "no_controls": 10000,
                "pvalue": 0.20,
            },
            {
                "gene": "BRCA1",
                "ancestry": "European",
                "phenotype_id": "p1",
                "phenotype_name": "Union#C50#Breast cancer",
                "variant_id": "v2",
                "variant_name": "17-200-C-T",
                "no_ab_cases": 1,
                "no_bb_cases": 1,
                "no_ab_controls": 0,
                "no_bb_controls": 1,
                "no_cases": 1000,
                "no_controls": 10000,
                "pvalue": 0.02,
            },
            # Non-P/LP should be ignored.
            {
                "gene": "BRCA1",
                "ancestry": "European",
                "phenotype_id": "p1",
                "phenotype_name": "Union#C50#Breast cancer",
                "variant_id": "v3",
                "variant_name": "17-300-G-A",
                "no_ab_cases": 10,
                "no_bb_cases": 0,
                "no_ab_controls": 10,
                "no_bb_controls": 0,
                "no_cases": 1000,
                "no_controls": 10000,
                "pvalue": 0.03,
            },
        ]
    )
    dyads_cfg = yaml.safe_load(
        """
BRCA1:
  HBOC_breast:
    icd_patterns: [C50]
    self_report_codes: []
"""
    )
    clinvar_path = tmp_path / "clinvar_status.csv"
    pd.DataFrame(
        [
            {"variant_id": "v1", "clinvar_status": "P/LP"},
            {"variant_id": "v2", "clinvar_status": "Pathogenic"},
            {"variant_id": "v3", "clinvar_status": "B/LB"},
        ]
    ).to_csv(clinvar_path, index=False)
    status_map = load_clinvar_status_map(clinvar_path)

    out = build_clinvar_plp_carriers(variant_level, dyads_cfg, status_map)

    assert len(out) == 1
    row = out.iloc[0]
    assert row["dyad"] == "BRCA1_HBOC_breast"
    assert row["a"] == 4  # v1:2 + v2:2
    assert row["b"] == 2  # v1:1 + v2:1
    assert row["N1"] == 1000
    assert row["N2"] == 10000
    assert row["n_variants_plp"] == 2
    assert row["carrier_union_method"] == "variant_row_sum_approx"


def test_build_clinvar_plp_carriers_returns_empty_when_no_plp() -> None:
    variant_level = pd.DataFrame(
        [
            {
                "gene": "MYH7",
                "ancestry": "European",
                "phenotype_id": "p2",
                "phenotype_name": "Union#I42#Cardiomyopathy",
                "variant_id": "m1",
                "variant_name": "14-1-A-C",
                "no_ab_cases": 1,
                "no_bb_cases": 0,
                "no_ab_controls": 1,
                "no_bb_controls": 0,
                "no_cases": 1000,
                "no_controls": 10000,
            }
        ]
    )
    dyads_cfg = yaml.safe_load(
        """
MYH7:
  cardiomyopathy:
    icd_patterns: [I42]
    self_report_codes: []
"""
    )
    status_map = {"m1": "B/LB"}
    out = build_clinvar_plp_carriers(variant_level, dyads_cfg, status_map)
    assert out.empty


def test_build_clinvar_plp_carriers_is_deterministic_without_pvalue_columns() -> None:
    base_rows = [
        {
            "gene": "BRCA1",
            "ancestry": "European",
            "phenotype_id": "p1",
            "phenotype_name": "Union#C50#Breast cancer",
            "variant_id": "v1",
            "variant_name": "17-100-A-G",
            "no_ab_cases": 3,
            "no_bb_cases": 0,
            "no_ab_controls": 2,
            "no_bb_controls": 0,
            "no_cases": 1000,
            "no_controls": 10000,
        },
        {
            "gene": "BRCA1",
            "ancestry": "European",
            "phenotype_id": "p1",
            "phenotype_name": "Union#C50#Breast cancer",
            "variant_id": "v1",
            "variant_name": "17-100-A-G",
            "no_ab_cases": 5,
            "no_bb_cases": 0,
            "no_ab_controls": 4,
            "no_bb_controls": 0,
            "no_cases": 1000,
            "no_controls": 10000,
        },
    ]
    dyads_cfg = yaml.safe_load(
        """
BRCA1:
  HBOC_breast:
    icd_patterns: [C50]
    self_report_codes: []
"""
    )
    status_map = {"v1": "P/LP"}
    forward = build_clinvar_plp_carriers(pd.DataFrame(base_rows), dyads_cfg, status_map)
    reverse = build_clinvar_plp_carriers(pd.DataFrame(list(reversed(base_rows))), dyads_cfg, status_map)

    assert len(forward) == 1
    assert len(reverse) == 1
    assert forward[["a", "b", "N1", "N2"]].iloc[0].to_dict() == reverse[["a", "b", "N1", "N2"]].iloc[0].to_dict()
