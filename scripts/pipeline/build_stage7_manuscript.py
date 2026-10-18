#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
from pathlib import Path
import re
import shutil
import sys
from typing import Any

from scripts.pipeline.check_stage7a_signoff import (
    content_findings_inventory_errors,
    verify_content_findings,
    verify_source_hashes,
    verify_source_run_binding,
)
from scripts.pipeline_common import load_json, load_yaml, sha256_file, write_json

REQUIRED_QUANTITY_KEYS = {
    "stage6_full_atlas_rows",
    "stage9_exact_signed_atlas_rows",
    "stage9_exact_signed_nonzero_tier_change_cells",
    "stage9_exact_signed_max_tier_change_probability",
    "stage6_mc_rows",
    "stage6_mc_reps",
    "stage6_clinical_probe_rows",
    "stage6_clinical_tier_shift_count",
    "stage6_myh7_probe_rows",
    "stage6_myh7_tier_shift_count",
    "stage8_full_panel_gene_count",
    "stage8_full_panel_dyad_count",
    "stage8_excluded_gene_list",
    "stage8_variant_mle_disagree_count",
    "stage8_variant_mle_denominator",
    "stage8_variant_mle_disagree_fraction",
    "stage8_variant_anchor_chained_disagree_fraction",
    "stage8_clinvar_anchor_status",
}

FINDING_RESOLUTION_RULES = {
    "stage6_top_cells_two_regimes": ("sparse", "near-neutral"),
    "clinical_shift_gene_concentration": ("MYH7", "row-denominator"),
    "mc_parity_sampling_rule": ("200", "5,000"),
    "stage7b_numeric_registry": ("stage9_exact_signed_atlas_rows", "stage8_variant_mle"),
}

HISTORICAL_FINDING_SCOPES = {
    "stage6_top_cells_two_regimes": {
        "scope_id": "stage6_historical_positive_tier_atlas",
        "section_id": "tier_distortion",
        "superseding_result_id": "exact_signed_tier_atlas",
        "superseding_estimand_id": "signed_tavtigian_ep_base_2p08_v1",
    },
    "clinical_shift_gene_concentration": {
        "scope_id": "stage6_historical_clinical_probe_rows",
        "section_id": "clinical_overlap",
        "superseding_result_id": "stage6_stage8_clinical_overlay",
        "superseding_estimand_id": "full_panel_unique_comparison_tavtigian_tier_change",
    },
}
SIGNED_ATLAS_SUMMARY = Path("runs/stage9-exact-threshold-atlas/audit/summary.json")
STAGE8_PUBLICATION_STATUS = Path("runs/stage8-panel32/audit/publication_status.json")
RESULT_REGISTRY = Path("config/result_registry.yaml")
THRESHOLD_CONVENTION = "tavtigian_ep_base_2p08_exact_powers_v1"


def rendered_section_evidence(section: dict[str, Any]) -> tuple[str, set[str]]:
    """Only rendered blocks count: unused registry quantities are not prose evidence."""
    blocks = [block for block in section.get("blocks", []) if block.get("present") is True]
    text = "\n".join(str(block.get("markdown", "")) for block in blocks)
    refs = {ref for block in blocks for ref in block.get("quantity_refs", [])}
    return text, refs


