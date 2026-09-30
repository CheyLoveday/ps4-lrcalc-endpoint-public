# ruff: noqa: E402
from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.run_stage8_pipeline import (
    build_anchor_policy_from_panel_masks,
    build_dyads_from_review,
    configured_steps,
    optional_existing_path,
)


def test_configured_steps_accepts_all_and_subsets() -> None:
    assert configured_steps("all") == {"prepare", "audit", "score", "compare"}
    assert configured_steps("audit,score") == {"audit", "score"}


def test_build_dyads_from_review_filters_priority_and_preserves_exclusions(tmp_path: Path) -> None:
    review_csv = tmp_path / "review.csv"
    pd.DataFrame(
        [
            {
                "review_priority": "A",
                "review_class": "ready_burden_and_variant",
                "gene": "LDLR",
                "dyad": "coronary_artery_disease",
                "icd_patterns": "I20,I24,I25",
                "exclude_icd_patterns": "I252",
                "self_report_codes": "20002#1074,6150#2",
            },
            {
                "review_priority": "D",
                "review_class": "variant_only_glr_blocked",
                "gene": "GLA",
                "dyad": "fabry",
                "icd_patterns": "E752,E75",
                "exclude_icd_patterns": "",
                "self_report_codes": "",
            },
        ]
    ).to_csv(review_csv, index=False)

    dyads = build_dyads_from_review(
        review_csv,
        {
            "priorities": ["A", "B"],
            "review_classes": ["ready_burden_and_variant"],
        },
    )

    assert set(dyads) == {"LDLR"}
    assert dyads["LDLR"]["coronary_artery_disease"] == {
        "icd_patterns": ["I20", "I24", "I25"],
        "self_report_codes": ["20002#1074", "6150#2"],
        "exclude_icd_patterns": ["I252"],
    }


def test_build_dyads_from_review_full_panel_includes_burden_only_c(tmp_path: Path) -> None:
    review_csv = tmp_path / "review.csv"
    pd.DataFrame(
        [
            {
                "review_priority": "A",
                "review_class": "ready_burden_and_variant",
                "gene": "LDLR",
                "dyad": "hyperlipidaemia",
                "icd_patterns": "E780,E78",
                "exclude_icd_patterns": "",
                "self_report_codes": "20002#1473",
            },
            {
                "review_priority": "C",
                "review_class": "burden_anchor_only",
                "gene": "ACTA2",
                "dyad": "thoracic_aortic_aneurysm",
                "icd_patterns": "I711,I712,I71",
                "exclude_icd_patterns": "",
                "self_report_codes": "20002#1492",
            },
            {
                "review_priority": "D",
                "review_class": "variant_only_glr_blocked",
                "gene": "PKD1",
                "dyad": "ADPKD",
                "icd_patterns": "Q612,Q613,Q61",
                "exclude_icd_patterns": "",
                "self_report_codes": "20002#1427",
            },
        ]
    ).to_csv(review_csv, index=False)

    dyads = build_dyads_from_review(
        review_csv,
        {
            "priorities": ["A", "B", "C"],
            "review_classes": ["ready_burden_and_variant", "burden_anchor_only"],
        },
    )

    assert set(dyads) == {"ACTA2", "LDLR"}
    assert dyads["ACTA2"]["thoracic_aortic_aneurysm"] == {
        "icd_patterns": ["I711", "I712", "I71"],
        "self_report_codes": ["20002#1492"],
    }


def test_build_anchor_policy_from_panel_masks_uses_aliases(tmp_path: Path) -> None:
    base_policy = tmp_path / "anchor_policy.yaml"
    base_policy.write_text(
        """
anchor_key: [gene, ancestry, phenotype_id, dyad]
K_clinvar_anchor: 10
K_canonical_anchor: 10
K_gene_pooled_anchor: 10
fallback_rule: data_unavailable_only
fallback_order: [clinvar, canonical, gene_pooled]
canonical_anchor_classes: {}
anchor_pool_classes: {}
exclude_from_anchor_pool:
  variant_class: [syn]
  clinvar_status: [B, LB]
""",
        encoding="utf-8",
    )
    panel_analysis = tmp_path / "panel32_analysis.yaml"
    panel_analysis.write_text(
        """
canonical_audit_masks:
  CHEK2: [ptv5pcnt]
  MYH7: [raredmg]
""",
        encoding="utf-8",
    )

    policy = build_anchor_policy_from_panel_masks(
        base_policy,
        panel_analysis,
        {
            "CHEK2": {"colorectal": {}},
            "MYH7": {"HCM": {}},
        },
        {"class_aliases": {"ptv5pcnt": "ptv"}, "default_anchor_classes": ["ptv"]},
    )

    assert policy["canonical_anchor_classes"]["CHEK2"]["colorectal"] == ["ptv"]
    assert policy["anchor_pool_classes"]["CHEK2"] == ["ptv"]
    assert policy["canonical_anchor_classes"]["MYH7"]["HCM"] == ["raredmg"]


def test_load_bearing_stage8_scoring_does_not_consume_literature_xg_sources() -> None:
    load_bearing_modules = [
        REPO_ROOT / "scripts/heavy/stage8/compute_anchor_targets.py",
        REPO_ROOT / "scripts/heavy/stage8/score_stage8.py",
        REPO_ROOT / "scripts/heavy/stage8/summarize_stage8.py",
        REPO_ROOT / "scripts/heavy/stage8/run_stage8_pipeline.py",
    ]
    for path in load_bearing_modules:
        text = path.read_text(encoding="utf-8")
        assert "x_g_sources" not in text
        assert "literature" not in text.lower()


def test_optional_existing_path_handles_blank_and_present(tmp_path: Path) -> None:
    assert optional_existing_path({"clinvar_status_tsv": ""}, "clinvar_status_tsv") is None
    assert optional_existing_path({}, "clinvar_status_tsv") is None

    path = tmp_path / "clinvar_status.tsv"
    path.write_text("variant_id\tclinvar_status\nv1\tP/LP\n", encoding="utf-8")
    out = optional_existing_path({"clinvar_status_tsv": str(path)}, "clinvar_status_tsv")
    assert out == path
