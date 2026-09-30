#!/usr/bin/env python3
# ruff: noqa: E402
from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline.evidence_thresholds import THRESHOLD_CONVENTION_ID
from scripts.pipeline_common import load_json, write_json

EXPECTED_ALLOWED_USE = "manuscript_facing_empirical_assay"
EXPECTED_ANALYSIS_STATUS = "locked_full_panel_manuscript_assay"
EXPECTED_ASSAY_ALLOWED_USE = "manuscript_facing_empirical_assay_table"
POLICY_IDS = (
    "MLE",
    "MLE_CI_upper",
    "MLE_CI_lower",
    "MLE_x0.5",
    "MLE_x2",
    "anchor_chained",
    "anchor_clinvar_only",
    "anchor_canonical_only",
    "anchor_gene_pooled",
)


def repo_relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def add_failure(failures: list[str], condition: bool, message: str) -> None:
    if not condition:
        failures.append(message)


def policy_row(s2_policy: dict[str, Any], granularity: str, policy: str) -> dict[str, Any]:
    return s2_policy.get("by_granularity", {}).get(granularity, {}).get(policy, {})


def matrix_policy_payload(policy: str, row: dict[str, Any]) -> dict[str, Any]:
    payload = dict(row)
    payload.setdefault("predicate", f"mask_tier_flip_{policy}")
    payload["outcome_id"] = "tavtigian_tier_change"
    return payload


def build_target_policy_matrix(s2_policy: dict[str, Any], source_path: Path) -> dict[str, Any]:
    matrix: dict[str, Any] = {
        "scope": "full_panel_stage8",
        "description": (
            "Endpoint-method disagreement by target-OR selection policy and "
            "analysis granularity; within each policy the same selected target "
            "OR is supplied to plug-in and fixed-margin scoring."
        ),
        "policies": list(POLICY_IDS),
        "variant_level": {},
        "class_burden": {},
        "source": repo_relative(source_path),
        "analysis_run": "full_panel_stage8",
        "counting_unit": "unique_clinical_comparison",
        "outcome_id": "tavtigian_tier_change",
        "predicate_template": "mask_tier_flip_{policy}",
        "threshold_convention_id": THRESHOLD_CONVENTION_ID,
        "common_support": s2_policy.get("common_support", {}),
    }
    for granularity in ("variant_level", "class_burden"):
        for policy in POLICY_IDS:
            matrix[granularity][policy] = matrix_policy_payload(
                policy,
                policy_row(s2_policy, granularity, policy),
            )
    return matrix