def current_estimand_evidence(
    finding: dict[str, Any], sections: dict[str, dict[str, Any]], quantities: dict[str, Any], source_run: Path
) -> tuple[dict[str, Any], list[str]]:
    """Narrow supersession route; retain old reporting duties if old results are used.

    This does not resolve the historical scientific finding. It establishes that
    its estimand is not promoted in the current package, whose replacement must
    be linked through rendered quantity references and checked source contracts.
    Stage 7A separately hash-binds these contracts and rendered source sections.
    """
    scope = HISTORICAL_FINDING_SCOPES[finding["id"]]
    errors: list[str] = []
    evidence: dict[str, Any] = {"applicability": scope, "artifacts": []}

    def check(condition: bool, message: str) -> None:
        if not condition:
            errors.append(message)

    def read_contract(path: Path, *, yaml: bool = False) -> dict[str, Any]:
        if not path.is_file():
            errors.append(f"missing current-estimand contract: {path}")
            return {}
        evidence["artifacts"].append({"path": repo_relative(path), "sha256": sha256_file(path)})
        payload = load_yaml(path) if yaml else load_json(path)
        return payload if isinstance(payload, dict) else {}

    check(finding.get("applicability") == scope, "historical finding lacks the expected explicit applicability scope")
    section_id = scope["section_id"]
    result_id = scope["superseding_result_id"]
    section = sections.get(section_id, {})
    text, refs = rendered_section_evidence(section)
    check(
        section.get("stable_id") == section_id and section.get("section_id") == section_id,
        "current section identity mismatch",
    )
    check(result_id in section.get("result_ids", []), "current result ID is not represented by the source section")
    check(
        bool(text.strip()) and refs == set(section.get("quantity_refs", [])),
        "rendered section quantity references are absent or inconsistent",
    )
    registry = read_contract(RESULT_REGISTRY, yaml=True)
    check(registry.get("schema_id") == "result_registry_v1", "unsupported current result registry")
    result = registry.get("results", {}).get(result_id, {})
    check(
        section_id in result.get("representations", {}).get("sections", []),
        "registry does not link the current result to the section",
    )
    all_text = "\n".join(rendered_section_evidence(item)[0] for item in sections.values())
    all_refs = {ref for item in sections.values() for ref in rendered_section_evidence(item)[1]}
    expected: dict[str, tuple[Any, str]] = {}

    if finding["id"] == "stage6_top_cells_two_regimes":
        check(
            not any(ref == "stage6_full_atlas_rows" or ref.startswith("stage6_historical_parity_") for ref in all_refs),
            "historical Stage 6 atlas quantities remain promoted",
        )
        check(
            not re.search(r"stage\s*6[^.\n]{0,100}top[- ](?:cell|discordance)|top[- ]discordance", all_text, re.I),
            "historical top-cell claim remains in rendered prose",
        )
        summary = read_contract(SIGNED_ATLAS_SUMMARY)
        check(
            result.get("evidence_class") == "exact_finite_sum", "current atlas is not registered as exact finite sums"
        )
        check(
            str(SIGNED_ATLAS_SUMMARY) in result.get("source_artifacts", []),
            "registry lacks the signed-atlas summary source",
        )
        check(
            summary.get("schema_id") == "failure_atlas_summary_v1"
            and summary.get("status") == "PASS"
            and summary.get("hard_failures") == [],
            "signed-atlas source is not a passing summary",
        )
        check(
            summary.get("tier_contract_id") == scope["superseding_estimand_id"]
            and summary.get("threshold_convention_id") == THRESHOLD_CONVENTION,
            "signed-atlas threshold/estimand contract mismatch",
        )
        check(
            summary.get("rows", 0) > 0 and summary.get("ok_rows") == summary.get("rows"),
            "signed-atlas source has incomplete supported rows",
        )
        direction = summary.get("direction_summary", {})
        fields = {
            "nonzero_tier_change_cells": "nonzero_discordance_cells",
            "zero_tier_change_cells": "zero_discordance_cells",
            "upgrade_cells": "cells_with_upgrade_probability",
            "downgrade_cells": "cells_with_downgrade_probability",
            "both_direction_cells": "cells_with_both_upgrade_and_downgrade_probability",
            "max_tier_change_probability": "max_tier_discordance",
            "max_upgrade_probability": "max_upgrade_probability",
            "max_downgrade_probability": "max_downgrade_probability",
        }
        expected["stage9_exact_signed_atlas_rows"] = (summary.get("rows"), str(SIGNED_ATLAS_SUMMARY))
        expected.update(
            {
                f"stage9_exact_signed_{key}": (direction.get(field), str(SIGNED_ATLAS_SUMMARY))
                for key, field in fields.items()
            }
        )
    else:
        check(
            not any(ref.startswith(("stage6_clinical_", "stage6_myh7_")) for ref in all_refs),
            "historical clinical probe-row quantities remain promoted",
        )
        check("myh7" not in all_text.lower(), "historical MYH7 claim remains in rendered prose")
        status = read_contract(STAGE8_PUBLICATION_STATUS)
        check(result.get("evidence_class") == "clinical_overlay", "current clinical result registry class mismatch")
        check(
            str(STAGE8_PUBLICATION_STATUS) in result.get("source_artifacts", []),
            "registry lacks the full-panel publication status source",
        )
        check(
            status.get("schema_id") == "stage8_publication_status_v1"
            and status.get("status") == "PASS"
            and status.get("hard_fail_count") == 0,
            "full-panel publication contract is not PASS",
        )
        check(
            status.get("analysis_status") == "locked_full_panel_manuscript_assay"
            and status.get("allowed_use") == "manuscript_facing_empirical_assay"
            and status.get("manuscript_primary_table") == "target_policy_matrix",
            "full-panel assay is not the locked manuscript-primary analysis",
        )
        estimand = status.get("empirical_estimand", {})
        for key, value in {
            "analysis_run": "full_panel_stage8",
            "counting_unit": "unique_clinical_comparison",
            "primary_outcome_id": "tavtigian_tier_change",
            "primary_predicate_template": "mask_tier_flip_{policy}",
            "target_specific_eligibility": True,
            "threshold_convention_id": THRESHOLD_CONVENTION,
        }.items():
            check(estimand.get(key) == value, f"full-panel estimand mismatch: {key}")
        matrix = status.get("target_policy_matrix", {})
        check(matrix.get("analysis_run") == "full_panel_stage8", "target-policy matrix run mismatch")
        for prefix, policy in (("stage8_variant_mle", "MLE"), ("stage8_variant_anchor_chained", "anchor_chained")):
            row = matrix.get("variant_level", {}).get(policy, {})
            check(
                row.get("counting_unit") == "unique_clinical_comparison"
                and row.get("outcome_id") == "tavtigian_tier_change"
                and row.get("predicate") == f"mask_tier_flip_{policy}",
                f"target-policy row estimand mismatch: {policy}",
            )
            for suffix, field in (
                ("denominator", "n_admissible"),
                ("disagree_count", "n_disagree"),
                ("disagree_fraction", "fraction_disagree"),
            ):
                expected[f"{prefix}_{suffix}"] = (
                    row.get(field),
                    "runs/stage8-panel32/full_panel_stage8/summary/s2_policy.json",
                )

    check(set(expected) <= refs, "current primary quantities are not referenced by rendered source blocks")
    check(
        set(expected) <= set(result.get("quantity_keys", [])),
        "current primary quantities are absent from the result registry",
    )
    for key, (value, source_file) in expected.items():
        quantity = quantities.get(key, {})
        actual = quantity.get("value")
        matches = (
            isinstance(value, (int, float))
            and isinstance(actual, (int, float))
            and math.isclose(actual, value, rel_tol=0, abs_tol=1e-12)
        )
        check(matches and quantity.get("source_file") == source_file, f"current quantity/source mismatch: {key}")
        if finding["id"] == "stage6_top_cells_two_regimes":
            check(
                quantity.get("tier_contract_id") == scope["superseding_estimand_id"],
                f"current quantity tier contract mismatch: {key}",
            )
    evidence["result_id"] = result_id
    evidence["quantity_refs"] = sorted(expected)
    for path in [source_run / "quantities/quantities.json", *sorted((source_run / "reporter/sections").glob("*.json"))]:
        evidence["artifacts"].append({"path": repo_relative(path), "sha256": sha256_file(path)})
    return evidence, errors


