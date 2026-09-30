#!/usr/bin/env python3
"""Release-grade provenance verification for manuscript-used Stage 8 analyses.

The private profile recomputes every stored policy cell from the frozen input
contract, replays eligibility and policy masks, rebuilds aggregate summaries
in scratch, and binds the manuscript-facing tables and figure package to those
artifacts.  The public profile deliberately does not attempt to rerun the
restricted-data computation: it validates the retained private attestation
against released code and aggregate artifacts and records that limitation.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any

import numpy as np
import pandas as pd
import yaml

from scripts.heavy.stage8.score_stage8 import (
    POLICY_IDS,
    _gates,
    attach_filters_and_estimators,
    compute_targets_per_policy,
    policy_columns_for_row,
    score_cell,
    score_rows_against_policies,
)
from scripts.pipeline.stage9b_manuscript_checks import (
    build_decomposition_rows,
    build_target_rule_rows,
)
from scripts.pipeline_common import load_json, sha256_file, write_json

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNS = ("locked_dyad_stage8", "full_panel_stage8")
GRANULARITIES = {
    "variant_level": "scored_variant_wide.csv",
    "class_burden": "scored_burden_wide.csv",
}
BASE_FIELDS = (
    "OR_hat",
    "OR_hat_conservative_cp_lower",
    "OR_hat_conservative_cp_upper",
    "OR_hat_CP_endpoint_lower",
    "OR_hat_CP_endpoint_upper",
    "OR_hat_CP_endpoint_label",
    "OR_hat_CP_lower",
    "OR_hat_CP_upper",
    "OR_hat_interval_method",
    "OR_hat_interval_label",
    "OR_hat_interval_is_conditional_exact",
    "OR_hat_interval_alpha",
    "log10_LR_p_OR_hat",
    "log10_OR_conservative_cp_lower_OR_hat",
    "log10_OR_conservative_cp_upper_OR_hat",
    "log10_OR_conservative_cp_width_OR_hat",
    "log10_LR_CP_lower_OR_hat",
    "log10_LR_CP_upper_OR_hat",
    "log10_LR_CI_width_OR_hat",
    "log10_LR_CI_width_OR_hat_method",
    "a_plus_b",
    "case_carrier_fraction",
    "control_carrier_fraction",
    "filter_dyad_permissive",
    "filter_observed",
    "filter_finite",
    "filter_carrier_floor",
    "filter_lr_stable",
    "mask_meaningful_lr",
)
POLICY_FIELDS = (
    "target_or",
    "EP_p",
    "EP_f",
    "EP_p_clipped",
    "EP_f_clipped",
    "delta_EP",
    "delta_EP_clipped",
    "delta_tier",
    "tier_p",
    "tier_f",
    "saturated_p",
    "saturated_f",
    "log10_LR_p",
    "log10_LR_f",
    "log10_LR_fold",
    "abs_log10_LR_fold",
    "mask_raw_disagree",
    "mask_clipped_disagree",
    "mask_tier_flip",
    "sign_raw",
    "sign_clipped",
    "tier_upgrade",
    "tier_downgrade",
    "filter_target_gt1",
)
PUBLIC_ARTIFACTS = (
    "runs/stage8-panel32/audit/publication_status.json",
    "runs/stage8-panel32/audit/target_policy_invariant.json",
    "runs/stage8-panel32/audit/endpoint_decomposition.json",
    "runs/stage8-panel32/full_panel_stage8/summary/full_panel_summary_manifest.json",
    "runs/stage9-manuscript-checks/tables/target_rule_sensitivity.json",
    "runs/stage9-manuscript-checks/tables/endpoint_component_decomposition.json",
)


def repo_path(path: str | Path) -> Path:
    value = Path(path)
    return value if value.is_absolute() else REPO_ROOT / value


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def file_record(path: Path) -> dict[str, Any]:
    return {
        "path": relative(path),
        "exists": path.is_file(),
        "bytes": path.stat().st_size if path.is_file() else None,
        "sha256": sha256_file(path) if path.is_file() else None,
    }


def same_value(actual: Any, expected: Any, *, atol: float = 1e-10, rtol: float = 1e-10) -> bool:
    """Compare numeric values with an explicit tolerance; other values exact."""

    if isinstance(actual, (bool, np.bool_)) or isinstance(expected, (bool, np.bool_)):
        return bool(actual) is bool(expected)
    try:
        left = float(actual)
        right = float(expected)
    except (TypeError, ValueError):
        return ("" if pd.isna(actual) else str(actual)) == ("" if pd.isna(expected) else str(expected))
    if math.isnan(left) and math.isnan(right):
        return True
    if math.isinf(left) or math.isinf(right):
        return left == right
    return bool(np.isclose(left, right, atol=atol, rtol=rtol))


def required_paths(stage8_root: Path) -> list[Path]:
    paths = [stage8_root / run / filename for run in RUNS for filename in GRANULARITIES.values()]
    paths.extend(
        [
            *(stage8_root / run / "anchor_targets.csv" for run in RUNS),
            stage8_root / "full_panel_stage8" / "stage8_scoring_run.json",
            stage8_root / "audit" / "publication_status.json",
            stage8_root / "audit" / "panel32_input_contract.json",
        ]
    )
    return paths


def anchor_lookup(path: Path) -> dict[tuple[str, str, str, str], dict[str, Any]]:
    frame = pd.read_csv(path, low_memory=False)
    fields = ["gene", "ancestry", "phenotype_id", "dyad"]
    if frame.duplicated(fields).any():
        raise ValueError(f"anchor target keys are not unique: {path}")
    return {
        tuple(str(row[field]) for field in fields): row.to_dict()
        for _, row in frame.iterrows()
    }


def add_mismatch(counter: dict[str, int], field: str) -> None:
    counter[field] = int(counter.get(field, 0)) + 1


def replay_table(
    path: Path,
    *,
    anchors: dict[tuple[str, str, str, str], dict[str, Any]],
    k_carrier: int,
    w_max: float,
    cap: float,
    threshold: float,
) -> dict[str, Any]:
    """Recompute all stored base and per-policy fields without retaining rows."""

    frame = pd.read_csv(path, low_memory=False)
    recomputed_base = attach_filters_and_estimators(frame.copy(), k_carrier, w_max)
    mismatches: dict[str, int] = {}
    missing_fields = [field for field in BASE_FIELDS if field not in frame.columns]
    for field in BASE_FIELDS:
        if field not in frame.columns or field not in recomputed_base.columns:
            continue
        for actual, expected in zip(frame[field], recomputed_base[field], strict=True):
            if not same_value(actual, expected):
                add_mismatch(mismatches, f"base:{field}")

    rows_without_anchor = 0
    policy_cells = 0
    for index, row in frame.iterrows():
        key = (str(row["gene"]), str(row["ancestry"]), str(row["phenotype_id"]), str(row["dyad"]))
        anchor = anchors.get(key)
        anchor_row_found = anchor is not None
        if not anchor_row_found:
            rows_without_anchor += 1
            anchor = {}
        expected_anchor_fields = {
            "x_g_clinvar": anchor.get("x_g_clinvar", np.nan),
            "x_g_canonical": anchor.get("x_g_canonical", np.nan),
            "x_g_gene_pooled": anchor.get("x_g_gene_pooled", np.nan),
            "anchor_priority_used": anchor.get("anchor_priority_used", "none"),
            "clinvar_anchor_status": anchor.get(
                "clinvar_anchor_status",
                "unknown" if anchor_row_found else "no_anchor_row_for_phenotype_id",
            ),
            "clinvar_carrier_union_method": anchor.get(
                "clinvar_carrier_union_method",
                "unknown" if anchor_row_found else "no_anchor_row_for_phenotype_id",
            ),
            "anchor_mask_union_method": anchor.get("anchor_mask_union_method", "unknown"),
            "canonical_mask_union_method": anchor.get("canonical_mask_union_method", "unknown"),
            "gene_pooled_mask_union_method": anchor.get("gene_pooled_mask_union_method", "unknown"),
            "anchor_row_found": anchor_row_found,
        }
        for field, expected_value in expected_anchor_fields.items():
            if field not in frame.columns:
                add_mismatch(mismatches, f"missing_anchor_field:{field}")
            elif not same_value(row[field], expected_value):
                add_mismatch(mismatches, f"anchor:{field}")

        expected_targets = compute_targets_per_policy(
            or_hat=float(recomputed_base.loc[index, "OR_hat"]),
            or_lower=float(recomputed_base.loc[index, "OR_hat_conservative_cp_lower"]),
            or_upper=float(recomputed_base.loc[index, "OR_hat_conservative_cp_upper"]),
            target_or_anchor_chained=anchor.get("target_or_anchor", np.nan),
            target_or_anchor_clinvar=anchor.get("x_g_clinvar", np.nan),
            target_or_anchor_canonical=anchor.get("x_g_canonical", np.nan),
            target_or_anchor_gene_pooled=anchor.get("x_g_gene_pooled", np.nan),
        )
        a, b = int(row["a"]), int(row["b"])
        n1, n2 = int(row["N1"]), int(row["N2"])
        for policy in POLICY_IDS:
            stored_target = row.get(f"target_or_{policy}", np.nan)
            expected_target = expected_targets[policy]
            if not same_value(stored_target, expected_target):
                add_mismatch(mismatches, f"target:{policy}")
            score = score_cell(a, b, n1, n2, float(expected_target) if not pd.isna(expected_target) else np.nan)
            expected = policy_columns_for_row(
                a + b,
                float(expected_target) if not pd.isna(expected_target) else np.nan,
                score,
                cap=cap,
                threshold=threshold,
            )
            for field in POLICY_FIELDS:
                stored_column = f"{field}_{policy}"
                if stored_column not in frame.columns:
                    add_mismatch(mismatches, f"missing_policy_field:{stored_column}")
                elif not same_value(row[stored_column], expected[field]):
                    add_mismatch(mismatches, f"policy:{stored_column}")
            policy_cells += 1

    return {
        "path": relative(path),
        "sha256": sha256_file(path),
        "rows": int(len(frame)),
        "policy_cells_replayed": policy_cells,
        "rows_without_anchor": rows_without_anchor,
        "missing_required_base_fields": missing_fields,
        "mismatch_total": int(sum(mismatches.values())),
        "mismatches_by_field": dict(sorted(mismatches.items())),
        "floating_tolerance": {"atol": 1e-10, "rtol": 1e-10},
    }


def verify_scoring_input_hashes(stage8_root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    records: list[dict[str, Any]] = []
    failures: list[str] = []
    for run in RUNS:
        run_path = stage8_root / run / "stage8_scoring_run.json"
        if not run_path.is_file():
            failures.append(f"missing scoring-run provenance: {relative(run_path)}")
            continue
        payload = load_json(run_path)
        inputs = payload.get("inputs", {})
        for name in ("row_universe", "variant_level"):
            entry = inputs.get(name) or {}
            path = repo_path(str(entry.get("path", "")))
            actual = file_record(path)
            actual["run"] = run
            actual["input"] = name
            actual["expected_sha256"] = entry.get("sha256")
            records.append(actual)
            if not actual["exists"]:
                failures.append(f"missing frozen private input for {run}/{name}: {relative(path)}")
            elif actual["sha256"] != entry.get("sha256"):
                failures.append(f"frozen private input hash mismatch for {run}/{name}")
        policy = payload.get("inputs", {}).get("scoring_policies", {})
        policy_path = repo_path(str(policy.get("path", "config/stage8/scoring_policies.yaml")))
        actual_policy = file_record(policy_path)
        actual_policy["run"] = run
        actual_policy["input"] = "scoring_policies"
        actual_policy["expected_sha256"] = policy.get("sha256")
        records.append(actual_policy)
        if not actual_policy["exists"] or actual_policy["sha256"] != policy.get("sha256"):
            failures.append(f"scoring-policy hash mismatch for {run}")
    return records, failures


def run_scratch_summary_checks(stage8_root: Path) -> tuple[dict[str, Any], list[str]]:
    """Hash-check regenerated tables and compare manifests with stable paths."""

    full = stage8_root / "full_panel_stage8"
    variant = full / "scored_variant_wide.csv"
    burden = full / "scored_burden_wide.csv"
    review = stage8_root / "phenotype_audit" / "clinical_dyad_decision_review.csv"
    expected_summary = full / "summary"
    failures: list[str] = []
    comparisons: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="ps4lr-empirical-provenance-") as temp_dir:
        temp = Path(temp_dir)
        scratch_summary = temp / "stage8-panel32" / "full_panel_stage8" / "summary"
        scratch_contract = temp / "stage8-panel32" / "audit" / "panel32_input_contract.json"
        scratch_contract.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(stage8_root / "audit" / "panel32_input_contract.json", scratch_contract)
        commands = [
            [
                sys.executable,
                "scripts/heavy/stage8/summarize_stage8.py",
                "--variant-wide", relative(variant), "--burden-wide", relative(burden),
                "--output-dir", str(scratch_summary),
            ],
            [
                sys.executable,
                "scripts/heavy/stage8/build_full_panel_summary.py",
                "--variant-wide", relative(variant), "--burden-wide", relative(burden),
                "--review-csv", relative(review),
                "--output-csv", str(scratch_summary / "full_panel_summary_table.csv"),
                "--domain-rollup-csv", str(scratch_summary / "full_panel_domain_rollup.csv"),
                "--manifest", str(scratch_summary / "full_panel_summary_manifest.json"),
            ],
            [
                sys.executable,
                "scripts/heavy/stage8/build_clinical_assay_tables.py",
                "--variant-wide", relative(variant), "--burden-wide", relative(burden),
                "--output-dir", str(scratch_summary / "clinical_assay_tables"),
            ],
        ]
        for command in commands:
            completed = subprocess.run(command, cwd=REPO_ROOT, capture_output=True, text=True)
            if completed.returncode != 0:
                failures.append(
                    "scratch aggregate regeneration failed: "
                    + " ".join(command[1:3])
                    + f" (exit {completed.returncode})"
                )
        if not failures:
            def stable_paths(value: Any) -> Any:
                if isinstance(value, dict):
                    return {key: stable_paths(item) for key, item in value.items()}
                if isinstance(value, list):
                    return [stable_paths(item) for item in value]
                if isinstance(value, str):
                    if value.startswith(str(scratch_summary) + "/"):
                        return relative(expected_summary / Path(value).relative_to(scratch_summary))
                    if value == str(scratch_contract):
                        return relative(stage8_root / "audit" / "panel32_input_contract.json")
                    if value.startswith(str(REPO_ROOT) + "/"):
                        return value.removeprefix(str(REPO_ROOT) + "/")
                return value

            for generated in sorted(scratch_summary.rglob("*")):
                if not generated.is_file():
                    continue
                expected = expected_summary / generated.relative_to(scratch_summary)
                hash_matches = expected.is_file() and sha256_file(generated) == sha256_file(expected)
                is_manifest = generated.name.endswith("_manifest.json")
                match = hash_matches or (
                    is_manifest
                    and expected.is_file()
                    and stable_paths(load_json(generated)) == load_json(expected)
                )
                comparisons.append(
                    {
                        "relative_path": generated.relative_to(scratch_summary).as_posix(),
                        "expected_exists": expected.is_file(),
                        "hash_matches": hash_matches,
                        "matches": match,
                        "comparison_mode": "stable_manifest_fields" if is_manifest else "exact_bytes",
                    }
                )
                if not match:
                    failures.append(f"aggregate summary differs: {relative(expected)}")
    return {
        "status": "PASS" if not failures else "FAIL",
        "regenerated_file_count": len(comparisons),
        "comparisons": comparisons,
    }, failures


def verify_manuscript_tables(stage8_root: Path) -> tuple[dict[str, Any], list[str]]:
    failures: list[str] = []
    publication = load_json(stage8_root / "audit" / "publication_status.json")
    endpoint = load_json(stage8_root / "audit" / "endpoint_decomposition.json")
    checks = {
        "target_rule_sensitivity": (
            REPO_ROOT / "runs/stage9-manuscript-checks/tables/target_rule_sensitivity.json",
            build_target_rule_rows(publication),
        ),
        "endpoint_component_decomposition": (
            REPO_ROOT / "runs/stage9-manuscript-checks/tables/endpoint_component_decomposition.json",
            build_decomposition_rows(endpoint),
        ),
    }
    report: dict[str, Any] = {}
    for name, (path, expected_rows) in checks.items():
        if not path.is_file():
            failures.append(f"missing manuscript table: {relative(path)}")
            continue
        stored = load_json(path)
        matches = stored.get("rows") == expected_rows
        report[name] = {**file_record(path), "row_count": len(expected_rows), "rows_match": matches}
        if not matches:
            failures.append(f"manuscript table does not match regenerated aggregate: {name}")
    package = REPO_ROOT / "manuscript/figures/figure_package_manifest.json"
    if package.is_file():
        payload = load_json(package)
        selected = [
            entry for entry in payload.get("figures", [])
            if str(entry.get("manifest_id", "")) in {"main_figure_3", "main_figure_4", "main_figure_5"}
        ]
        matched_assets = 0
        for entry in selected:
            artifact = repo_path(str((entry.get("output") or {}).get("path", "")))
            if artifact.is_file() and (entry.get("output") or {}).get("sha256") == sha256_file(artifact):
                matched_assets += 1
        report["selected_figure_assets"] = {
            **file_record(package),
            "expected_count": 3,
            "found_count": len(selected),
            "hash_bound_assets": matched_assets,
        }
        if len(selected) != 3 or matched_assets != 3:
            failures.append("manuscript-selected empirical figure assets are not hash-bound")
    else:
        failures.append("missing manuscript figure package manifest")
    return report, failures


def private_report(stage8_root: Path) -> dict[str, Any]:
    failures: list[str] = []
    missing = [relative(path) for path in required_paths(stage8_root) if not path.is_file()]
    if missing:
        return {
            "schema_id": "empirical_provenance_v1",
            "profile": "private",
            "status": "FAIL",
            "restricted_data_computation_rerun": False,
            "hard_failures": [f"missing required private artifact: {path}" for path in missing],
        }

    input_records, input_failures = verify_scoring_input_hashes(stage8_root)
    failures.extend(input_failures)
    policies_path = REPO_ROOT / "config/stage8/scoring_policies.yaml"
    policy_cfg = yaml.safe_load(policies_path.read_text(encoding="utf-8"))
    k_carrier, w_max, cap, threshold = _gates(policy_cfg)
    anchors_by_run = {
        run: anchor_lookup(stage8_root / run / "anchor_targets.csv") for run in RUNS
    }

    table_reports: dict[str, Any] = {}
    for run in RUNS:
        for granularity, filename in GRANULARITIES.items():
            path = stage8_root / run / filename
            report = replay_table(
                path,
                anchors=anchors_by_run[run],
                k_carrier=k_carrier,
                w_max=w_max,
                cap=cap,
                threshold=threshold,
            )
            table_reports[f"{run}/{granularity}"] = report
            if report["missing_required_base_fields"] or report["mismatch_total"]:
                failures.append(f"score/mask replay mismatch: {run}/{granularity}")

    invariant_path = stage8_root / "audit" / "target_policy_invariant.json"
    invariant = load_json(invariant_path)
    if invariant.get("status") != "PASS" or int(invariant.get("hard_fail_count", 1)) != 0:
        failures.append("same-target policy invariant failed")
    endpoint_path = stage8_root / "audit" / "endpoint_decomposition.json"
    endpoint = load_json(endpoint_path)
    if endpoint.get("status") != "PASS" or int(endpoint.get("hard_fail_count", 1)) != 0:
        failures.append("endpoint decomposition failed")
    scratch, scratch_failures = run_scratch_summary_checks(stage8_root)
    failures.extend(scratch_failures)
    manuscript_tables, table_failures = verify_manuscript_tables(stage8_root)
    failures.extend(table_failures)

    artifacts = {path: file_record(REPO_ROOT / path) for path in PUBLIC_ARTIFACTS}
    return {
        "schema_id": "empirical_provenance_v1",
        "profile": "private",
        "status": "PASS" if not failures else "FAIL",
        "restricted_data_computation_rerun": True,
        "score_tolerances": {"atol": 1e-10, "rtol": 1e-10},
        "inputs": input_records,
        "configuration": {
            "scoring_policies": file_record(policies_path),
            "k_carrier": k_carrier,
            "w_max": w_max,
            "ep_clip_cap": cap,
            "disagreement_threshold": threshold,
        },
        "scored_tables": table_reports,
        "same_target_invariant": {
            "status": invariant.get("status"),
            "summary": invariant.get("summary", {}),
            "source": file_record(invariant_path),
        },
        "endpoint_decomposition": {
            "status": endpoint.get("status"),
            "summary": endpoint.get("summary", {}),
            "source": file_record(endpoint_path),
        },
        "aggregate_regeneration": scratch,
        "manuscript_tables_and_figures": manuscript_tables,
        "public_artifact_bindings": artifacts,
        "hard_failures": failures,
    }


def refresh_cached_table(frame: pd.DataFrame, anchors: dict, policy_cfg: dict) -> tuple[pd.DataFrame, dict]:
    """Refresh derived columns only; preserve each stored selection and count."""
    k_carrier, w_max, cap, threshold = _gates(policy_cfg)
    anchor_fields = {"anchor_priority_used", "x_g_clinvar", "x_g_canonical", "x_g_gene_pooled",
                     "clinvar_anchor_status", "clinvar_carrier_union_method", "anchor_row_found",
                     "anchor_mask_union_method", "canonical_mask_union_method", "gene_pooled_mask_union_method"}
    policy_fields = {f+"_"+p for f in POLICY_FIELDS for p in POLICY_IDS}
    recalculated = attach_filters_and_estimators(frame.copy(), k_carrier, w_max)
    normalized_anchors = {}
    for _, row in frame.iterrows():
        key = tuple(row[f] for f in ("gene", "ancestry", "phenotype_id", "dyad"))
        anchor = anchors.get(tuple(str(value) for value in key))
        if anchor is not None:
            normalized_anchors[key] = anchor
    recalculated = recalculated.drop(columns=list((policy_fields | anchor_fields) & set(recalculated.columns)))
    refreshed = score_rows_against_policies(recalculated, normalized_anchors, cap=cap, threshold=threshold)
    protected = [f for f in frame.columns if f not in BASE_FIELDS and f not in policy_fields | anchor_fields
                 and f not in {"phenotype_prefix", "phenotype_icd_code", "bin_carrier", "bin_case_carrier_fraction"}
                 and not f.startswith("filter_ascertainment_") and f != "filter_ancestry_european"]
    pd.testing.assert_frame_equal(frame[protected].reset_index(drop=True), refreshed[protected], check_exact=True)
    if len(refreshed) != len(frame) or refreshed.columns.duplicated().any():
        raise ValueError("cached refresh changed selection or duplicated columns")
    changes = {}
    for field in sorted(set(frame.columns) & set(refreshed.columns)):
        count = sum(not same_value(a, b) for a, b in zip(frame[field], refreshed[field], strict=True))
        if count:
            changes[field] = count
    return refreshed, {"rows": len(frame), "policy_cells": len(frame)*len(POLICY_IDS),
                       "added_derived_fields": sorted(set(refreshed.columns)-set(frame.columns)),
                       "field_change_counts": changes, "protected_selection_and_counts_unchanged": True}


def refresh_cached_derivations(stage8_root: Path, source_commit: str) -> dict:
    """The dated handover's bounded discrepancy repair, never acquisition."""
    import re
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise ValueError("bounded refresh requires an exact producing source commit")
    _, failures = verify_scoring_input_hashes(stage8_root)
    if any(not f.startswith("scoring-policy hash mismatch") for f in failures):
        raise ValueError("frozen raw input integrity failed before cached refresh")
    policy_path = REPO_ROOT / "config/stage8/scoring_policies.yaml"
    policy_cfg = yaml.safe_load(policy_path.read_text())
    projection = copy.deepcopy(policy_cfg)
    projection.pop("outcome_contract", None)
    for section in ("manuscript_reported", "transparency_only"):
        for policy in projection[section]:
            policy.pop("role", None)
    projection_hash = hashlib.sha256(json.dumps(projection, sort_keys=True).encode()).hexdigest()
    if projection_hash != "d7b8a282c29312f2dcb6df2852f08d18cd9c2debfc0a889a6d0a03ad7b44ad6d":
        raise ValueError("bounded cached refresh would change the reviewed numerical policy")
    counts = {("locked_dyad_stage8", "variant_level"): 35, ("locked_dyad_stage8", "class_burden"): 346,
              ("full_panel_stage8", "variant_level"): 1273, ("full_panel_stage8", "class_burden"): 3793}
    records = {}
    for run in RUNS:
        anchors = anchor_lookup(stage8_root / run / "anchor_targets.csv")
        for granularity, filename in GRANULARITIES.items():
            path = stage8_root / run / filename
            before = sha256_file(path)
            frame = pd.read_csv(path, low_memory=False)
            if len(frame) != counts[run, granularity]:
                raise ValueError("cached refresh exceeds the exact reviewed row inventory")
            refreshed, changes = refresh_cached_table(frame, anchors, policy_cfg)
            refreshed.to_csv(path, index=False)
            records[run+"/"+granularity] = {**changes, "before_sha256": before, "after_sha256": sha256_file(path)}
        manifest_path = stage8_root / run / "stage8_scoring_run.json"
        metadata = load_json(manifest_path)
        original = sha256_file(manifest_path)
        metadata["inputs"]["scoring_policies"]["sha256"] = sha256_file(policy_path)
        metadata["bounded_cached_refresh"] = {"source_commit": source_commit, "previous_manifest_sha256": original,
                                              "raw_inputs_and_row_selection_unchanged": True}
        write_json(manifest_path, metadata)
    full = stage8_root / "full_panel_stage8"
    summary = full / "summary"
    variant, burden = (relative(full / f) for f in ("scored_variant_wide.csv", "scored_burden_wide.csv"))
    commands = [
        ["scripts/heavy/stage8/summarize_stage8.py", "--variant-wide", variant, "--burden-wide", burden, "--output-dir", relative(summary)],
        ["scripts/heavy/stage8/build_full_panel_summary.py", "--variant-wide", variant, "--burden-wide", burden,
         "--review-csv", relative(stage8_root / "phenotype_audit/clinical_dyad_decision_review.csv"),
         "--output-csv", relative(summary / "full_panel_summary_table.csv"), "--domain-rollup-csv", relative(summary / "full_panel_domain_rollup.csv"),
         "--manifest", relative(summary / "full_panel_summary_manifest.json")],
        ["scripts/heavy/stage8/build_clinical_assay_tables.py", "--variant-wide", variant, "--burden-wide", burden,
         "--output-dir", relative(summary / "clinical_assay_tables")],
        ["-m", "scripts.validators.stage8_target_policy_invariant", "--stage8-root", relative(stage8_root), "--out", relative(stage8_root / "audit/target_policy_invariant.json")],
        ["-m", "scripts.validators.stage8_endpoint_decomposition", "--stage8-root", relative(stage8_root), "--out", relative(stage8_root / "audit/endpoint_decomposition.json"),
         "--rows-out", relative(stage8_root / "audit/endpoint_decomposition_rows.csv")],
        ["scripts/heavy/stage8/build_publication_status.py", "--run-root", relative(stage8_root), "--out", relative(stage8_root / "audit/publication_status.json")],
    ]
    refresh_receipt = {"schema_id": "ps4lr_bounded_cached_refresh_v1", "source_commit": source_commit,
            "authority": "final closeout handover 2026-09-29 section 7B: regenerate only affected evidence after a reproducible discrepancy",
            "scope": "four cached Stage 8 tables, dependent summaries and audits; no acquisition or full Stage 8 rebuild",
            "raw_inputs_unchanged": True, "anchor_inputs_unchanged": True, "tables": records,
            "policy_sha256": sha256_file(policy_path), "policy_numeric_projection_sha256": projection_hash,
            "dependent_gates": [], "status": "IN_PROGRESS"}
    progress_path = stage8_root / "audit/derived_refresh.json"
    write_json(progress_path, refresh_receipt)
    for index, command in enumerate(commands):
        result = subprocess.run([sys.executable, *command], cwd=REPO_ROOT, capture_output=True)
        refresh_receipt["dependent_gates"].append({"index": index, "status": "PASS" if result.returncode == 0 else "FAIL"})
        write_json(progress_path, refresh_receipt)
        if result.returncode:
            raise ValueError("bounded cached refresh dependent gate failed")
    publication = load_json(stage8_root / "audit/publication_status.json")
    endpoint = load_json(stage8_root / "audit/endpoint_decomposition.json")
    for name, rows in (("target_rule_sensitivity", build_target_rule_rows(publication)),
                       ("endpoint_component_decomposition", build_decomposition_rows(endpoint))):
        path = REPO_ROOT / f"runs/stage9-manuscript-checks/tables/{name}.json"
        table = load_json(path)
        table["rows"] = rows
        write_json(path, table)
    refresh_receipt["status"] = "PASS"
    write_json(progress_path, refresh_receipt)
    return refresh_receipt


