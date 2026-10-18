#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from scripts.pipeline_common import sha256_file


STAGE5_HASH_PATHS = (
    "runs/contract-check/audit/signoff.json",
    "runs/contract-check/audit/validation.json",
    "runs/contract-check/audit/stray_digits_report.json",
    "runs/contract-check/quantities/quantities.json",
)


def load_json(path: Path, failures: list[dict[str, Any]], label: str) -> dict[str, Any]:
    if not path.exists():
        failures.append({"check": "required_file_exists", "label": label, "path": path.as_posix()})
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_optional_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def stage5_hashes(root: Path) -> dict[str, dict[str, Any]]:
    hashes: dict[str, dict[str, Any]] = {}
    for rel in STAGE5_HASH_PATHS:
        path = root / rel
        hashes[rel] = {"sha256": sha256_file(path), "bytes": path.stat().st_size} if path.exists() else {"missing": True}
    return hashes


def compare_stage5_hashes(plan: dict[str, Any], current: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    recorded = plan.get("stage5_non_regression_hashes", {})
    for rel in STAGE5_HASH_PATHS:
        if recorded.get(rel) != current.get(rel):
            failures.append(
                {
                    "check": "stage5_hash_unchanged",
                    "path": rel,
                    "recorded": recorded.get(rel),
                    "current": current.get(rel),
                }
            )
    return failures


def main() -> None:
    parser = argparse.ArgumentParser(description="Aggregate Stage 6 failure-atlas audit signoff.")
    parser.add_argument("--run-root", default="runs/stage6-failure-atlas")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--out-json", required=True)
    args = parser.parse_args()

    repo_root = Path(args.repo_root)
    run_root = Path(args.run_root)
    failures: list[dict[str, Any]] = []
    plan = load_json(run_root / "plan/pilot_plan_manifest.json", failures, "plan_manifest")
    full_plan = load_optional_json(run_root / "plan/full_plan_manifest.json")
    exact = load_json(run_root / "exact/pilot_exact_manifest.json", failures, "exact_manifest")
    exact_validation = load_json(run_root / "audit/pilot_exact_validation.json", failures, "exact_validation")
    full_exact_local = load_optional_json(run_root / "exact/full_exact_local_manifest.json")
    full_exact_modal = load_optional_json(run_root / "exact/full_exact_modal_manifest.json")
    full_modal_validation = load_optional_json(run_root / "audit/full_modal_validation.json")
    full_summary = load_optional_json(run_root / "audit/full_atlas_summary.json")
    artifact_manifest = load_optional_json(run_root / "audit/artifact_manifest.json")
    overlay = load_json(run_root / "audit/overlay_input_feasibility.json", failures, "overlay_preflight")
    clinical = load_json(run_root / "audit/clinical_consequences.json", failures, "clinical_consequences")
    projection = load_json(run_root / "projections/row_projection_manifest.json", failures, "row_projection")
    mc = load_json(run_root / "audit/pilot_mc_parity_manifest.json", failures, "mc_parity")

    if exact_validation.get("status") != "PASS":
        failures.append({"check": "exact_validation_pass", "status": exact_validation.get("status")})
    if overlay.get("status") not in {"PASS", "PASS_WITH_JOIN_REQUIRED"}:
        failures.append({"check": "overlay_preflight_pass", "status": overlay.get("status")})
    if clinical.get("invariants", {}).get("stage5_probe_row_tier_shift_count_matches") is not True:
        failures.append({"check": "clinical_stage5_tier_shift_invariant"})
    if clinical.get("invariants", {}).get("rates_are_probe_row_stratified_unless_unique_row_metric_is_named") is not True:
        failures.append({"check": "clinical_denominator_policy"})
    if projection.get("truth_policy") != "agnostic":
        failures.append({"check": "projection_truth_policy", "truth_policy": projection.get("truth_policy")})
    if projection.get("projection_unit") != "row_id_x_probe_label":
        failures.append({"check": "projection_unit", "projection_unit": projection.get("projection_unit")})
    if plan.get("method") != "exact_finite_sum_carrier_conditional_binomial":
        failures.append({"check": "plan_exact_method", "method": plan.get("method")})
    if exact.get("method") != "exact_finite_sum_carrier_conditional_binomial":
        failures.append({"check": "exact_method", "method": exact.get("method")})
    if mc.get("statistic") != "P(tier_plug != tier_fixed)":
        failures.append({"check": "mc_statistic", "statistic": mc.get("statistic")})
    if exact and plan and exact.get("rows") != plan.get("cell_count"):
        failures.append({"check": "exact_rows_match_plan", "exact_rows": exact.get("rows"), "plan_cells": plan.get("cell_count")})
    if full_plan is not None:
        if full_plan.get("method") != "exact_finite_sum_carrier_conditional_binomial":
            failures.append({"check": "full_plan_exact_method", "method": full_plan.get("method")})
        if full_modal_validation is None:
            failures.append({"check": "full_modal_validation_present"})
        elif full_modal_validation.get("status") != "PASS":
            failures.append({"check": "full_modal_validation_pass", "status": full_modal_validation.get("status")})
        if full_summary is None:
            failures.append({"check": "full_summary_present"})
        elif full_summary.get("status") != "PASS":
            failures.append({"check": "full_summary_pass", "status": full_summary.get("status")})
        if full_exact_local is None:
            failures.append({"check": "full_exact_local_manifest_present"})
        elif full_exact_local.get("rows") != full_plan.get("cell_count"):
            failures.append(
                {
                    "check": "full_local_rows_match_plan",
                    "exact_rows": full_exact_local.get("rows"),
                    "plan_cells": full_plan.get("cell_count"),
                }
            )
        if full_exact_modal is None:
            failures.append({"check": "full_exact_modal_manifest_present"})
        elif full_exact_modal.get("rows") != full_plan.get("cell_count"):
            failures.append(
                {
                    "check": "full_modal_rows_match_plan",
                    "exact_rows": full_exact_modal.get("rows"),
                    "plan_cells": full_plan.get("cell_count"),
                }
            )
        if artifact_manifest is None:
            failures.append({"check": "artifact_manifest_present"})
        elif artifact_manifest.get("status") != "PASS":
            failures.append({"check": "artifact_manifest_pass", "status": artifact_manifest.get("status")})

    current_stage5 = stage5_hashes(repo_root)
    failures.extend(compare_stage5_hashes(plan, current_stage5))
    if full_plan is not None:
        failures.extend(compare_stage5_hashes(full_plan, current_stage5))
    report = {
        "schema_id": "failure_atlas_signoff_v1",
        "status": "PASS" if not failures else "FAIL",
        "hard_fail_count": len(failures),
        "hard_failures": failures,
        "run_root": run_root.as_posix(),
        "stage5_non_regression_hashes": current_stage5,
        "summary": {
            "plan_cells": plan.get("cell_count"),
            "exact_rows": exact.get("rows"),
            "exact_validation_status": exact_validation.get("status"),
            "full_plan_cells": full_plan.get("cell_count") if full_plan else None,
            "full_local_rows": full_exact_local.get("rows") if full_exact_local else None,
            "full_modal_rows": full_exact_modal.get("rows") if full_exact_modal else None,
            "full_modal_validation_status": full_modal_validation.get("status") if full_modal_validation else None,
            "full_modal_soft_warning_count": len(full_modal_validation.get("soft_warnings", [])) if full_modal_validation else None,
            "full_summary_status": full_summary.get("status") if full_summary else None,
            "full_nonzero_discordance_cells": (
                full_summary.get("direction_summary", {}).get("nonzero_discordance_cells") if full_summary else None
            ),
            "full_max_tier_discordance": (
                full_summary.get("direction_summary", {}).get("max_tier_discordance") if full_summary else None
            ),
            "artifact_manifest_file_count": artifact_manifest.get("file_count") if artifact_manifest else None,
            "overlay_status": overlay.get("status"),
            "projection_rows": projection.get("rows"),
            "clinical_tier_shift_count": clinical.get("tier_shift_count"),
            "clinical_unique_row_ids_with_any_shift": clinical.get("unique_row_ids_with_any_shift"),
            "mc_rows": mc.get("rows"),
            "mc_reps": mc.get("reps"),
        },
    }
    out = Path(args.out_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "hard_fail_count": report["hard_fail_count"]}, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
