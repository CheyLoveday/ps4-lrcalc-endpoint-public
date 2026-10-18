# ruff: noqa: E402
from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.build_panel32_review_html import (
    DROPPED_GENES,
    build_decision_rows,
    compute_per_dyad_evidence,
    count_flags,
    split_multi,
)

RUN_ROOT = REPO_ROOT / "runs" / "stage8-panel32"
DECISION_REVIEW = RUN_ROOT / "phenotype_audit" / "clinical_dyad_decision_review.csv"
BURDEN_WIDE = RUN_ROOT / "full_panel_stage8" / "scored_burden_wide.csv"
VARIANT_WIDE = RUN_ROOT / "full_panel_stage8" / "scored_variant_wide.csv"
ANCHOR_POLICY = REPO_ROOT / "config" / "stage8" / "anchor_policy.yaml"


def _have_inputs() -> bool:
    return all(p.exists() for p in (DECISION_REVIEW, BURDEN_WIDE, VARIANT_WIDE, ANCHOR_POLICY))


@pytest.fixture(scope="module")
def per_dyad_evidence() -> pd.DataFrame:
    if not _have_inputs():
        pytest.skip("Stage 8 panel32 inputs not present")
    return compute_per_dyad_evidence(
        decision_review_csv=DECISION_REVIEW,
        burden_wide_csv=BURDEN_WIDE,
        variant_wide_csv=VARIANT_WIDE,
        anchor_policy_yaml=ANCHOR_POLICY,
    )


def test_split_multi_handles_blank_values() -> None:
    assert split_multi("") == []
    assert split_multi(float("nan")) == []
    assert split_multi("sex_stratification_review;broad_or_imperfect_proxy_review") == [
        "sex_stratification_review",
        "broad_or_imperfect_proxy_review",
    ]


def test_decision_rows_surface_panel32_blockers() -> None:
    review = pd.DataFrame(
        [
            {
                "review_priority": "A",
                "review_class": "ready_burden_and_variant",
                "flags": "",
            },
            {
                "review_priority": "B",
                "review_class": "ready_burden_and_variant",
                "flags": "sex_stratification_review;broad_or_imperfect_proxy_review",
            },
            {
                "review_priority": "C",
                "review_class": "burden_anchor_only",
                "flags": "",
            },
            {
                "review_priority": "D",
                "review_class": "variant_only_glr_blocked",
                "flags": "sex_stratification_review",
            },
        ]
    )
    input_contract = {
        "full_panel_stage8_scoring_ready": False,
        "full_panel_stage8_scoring_blockers": [
            "GLA/NF1/JUP/PKD1 gene_level.csv entries are variant-style wide exports",
            "sex-stratified full-panel scoring is not wired",
        ],
    }
    scoring_run = {
        "analysis_status": "locked_full_panel_manuscript_assay",
        "allowed_use": "manuscript_facing_empirical_assay",
        "inputs": {"clinvar_status_tsv": None},
    }
    assay_manifest = {
        "policy_collapse_status": {
            "anchor_chained_eq_canonical_only": True,
            "reason": ["clinvar_carrier_table_unavailable_or_not_estimable"],
        }
    }

    rows = build_decision_rows(review, input_contract, scoring_run, assay_manifest)
    decisions = {row["decision"]: row for row in rows}

    assert count_flags(review)["sex_stratification_review"] == 2
    assert "Phenotype and dyad lock" in decisions
    assert "Full-panel ClinVar overlay" in decisions
    assert "D-class source gaps" in decisions
    assert "locked_full_panel_manuscript_assay" in decisions["Promote candidate configs"]["evidence"]


def test_per_dyad_lock_partition(per_dyad_evidence: pd.DataFrame) -> None:
    assert len(per_dyad_evidence) == 58
    assert int((per_dyad_evidence["lock_status"] == "DROPPED").sum()) == 9
    assert int((per_dyad_evidence["lock_status"] == "LOCKED").sum()) == 49


def test_per_dyad_no_dropped_gene_locked(per_dyad_evidence: pd.DataFrame) -> None:
    locked = per_dyad_evidence[per_dyad_evidence["lock_status"] == "LOCKED"]
    bad = locked[locked["gene"].isin(DROPPED_GENES)]
    assert bad.empty, f"locked rows must not include dropped genes: {bad['gene'].tolist()}"
    dropped = per_dyad_evidence[per_dyad_evidence["lock_status"] == "DROPPED"]
    assert set(dropped["gene"].astype(str)) <= set(DROPPED_GENES)


def test_per_dyad_variant_headline_nonneg_int(per_dyad_evidence: pd.DataFrame) -> None:
    col = per_dyad_evidence["clipped_disagree_count_variant"]
    assert (col >= 0).all()
    assert pd.api.types.is_integer_dtype(col)
    rows = per_dyad_evidence["n_phenotype_rows_variant"]
    assert (rows >= 0).all()
    assert pd.api.types.is_integer_dtype(rows)


def test_per_dyad_canonical_mask_present_for_locked(per_dyad_evidence: pd.DataFrame) -> None:
    locked = per_dyad_evidence[per_dyad_evidence["lock_status"] == "LOCKED"]
    # Every locked dyad in the panel has a canonical mask in anchor_policy.yaml.
    assert (locked["canonical_mask_used"].astype(str).str.len() > 0).all()