def public_report(stage8_root: Path, attestation_path: Path) -> dict[str, Any]:
    failures: list[str] = []
    if not attestation_path.is_file():
        return {
            "schema_id": "empirical_provenance_v1",
            "profile": "public",
            "status": "FAIL",
            "restricted_data_computation_rerun": False,
            "hard_failures": [f"private empirical attestation is missing: {relative(attestation_path)}"],
        }
    attestation = load_json(attestation_path)
    if attestation.get("profile") != "private" or attestation.get("status") != "PASS":
        failures.append("private empirical attestation is not a passing private-profile record")
    expected = attestation.get("public_artifact_bindings", {})
    observed = {path: file_record(REPO_ROOT / path) for path in PUBLIC_ARTIFACTS}
    for path, record in observed.items():
        if not record["exists"]:
            failures.append(f"released aggregate artifact is missing: {path}")
        elif (expected.get(path) or {}).get("sha256") != record["sha256"]:
            failures.append(f"released aggregate artifact hash differs from private attestation: {path}")
    policy_path = REPO_ROOT / "config/stage8/scoring_policies.yaml"
    expected_policy = (attestation.get("configuration") or {}).get("scoring_policies", {})
    if not policy_path.is_file() or expected_policy.get("sha256") != sha256_file(policy_path):
        failures.append("released scoring-policy configuration differs from private attestation")
    return {
        "schema_id": "empirical_provenance_v1",
        "profile": "public",
        "status": "PASS" if not failures else "FAIL",
        "restricted_data_computation_rerun": False,
        "private_attestation": file_record(attestation_path),
        "released_aggregate_bindings": observed,
        "hard_failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("private", "public"), required=True)
    parser.add_argument("--stage8-root", type=Path, default=Path("runs/stage8-panel32"))
    parser.add_argument("--attestation", type=Path, default=Path("runs/stage8-panel32/audit/empirical_provenance.json"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--refresh-cached-source", help="Exact source SHA for the handover-authorized bounded cached discrepancy repair.")
    args = parser.parse_args()
    stage8_root = repo_path(args.stage8_root)
    attestation = repo_path(args.attestation)
    refresh = None
    if args.refresh_cached_source:
        if args.profile != "private":
            raise ValueError("cached refresh is confined to the private profile")
        refresh = refresh_cached_derivations(stage8_root, args.refresh_cached_source)
        write_json(stage8_root / "audit/derived_refresh.json", refresh)
    report = private_report(stage8_root) if args.profile == "private" else public_report(stage8_root, attestation)
    if refresh:
        report["bounded_cached_refresh"] = refresh
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, report)
    print(json.dumps({"status": report["status"], "profile": args.profile, "hard_failures": report["hard_failures"]}, indent=2))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
