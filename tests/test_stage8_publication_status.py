from __future__ import annotations

import json
from pathlib import Path

from scripts.heavy.stage8.build_publication_status import build_status


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


POLICIES = [
    "MLE",
    "MLE_CI_upper",
    "MLE_CI_lower",
    "MLE_x0.5",
    "MLE_x2",
    "anchor_chained",
    "anchor_clinvar_only",
    "anchor_canonical_only",
    "anchor_gene_pooled",
]


def policy_fixture(
    *,
    n_admissible: int = 10,
    n_disagree: int = 1,
    fraction_disagree: float | None = 0.1,
) -> dict:
    return {
        "counting_unit": "unique_clinical_comparison",
        "n_admissible": n_admissible,
        "n_disagree": n_disagree,
        "fraction_disagree": fraction_disagree,
    }


def s2_fixture_by_granularity() -> dict:
    variant = {
        policy: policy_fixture(n_admissible=100, n_disagree=2, fraction_disagree=0.02)
        for policy in POLICIES
    }
    burden = {
        policy: policy_fixture(n_admissible=100, n_disagree=1, fraction_disagree=0.01)
        for policy in POLICIES
    }
    variant["MLE"] = policy_fixture(n_admissible=736, n_disagree=82, fraction_disagree=0.1114)
    variant["anchor_chained"] = policy_fixture(n_admissible=598, n_disagree=4, fraction_disagree=0.0067)
    burden["MLE"] = policy_fixture(n_admissible=1934, n_disagree=0, fraction_disagree=0.0)
    for rows in (variant, burden):
        rows["anchor_clinvar_only"] = {
            "counting_unit": "unique_clinical_comparison",
            "n_admissible": 0,
            "n_disagree": 0,
            "fraction_disagree": None,
            "estimability_status": "not_estimable_no_clinvar_anchor",
        }
    return {"variant_level": variant, "class_burden": burden}


def populate_stage8_status_fixture(root: Path, *, assay_status: str = "locked_full_panel_assay") -> None:
    full = root / "full_panel_stage8"
    write_json(
        root / "audit" / "panel32_input_contract.json",
        {
            "full_panel_stage8_scoring_ready": True,
            "full_panel_stage8_scoring_blockers": [],
            "full_panel_stage8_locked_dropped_genes": ["GLA", "NF1", "JUP", "PKD1"],
            "n_glr_compatible_genes": 28,
        },
    )
    write_json(
        full / "stage8_scoring_run.json",
        {
            "run_name": "full_panel_stage8",
            "analysis_status": "locked_full_panel_manuscript_assay",
            "allowed_use": "manuscript_facing_empirical_assay",
        },
    )
    write_json(full / "generated_config_manifest.json", {"n_genes": 28, "n_dyads": 49})
    write_json(
        full / "summary" / "full_panel_summary_manifest.json",
        {"usable_review_genes": 28, "usable_review_dyads": 49},
    )
    write_json(
        full / "summary" / "clinical_assay_tables" / "clinical_assay_tables_manifest.json",
        {
            "analysis_status": assay_status,
            "allowed_use": (
                "manuscript_facing_empirical_assay_table"
                if assay_status == "locked_full_panel_assay"
                else "qa_and_method_hardening_only_not_locked_full_panel_conclusion"
            ),
            "full_panel_stage8_scoring_ready": assay_status == "locked_full_panel_assay",
            "full_panel_stage8_scoring_blockers": (
                [] if assay_status == "locked_full_panel_assay" else ["phenotype lock pending"]
            ),
        },
    )
    write_json(
        full / "summary" / "s2_policy.json",
        {"by_granularity": s2_fixture_by_granularity()},
    )
    write_json(full / "anchor_targets.manifest.json", {"clinvar_carriers": None})
    write_json(
        root / "audit" / "target_policy_invariant.json",
        {
            "status": "PASS",
            "hard_fail_count": 0,
            "summary": {
                "scanned_tables": 4,
                "replayed_policy_cells": 49023,
                "mismatch_total": 0,
                "method_specific_target_column_count": 0,
            },
        },
    )
    write_json(
        root / "audit" / "endpoint_decomposition.json",
        {
            "status": "PASS",
            "hard_fail_count": 0,
            "summary": {
                "scanned_tables": 4,
                "decomposed_rows": 18685,
                "stored_clipped_disagree_rows": 485,
            },
            "rows_csv": "runs/stage8-panel32/audit/endpoint_decomposition_rows.csv",
        },
    )


def test_stage8_publication_status_passes_for_locked_full_panel(tmp_path: Path) -> None:
    root = tmp_path / "runs" / "stage8-panel32"
    populate_stage8_status_fixture(root)

    payload = build_status(root, root / "audit" / "publication_status.json")

    assert payload["status"] == "PASS"
    assert payload["target_policy_matrix"]["variant_level"]["MLE"]["n_disagree"] == 82
    assert (
        payload["target_policy_matrix"]["variant_level"]["MLE"]["predicate"]
        == "mask_tier_flip_MLE"
    )
    assert payload["target_policy_matrix"]["outcome_id"] == "tavtigian_tier_change"
    assert (
        payload["target_policy_matrix"]["threshold_convention_id"]
        == "tavtigian_ep_base_2p08_exact_powers_v1"
    )
    assert payload["target_policy_matrix"]["variant_level"]["anchor_chained"]["n_disagree"] == 4
    assert set(payload["target_policy_matrix"]["variant_level"]) == set(POLICIES)
    assert set(payload["target_policy_matrix"]["class_burden"]) == set(POLICIES)
    assert (
        payload["target_policy_matrix"]["variant_level"]["anchor_clinvar_only"]["estimability_status"]
        == "not_estimable_no_clinvar_anchor"
    )
    assert payload["manuscript_primary_table"] == "target_policy_matrix"
    assert payload["compatibility_variant_mle_summary"]["n_disagree"] == 82
    assert payload["target_policy_invariant"]["status"] == "PASS"
    assert payload["endpoint_decomposition"]["summary"]["decomposed_rows"] == 18685
    assert "same selected target OR" in payload["target_policy_matrix"]["description"]
    assert payload["canonical_headline"]["n_disagree"] == 82
    assert payload["clinvar_anchor_status"] == "not_estimable_no_full_panel_clinvar_carrier_table"
    assert payload["empirical_estimand"]["analysis_run"] == "full_panel_stage8"
    assert payload["empirical_estimand"]["secondary_outcome_id"] == "clipped_ep_displacement_ge_1"


def test_stage8_publication_status_fails_on_candidate_assay_manifest(tmp_path: Path) -> None:
    root = tmp_path / "runs" / "stage8-panel32"
    populate_stage8_status_fixture(root, assay_status="candidate_panel_qa")

    payload = build_status(root, root / "audit" / "publication_status.json")

    assert payload["status"] == "FAIL"
    assert any("clinical assay manifest is not locked" in item for item in payload["hard_failures"])