def repo_relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(Path.cwd().resolve()))
    except ValueError:
        return str(path)


def require_stage7a_signed(review_root: Path, *, source_run: Path | None = None) -> dict[str, Any]:
    signoff_path = review_root / "audit" / "signoff.json"
    if not signoff_path.exists():
        raise SystemExit(f"Missing Stage 7A signoff: {signoff_path}")
    signoff = load_json(signoff_path)
    if signoff.get("status") != "PASS" or signoff.get("stage7a_signed_off") is not True:
        raise SystemExit(
            "Refusing Stage 7B package build until Stage 7A content signoff is PASS "
            f"(status={signoff.get('status')}, stage7a_signed_off={signoff.get('stage7a_signed_off')})."
        )
    source_hashes = verify_source_hashes(review_root, signoff)
    verify_content_findings(review_root, signoff)
    verify_source_run_binding(
        source_run if source_run is not None else Path(signoff.get("stage5", {}).get("root", ".")),
        signoff,
        source_hashes,
    )
    return signoff


def copy_file(source: Path, destination: Path) -> dict[str, Any]:
    if not source.exists():
        raise SystemExit(f"missing source artifact: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    return {
        "source": repo_relative(source),
        "path": repo_relative(destination),
        "bytes": destination.stat().st_size,
        "sha256": sha256_file(destination),
    }


def copy_dir(source: Path, destination: Path) -> dict[str, Any]:
    if not source.exists():
        raise SystemExit(f"missing source directory: {source}")
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination)
    file_count = sum(1 for path in destination.rglob("*") if path.is_file())
    return {
        "source": repo_relative(source),
        "path": repo_relative(destination),
        "file_count": file_count,
    }


