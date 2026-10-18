#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd

from scripts.pipeline.evidence_thresholds import (
    SIGNED_TAVTIGIAN_LR_CUTPOINTS,
    THRESHOLD_CONVENTION_ID,
)
from scripts.pipeline_common import load_json, load_yaml, sha256_file, write_json, write_text

SCHEMA_ID = "stage9b_manuscript_checks_signoff_v1"
POLICY_ORDER = (
    "MLE_CI_upper",
    "MLE",
    "MLE_CI_lower",
    "MLE_x2",
    "MLE_x0.5",
    "anchor_chained",
    "anchor_clinvar_only",
)
POLICY_LABELS = {
    "MLE": "Observed-row MLE target",
    "MLE_CI_upper": "Upper-bound observed-row target",
    "MLE_CI_lower": "Lower-bound observed-row target",
    "MLE_x0.5": "Half-MLE target",
    "MLE_x2": "Doubled-MLE target",
    "anchor_chained": "Dataset-derived gene/dyad anchor",
    "anchor_canonical_only": "Dataset-derived canonical-class anchor",
    "anchor_gene_pooled": "Dataset-derived gene-pooled anchor",
    "anchor_clinvar_only": "ClinVar external-anchor target",
}
POLICY_PROVENANCE = {
    "MLE": "same-row observed MLE",
    "MLE_CI_upper": "same-row conservative upper bound",
    "MLE_CI_lower": "same-row conservative lower bound",
    "MLE_x0.5": "same-row MLE multiplied by 0.5",
    "MLE_x2": "same-row MLE multiplied by 2",
    "anchor_chained": "dataset-derived gene/dyad anchor",
    "anchor_canonical_only": "dataset-derived canonical-class anchor",
    "anchor_gene_pooled": "dataset-derived gene-pooled anchor",
    "anchor_clinvar_only": "external ClinVar carrier anchor",
}
LEVEL_LABELS = {
    "variant_level": "variant level",
    "class_burden": "class-burden level",
}
DECOMPOSITION_ROWS = tuple(
    (level, policy, POLICY_LABELS[policy])
    for level in ("variant_level", "class_burden")
    for policy in POLICY_ORDER if policy != "anchor_clinvar_only"
)
CLINICAL_REPORTING = Path("artifacts/source/manuscript_public_v1/clinical_grid_reporting.json")
LEGACY_FORBIDDEN_PATTERNS = (
    ("policy matrix", re.compile(r"\bpolicy matrix\b", re.IGNORECASE)),
    ("target policy", re.compile(r"\btarget[- ]policy\b", re.IGNORECASE)),
    ("granularity", re.compile(r"\bgranularity\b", re.IGNORECASE)),
    ("probe rows", re.compile(r"\bprobe rows?\b", re.IGNORECASE)),
    ("canonical_headline", re.compile(r"\bcanonical_headline\b", re.IGNORECASE)),
    ("oracle", re.compile(r"\boracle\b", re.IGNORECASE)),
    ("Stage 8", re.compile(r"\bStage\s*8\b", re.IGNORECASE)),
    ("fixed hypothesis", re.compile(r"\bfixed hypothesis\b", re.IGNORECASE)),
    ("leaky", re.compile(r"\bleaky\b", re.IGNORECASE)),
    ("fixed-margin", re.compile(r"\bfixed-margin\b", re.IGNORECASE)),
)
DEFAULT_VOCABULARY_POLICY = Path("manuscript/controlled_vocabulary_policy.yaml")
REQUIRED_MAIN_PHRASES = (
    "selected-cell pointwise Wilson intervals",
    "ClinVar external-anchor target selection is non-estimable",
    "Raw log10 LR ratio extrema remain caveated",
    "formal validation layer",
    "target-OR selection rule",
    "variant and class-burden analysis levels",
    "Rowlands et al. (2024) observed-noncarrier endpoint formulation",
    "fixed-cutoff formulation",
    "We retain the carrier-conditional binomial likelihood used by PS4-LRCalc",
    "the algebra identifies the cutoff dependence itself",
    "The mixed-table validation argument is self-confirming",
    "The observed-row MLE target rule remains part of the target-rule sensitivity analysis",
    "PS4 evidence-assignment events",
    "PS4 can become a load-bearing evidence element",
    "Box 1",
    "conditional on a prespecified target odds ratio",
    "empirical relevance and stress-test analysis",
    "deliberately selected, high-contrast examples",
    "PS4 evidence overcall relative to the fixed-cutoff reference",
    "PS4 undercall",
    "cutoff shifts that leave assigned evidence strength unchanged",
    "final ACMG/AMP classification requires all evidence criteria and clinical context",
    "deliberately selected",
    "illustrative rather than representative",
    "not used to estimate rates",
    "Supplementary Methods S9",
    "Supplementary Table S9",
)
EXPECTED_THRESHOLDS = ("2.08", "4.3", "18.7", "350")
MATH_MARKDOWN_ARTIFACT = re.compile(r"(^|\s)(#{1,6}|={4,}|-{4,})(\s|$)")
VALID_TARGETS = ("DEFAULT", "JCE", "MEDRXIV", "RELEASE", "POSTED")
JCE_MAIN_WORD_LIMIT = 3000
JCE_ABSTRACT_WORD_LIMIT = 350
JCE_REFERENCE_LIMIT = 100
JCE_MAIN_FIGURE_LIMIT = 5
JCE_MAIN_TABLE_LIMIT = 5
WORD_PATTERN = re.compile(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)?")
DATA_CODE_SECTION = "Data and code availability"
AI_DECLARATION_SECTION = (
    "Declaration of generative AI and AI-assisted technologies in the manuscript preparation process"
)
PREPRINT_SECTION = "Preprint versioning and journal submission disclosure"
DATA_CODE_REQUIRED_PHRASES = (
    "Repository commit:",
    "Archive DOI:",
    "License:",
    "Restricted-data caveat:",
)
AI_REQUIRED_PHRASES = (
    "OpenAI",
    "AI-assisted content",
    "takes responsibility",
)
MEDRXIV_REQUIRED_PHRASES = (
    "preprint, not peer reviewed",
    "Preprint version/date:",
    "Supplement version:",
    "Preprint DOI:",
    "Preprint license:",
    "Published article link:",
    "Journal submission disclosure:",
)
MEDRXIV_DECLARATION_REQUIREMENTS = {
    "Funding": (),
    "Competing interests": (),
    "Ethics and consent": (
        "no new participant recruitment",
        "no individual-level UK Biobank data",
    ),
    "Trial registration": ("Not applicable",),
    "Author contributions": ("Chey Loveday",),
    "Acknowledgements": ("AstraZeneca UK Ltd",),
    "Clinical use statement": (
        "does not provide variant-specific clinical classifications",
        "not a substitute for disease-specific ACMG/AMP specifications",
    ),
}
SUBMISSION_PLACEHOLDER = re.compile(r"\[[A-Z][A-Z0-9 _/-]{2,}\]")
RELEASE_UNRESOLVED_MARKERS = (
    (
        "bracketed_confirmation",
        re.compile(
            r"\[(?:AUTHOR|PUBLIC|INSTITUTION|REPOSITORY|ARCHIVE|EMAIL|DOI|CONFIRMATION)[^\]]*\]",
            re.IGNORECASE,
        ),
    ),
    ("author_confirmation", re.compile(r"\bauthor confirmation required\b", re.IGNORECASE)),
    ("draft_contribution", re.compile(r"\bdraft CRediT statement\b", re.IGNORECASE)),
    ("release_approval_pending", re.compile(r"\bfinal author release approval:\s*pending\b", re.IGNORECASE)),
)
POSTED_UNRESOLVED_MARKERS = (
    (
        "private_repository",
        re.compile(r"\brepository is private\b|\bprivate during final", re.IGNORECASE),
    ),
    ("future_publication", re.compile(r"\bwill be made public\b", re.IGNORECASE)),
)
NEGATIVE_POSTURE_PATTERNS = (
    (
        "paper_is_not",
        re.compile(
            r"(?m)(?:^|(?<=[.!?])\s+)(?:This|The present) "
            r"(?:paper|manuscript|analysis) (?:is not|does not)\b"
        ),
    ),
    (
        "defensive_it_is_not",
        re.compile(r"(?m)(?:^|(?<=[.!?])\s+)It is not (?:a reason|a new|a broad)\b"),
    ),
    (
        "defensive_it_does_not",
        re.compile(r"(?m)(?:^|(?<=[.!?])\s+)It does not (?:compare|validate|reject)\b"),
    ),
    (
        "defect_is_not_objective",
        re.compile(r"(?m)(?:^|(?<=[.!?])\s+)The defect (?:identified here )?is not\b"),
    ),
    (
        "analyses_do_not_estimate",
        re.compile(r"(?m)(?:^|(?<=[.!?])\s+)These analyses do not estimate\b"),
    ),
)
RELEASE_PENDING_PATTERNS = (
    ("pending_value", re.compile(r"\bpending\b", re.IGNORECASE)),
    ("not_available_placeholder", re.compile(r"\bnot available at initial preprint posting\b", re.IGNORECASE)),
    (
        "redistribution_pending",
        re.compile(
            r"\b(?:final redistribution review pending|pending final redistribution review)\b",
            re.IGNORECASE,
        ),
    ),
)
VALID_FIGURE_OUTPUT_EXTENSIONS = {".png", ".tif", ".tiff", ".pdf", ".svg"}
SOURCE_FIGURE_ROOT = Path("runs/contract-check/figures")
TAVTIGIAN_LR_CUTPOINTS = SIGNED_TAVTIGIAN_LR_CUTPOINTS
FIGURE5_GRID_PREVIEW_MD = Path("manuscript/figures/main_redesign_v2/figure5_supplementary_table_s9_preview.md")
FIGURE5_GRID_PREVIEW_JSON = Path("manuscript/figures/main_redesign_v2/figure5_supplementary_table_s9_preview.json")
EXACT_ATLAS_PATH = Path("runs/stage9-exact-threshold-atlas/exact/full_exact.csv")