def build_status(run_root: Path, output: Path) -> dict[str, Any]:
    full_panel = run_root / "full_panel_stage8"
    contract_path = run_root / "audit" / "panel32_input_contract.json"
    scoring_run_path = full_panel / "stage8_scoring_run.json"
    generated_config_path = full_panel / "generated_config_manifest.json"
    summary_manifest_path = full_panel / "summary" / "full_panel_summary_manifest.json"
    assay_manifest_path = (
        full_panel / "summary" / "clinical_assay_tables" / "clinical_assay_tables_manifest.json"
    )
    s2_policy_path = full_panel / "summary" / "s2_policy.json"
    anchor_manifest_path = full_panel / "anchor_targets.manifest.json"
    target_policy_invariant_path = run_root / "audit" / "target_policy_invariant.json"
    endpoint_decomposition_path = run_root / "audit" / "endpoint_decomposition.json"

    paths = {
        "input_contract": contract_path,
        "scoring_run": scoring_run_path,
        "generated_config_manifest": generated_config_path,
        "summary_manifest": summary_manifest_path,
        "clinical_assay_manifest": assay_manifest_path,
        "s2_policy": s2_policy_path,
        "anchor_targets_manifest": anchor_manifest_path,
        "target_policy_invariant": target_policy_invariant_path,
        "endpoint_decomposition": endpoint_decomposition_path,
    }

    missing = [name for name, path in paths.items() if not path.exists()]
    if missing:
        return {
            "schema_id": "stage8_publication_status_v1",
            "status": "FAIL",
            "hard_failures": [f"missing required artifact: {name}" for name in missing],
            "hard_fail_count": len(missing),
            "warning_count": 0,
            "warnings": [],
            "paths": {name: repo_relative(path) for name, path in paths.items()},
        }

    contract = load_json(contract_path)
    scoring_run = load_json(scoring_run_path)
    generated_config = load_json(generated_config_path)
    summary_manifest = load_json(summary_manifest_path)
    assay_manifest = load_json(assay_manifest_path)
    s2_policy = load_json(s2_policy_path)
    anchor_manifest = load_json(anchor_manifest_path)
    target_policy_invariant = load_json(target_policy_invariant_path)
    endpoint_decomposition = load_json(endpoint_decomposition_path)

    failures: list[str] = []
    warnings: list[str] = []

    blockers = list(contract.get("full_panel_stage8_scoring_blockers", []))
    add_failure(
        failures,
        bool(contract.get("full_panel_stage8_scoring_ready")) and not blockers,
        "panel32 input contract is not ready or still lists blockers",
    )
    add_failure(
        failures,
        scoring_run.get("run_name") == "full_panel_stage8",
        "stage8 scoring run is not full_panel_stage8",
    )
    add_failure(
        failures,
        scoring_run.get("analysis_status") == EXPECTED_ANALYSIS_STATUS,
        f"stage8 scoring run analysis_status is not {EXPECTED_ANALYSIS_STATUS}",
    )
    add_failure(
        failures,
        scoring_run.get("allowed_use") == EXPECTED_ALLOWED_USE,
        f"stage8 scoring run allowed_use is not {EXPECTED_ALLOWED_USE}",
    )
    add_failure(
        failures,
        int(generated_config.get("n_genes", 0)) == int(contract.get("n_glr_compatible_genes", 0)),
        "generated full-panel config gene count does not match GLR-compatible contract count",
    )
    add_failure(
        failures,
        int(generated_config.get("n_dyads", 0)) == int(summary_manifest.get("usable_review_dyads", 0)),
        "generated full-panel dyad count does not match summary manifest usable dyads",
    )
    add_failure(
        failures,
        assay_manifest.get("analysis_status") == "locked_full_panel_assay",
        "clinical assay manifest is not locked_full_panel_assay",
    )
    add_failure(
        failures,
        assay_manifest.get("allowed_use") == EXPECTED_ASSAY_ALLOWED_USE,
        f"clinical assay manifest allowed_use is not {EXPECTED_ASSAY_ALLOWED_USE}",
    )
    add_failure(
        failures,
        bool(assay_manifest.get("full_panel_stage8_scoring_ready"))
        and not assay_manifest.get("full_panel_stage8_scoring_blockers"),
        "clinical assay manifest is not ready or still lists blockers",
    )
    add_failure(
        failures,
        target_policy_invariant.get("status") == "PASS"
        and int(target_policy_invariant.get("hard_fail_count", 1)) == 0,
        "Stage 8 target-policy invariant audit is not PASS",
    )
    add_failure(
        failures,
        endpoint_decomposition.get("status") == "PASS"
        and int(endpoint_decomposition.get("hard_fail_count", 1)) == 0,
        "Stage 8 endpoint decomposition audit is not PASS",
    )

    variant_mle = policy_row(s2_policy, "variant_level", "MLE")
    variant_anchor = policy_row(s2_policy, "variant_level", "anchor_chained")
    burden_mle = policy_row(s2_policy, "class_burden", "MLE")
    clinvar_variant = policy_row(s2_policy, "variant_level", "anchor_clinvar_only")
    clinvar_burden = policy_row(s2_policy, "class_burden", "anchor_clinvar_only")
    missing_matrix_policies = [
        f"{granularity}/{policy}"
        for granularity in ("variant_level", "class_burden")
        for policy in POLICY_IDS
        if not policy_row(s2_policy, granularity, policy)
    ]
    add_failure(
        failures,
        not missing_matrix_policies,
        "S2 policy matrix is missing policies: " + ", ".join(missing_matrix_policies),
    )
    add_failure(
        failures,
        int(variant_mle.get("n_admissible", 0)) > 0,
        "variant-level row-derived MLE policy has no admissible rows",
    )
    add_failure(
        failures,
        int(variant_anchor.get("n_admissible", 0)) > 0,
        "variant-level chained-anchor sensitivity has no admissible rows",
    )
    add_failure(
        failures,
        int(burden_mle.get("n_admissible", 0)) > 0,
        "class-burden row-derived MLE policy has no admissible rows",
    )

    clinvar_statuses = {
        str(clinvar_variant.get("estimability_status", "")),
        str(clinvar_burden.get("estimability_status", "")),
    }
    if "not_estimable_no_clinvar_anchor" in clinvar_statuses:
        warnings.append(
            "ClinVar-only anchor policy is non-estimable for the promoted frozen full-panel run; "
            "manuscript wording must report this as non-estimable, not as informative sensitivity."
        )
    if not bool(anchor_manifest.get("clinvar_carriers")):
        warnings.append(
            "No full-panel ClinVar carrier table is provided in the frozen primary Stage 8 run."
        )

    target_policy_matrix = build_target_policy_matrix(s2_policy, s2_policy_path)
    compatibility_variant_mle_summary = target_policy_matrix["variant_level"]["MLE"]

    payload = {
        "schema_id": "stage8_publication_status_v1",
        "status": "PASS" if not failures else "FAIL",
        "analysis_status": scoring_run.get("analysis_status"),
        "allowed_use": scoring_run.get("allowed_use"),
        "hard_fail_count": len(failures),
        "hard_failures": failures,
        "warning_count": len(warnings),
        "warnings": warnings,
        "manuscript_primary_table": "target_policy_matrix",
        "empirical_estimand": {
            "primary_outcome_id": "tavtigian_tier_change",
            "primary_predicate_template": "mask_tier_flip_{policy}",
            "secondary_outcome_id": "clipped_ep_displacement_ge_1",
            "secondary_predicate_template": "mask_clipped_disagree_{policy}",
            "analysis_run": "full_panel_stage8",
            "counting_unit": "unique_clinical_comparison",
            "threshold_convention_id": THRESHOLD_CONVENTION_ID,
            "target_specific_eligibility": True,
            "common_support_policies": s2_policy.get("common_support_policies", []),
        },
        "target_policy_matrix": target_policy_matrix,
        "compatibility_variant_mle_summary": compatibility_variant_mle_summary,
        # Backward-compatible mirror for older readers. Do not describe this as
        # the singular clinical estimand in manuscript-facing text.
        "canonical_headline": compatibility_variant_mle_summary,
        "panel": {
            "genes": summary_manifest.get("usable_review_genes"),
            "dyads": summary_manifest.get("usable_review_dyads"),
            "dropped_genes": contract.get("full_panel_stage8_locked_dropped_genes", []),
        },
        "clinvar_anchor_status": (
            "not_estimable_no_full_panel_clinvar_carrier_table"
            if warnings
            else "estimable_or_not_applicable"
        ),
        "target_policy_invariant": {
            "status": target_policy_invariant.get("status"),
            "hard_fail_count": target_policy_invariant.get("hard_fail_count"),
            "summary": target_policy_invariant.get("summary", {}),
            "source": repo_relative(target_policy_invariant_path),
        },
        "endpoint_decomposition": {
            "status": endpoint_decomposition.get("status"),
            "hard_fail_count": endpoint_decomposition.get("hard_fail_count"),
            "summary": endpoint_decomposition.get("summary", {}),
            "source": repo_relative(endpoint_decomposition_path),
            "rows_csv": endpoint_decomposition.get("rows_csv"),
        },
        "paths": {name: repo_relative(path) for name, path in paths.items()},
    }
    write_json(output, payload)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-root", type=Path, default=Path("runs/stage8-panel32"))
    parser.add_argument("--out", type=Path, default=Path("runs/stage8-panel32/audit/publication_status.json"))
    args = parser.parse_args()
    payload = build_status(args.run_root, args.out)
    if payload.get("status") != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