def first_existing(paths: list[Path], *, label: str) -> Path:
    for path in paths:
        if path.exists():
            return path
    raise SystemExit(f"missing source artifact for {label}: " + ", ".join(repo_relative(path) for path in paths))


def result_id_coverage(source_run: Path) -> dict[str, Any]:
    figure_missing = []
    for path in sorted((source_run / "reporter" / "manifests").glob("*.json")):
        payload = load_json(path)
        if not payload.get("stable_id") or not payload.get("result_ids"):
            figure_missing.append(path.stem)

    section_missing = []
    for path in sorted((source_run / "reporter" / "sections").glob("*.json")):
        payload = load_json(path)
        if not payload.get("result_ids") or not payload.get("stable_id"):
            section_missing.append(path.stem)

    notebook_missing = []
    for path in sorted((source_run / "reporter" / "notebook_refs").glob("*.json")):
        payload = load_json(path)
        if not payload.get("result_ids"):
            notebook_missing.append(path.stem)

    return {
        "schema_id": "stage7b_result_id_coverage_v1",
        "status": "PASS" if not (figure_missing or section_missing or notebook_missing) else "FAIL",
        "figure_missing_result_ids": figure_missing,
        "section_missing_result_ids": section_missing,
        "notebook_missing_result_ids": notebook_missing,
    }


def validate_final_run(source_run: Path) -> tuple[dict[str, Any], list[str]]:
    failures: list[str] = []
    signoff = load_json(source_run / "audit" / "signoff.json")
    validation = load_json(source_run / "audit" / "validation.json")
    stray = load_json(source_run / "audit" / "stray_digits_report.json")
    quantities = load_json(source_run / "quantities" / "quantities.json")
    result_coverage = result_id_coverage(source_run)
    stage8_status = load_json(Path("runs/stage8-panel32/audit/publication_status.json"))
    html_text = (source_run / "document" / "walkthrough.html").read_text(encoding="utf-8")

    if signoff.get("status") != "PASS":
        failures.append("contract-check signoff is not PASS")
    if int(validation.get("hard_fail_count", 0)) != 0:
        failures.append("contract-check validation has hard failures")
    if int(stray.get("hard_fail_count", 0)) != 0:
        failures.append("contract-check stray-digit report has hard failures")
    if stage8_status.get("status") != "PASS":
        failures.append("Stage 8 publication status is not PASS")
    if result_coverage.get("status") != "PASS":
        failures.append("source run result-ID coverage is incomplete")

    missing_quantities = sorted(REQUIRED_QUANTITY_KEYS.difference(quantities))
    if missing_quantities:
        failures.append("missing required Stage 6/8 quantity keys: " + ", ".join(missing_quantities))

    if "Working document for internal review" in html_text:
        failures.append("rendered analytical package still contains internal-review subtitle")
    if "{TODO" in html_text or "TODO:" in html_text:
        failures.append("rendered analytical package contains unresolved TODO marker")

    return {
        "contract_check_signoff": signoff,
        "validation": validation,
        "stray_digits": stray,
        "quantity_count": len(quantities),
        "result_id_coverage": result_coverage,
        "stage8_publication_status": stage8_status,
    }, failures