def repo_relative(path: Path, *, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def target_audit_root(out_root: Path, target: str) -> Path:
    if target.upper() == "DEFAULT":
        return out_root / "audit"
    return out_root / target.lower() / "audit"


def write_signoff_files(
    out_root: Path,
    audit_root: Path,
    target: str,
    signoff: dict[str, Any],
    *,
    mirror_audit_root: bool = False,
) -> None:
    canonical_audit_root = target_audit_root(out_root, target)
    canonical_audit_root.mkdir(parents=True, exist_ok=True)
    write_json(canonical_audit_root / "signoff.json", signoff)
    target_specific_audit_root = out_root / target.lower() / "audit"
    target_specific_audit_root.mkdir(parents=True, exist_ok=True)
    write_json(target_specific_audit_root / "signoff.json", signoff)
    if mirror_audit_root and audit_root != canonical_audit_root:
        audit_root.mkdir(parents=True, exist_ok=True)
        write_json(audit_root / "signoff.json", signoff)


def configured_main_source(
    target: str,
    *,
    versions_manifest_path: Path,
) -> Path | None:
    if target == "RELEASE" or not versions_manifest_path.exists():
        return None
    payload = load_yaml(versions_manifest_path)
    matches = [
        Path(str(item["main_source"]))
        for item in payload.get("versions", [])
        if str(item.get("stage9_target", "")).upper() == target
    ]
    if len(matches) > 1:
        raise ValueError(f"multiple manuscript sources are configured for target {target}")
    return matches[0] if matches else None


def resolve_target_main_source(
    *,
    target: str,
    explicit_source: str | None,
    manifest_source: str,
    versions_manifest_path: Path,
) -> tuple[Path, list[dict[str, Any]]]:
    configured = configured_main_source(
        target,
        versions_manifest_path=versions_manifest_path,
    )
    resolved = Path(explicit_source) if explicit_source else configured or Path(manifest_source)
    failures: list[dict[str, Any]] = []
    if explicit_source and configured and resolved.resolve() != configured.resolve():
        failures.append(
            {
                "check": "target_source_routing",
                "target": target,
                "configured_source": configured.as_posix(),
                "requested_source": resolved.as_posix(),
                "message": "explicit manuscript source does not match the configured target source",
            }
        )
    return resolved, failures


def format_fraction(value: Any) -> str:
    if value is None:
        return "non-estimable"
    fraction = float(value)
    pct = fraction * 100.0
    if pct == 0:
        return "0.0%"
    if pct < 1:
        return f"{pct:.2f}%"
    return f"{pct:.1f}%"


def build_target_rule_rows(publication_status: dict[str, Any]) -> list[dict[str, Any]]:
    matrix = publication_status["target_policy_matrix"]
    common_support = matrix.get("common_support", {})
    rows: list[dict[str, Any]] = []
    for level in ("variant_level", "class_burden"):
        level_payload = matrix[level]
        common_level = common_support.get(level, {})
        common_by_policy = common_level.get("by_policy", {})
        for policy in POLICY_ORDER:
            item = level_payload[policy]
            n_admissible = int(item.get("n_admissible", 0))
            n_disagree = int(item.get("n_disagree", 0))
            fraction = item.get("fraction_disagree")
            estimable = n_admissible > 0 and fraction is not None
            common_item = common_by_policy.get(policy, {})
            n_common = int(common_item.get("n_admissible", 0))
            n_common_disagree = int(common_item.get("n_disagree", 0))
            common_fraction = common_item.get("fraction_disagree")
            rows.append(
                {
                    "analysis_level": LEVEL_LABELS[level],
                    "source_analysis_level": level,
                    "target_rule": POLICY_LABELS[policy],
                    "source_policy": policy,
                    "target_provenance": POLICY_PROVENANCE[policy],
                    "analysis_run": matrix.get("analysis_run", "full_panel_stage8"),
                    "counting_unit": matrix.get("counting_unit", "unique_clinical_comparison"),
                    "outcome_id": matrix.get("outcome_id", "tavtigian_tier_change"),
                    "predicate": item.get("predicate", f"mask_tier_flip_{policy}"),
                    "threshold_convention_id": matrix.get("threshold_convention_id", THRESHOLD_CONVENTION_ID),
                    "n_disagree": n_disagree,
                    "n_admissible": n_admissible,
                    "fraction_disagree": fraction,
                    "display": (
                        f"{n_disagree:,} / {n_admissible:,} = {format_fraction(fraction)}"
                        if estimable
                        else "non-estimable"
                    ),
                    "estimable": estimable,
                    "n_common_support": n_common,
                    "n_common_disagree": n_common_disagree,
                    "common_fraction_disagree": common_fraction,
                    "common_support_estimable": n_common > 0 and common_fraction is not None,
                }
            )
    return rows


def target_rule_markdown(rows: list[dict[str, Any]]) -> str:
    lines = [
        "| Analysis level | Target-OR selection rule | Tier changes / eligible | Fraction | Tier changes on common support |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for row in rows:
        if row["estimable"]:
            ratio = f"{row['n_disagree']:,} / {row['n_admissible']:,}"
            fraction = format_fraction(row["fraction_disagree"])
        else:
            ratio = "non-estimable"
            fraction = "non-estimable"
        common_ratio = (
            f"{row['n_common_disagree']:,} / {row['n_common_support']:,}"
            if row["common_support_estimable"]
            else "non-estimable"
        )
        lines.append(f"| {row['analysis_level']} | {row['target_rule']} | {ratio} | {fraction} | {common_ratio} |")
    return "\n".join(lines) + "\n"


def component_display(target_count: int, comparator_count: int) -> str:
    if target_count and comparator_count:
        return f"mixed ({target_count} pathogenic-enrichment, {comparator_count} lower-OR comparator)"
    if target_count:
        return f"pathogenic-enrichment cutoff ({target_count} pathogenic-enrichment)"
    if comparator_count:
        return f"lower-OR comparator cutoff ({comparator_count} lower-OR comparator)"
    return "none"


def build_decomposition_rows(endpoint_decomposition: dict[str, Any]) -> list[dict[str, Any]]:
    run_payload = endpoint_decomposition["by_run"]["full_panel_stage8"]
    rows: list[dict[str, Any]] = []
    for level, policy, label in DECOMPOSITION_ROWS:
        item = run_payload[level]["by_policy"][policy]
        counts = item.get("dominance_counts_tier_flip", {})
        target_count = int(counts.get("target_component", 0))
        comparator_count = int(counts.get("neutral_component", 0))
        disagreements = int(item.get("stored_tier_flip_count", 0))
        rows.append(
            {
                "analysis_level": LEVEL_LABELS[level],
                "source_analysis_level": level,
                "target_rule": label,
                "source_policy": policy,
                "analysis_run": "full_panel_stage8",
                "counting_unit": "unique_clinical_comparison",
                "outcome_id": "tavtigian_tier_change",
                "predicate": f"mask_tier_flip_{policy}",
                "threshold_convention_id": THRESHOLD_CONVENTION_ID,
                "disagreements": disagreements,
                "target_component": target_count,
                "comparator_component": comparator_count,
                "dominant_component": component_display(target_count, comparator_count),
                "identity_failures": int(item.get("decomposition_identity_failure_count", 0)),
                "stored_value_mismatches": int(item.get("stored_value_mismatch_count", 0)),
            }
        )
    return rows


def validate_empirical_estimand_contract(
    publication_status: dict[str, Any],
    endpoint_decomposition: dict[str, Any],
) -> list[dict[str, Any]]:
    """Require all manuscript-facing empirical artifacts to use one estimand."""
    failures: list[dict[str, Any]] = []
    estimand = publication_status.get("empirical_estimand", {})
    expected = {
        "primary_outcome_id": "tavtigian_tier_change",
        "primary_predicate_template": "mask_tier_flip_{policy}",
        "analysis_run": "full_panel_stage8",
        "counting_unit": "unique_clinical_comparison",
        "threshold_convention_id": THRESHOLD_CONVENTION_ID,
    }
    for field, value in expected.items():
        if estimand.get(field) != value:
            failures.append(
                {
                    "check": "empirical_estimand_contract",
                    "field": field,
                    "expected": value,
                    "actual": estimand.get(field),
                    "message": "publication-status empirical estimand does not match the manuscript contract",
                }
            )

    matrix = publication_status.get("target_policy_matrix", {})
    for level in ("variant_level", "class_burden"):
        for policy, row in matrix.get(level, {}).items():
            expected_predicate = f"mask_tier_flip_{policy}"
            if row.get("predicate") != expected_predicate:
                failures.append(
                    {
                        "check": "empirical_estimand_contract",
                        "analysis_level": level,
                        "policy": policy,
                        "expected": expected_predicate,
                        "actual": row.get("predicate"),
                        "message": "target-rule row does not use the primary tier-change predicate",
                    }
                )

    convention = endpoint_decomposition.get("decomposition_convention", {})
    if convention.get("primary_outcome") != "stored_tier_flip":
        failures.append(
            {
                "check": "empirical_estimand_contract",
                "field": "decomposition.primary_outcome",
                "actual": convention.get("primary_outcome"),
                "message": "endpoint decomposition is not attributed over tier-change events",
            }
        )
    if convention.get("threshold_convention_id") != THRESHOLD_CONVENTION_ID:
        failures.append(
            {
                "check": "empirical_estimand_contract",
                "field": "decomposition.threshold_convention_id",
                "actual": convention.get("threshold_convention_id"),
                "message": "endpoint decomposition uses a different threshold convention",
            }
        )
    return failures


def decomposition_markdown(rows: list[dict[str, Any]]) -> str:
    lines = [
        "| Analysis level | Target-OR selection rule | Tier changes | Pathogenic-enrichment cutoff | Lower-OR comparator cutoff |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for row in rows:
        lines.append(
            f"| {row['analysis_level']} | {row['target_rule']} | "
            f"{row['disagreements']:,} | {row['target_component']:,} | {row['comparator_component']:,} |"
        )
    return "\n".join(lines) + "\n"


def format_probability(value: Any) -> str:
    probability = float(value)
    return f"{probability:.4f}"


def build_exact_atlas_rows(
    exact_atlas: pd.DataFrame, *, truth: str | None = None, limit: int = 12
) -> list[dict[str, Any]]:
    rows = exact_atlas.loc[exact_atlas["status"].eq("ok")].copy()
    if truth is not None:
        rows = rows.loc[rows["truth"].eq(truth)].copy()
    rows = rows.sort_values(
        ["pr_tier_discordant", "pr_tier_plug_gt_fixed", "cell_id"],
        ascending=[False, False, True],
        kind="mergesort",
    ).head(limit)
    fields = (
        "cell_id",
        "grid_id",
        "N1",
        "N2",
        "n",
        "x",
        "truth",
        "median_ratio",
        "pr_tier_discordant",
        "pr_tier_plug_gt_fixed",
        "pr_tier_plug_lt_fixed",
    )
    return [{field: row[field] for field in fields} for _, row in rows.iterrows()]


def exact_atlas_markdown(rows: list[dict[str, Any]]) -> str:
    lines = [
        "**Panel A. Cell design.**",
        "",
        "| Cell | Cohort geometry | N1 | N2 | Carriers n | Target OR x |",
        "| ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    truth_labels = {
        "alt_fixed": "fixed target",
        "null_pi": "neutral",
    }
    for rank, row in enumerate(rows, 1):
        lines.append(
            f"| {rank} | {str(row['grid_id']).replace('_', ' ')} | "
            f"{int(row['N1']):,} | {int(row['N2']):,} | "
            f"{int(row['n']):,} | {float(row['x']):g} |"
        )
    lines.extend(
        [
            "",
            "**Panel B. Exact tier-change results.**",
            "",
            "| Cell | Truth regime | Median implemented/fixed LR | Any tier change | Upgrade | Downgrade |",
            "| ---: | --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for rank, row in enumerate(rows, 1):
        lines.append(
            f"| {rank} | {truth_labels.get(str(row['truth']), row['truth'])} | "
            f"{float(row['median_ratio']):.4f} | "
            f"{format_probability(row['pr_tier_discordant'])} | "
            f"{format_probability(row['pr_tier_plug_gt_fixed'])} | "
            f"{format_probability(row['pr_tier_plug_lt_fixed'])} |"
        )
    return "\n".join(lines) + "\n"


def build_full_decomposition_rows(
    endpoint_decomposition: dict[str, Any],
) -> list[dict[str, Any]]:
    run_payload = endpoint_decomposition["by_run"]["full_panel_stage8"]
    rows: list[dict[str, Any]] = []
    for level in ("variant_level", "class_burden"):
        by_policy = run_payload[level]["by_policy"]
        for policy in POLICY_ORDER:
            item = by_policy[policy]
            counts = item.get("dominance_counts_tier_flip", {})
            target_count = int(counts.get("target_component", 0))
            comparator_count = int(counts.get("neutral_component", 0))
            rows.append(
                {
                    "analysis_level": LEVEL_LABELS[level],
                    "target_rule": POLICY_LABELS[policy],
                    "tier_changes": int(item.get("stored_tier_flip_count", 0)),
                    "target_component": target_count,
                    "comparator_component": comparator_count,
                    "dominant_component": component_display(target_count, comparator_count),
                    "identity_failures": int(item.get("decomposition_identity_failure_count", 0)),
                    "stored_value_mismatches": int(item.get("stored_value_mismatch_count", 0)),
                }
            )
    return rows


def full_decomposition_markdown(rows: list[dict[str, Any]]) -> str:
    lines = [
        "**Panel A. Tier-change attribution counts.**",
        "",
        "| Analysis level | Target-OR selection rule | Tier changes | Pathogenic-enrichment cutoff | Lower-OR comparator cutoff |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for row in rows:
        lines.append(
            f"| {row['analysis_level']} | {row['target_rule']} | "
            f"{row['tier_changes']:,} | {row['target_component']:,} | "
            f"{row['comparator_component']:,} |"
        )
    lines.extend(
        [
            "",
            "**Panel B. Component balance and replay validation.**",
            "",
            "| Analysis level | Target-OR selection rule | Component balance | Identity failures | Stored-value mismatches |",
            "| --- | --- | --- | ---: | ---: |",
        ]
    )
    for row in rows:
        target_count = int(row["target_component"])
        comparator_count = int(row["comparator_component"])
        if target_count and comparator_count:
            dominant = "mixed"
        elif target_count:
            dominant = "pathogenic-enrichment cutoff"
        elif comparator_count:
            dominant = "lower-OR comparator cutoff"
        else:
            dominant = "none"
        lines.append(
            f"| {row['analysis_level']} | {row['target_rule']} | "
            f"{dominant} | "
            f"{row['identity_failures']:,} | {row['stored_value_mismatches']:,} |"
        )
    return "\n".join(lines) + "\n"


def beta_tail_markdown(beta_tail: dict[str, Any]) -> str:
    summary = beta_tail["summary"]
    rows = (
        ("Audited records", summary["audited_records"]),
        ("Single-tail underflow records", summary["single_tail_underflow_records"]),
        (
            "Raw LR-fold records censored or numerically mismatched",
            summary["censored_or_mismatched_fold_records"],
        ),
        (
            "Tavtigian tier or tier-change mismatches",
            summary["tier_or_tier_change_mismatch_records"],
        ),
        (
            "Clipped evidence-point diagnostic mismatches",
            summary["mask_clipped_disagree_mismatch_records"],
        ),
        ("Hard failures", beta_tail["hard_fail_count"]),
    )
    lines = ["| Numerical validation metric | Count |", "| --- | ---: |"]
    lines.extend(f"| {label} | {int(value):,} |" for label, value in rows)
    return "\n".join(lines) + "\n"


def frozen_public_clinical_table() -> tuple[str, int, int]:
    """Read only hash-bound publication text when private previews are absent."""
    path = Path("runs/stage9-manuscript-checks/tables/clinical_endpoint_grid.md")
    manifest = load_json(Path("PUBLIC_RELEASE_MANIFEST.json"))
    if manifest.get("selection_policy") == "scripts.release.export_public_repo.include_path/v1":
        if manifest.get("schema_id") != "ps4_lrcalc_public_export_manifest_v1" or manifest.get("visibility_at_creation") != "private":
            raise ValueError("frozen clinical publication text requires the exact export policy")
    else:
        from scripts.release.publication_contract import verify_frozen_export
        verify_frozen_export(Path.cwd(), manifest)
    records = [r for r in manifest.get("files", []) if r.get("path") == path.as_posix()]
    if len(records) != 1 or not path.is_file() or path.stat().st_size != records[0].get("bytes") or sha256_file(path) != records[0].get("sha256"):
        raise ValueError("frozen clinical publication text is missing or differs from its hash")
    text = path.read_text()
    definitions = text.split("**Panel A. Grid definitions.**",1)[1].split("**Panel B. Complete cell counts.**",1)[0]
    identities = text.split("**Panel C. Source identity and target rule.**",1)[1].split("**Panel D. Source counts and target placement.**",1)[0]
    cells = set(re.findall(r"(?m)^\| ([A-I]) \|", definitions))
    examples = set(re.findall(r"Figure 5 [A-I]\.\d+", identities))
    if cells != set("ABCDEFGHI") or len(examples) < 9:
        raise ValueError("frozen clinical publication text lacks its complete grid/examples")
    return text.strip()+"\n", len(cells), len(examples)


def clinical_endpoint_grid_markdown(preview_md_path: Path = FIGURE5_GRID_PREVIEW_MD) -> str:
    if not preview_md_path.with_suffix(".json").is_file():
        if preview_md_path.resolve() != FIGURE5_GRID_PREVIEW_MD.resolve():
            raise FileNotFoundError("custom clinical preview is missing; frozen publication substitution refused")
        return frozen_public_clinical_table()[0]
    preview = build_clinical_endpoint_grid_payload(preview_md_path.with_suffix(".json"))
    summaries = list(preview["full_cell_summaries"])
    selected = list(preview["selected_rows"])
    lines = [
        "Displayed trajectories are deliberately selected, high-contrast examples; they are illustrative rather than representative and are not used to estimate rates.",
        "",
        *clinical_selection_markdown(preview.get("reporting", {})),
        "#### Full cell summaries",
        "",
        "**Panel A. Grid definitions.**",
        "",
        "| Panel | Threshold proximity | Target placement |",
        "| --- | --- | --- |",
    ]
    for row in summaries:
        lines.append(f"| {row['panel']} | {row['threshold_proximity_label']} | {row['target_placement_label']} |")
    lines.extend(
        [
            "",
            "**Panel B. Complete cell counts.**",
            "",
            "| Panel | Target-rule evaluations | Unique source rows | Tier shifts | Overcalls | Undercalls | Assigned strength unchanged |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for row in summaries:
        lines.append(
            f"| {row['panel']} | {int(row['policy_evaluations']):,} | "
            f"{int(row['unique_source_rows']):,} | {int(row['tier_shifts']):,} | "
            f"{int(row['overcalls']):,} | {int(row['undercalls']):,} | "
            f"{int(row['assigned_strength_unchanged']):,} |"
        )
    lines.extend(
        [
            "",
            "#### Selected displayed rows",
            "",
            "**Panel C. Source identity and target rule.**",
            "",
            "| Selected row | Analysis level | Target-OR selection rule |",
            "| --- | --- | --- |",
        ]
    )
    for row in selected:
        target_rule = manuscript_target_rule_label(str(row["target_rule"]))
        lines.append(f"| {row['anonymized_row_id']} | {row['analysis_level']} | {target_rule} |")
    lines.extend(
        [
            "",
            "**Panel D. Source counts and target placement.**",
            "",
            "| Selected row | Case carriers | Control carriers | Observed OR | Target OR | Target gap log2 |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for row in selected:
        # Round only the displayed gap, matching Figure 5's preview formatter;
        # exact MLE equality can otherwise appear as a misleading '-0.00'.
        gap_display = round(float(row["target_gap_log2"]), 2) or 0.0
        lines.append(
            f"| {row['anonymized_row_id']} | {int(row['case_carriers']):,} | "
            f"{int(row['control_carriers']):,} | {float(row['observed_or']):.3g} | "
            f"{float(row['target_or']):.3g} | {gap_display:.2f} |"
        )
    lines.extend(
        [
            "",
            "**Panel E. Score movement and clinical role.**",
            "",
            "| Selected row | Fixed LR | Implemented LR | Threshold proximity | Tier delta | Role |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for row in selected:
        lines.append(
            f"| {row['anonymized_row_id']} | {row['fixed_lr']} | "
            f"{row['implemented_lr']} | {row.get('threshold_proximity_display', format(float(row['threshold_proximity']), '.3g'))} | "
            f"{int(row['tier_delta'])} | {row['trajectory_role']} |"
        )
    if preview.get("reporting"):
        lines.extend(["", "LR cells marked 'unstable' are censored under the retained numerical audit's single-tail underflow or magnitude-mismatch flags. This applies consistently to every flagged displayed tail; source values remain in the audit. Unflagged magnitudes are retained, including very small LRs. Tier assignments and the displayed Figure 5 trajectories are unchanged."])
    return "\n".join(lines).strip() + "\n"


def clinical_selection_markdown(reporting: dict[str, Any]) -> list[str]:
    if not reporting:
        return []
    lines = ["**Selection from Table 2 to Figure 5.**", "",
             "| Selection step | Evaluations retained | Tier changes retained | Evaluations excluded at step | Tier changes excluded at step |",
             "| --- | ---: | ---: | ---: | ---: |"]
    for step in reporting["selection"]["steps"]:
        lines.append(f"| {step['label']} | {step['evaluations']:,} | {step['tier_changes']:,} | {step['excluded_evaluations']:,} | {step['excluded_tier_changes']:,} |")
    return lines + ["", "Exclusions are sequential: the finite-score gate is applied after the class filter, so rows are counted once. These are target-rule evaluations; the same source comparison may occur under several rules.", ""]


def build_clinical_endpoint_grid_payload(
    preview_json_path: Path = FIGURE5_GRID_PREVIEW_JSON,
) -> dict[str, Any]:
    if not preview_json_path.is_file():
        if preview_json_path.resolve() != FIGURE5_GRID_PREVIEW_JSON.resolve():
            raise FileNotFoundError("custom clinical preview is missing; frozen publication substitution refused")
        _, cells, examples = frozen_public_clinical_table()
        return {"schema_id":"stage9b_clinical_endpoint_grid_table_v1", "source":"runs/stage9-manuscript-checks/tables/clinical_endpoint_grid.md", "selection_note":"Displayed trajectories are deliberately selected, high-contrast examples; they are illustrative rather than representative and are not used to estimate rates.", "full_cell_summaries":[], "selected_rows":[], "cell_count":cells, "selected_row_count":examples, "public_frozen_publication_text":True}
    preview = load_json(preview_json_path)
    full_cell_summaries = list(preview.get("full_cell_summaries", []))
    selected_rows = [
        {
            **row,
            "target_rule": manuscript_target_rule_label(str(row.get("target_rule", ""))),
        }
        for row in preview.get("selected_rows", [])
    ]
    reporting: dict[str, Any] = {}
    if preview_json_path.resolve() == FIGURE5_GRID_PREVIEW_JSON.resolve() and CLINICAL_REPORTING.is_file():
        reporting = load_json(CLINICAL_REPORTING)
        if reporting.get("schema_id") != "ps4_clinical_grid_reporting_v1" or reporting.get("preview_sha256") != sha256_file(preview_json_path):
            raise ValueError("Clinical reporting decisions differ from their frozen preview")
        from scripts.pipeline.reconcile_publication_selection import publication_display, validate_publication_row_fields
        baseline = Path("artifacts/source/manuscript_public_v1/clinical_grid_reporting_baseline.md")
        receipts = [item for item in reporting["inputs"] if item["path"] == baseline.as_posix()]
        if len(receipts) != 1 or sha256_file(baseline) != receipts[0]["sha256"] or publication_display(baseline) != reporting["frozen_publication_display"]:
            raise ValueError("Clinical reporting display differs from its retained publication baseline")
        selected_rows = [dict(row) for row in reporting["publication_rows"]]
        validate_publication_row_fields(baseline, selected_rows)
        by_id = {row["anonymized_row_id"]: row for row in selected_rows}
        if set(reporting["frozen_publication_display"]) != set(by_id):
            raise ValueError("Clinical reporting display does not cover the frozen examples")
        for row_id, display in reporting["frozen_publication_display"].items():
            by_id[row_id].update(display)
        for decision in reporting["censored_cells"]:
            row = by_id[decision["row"]]
            field = decision["field"]
            if field not in {"fixed_lr", "implemented_lr"} or row[field] != decision["original_display"]:
                raise ValueError("Clinical censoring decision differs from the selected cell")
            row[field] = "unstable"
    return {
        "schema_id": "stage9b_clinical_endpoint_grid_table_v1",
        "source": preview_json_path.as_posix(),
        "selection_note": (
            "Displayed trajectories are deliberately selected, high-contrast examples; "
            "they are illustrative rather than representative and are not used to estimate rates."
        ),
        "full_cell_summaries": full_cell_summaries,
        "selected_rows": selected_rows,
        "cell_count": len(full_cell_summaries),
        "selected_row_count": len(selected_rows),
        "reporting": reporting,
    }


def manuscript_target_rule_label(label: str) -> str:
    """Normalize renderer shorthand to manuscript-facing target-rule labels."""
    return {
        "observed MLE": POLICY_LABELS["MLE"],
        "upper-bound observed": POLICY_LABELS["MLE_CI_upper"],
        "lower-bound observed": POLICY_LABELS["MLE_CI_lower"],
        "doubled MLE": POLICY_LABELS["MLE_x2"],
        "half MLE": POLICY_LABELS["MLE_x0.5"],
        "chained anchor": POLICY_LABELS["anchor_chained"],
        "canonical-class anchor": POLICY_LABELS["anchor_canonical_only"],
        "gene-pooled anchor": POLICY_LABELS["anchor_gene_pooled"],
    }.get(label, label)


def source_record(path: Path, *, root: Path) -> dict[str, Any]:
    return {
        "path": repo_relative(path, root=root),
        "exists": path.exists(),
        "sha256": sha256_file(path) if path.exists() else None,
        "bytes": path.stat().st_size if path.exists() else None,
    }


def validate_placements(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for kind in ("figures", "tables"):
        for item in manifest.get(kind, []):
            placement = item.get("placement")
            if placement not in {"main", "supplement"}:
                failures.append(
                    {
                        "check": "placement",
                        "kind": kind,
                        "id": item.get("id"),
                        "message": f"placement must be main or supplement, got {placement!r}",
                    }
                )
    for kind in ("figures", "tables"):
        numbers = sorted(
            int(item["display_number"]) for item in manifest.get(kind, []) if item.get("placement") == "main"
        )
        expected = list(range(1, len(numbers) + 1))
        if numbers != expected:
            failures.append(
                {
                    "check": "numbering",
                    "kind": kind,
                    "message": f"main {kind} numbering is {numbers}, expected {expected}",
                }
            )
    return failures


def resolve_repo_path(path: str | Path, *, root: Path) -> Path:
    value = Path(path)
    return value if value.is_absolute() else root / value


def figure_package_records(package_manifest_path: Path) -> dict[str, dict[str, Any]]:
    package_payload = load_json(package_manifest_path) if package_manifest_path.exists() else {}
    return {
        str(record.get("manifest_id")): record
        for record in package_payload.get("figures", [])
        if isinstance(record, dict)
    }


def validate_vector_figure_output(
    *,
    item: dict[str, Any],
    record: dict[str, Any],
    package_manifest_path: Path,
    root: Path,
) -> list[dict[str, Any]]:
    vector_output_file = item.get("vector_output_file")
    if not vector_output_file:
        return []
    figure_id = str(item.get("id"))
    vector_output_path = resolve_repo_path(str(vector_output_file), root=root)
    expected_vector_path = repo_relative(vector_output_path, root=root)
    vector_record = record.get("vector_output", {})
    failures: list[dict[str, Any]] = []
    if vector_output_path.suffix.lower() not in {".pdf", ".svg"}:
        failures.append(
            {
                "check": "figure_package",
                "id": figure_id,
                "path": expected_vector_path,
                "message": "declared vector output must be PDF or SVG",
            }
        )
        return failures
    if not vector_output_path.exists() or vector_output_path.stat().st_size == 0:
        failures.append(
            {
                "check": "figure_package",
                "id": figure_id,
                "path": expected_vector_path,
                "message": "declared vector output is missing or empty",
            }
        )
        return failures
    if vector_record.get("path") != expected_vector_path:
        failures.append(
            {
                "check": "figure_package",
                "id": figure_id,
                "path": repo_relative(package_manifest_path, root=root),
                "message": "figure package manifest vector path is stale",
            }
        )
    if vector_record.get("sha256") != sha256_file(vector_output_path):
        failures.append(
            {
                "check": "figure_package",
                "id": figure_id,
                "path": expected_vector_path,
                "message": "figure package manifest vector hash is stale",
            }
        )
    return failures


def validate_figure_output(
    *,
    item: dict[str, Any],
    output_path: Path,
    record: dict[str, Any] | None,
    package_manifest_path: Path,
    root: Path,
) -> list[dict[str, Any]]:
    figure_id = str(item.get("id"))
    failures: list[dict[str, Any]] = []
    if output_path.suffix.lower() not in VALID_FIGURE_OUTPUT_EXTENSIONS:
        failures.append(
            {
                "check": "figure_package",
                "id": figure_id,
                "path": repo_relative(output_path, root=root),
                "message": "figure output has an unsupported file extension",
            }
        )
    if not output_path.exists():
        return [
            *failures,
            {
                "check": "figure_package",
                "id": figure_id,
                "path": repo_relative(output_path, root=root),
                "message": "packaged manuscript figure file is missing",
            },
        ]
    if output_path.stat().st_size == 0:
        failures.append(
            {
                "check": "figure_package",
                "id": figure_id,
                "path": repo_relative(output_path, root=root),
                "message": "packaged manuscript figure file is empty",
            }
        )

    metadata_path = output_path.with_suffix(".package.json")
    if not metadata_path.exists():
        failures.append(
            {
                "check": "figure_package",
                "id": figure_id,
                "path": repo_relative(metadata_path, root=root),
                "message": "packaged manuscript figure metadata file is missing",
            }
        )

    if record is None:
        failures.append(
            {
                "check": "figure_package",
                "id": figure_id,
                "path": repo_relative(package_manifest_path, root=root),
                "message": "figure package manifest lacks this figure record",
            }
        )
        return failures

    output_record = record.get("output", {})
    expected_path = repo_relative(output_path, root=root)
    if output_record.get("path") != expected_path:
        failures.append(
            {
                "check": "figure_package",
                "id": figure_id,
                "path": repo_relative(package_manifest_path, root=root),
                "message": "figure package manifest output path is stale",
            }
        )
    if output_record.get("sha256") != sha256_file(output_path):
        failures.append(
            {
                "check": "figure_package",
                "id": figure_id,
                "path": expected_path,
                "message": "figure package manifest hash is stale",
            }
        )
    failures.extend(
        validate_vector_figure_output(
            item=item,
            record=record,
            package_manifest_path=package_manifest_path,
            root=root,
        )
    )
    return failures


def validate_source_figures(item: dict[str, Any], *, root: Path) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    figure_id = str(item.get("id"))
    copy_source = item.get("copy_source_file")
    if copy_source:
        source_path = resolve_repo_path(str(copy_source), root=root)
        if not source_path.exists():
            failures.append(
                {
                    "check": "figure_source",
                    "id": figure_id,
                    "path": repo_relative(source_path, root=root),
                    "message": "declared copy_source_file is missing",
                }
            )
        elif source_path.stat().st_size == 0:
            failures.append(
                {
                    "check": "figure_source",
                    "id": figure_id,
                    "path": repo_relative(source_path, root=root),
                    "message": "declared copy_source_file is empty",
                }
            )
    copy_source_vector = item.get("copy_source_vector_file")
    vector_output_file = item.get("vector_output_file")
    if bool(copy_source_vector) != bool(vector_output_file):
        failures.append(
            {
                "check": "figure_source",
                "id": figure_id,
                "message": ("copy_source_vector_file and vector_output_file must be declared together"),
            }
        )
    if copy_source_vector:
        vector_source_path = resolve_repo_path(str(copy_source_vector), root=root)
        if not vector_source_path.exists() or vector_source_path.stat().st_size == 0:
            failures.append(
                {
                    "check": "figure_source",
                    "id": figure_id,
                    "path": repo_relative(vector_source_path, root=root),
                    "message": "declared vector source is missing or empty",
                }
            )
    for source_stem in item.get("source_figures", []) or []:
        source_path = resolve_repo_path(SOURCE_FIGURE_ROOT / f"{source_stem}.png", root=root)
        if not source_path.exists():
            failures.append(
                {
                    "check": "figure_source",
                    "id": figure_id,
                    "source_figure": source_stem,
                    "path": repo_relative(source_path, root=root),
                    "message": "declared source figure is missing",
                }
            )
        elif source_path.stat().st_size == 0:
            failures.append(
                {
                    "check": "figure_source",
                    "id": figure_id,
                    "source_figure": source_stem,
                    "path": repo_relative(source_path, root=root),
                    "message": "declared source figure is empty",
                }
            )
    return failures


def validate_figure_package(
    manifest: dict[str, Any], package_manifest_path: Path, *, root: Path
) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    package_records = figure_package_records(package_manifest_path)

    for item in manifest.get("figures", []):
        figure_id = str(item.get("id"))
        output_file = item.get("output_file")
        if not output_file:
            failures.append(
                {
                    "check": "figure_package",
                    "id": figure_id,
                    "message": "figure manifest item is missing output_file",
                }
            )
            continue
        output_path = resolve_repo_path(str(output_file), root=root)
        failures.extend(
            validate_figure_output(
                item=item,
                output_path=output_path,
                record=package_records.get(figure_id),
                package_manifest_path=package_manifest_path,
                root=root,
            )
        )
        failures.extend(validate_source_figures(item, root=root))
    return failures


def supplement_object_labels(manifest: dict[str, Any]) -> list[dict[str, str]]:
    labels: list[dict[str, str]] = []
    for item in manifest.get("supplement_methods", []):
        labels.append(
            {
                "kind": "supplement_method",
                "id": str(item.get("id")),
                "label": f"Supplementary Methods S{int(item['display_number'])}",
            }
        )
    for item in manifest.get("figures", []):
        if item.get("placement") == "supplement":
            labels.append(
                {
                    "kind": "supplement_figure",
                    "id": str(item.get("id")),
                    "label": f"Supplementary Figure S{int(item['display_number'])}",
                }
            )
    for item in manifest.get("tables", []):
        if item.get("placement") == "supplement":
            labels.append(
                {
                    "kind": "supplement_table",
                    "id": str(item.get("id")),
                    "label": f"Supplementary Table S{int(item['display_number'])}",
                }
            )
    for item in manifest.get("supplement_sections", []):
        labels.append(
            {
                "kind": "supplement_section",
                "id": str(item.get("id")),
                "label": str(item["title"]),
            }
        )
    return labels


def validate_supplement_callouts(main_path: Path, manifest: dict[str, Any]) -> list[dict[str, Any]]:
    text = main_path.read_text(encoding="utf-8")
    failures: list[dict[str, Any]] = []
    for item in supplement_object_labels(manifest):
        if item["label"] not in text:
            failures.append(
                {
                    "check": "supplement_callout",
                    "kind": item["kind"],
                    "id": item["id"],
                    "label": item["label"],
                    "path": main_path.as_posix(),
                    "message": "supplement object lacks an explicit main-text callout",
                }
            )
    return failures


def scan_forbidden_terms(paths: list[Path]) -> list[dict[str, Any]]:
    """Compatibility scanner retained for focused unit tests and legacy callers."""
    findings: list[dict[str, Any]] = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for label, pattern in LEGACY_FORBIDDEN_PATTERNS:
            for match in pattern.finditer(text):
                findings.append(
                    {
                        "check": "forbidden_term",
                        "path": path.as_posix(),
                        "line": text.count("\n", 0, match.start()) + 1,
                        "term": label,
                        "value": match.group(0),
                    }
                )
    return findings


# The terminology-only command and full validator share the same scanner.
from scripts.validators.controlled_vocabulary import markdown_visible_text, scan_controlled_vocabulary


def scan_negative_posture(paths: list[Path]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for label, pattern in NEGATIVE_POSTURE_PATTERNS:
            for match in pattern.finditer(text):
                findings.append(
                    {
                        "check": "negative_posture",
                        "path": path.as_posix(),
                        "line": text.count("\n", 0, match.start()) + 1,
                        "pattern": label,
                        "value": match.group(0).strip(),
                        "message": (
                            "sentence-leading defensive framing should be rewritten as "
                            "positive scope or constructive claim language"
                        ),
                    }
                )
    return findings


def bib_keys(bib_path: Path) -> set[str]:
    text = bib_path.read_text(encoding="utf-8")
    return set(re.findall(r"^@\w+\{([^,\s]+)", text, flags=re.MULTILINE))


def citation_keys(paths: list[Path]) -> set[str]:
    keys: set[str] = set()
    for path in paths:
        text = path.read_text(encoding="utf-8")
        keys.update(re.findall(r"(?<![\w/.-])@([A-Za-z][A-Za-z0-9:_-]*)", text))
    return keys


def validate_citations(paths: list[Path], bib_path: Path) -> dict[str, Any]:
    used = citation_keys(paths)
    known = bib_keys(bib_path)
    return {
        "used": sorted(used),
        "known_count": len(known),
        "unknown": sorted(used - known),
        "unused": sorted(known - used),
    }


def first_callout_numbers(text: str, label: str) -> list[int]:
    pattern = re.compile(rf"\b{label}\s+(\d+)\b")
    numbers: list[int] = []
    seen: set[int] = set()
    for match in pattern.finditer(text):
        prefix = text[max(0, match.start() - 24) : match.start()]
        if "Supplementary" in prefix:
            continue
        number = int(match.group(1))
        if number not in seen:
            numbers.append(number)
            seen.add(number)
    return numbers


def validate_callout_order(main_path: Path, manifest: dict[str, Any]) -> list[dict[str, Any]]:
    text = main_path.read_text(encoding="utf-8")
    failures: list[dict[str, Any]] = []
    for label, kind in (("Figure", "figures"), ("Table", "tables")):
        expected = [int(item["display_number"]) for item in manifest.get(kind, []) if item.get("placement") == "main"]
        expected = sorted(expected)
        found = first_callout_numbers(text, label)
        if found != expected:
            failures.append(
                {
                    "check": "callout_order",
                    "label": label,
                    "found": found,
                    "expected": expected,
                }
            )
    return failures


def validate_required_phrases(main_path: Path) -> list[dict[str, Any]]:
    text = main_path.read_text(encoding="utf-8")
    return [
        {
            "check": "required_phrase",
            "path": main_path.as_posix(),
            "phrase": phrase,
            "message": "required manuscript-facing phrase is missing",
        }
        for phrase in REQUIRED_MAIN_PHRASES
        if phrase not in text
    ]


def section_body(text: str, heading: str) -> str | None:
    pattern = re.compile(rf"^## {re.escape(heading)}\s*\n(?P<body>.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)
    match = pattern.search(text)
    return match.group("body") if match else None


def validate_required_section(
    text: str, heading: str, required_phrases: tuple[str, ...], *, check: str
) -> list[dict[str, Any]]:
    body = section_body(text, heading)
    if body is None:
        return [
            {
                "check": check,
                "section": heading,
                "message": "required section is missing",
            }
        ]
    return [
        {
            "check": check,
            "section": heading,
            "phrase": phrase,
            "message": "required section phrase is missing",
        }
        for phrase in required_phrases
        if phrase not in body
    ]


def validate_declaration_sections(main_path: Path) -> list[dict[str, Any]]:
    text = main_path.read_text(encoding="utf-8")
    failures = validate_required_section(
        text,
        DATA_CODE_SECTION,
        DATA_CODE_REQUIRED_PHRASES,
        check="data_code_availability",
    )
    failures.extend(
        validate_required_section(
            text,
            AI_DECLARATION_SECTION,
            AI_REQUIRED_PHRASES,
            check="ai_declaration",
        )
    )
    return failures


def numeric_token_present(text: str, token: str) -> bool:
    return re.search(rf"(?<![\d.]){re.escape(token)}(?!\d)", text) is not None


def validate_threshold_consistency(main_path: Path, package_paths: list[Path]) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    main_text = main_path.read_text(encoding="utf-8")
    package_text = "\n".join(path.read_text(encoding="utf-8") for path in package_paths)
    for threshold in EXPECTED_THRESHOLDS:
        if not numeric_token_present(main_text, threshold):
            failures.append(
                {
                    "check": "threshold_convention",
                    "path": main_path.as_posix(),
                    "threshold": threshold,
                    "message": "expected Tavtigian threshold token is missing from main manuscript",
                }
            )
    if numeric_token_present(package_text, "4.33"):
        failures.append(
            {
                "check": "threshold_convention",
                "threshold": "4.33",
                "message": "mixed Tavtigian threshold rounding is forbidden; use 4.3",
            }
        )
    return failures


def validate_math_display_integrity(paths: list[Path]) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for path in paths:
        in_display = False
        start_line: int | None = None
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.strip()
            if stripped in {"[", "]"}:
                failures.append(
                    {
                        "check": "math_display_integrity",
                        "path": path.as_posix(),
                        "line": line_number,
                        "message": "bare display-math delimiter must be written as \\[ or \\]",
                    }
                )
            if stripped == "$$":
                failures.append(
                    {
                        "check": "math_display_integrity",
                        "path": path.as_posix(),
                        "line": line_number,
                        "message": "display math must use \\[ and \\], not $$ delimiters",
                    }
                )
            if stripped == r"\[":
                if in_display:
                    failures.append(
                        {
                            "check": "math_display_integrity",
                            "path": path.as_posix(),
                            "line": line_number,
                            "message": "nested display-math opener",
                        }
                    )
                in_display = True
                start_line = line_number
                continue
            if stripped == r"\]":
                if not in_display:
                    failures.append(
                        {
                            "check": "math_display_integrity",
                            "path": path.as_posix(),
                            "line": line_number,
                            "message": "display-math closer without opener",
                        }
                    )
                in_display = False
                start_line = None
                continue
            if in_display and MATH_MARKDOWN_ARTIFACT.search(line):
                failures.append(
                    {
                        "check": "math_display_integrity",
                        "path": path.as_posix(),
                        "line": line_number,
                        "message": "Markdown heading/rule artifact found inside display math",
                    }
                )
        if in_display:
            failures.append(
                {
                    "check": "math_display_integrity",
                    "path": path.as_posix(),
                    "line": start_line,
                    "message": "display-math opener has no closer",
                }
            )
    return failures


def normalize_markdown_block(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def validate_generated_table_embeds(
    main_path: Path, table_outputs: dict[str, str], supplement_path: Path | None = None
) -> list[dict[str, Any]]:
    main_text = normalize_markdown_block(main_path.read_text(encoding="utf-8"))
    failures: list[dict[str, Any]] = []
    expected_tables = {
        "main_table_2": Path(table_outputs["target_rule_sensitivity_markdown"]),
        "main_table_3": Path(table_outputs["endpoint_component_decomposition_markdown"]),
    }
    for table_id, table_path in expected_tables.items():
        table_text = normalize_markdown_block(table_path.read_text(encoding="utf-8"))
        if table_text not in main_text:
            failures.append(
                {
                    "check": "embedded_generated_table",
                    "table_id": table_id,
                    "path": table_path.as_posix(),
                    "message": "embedded manuscript table does not match generated Stage 9B table",
                }
            )
    supplementary_table_keys = {
        "supplementary_table_1": "exact_target_top_cells_markdown",
        "supplementary_table_2": "exact_neutral_top_cells_markdown",
        "supplementary_table_3": "exact_ranked_cells_markdown",
        "supplementary_table_4": "target_rule_sensitivity_markdown",
        "supplementary_table_5": "full_endpoint_component_decomposition_markdown",
        "supplementary_table_6": "numerical_stability_validation_markdown",
    }
    supplementary_tables = (
        {
            table_id: output_key
            for table_id, output_key in supplementary_table_keys.items()
            if output_key in table_outputs
        }
        if supplement_path is not None
        else {}
    )
    if supplement_path is not None:
        supplement_text = normalize_markdown_block(supplement_path.read_text(encoding="utf-8"))
    else:
        supplement_text = ""
    for table_id, output_key in supplementary_tables.items():
        table_path = Path(table_outputs[output_key])
        table_text = normalize_markdown_block(table_path.read_text(encoding="utf-8"))
        if table_text not in supplement_text:
            failures.append(
                {
                    "check": "embedded_generated_table",
                    "table_id": table_id,
                    "path": table_path.as_posix(),
                    "message": "embedded supplementary table does not match generated Stage 9B table",
                }
            )
    if "clinical_endpoint_grid_markdown" in table_outputs:
        if supplement_path is None:
            failures.append(
                {
                    "check": "embedded_generated_table",
                    "table_id": "supplementary_table_9",
                    "message": "supplement path is required to validate clinical endpoint-grid table embed",
                }
            )
        else:
            table_path = Path(table_outputs["clinical_endpoint_grid_markdown"])
            table_text = normalize_markdown_block(table_path.read_text(encoding="utf-8"))
            if table_text not in supplement_text:
                failures.append(
                    {
                        "check": "embedded_generated_table",
                        "table_id": "supplementary_table_9",
                        "path": table_path.as_posix(),
                        "message": "embedded supplementary endpoint-grid table does not match generated Stage 9B table",
                    }
                )
    return failures


def validate_clinical_vignette_manifest(
    manifest: dict[str, Any],
    table_outputs: dict[str, str],
    *,
    allow_generated_output_root_override: bool = False,
) -> list[dict[str, Any]]:
    rows = [item for item in manifest.get("tables", []) if item.get("id") == "supplementary_table_9"]
    if not rows:
        return [
            {
                "check": "clinical_vignette_manifest",
                "message": "manifest lacks supplementary_table_9",
            }
        ]
    item = rows[0]
    expected = {
        "placement": "supplement",
        "generated_from": "clinical_endpoint_grid",
        "output_markdown": table_outputs["clinical_endpoint_grid_markdown"],
        "output_json": table_outputs["clinical_endpoint_grid_json"],
    }
    failures: list[dict[str, Any]] = []
    for field, value in expected.items():
        observed = item.get(field)
        matches = observed == value
        if allow_generated_output_root_override and field in {"output_markdown", "output_json"} and observed:
            matches = Path(str(observed)).name == Path(str(value)).name
        if not matches:
            failures.append(
                {
                    "check": "clinical_vignette_manifest",
                    "id": "supplementary_table_9",
                    "field": field,
                    "expected": value,
                    "observed": observed,
                    "message": "clinical endpoint-grid manifest field is stale",
                }
            )
    return failures


def strip_markdown_for_word_count(text: str) -> str:
    lines: list[str] = []
    in_display_math = False
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if stripped == r"\[":
            in_display_math = True
            continue
        if stripped == r"\]":
            in_display_math = False
            continue
        if in_display_math:
            continue
        if stripped.startswith("#"):
            continue
        if stripped.startswith("|"):
            continue
        if re.match(r"^\|?\s*:?-{3,}", stripped):
            continue
        lines.append(line)
    return "\n".join(lines)


def word_count_markdown(text: str) -> int:
    return len(WORD_PATTERN.findall(strip_markdown_for_word_count(text)))


def main_body_text(text: str) -> str:
    # The title page precedes the abstract in the publication sources. Author
    # and affiliation metadata are not part of the journal's main-text limit.
    abstract_heading = re.search(r"^## Abstract\s*\n", text, flags=re.MULTILINE)
    if abstract_heading is not None:
        text = text[abstract_heading.start():]
    return re.sub(r"^## Abstract\s*\n.*?(?=^## |\Z)", "", text, flags=re.MULTILINE | re.DOTALL)


def validate_jce_limits(main_path: Path, manifest: dict[str, Any], bib_path: Path) -> list[dict[str, Any]]:
    text = main_path.read_text(encoding="utf-8")
    failures: list[dict[str, Any]] = []

    abstract = section_body(text, "Abstract")
    abstract_count = word_count_markdown(abstract or "")
    body_count = word_count_markdown(main_body_text(text))
    main_figures = [item for item in manifest.get("figures", []) if item.get("placement") == "main"]
    main_tables = [item for item in manifest.get("tables", []) if item.get("placement") == "main"]
    reference_count = len(bib_keys(bib_path))

    if abstract is None:
        failures.append(
            {
                "check": "jce_abstract",
                "message": "abstract section is missing",
            }
        )
    if abstract_count > JCE_ABSTRACT_WORD_LIMIT:
        failures.append(
            {
                "check": "jce_abstract_word_count",
                "word_count": abstract_count,
                "limit": JCE_ABSTRACT_WORD_LIMIT,
                "message": "abstract exceeds JCE word limit",
            }
        )
    if body_count > JCE_MAIN_WORD_LIMIT:
        failures.append(
            {
                "check": "jce_main_word_count",
                "word_count": body_count,
                "limit": JCE_MAIN_WORD_LIMIT,
                "message": "main manuscript body exceeds JCE Original Research word limit",
            }
        )
    if len(main_figures) > JCE_MAIN_FIGURE_LIMIT:
        failures.append(
            {
                "check": "jce_main_figure_count",
                "count": len(main_figures),
                "limit": JCE_MAIN_FIGURE_LIMIT,
                "message": "main figure count exceeds JCE limit",
            }
        )
    if len(main_tables) > JCE_MAIN_TABLE_LIMIT:
        failures.append(
            {
                "check": "jce_main_table_count",
                "count": len(main_tables),
                "limit": JCE_MAIN_TABLE_LIMIT,
                "message": "main table count exceeds JCE limit",
            }
        )
    if reference_count > JCE_REFERENCE_LIMIT:
        failures.append(
            {
                "check": "jce_reference_count",
                "count": reference_count,
                "limit": JCE_REFERENCE_LIMIT,
                "message": "reference count exceeds JCE limit",
            }
        )
    return failures


def validate_medrxiv_metadata(main_path: Path) -> list[dict[str, Any]]:
    text = main_path.read_text(encoding="utf-8")
    failures = validate_required_section(
        text,
        PREPRINT_SECTION,
        MEDRXIV_REQUIRED_PHRASES,
        check="medrxiv_metadata",
    )
    for heading, phrases in MEDRXIV_DECLARATION_REQUIREMENTS.items():
        failures.extend(
            validate_required_section(
                text,
                heading,
                phrases,
                check="medrxiv_declaration",
            )
        )
    return failures


def validate_release_readiness(  # noqa: C901 - aggregate release gate
    main_path: Path,
    supplement_path: Path,
    *,
    root: Path,
    submission_metadata_path: Path | None = None,
) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    main_text = main_path.read_text(encoding="utf-8")
    supplement_text = supplement_path.read_text(encoding="utf-8")
    release_texts = {main_path.as_posix(): main_text}
    if submission_metadata_path is not None:
        if not submission_metadata_path.exists():
            failures.append(
                {
                    "check": "release_submission_metadata",
                    "path": submission_metadata_path.as_posix(),
                    "message": "medRxiv submission metadata file is missing",
                }
            )
        else:
            release_texts[submission_metadata_path.as_posix()] = submission_metadata_path.read_text(encoding="utf-8")

    for path, text in release_texts.items():
        for label, pattern in RELEASE_UNRESOLVED_MARKERS:
            match = pattern.search(text)
            if match:
                failures.append(
                    {
                        "check": "release_unresolved_marker",
                        "path": path,
                        "pattern": label,
                        "value": match.group(0),
                        "message": "release mode requires finalized author and repository metadata",
                    }
                )

    for heading in (DATA_CODE_SECTION, PREPRINT_SECTION):
        body = section_body(main_text, heading)
        if body is None:
            failures.append(
                {
                    "check": "release_metadata",
                    "section": heading,
                    "message": "required release metadata section is missing",
                }
            )
            continue
        for label, pattern in RELEASE_PENDING_PATTERNS[:2]:
            match = pattern.search(body)
            if match:
                failures.append(
                    {
                        "check": "release_metadata",
                        "section": heading,
                        "pattern": label,
                        "value": match.group(0),
                        "message": "release mode requires finalized metadata, not placeholders",
                    }
                )

    for label, pattern in RELEASE_PENDING_PATTERNS:
        match = pattern.search(supplement_text)
        if match:
            failures.append(
                {
                    "check": "release_metadata",
                    "path": supplement_path.as_posix(),
                    "pattern": label,
                    "value": match.group(0),
                    "message": "release mode requires finalized supplement redistribution status",
                }
            )

    if not any((root / name).exists() for name in ("LICENSE", "LICENSE.md", "LICENCE", "LICENCE.md")):
        failures.append(
            {
                "check": "release_license",
                "message": "release mode requires a root LICENSE/LICENCE file",
            }
        )
    return failures


def validate_posted_readiness(main_path: Path) -> list[dict[str, Any]]:
    """Require public-repository wording only after medRxiv has visibly posted v1."""
    text = main_path.read_text(encoding="utf-8")
    failures: list[dict[str, Any]] = []
    for label, pattern in POSTED_UNRESOLVED_MARKERS:
        match = pattern.search(text)
        if match:
            failures.append(
                {
                    "check": "posted_unresolved_marker",
                    "path": main_path.as_posix(),
                    "pattern": label,
                    "value": match.group(0),
                    "message": "posted mode requires public-repository wording",
                }
            )
    return failures


def generate_tables(
    *,
    publication_status: dict[str, Any],
    endpoint_decomposition: dict[str, Any],
    beta_tail: dict[str, Any],
    beta_tail_path: Path,
    exact_atlas_path: Path,
    out_root: Path,
) -> dict[str, Any]:
    table_root = out_root / "tables"
    exact_atlas = pd.read_csv(exact_atlas_path)
    target_rows = build_target_rule_rows(publication_status)
    decomposition_rows = build_decomposition_rows(endpoint_decomposition)
    full_decomposition_rows = build_full_decomposition_rows(endpoint_decomposition)
    clinical_endpoint_grid = build_clinical_endpoint_grid_payload()
    exact_target_rows = build_exact_atlas_rows(exact_atlas, truth="alt_fixed", limit=12)
    exact_neutral_rows = build_exact_atlas_rows(exact_atlas, truth="null_pi", limit=12)
    exact_ranked_rows = build_exact_atlas_rows(exact_atlas, limit=16)

    target_md = table_root / "target_rule_sensitivity.md"
    target_json = table_root / "target_rule_sensitivity.json"
    decomp_md = table_root / "endpoint_component_decomposition.md"
    decomp_json = table_root / "endpoint_component_decomposition.json"
    exact_target_md = table_root / "exact_target_top_cells.md"
    exact_target_json = table_root / "exact_target_top_cells.json"
    exact_neutral_md = table_root / "exact_neutral_top_cells.md"
    exact_neutral_json = table_root / "exact_neutral_top_cells.json"
    exact_ranked_md = table_root / "exact_ranked_cells.md"
    exact_ranked_json = table_root / "exact_ranked_cells.json"
    full_decomp_md = table_root / "full_endpoint_component_decomposition.md"
    full_decomp_json = table_root / "full_endpoint_component_decomposition.json"
    beta_md = table_root / "numerical_stability_validation.md"
    beta_json = table_root / "numerical_stability_validation.json"
    clinical_md = table_root / "clinical_endpoint_grid.md"
    clinical_json = table_root / "clinical_endpoint_grid.json"

    write_text(exact_target_md, exact_atlas_markdown(exact_target_rows))
    write_json(
        exact_target_json,
        {
            "schema_id": "stage9b_exact_target_top_cells_v1",
            "source": exact_atlas_path.as_posix(),
            "threshold_convention_id": THRESHOLD_CONVENTION_ID,
            "truth": "alt_fixed",
            "rows": exact_target_rows,
        },
    )
    write_text(exact_neutral_md, exact_atlas_markdown(exact_neutral_rows))
    write_json(
        exact_neutral_json,
        {
            "schema_id": "stage9b_exact_neutral_top_cells_v1",
            "source": exact_atlas_path.as_posix(),
            "threshold_convention_id": THRESHOLD_CONVENTION_ID,
            "truth": "null_pi",
            "rows": exact_neutral_rows,
        },
    )
    write_text(exact_ranked_md, exact_atlas_markdown(exact_ranked_rows))
    write_json(
        exact_ranked_json,
        {
            "schema_id": "stage9b_exact_ranked_cells_v1",
            "source": exact_atlas_path.as_posix(),
            "threshold_convention_id": THRESHOLD_CONVENTION_ID,
            "rows": exact_ranked_rows,
        },
    )
    write_text(target_md, target_rule_markdown(target_rows))
    write_json(
        target_json,
        {
            "schema_id": "stage9b_target_rule_sensitivity_table_v2",
            "source": "runs/stage8-panel32/audit/publication_status.json",
            "analysis_run": "full_panel_stage8",
            "counting_unit": "unique_clinical_comparison",
            "primary_outcome": "tavtigian_tier_change",
            "threshold_convention_id": THRESHOLD_CONVENTION_ID,
            "rows": target_rows,
        },
    )
    write_text(decomp_md, decomposition_markdown(decomposition_rows))
    write_json(
        decomp_json,
        {
            "schema_id": "stage9b_endpoint_component_decomposition_table_v2",
            "source": "runs/stage8-panel32/audit/endpoint_decomposition.json",
            "analysis_run": "full_panel_stage8",
            "counting_unit": "unique_clinical_comparison",
            "primary_outcome": "tavtigian_tier_change",
            "threshold_convention_id": THRESHOLD_CONVENTION_ID,
            "rows": decomposition_rows,
        },
    )
    write_text(full_decomp_md, full_decomposition_markdown(full_decomposition_rows))
    write_json(
        full_decomp_json,
        {
            "schema_id": "stage9b_full_endpoint_component_decomposition_v1",
            "source": "runs/stage8-panel32/audit/endpoint_decomposition.json",
            "analysis_run": "full_panel_stage8",
            "counting_unit": "unique_clinical_comparison",
            "primary_outcome": "tavtigian_tier_change",
            "threshold_convention_id": THRESHOLD_CONVENTION_ID,
            "rows": full_decomposition_rows,
        },
    )
    write_text(beta_md, beta_tail_markdown(beta_tail))
    write_json(
        beta_json,
        {
            "schema_id": "stage9b_numerical_stability_validation_v1",
            "source": beta_tail_path.as_posix(),
            "primary_outcome": beta_tail.get("primary_outcome"),
            "threshold_convention_id": beta_tail.get("threshold_convention_id"),
            "status": beta_tail.get("status"),
            "summary": beta_tail.get("summary"),
        },
    )
    write_text(clinical_md, clinical_endpoint_grid_markdown())
    write_json(clinical_json, clinical_endpoint_grid)
    return {
        "exact_target_top_cells_markdown": exact_target_md.as_posix(),
        "exact_target_top_cells_json": exact_target_json.as_posix(),
        "exact_neutral_top_cells_markdown": exact_neutral_md.as_posix(),
        "exact_neutral_top_cells_json": exact_neutral_json.as_posix(),
        "exact_ranked_cells_markdown": exact_ranked_md.as_posix(),
        "exact_ranked_cells_json": exact_ranked_json.as_posix(),
        "target_rule_sensitivity_markdown": target_md.as_posix(),
        "target_rule_sensitivity_json": target_json.as_posix(),
        "endpoint_component_decomposition_markdown": decomp_md.as_posix(),
        "endpoint_component_decomposition_json": decomp_json.as_posix(),
        "full_endpoint_component_decomposition_markdown": full_decomp_md.as_posix(),
        "full_endpoint_component_decomposition_json": full_decomp_json.as_posix(),
        "numerical_stability_validation_markdown": beta_md.as_posix(),
        "numerical_stability_validation_json": beta_json.as_posix(),
        "clinical_endpoint_grid_markdown": clinical_md.as_posix(),
        "clinical_endpoint_grid_json": clinical_json.as_posix(),
    }


def required_source_paths(
    *,
    manifest: dict[str, Any],
    manifest_path: Path,
    main_path: Path,
    supplement_path: Path,
    references_path: Path,
    figure_captions_path: Path,
    vocabulary_policy_path: Path,
    versions_manifest_path: Path,
    figure_package_manifest_path: Path,
    triple_check_report_path: Path,
    publication_status_path: Path,
    endpoint_decomposition_path: Path,
    beta_tail_path: Path,
    exact_atlas_path: Path,
) -> list[Path]:
    paths = [
        manifest_path,
        main_path,
        supplement_path,
        references_path,
        figure_captions_path,
        vocabulary_policy_path,
        versions_manifest_path,
        figure_package_manifest_path,
        triple_check_report_path,
        publication_status_path,
        endpoint_decomposition_path,
        beta_tail_path,
        exact_atlas_path,
    ]
    for figure in manifest.get("figures", []):
        output_file = figure.get("output_file")
        if output_file:
            output_path = Path(str(output_file))
            paths.extend([output_path, output_path.with_suffix(".package.json")])
    return paths


def main_render_metadata_paths(manifest: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    for figure in manifest.get("figures", []):
        if figure.get("placement") != "main":
            continue
        source = figure.get("copy_source_file")
        if source:
            paths.append(Path(str(source)).with_suffix(".render.json"))
    return paths


def build(args: argparse.Namespace) -> dict[str, Any]:  # noqa: C901 - one signoff transaction
    root = Path.cwd()
    manifest_path = Path(args.manifest)
    out_root = Path(args.out_root)
    target = str(args.target).upper()
    if target not in VALID_TARGETS:
        raise SystemExit(f"unknown Stage 9B target {args.target!r}; expected one of {VALID_TARGETS}")
    version_bundle = bool(getattr(args, "version_bundle", False))
    audit_root = out_root / "audit" if version_bundle else target_audit_root(out_root, target)
    audit_root.mkdir(parents=True, exist_ok=True)

    manifest = load_yaml(manifest_path)
    sources = manifest.get("sources", {})
    versions_manifest_path = Path(
        getattr(args, "versions_manifest", None)
        or sources.get("manuscript_versions", "manuscript/manuscript_versions.yaml")
    )
    main_path, routing_failures = resolve_target_main_source(
        target=target,
        explicit_source=getattr(args, "main_source", None),
        manifest_source=str(sources["main_manuscript"]),
        versions_manifest_path=versions_manifest_path,
    )
    supplement_path = Path(getattr(args, "supplement_source", None) or sources["supplement"])
    references_path = Path(sources["references"])
    figure_captions_path = Path(sources.get("figure_captions", "manuscript/figure_captions.md"))
    vocabulary_policy_path = Path(sources.get("controlled_vocabulary_policy", DEFAULT_VOCABULARY_POLICY))
    figure_package_manifest_path = Path(sources["figure_package_manifest"])
    triple_check_report_path = Path(sources["triple_check_report"])
    publication_status_path = Path(sources["stage8_publication_status"])
    endpoint_decomposition_path = Path(sources["endpoint_decomposition"])
    beta_tail_path = Path(sources["beta_tail_check"])
    exact_atlas_path = Path(sources["exact_threshold_atlas"])

    source_paths = required_source_paths(
        manifest=manifest,
        manifest_path=manifest_path,
        main_path=main_path,
        supplement_path=supplement_path,
        references_path=references_path,
        figure_captions_path=figure_captions_path,
        vocabulary_policy_path=vocabulary_policy_path,
        versions_manifest_path=versions_manifest_path,
        figure_package_manifest_path=figure_package_manifest_path,
        triple_check_report_path=triple_check_report_path,
        publication_status_path=publication_status_path,
        endpoint_decomposition_path=endpoint_decomposition_path,
        beta_tail_path=beta_tail_path,
        exact_atlas_path=exact_atlas_path,
    )
    render_metadata_paths = main_render_metadata_paths(manifest)
    source_paths.extend(render_metadata_paths)
    named_submission_sources = {
        "manifest": manifest_path,
        "main_manuscript": main_path,
        "supplement": supplement_path,
        "references": references_path,
        "figure_captions": figure_captions_path,
        "controlled_vocabulary_policy": vocabulary_policy_path,
        "manuscript_versions": versions_manifest_path,
    }
    failures: list[dict[str, Any]] = list(routing_failures)
    for path in source_paths:
        if not path.exists():
            failures.append(
                {
                    "check": "source_exists",
                    "path": path.as_posix(),
                    "message": "required source file is missing",
                }
            )
    if failures:
        signoff = {
            "schema_id": SCHEMA_ID,
            "status": "FAIL",
            "target": target,
            "main_manuscript": repo_relative(main_path, root=root),
            "hard_fail_count": len(failures),
            "hard_failures": failures,
            "source_hashes": {key: source_record(path, root=root) for key, path in named_submission_sources.items()},
        }
        write_signoff_files(
            out_root,
            audit_root,
            target,
            signoff,
            mirror_audit_root=version_bundle,
        )
        return signoff

    publication_status = load_json(publication_status_path)
    endpoint_decomposition = load_json(endpoint_decomposition_path)
    beta_tail = load_json(beta_tail_path)

    if publication_status.get("status") != "PASS":
        failures.append({"check": "stage8_publication_status", "message": "status is not PASS"})
    if endpoint_decomposition.get("status") != "PASS":
        failures.append({"check": "endpoint_decomposition", "message": "status is not PASS"})
    if int(beta_tail.get("hard_fail_count", 1)) != 0:
        failures.append({"check": "beta_tail_check", "message": "hard_fail_count is not zero"})
    failures.extend(validate_empirical_estimand_contract(publication_status, endpoint_decomposition))

    failures.extend(validate_placements(manifest))
    failures.extend(validate_figure_package(manifest, figure_package_manifest_path, root=root))
    vocabulary_report = scan_controlled_vocabulary(
        [main_path, supplement_path, figure_captions_path],
        policy_path=vocabulary_policy_path,
        render_metadata_paths=render_metadata_paths,
    )
    failures.extend(vocabulary_report["hard_failures"])
    failures.extend(validate_callout_order(main_path, manifest))
    failures.extend(validate_supplement_callouts(main_path, manifest))
    failures.extend(validate_required_phrases(main_path))
    failures.extend(validate_declaration_sections(main_path))
    failures.extend(validate_threshold_consistency(main_path, [main_path, supplement_path]))
    failures.extend(validate_math_display_integrity([main_path, supplement_path]))
    if target == "JCE":
        failures.extend(validate_jce_limits(main_path, manifest, references_path))
    if target == "MEDRXIV":
        failures.extend(validate_medrxiv_metadata(main_path))
    if target in {"RELEASE", "POSTED"}:
        failures.extend(validate_medrxiv_metadata(main_path))
        failures.extend(
            validate_release_readiness(
                main_path,
                supplement_path,
                root=root,
                submission_metadata_path=Path("manuscript/versions/medrxiv/submission_metadata.md"),
            )
        )
    if target == "POSTED":
        failures.extend(validate_posted_readiness(main_path))

    citation_report = validate_citations([main_path, supplement_path], references_path)
    if citation_report["unknown"] or citation_report["unused"]:
        failures.append(
            {
                "check": "citations",
                "unknown": citation_report["unknown"],
                "unused": citation_report["unused"],
                "message": "citation keys must match references.bib in both directions",
            }
        )

    table_outputs = generate_tables(
        publication_status=publication_status,
        endpoint_decomposition=endpoint_decomposition,
        beta_tail=beta_tail,
        beta_tail_path=beta_tail_path,
        exact_atlas_path=exact_atlas_path,
        out_root=out_root,
    )
    failures.extend(
        validate_clinical_vignette_manifest(
            manifest,
            table_outputs,
            allow_generated_output_root_override=bool(
                getattr(args, "main_source", None) or getattr(args, "supplement_source", None)
            ),
        )
    )
    failures.extend(validate_generated_table_embeds(main_path, table_outputs, supplement_path))

    generated_summary = {
        "target_rule_row_count": len(build_target_rule_rows(publication_status)),
        "decomposition_row_count": len(build_decomposition_rows(endpoint_decomposition)),
        "clinical_endpoint_grid_cell_count": build_clinical_endpoint_grid_payload()["cell_count"],
        "clinical_endpoint_grid_selected_row_count": build_clinical_endpoint_grid_payload()["selected_row_count"],
        "table_outputs": table_outputs,
    }
    write_json(
        audit_root / "generated_tables.json",
        {
            "schema_id": "stage9b_generated_tables_v1",
            **generated_summary,
        },
    )
    write_json(
        audit_root / "citation_check.json",
        {
            "schema_id": "stage9b_citation_check_v1",
            **citation_report,
        },
    )
    write_json(audit_root / "controlled_vocabulary_lint.json", vocabulary_report)
    write_json(
        audit_root / "source_manifest.json",
        {
            "schema_id": "stage9b_source_manifest_v1",
            "sources": [source_record(path, root=root) for path in source_paths],
        },
    )

    signoff = {
        "schema_id": SCHEMA_ID,
        "status": "PASS" if not failures else "FAIL",
        "hard_fail_count": len(failures),
        "hard_failures": failures,
        "manifest": repo_relative(manifest_path, root=root),
        "target": target,
        "main_manuscript": repo_relative(main_path, root=root),
        "supplement": repo_relative(supplement_path, root=root),
        "source_hashes": {key: source_record(path, root=root) for key, path in named_submission_sources.items()},
        "generated_tables": generated_summary,
        "citation_unknown_count": len(citation_report["unknown"]),
        "citation_unused_count": len(citation_report["unused"]),
        "vocabulary_warning_count": int(vocabulary_report["warning_count"]),
        "vocabulary_warnings": vocabulary_report["warnings"],
    }
    write_signoff_files(
        out_root,
        audit_root,
        target,
        signoff,
        mirror_audit_root=version_bundle,
    )
    return signoff


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="manuscript/manuscript_manifest.yaml")
    parser.add_argument(
        "--versions-manifest",
        default="manuscript/manuscript_versions.yaml",
        help="target-to-source routing contract",
    )
    parser.add_argument("--out-root", default="runs/stage9-manuscript-checks")
    parser.add_argument("--target", default="DEFAULT")
    parser.add_argument(
        "--main-source",
        help="override the manifest main-manuscript source for a publication version",
    )
    parser.add_argument(
        "--supplement-source",
        help="override the manifest supplement source",
    )
    parser.add_argument(
        "--tables-only",
        action="store_true",
        help="regenerate manuscript-facing tables without running assembly checks",
    )
    args = parser.parse_args()
    if args.tables_only:
        manifest = load_yaml(Path(args.manifest))
        sources = manifest["sources"]
        endpoint_decomposition_path = Path(sources["endpoint_decomposition"])
        generate_tables(
            publication_status=load_json(Path(sources["stage8_publication_status"])),
            endpoint_decomposition=load_json(endpoint_decomposition_path),
            beta_tail=load_json(Path(sources["beta_tail_check"])),
            beta_tail_path=Path(sources["beta_tail_check"]),
            exact_atlas_path=Path(sources["exact_threshold_atlas"]),
            out_root=Path(args.out_root),
        )
        return
    signoff = build(args)
    if signoff.get("status") != "PASS":
        raise SystemExit(f"Stage 9B manuscript checks failed with {signoff['hard_fail_count']} hard failures")


if __name__ == "__main__":
    main()