def resolve_content_findings(
    *,
    review_root: Path,
    source_run: Path,
) -> tuple[dict[str, Any], list[str]]:
    findings_path = review_root / "audit" / "content_findings.json"
    findings = load_json(findings_path) if findings_path.exists() else {"findings": []}
    sections = {path.stem: load_json(path) for path in sorted((source_run / "reporter/sections").glob("*.json"))}
    clinical_text = rendered_section_evidence(sections.get("clinical_overlap", {}))[0]
    quantities_text = (source_run / "quantities" / "quantities.json").read_text(encoding="utf-8")
    quantities = load_json(source_run / "quantities/quantities.json")
    combined = clinical_text + "\n" + quantities_text

    failures: list[str] = content_findings_inventory_errors(findings)
    if not findings_path.exists() or not findings.get("findings"):
        failures.append("missing or empty Stage 7 content findings; rebuild the signed review")
    resolutions: list[dict[str, Any]] = []
    for finding in findings.get("findings", []):
        finding_id = str(finding.get("id", ""))
        required_terms = FINDING_RESOLUTION_RULES.get(finding_id)
        status = "unresolved"
        evidence: dict[str, Any] = {}
        applicability_errors: list[str] = []
        reason = "unknown finding ID; explicit review rule required"
        if finding_id in HISTORICAL_FINDING_SCOPES:
            section_id = HISTORICAL_FINDING_SCOPES[finding_id]["section_id"]
            section_text = rendered_section_evidence(sections.get(section_id, {}))[0]
            if all(term.lower() in section_text.lower() for term in required_terms):
                status = "resolved"
                reason = "historical finding addressed in its rendered source section"
            else:
                evidence, applicability_errors = current_estimand_evidence(finding, sections, quantities, source_run)
                if not applicability_errors:
                    status = "superseded_by_current_estimand"
                    reason = (
                        "Historical finding retained, not resolved by reporting: its Stage 6 estimand is not "
                        "promoted in the rendered package. The linked current estimand and quantity provenance "
                        "are verified in the recorded evidence."
                    )
                else:
                    reason = "historical reporting requirement remains applicable or current-estimand provenance is incomplete"
        elif required_terms is not None and all(term in combined for term in required_terms):
            status = "resolved"
            reason = "required reporting evidence present"
        passed = status != "unresolved"
        if not passed:
            failures.append(f"unresolved Stage 7 content finding: {finding_id}")
        resolutions.append(
            {
                "id": finding_id,
                "status": status,
                "reason": reason,
                "required_evidence_terms": list(required_terms or ()),
                "source_finding": finding.get("finding", ""),
                "original_finding": finding,
                "current_estimand_evidence": evidence,
                "applicability_failures": applicability_errors,
            }
        )

    payload = {
        "schema_id": "stage7b_content_findings_resolution_v1",
        "source": repo_relative(findings_path),
        "status": "PASS" if not failures else "FAIL",
        "finding_count": len(resolutions),
        "resolutions": resolutions,
    }
    return payload, failures


def build(args: argparse.Namespace) -> dict[str, Any]:
    review_root = Path(args.review_root)
    source_run = Path(args.source_run_root)
    out_root = Path(args.out_root)
    out_root.mkdir(parents=True, exist_ok=True)

    stage7a_signoff = require_stage7a_signed(review_root, source_run=source_run)
    final_run_evidence, failures = validate_final_run(source_run)
    content_resolution, content_failures = resolve_content_findings(
        review_root=review_root,
        source_run=source_run,
    )
    failures.extend(content_failures)

    copied = {
        "html": copy_file(
            source_run / "document" / "walkthrough.html",
            out_root / "document" / "analysis_package.html",
        ),
        "docx": copy_file(
            first_existing([source_run / "document" / "analysis_package.docx"], label="DOCX"),
            out_root / "document" / "analysis_package.docx",
        ),
        "pandoc_markdown": copy_file(
            first_existing(
                [source_run / "document" / "analysis_package.pandoc.md"],
                label="Pandoc markdown",
            ),
            out_root / "document" / "analysis_package.pandoc.md",
        ),
        "figures": copy_dir(source_run / "figures", out_root / "figures"),
        "quantities": copy_dir(source_run / "quantities", out_root / "quantities"),
        "reporter_sections": copy_dir(source_run / "reporter" / "sections", out_root / "tables" / "sections"),
    }

    write_json(out_root / "audit" / "content_findings_resolution.json", content_resolution)
    signoff = {
        "schema_id": "stage7b_analysis_package_signoff_v1",
        "status": "PASS" if not failures else "FAIL",
        "hard_fail_count": len(failures),
        "hard_failures": failures,
        "stage7a": {
            "review_root": repo_relative(review_root),
            "status": stage7a_signoff.get("status"),
            "stage7a_signed_off": stage7a_signoff.get("stage7a_signed_off"),
            "source_hashes": stage7a_signoff.get("source_hashes"),
        },
        "source_run": repo_relative(source_run),
        "final_run_evidence": final_run_evidence,
        "content_findings_resolution": repo_relative(out_root / "audit" / "content_findings_resolution.json"),
        "copied_artifacts": copied,
    }
    write_json(out_root / "audit" / "signoff.json", signoff)
    return signoff


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--review-root", default="runs/stage7-analysis-review")
    parser.add_argument("--source-run-root", default="runs/contract-check")
    parser.add_argument("--out-root", default="runs/stage7-analysis-package")
    args = parser.parse_args()
    signoff = build(args)
    if signoff.get("status") != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
