#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import re
from html import escape
from pathlib import Path
from typing import Any

from scripts.pipeline_common import load_json, load_yaml, md_to_html, sha256_file, write_json, write_text
from scripts.validators.controlled_vocabulary import DEFAULT_VOCABULARY_POLICY, scan_controlled_vocabulary


SCHEMA_ID = "stage7_review_walkthrough_v1"
STAGE5_ROOT = Path("runs/contract-check")
STAGE6_ROOT = Path("runs/stage6-failure-atlas")
STAGE9_RESULT_ROOT = Path("runs/stage9-result-crosscheck")
OUT_ROOT = Path("runs/stage7-analysis-review")
CONTROLLED_VOCAB = Path("manuscript/controlled_vocabulary.md")
ESSAY_OVERVIEW = Path("manuscript/essay_overview_v1.md")
REVIEW_STATUS = Path("manuscript/stage7_review_status.yaml")
REVIEW_RUBRIC = Path("manuscript/stage7_review_rubric.md")
RESULT_REGISTRY = Path("config/result_registry.yaml")
PUBLIC_CLINICAL_SUMMARY = Path("artifacts/source/manuscript_public_v1/clinical_consequences_summary.json")
PUBLIC_RELEASE_MANIFEST = Path("PUBLIC_RELEASE_MANIFEST.json")

AUTOMATED_BANNED_EXCLUSIONS = {
    "association = OR > 1 (as identity)",
    "alternative = association",
    "null = no association",
    "boundary",
}

CLAIM_TYPES = {
    "intro": "synthesis_or_framing",
    "correct_null": "theorem_backed",
    "self_confirming_validation": "theorem_backed",
    "leak_identity": "theorem_backed",
    "directionality": "theorem_backed",
    "fixed_boundary": "theorem_backed_constructive_reference",
    "not_profile_likelihood": "methodological_scope",
    "tier_distortion": "stage5_simulation_backed",
    "null_side": "stage5_simulation_backed",
    "replicate_divergence": "stage5_simulation_backed",
    "clinical_overlap": "clinical_overlay_backed",
    "diagnosis": "synthesis_or_framing",
    "validation_stack": "validation_crosswalk",
    "lr_geometry": "stage5_simulation_backed_extended_check",
    "net_distortion": "stage5_simulation_backed_extended_check",
    "worst_regimes": "stage5_simulation_backed_extended_check",
    "leak_residual": "validation_crosswalk_extended_check",
}

SECTION_THEOREM_HINTS = {
    "correct_null": ["expected_null_or_one"],
    "self_confirming_validation": ["mixed_table_or_eq_x"],
    "leak_identity": ["plug_minus_pi_identity"],
    "directionality": ["p_plug_x_strict_antitone", "p_plug_x_difference_identity"],
    "fixed_boundary": [
        "fixed_boundary_quadratic",
        "quadratic_at_one_eq_pi",
        "root_exists_in_unit_interval",
        "root_unique_in_unit_interval",
    ],
}

CSS = """
:root {
  --bg: #fbfbfa;
  --panel: #ffffff;
  --ink: #1f2933;
  --muted: #58606f;
  --line: #d9dee7;
  --ok: #17663a;
  --warn: #9a5b00;
  --bad: #a11b1b;
  --info: #234e70;
  --soft: #eef5f9;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  line-height: 1.55;
}
.layout {
  display: grid;
  grid-template-columns: 270px minmax(0, 1fr);
  min-height: 100vh;
}
nav {
  position: sticky;
  top: 0;
  align-self: start;
  height: 100vh;
  overflow: auto;
  border-right: 1px solid var(--line);
  background: #f5f7f8;
  padding: 18px 16px;
}
main {
  max-width: 1220px;
  padding: 28px 34px 70px;
}
h1 { font-size: 30px; line-height: 1.15; margin: 0 0 8px; }
h2 { font-size: 22px; margin: 36px 0 12px; border-bottom: 1px solid var(--line); padding-bottom: 6px; }
h3 { font-size: 17px; margin: 20px 0 8px; }
h4 { font-size: 15px; margin: 12px 0 6px; }
p { margin: 8px 0 12px; }
a { color: var(--info); text-decoration: none; }
a:hover { text-decoration: underline; }
code {
  font-family: "SFMono-Regular", Consolas, monospace;
  background: #f0f2f4;
  border-radius: 4px;
  padding: 1px 4px;
  font-size: 0.92em;
}
pre {
  overflow: auto;
  padding: 12px;
  border: 1px solid var(--line);
  background: #f6f8fa;
  border-radius: 6px;
}
table {
  width: 100%;
  border-collapse: collapse;
  margin: 10px 0 16px;
  font-size: 13px;
}
th, td { border: 1px solid var(--line); padding: 7px 8px; vertical-align: top; }
th { background: var(--soft); text-align: left; }
img { max-width: 100%; height: auto; border: 1px solid var(--line); background: white; }
.muted { color: var(--muted); }
.small { font-size: 12px; }
.nav-title { font-weight: 700; margin: 0 0 10px; }
.nav-section { margin: 14px 0 6px; font-size: 12px; color: var(--muted); text-transform: uppercase; }
.nav-list { list-style: none; padding: 0; margin: 0; }
.nav-list li { margin: 4px 0; }
.card {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 16px;
  margin: 14px 0;
}
.grid { display: grid; gap: 12px; }
.grid-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.grid-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.badge {
  display: inline-block;
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 2px 8px;
  font-size: 12px;
  font-weight: 650;
  margin: 0 5px 5px 0;
}
.pass { color: var(--ok); border-color: #9fd4b2; background: #eefaf2; }
.pending { color: var(--warn); border-color: #e4c47f; background: #fff7e6; }
.blocked { color: var(--bad); border-color: #e7a2a2; background: #fff0f0; }
.info { color: var(--info); border-color: #aac3d6; background: #f0f7fb; }
.section-card { scroll-margin-top: 14px; }
.section-meta { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0 10px; }
.block {
  border-left: 4px solid #b8c6d1;
  padding: 8px 12px;
  margin: 10px 0;
  background: #fbfcfd;
}
.block-label {
  display: block;
  font-size: 12px;
  text-transform: uppercase;
  font-weight: 700;
  color: var(--muted);
  margin-bottom: 4px;
}
.figure-row {
  display: grid;
  grid-template-columns: minmax(240px, 360px) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.source-list { margin: 0; padding-left: 18px; }
.source-list li { margin-bottom: 4px; }
@media (max-width: 900px) {
  .layout { grid-template-columns: 1fr; }
  nav { position: relative; height: auto; border-right: 0; border-bottom: 1px solid var(--line); }
  main { padding: 22px 16px 44px; }
  .grid-2, .grid-3, .figure-row { grid-template-columns: 1fr; }
}
"""


def repo_relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def ensure_not_locked_root(out_root: Path, locked_roots: list[Path]) -> None:
    out_resolved = out_root.resolve()
    for locked in locked_roots:
        locked_resolved = locked.resolve()
        if out_resolved == locked_resolved or locked_resolved in out_resolved.parents:
            raise SystemExit(f"refusing to write Stage 7 output under locked root: {locked}")


def file_record(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"path": repo_relative(path), "exists": False}
    return {
        "path": repo_relative(path),
        "exists": True,
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def load_required_json(path: Path, failures: list[str]) -> Any:
    if not path.exists():
        failures.append(f"missing required JSON: {repo_relative(path)}")
        return {}
    try:
        return load_json(path)
    except json.JSONDecodeError as exc:
        failures.append(f"invalid JSON at {repo_relative(path)}: {exc}")
        return {}


def load_clinical_summary(
    stage6_root: Path, artifact_manifest: dict[str, Any], failures: list[str]
) -> tuple[dict[str, Any], Path]:
    """Use the released aggregate only for the canonical public review inputs.

    The original audit and source rows remain unexported. Both the aggregate's
    release hash and its original-audit provenance must match; missing private
    input alone is not permission to silently substitute another dataset.
    """
    private_path = stage6_root / "audit" / "clinical_consequences.json"
    if private_path.exists() or stage6_root.resolve() != STAGE6_ROOT.resolve():
        return load_required_json(private_path, failures), private_path

    clinical = load_required_json(PUBLIC_CLINICAL_SUMMARY, failures)
    release = load_required_json(PUBLIC_RELEASE_MANIFEST, failures)
    if (
        clinical.get("schema_id") != "public_clinical_consequence_summary_v1"
        or clinical.get("distribution") != "aggregate_summary_only"
    ):
        failures.append("public clinical summary is not the declared aggregate-only schema")
    if release.get("schema_id") != "ps4_lrcalc_public_export_manifest_v1":
        failures.append("public clinical summary requires the public release manifest")
    records = [
        record for record in release.get("files", [])
        if record.get("path") == PUBLIC_CLINICAL_SUMMARY.as_posix()
    ]
    if (
        len(records) != 1
        or not PUBLIC_CLINICAL_SUMMARY.exists()
        or records[0].get("sha256") != sha256_file(PUBLIC_CLINICAL_SUMMARY)
    ):
        failures.append("public clinical summary is missing or differs from its release hash")
    original_records = [
        record for record in artifact_manifest.get("files", [])
        if record.get("path") == repo_relative(private_path)
    ]
    if (
        len(original_records) != 1
        or clinical.get("source_audit", {}).get("sha256") != original_records[0].get("sha256")
    ):
        failures.append("public clinical summary original-audit provenance does not match Stage 6")
    return clinical, PUBLIC_CLINICAL_SUMMARY


def parse_banned_terms(vocab_path: Path) -> list[str]:
    """Read historical wording candidates; the current policy decides findings.

    The controlling glossary retains a Banned/Replace with table under its
    context-specific section. Its heading is not an active blanket term ban.
    """
    text = vocab_path.read_text(encoding="utf-8")
    in_table = False
    terms: list[str] = []
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.strip().startswith("|") and cells == ["Banned", "Replace with"]:
            in_table = True
            continue
        if in_table and line.strip().startswith("## "):
            break
        if not in_table or not line.strip().startswith("|"):
            continue
        if len(cells) < 2 or cells[0] == "Banned" or set(cells[0]) <= {"-", ":"}:
            continue
        raw = cells[0]
        if raw in AUTOMATED_BANNED_EXCLUSIONS:
            continue
        if "=" in raw:
            continue
        term = re.sub(r"\s*\([^)]*\)", "", raw).strip()
        if term and term not in AUTOMATED_BANNED_EXCLUSIONS:
            terms.append(term)
    return sorted(set(terms), key=lambda value: (value.lower(), value))


def term_regex(term: str) -> re.Pattern[str]:
    escaped = re.escape(term)
    return re.compile(rf"(?<![\w-]){escaped}(?![\w-])", re.IGNORECASE)


def scan_language(
    paths: list[Path],
    banned_terms: list[str],
    *,
    policy_path: Path = DEFAULT_VOCABULARY_POLICY,
) -> dict[str, Any]:
    """Use the normative context rules, not the glossary's historical examples."""
    violations: list[dict[str, Any]] = []
    text_paths: list[Path] = []
    metadata_paths: list[Path] = []
    for path in paths:
        if not path.exists():
            violations.append(
                {
                    "path": repo_relative(path),
                    "line": None,
                    "term": "__missing_file__",
                    "rule": "missing_file",
                    "text": "language scan source is missing",
                }
            )
            continue
        (metadata_paths if path.suffix == ".json" else text_paths).append(path)
    report = scan_controlled_vocabulary(
        text_paths, policy_path=policy_path, render_metadata_paths=metadata_paths,
    )
    violations.extend(
        {
            "path": repo_relative(Path(item["path"])),
            "line": item.get("line"),
            "term": item["value"],
            "rule": item["rule"],
            **({"location": item["location"]} if "location" in item else {}),
        }
        for item in report["hard_failures"]
    )
    return {
        "status": "PASS" if not violations else "FAIL",
        "checked_file_count": len(paths),
        "historical_candidate_term_count": len(banned_terms),
        "vocabulary_mode": "contextual_policy",
        "policy": file_record(policy_path),
        "violation_count": len(violations),
        "violations": violations,
        "warnings": report["warnings"],
        "exceptions": report["exceptions"],
    }


def html_table(rows: list[dict[str, Any]], columns: list[tuple[str, str]], *, limit: int | None = None) -> str:
    display_rows = rows[:limit] if limit is not None else rows
    parts = ["<table>", "<tr>" + "".join(f"<th>{escape(label)}</th>" for _, label in columns) + "</tr>"]
    for row in display_rows:
        cells = []
        for key, _ in columns:
            value = row.get(key, "")
            cells.append(f"<td>{escape(format_value(value))}</td>")
        parts.append("<tr>" + "".join(cells) + "</tr>")
    parts.append("</table>")
    return "\n".join(parts)


def format_value(value: Any) -> str:
    if isinstance(value, float):
        if value == 0:
            return "0"
        if abs(value) >= 1000 or abs(value) < 0.001:
            return f"{value:.4g}"
        return f"{value:.4f}".rstrip("0").rstrip(".")
    return str(value)


def read_top_atlas_rows(path: Path, *, count: int = 12) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            converted: dict[str, Any] = dict(row)
            for key in (
                "N1",
                "N2",
                "n",
                "x",
                "pr_tier_discordant",
                "pr_tier_plug_gt_fixed",
                "pr_tier_plug_lt_fixed",
                "mean_tier_diff",
            ):
                if key in converted and converted[key] != "":
                    converted[key] = float(converted[key])
            rows.append(converted)
    rows.sort(
        key=lambda row: (
            float(row.get("pr_tier_discordant", 0.0)),
            float(row.get("pr_tier_plug_gt_fixed", 0.0)),
            -float(row.get("pr_tier_plug_lt_fixed", 0.0)),
        ),
        reverse=True,
    )
    return rows[:count]


def write_output_json(path: Path, payload: Any) -> None:
    write_json(path, payload)


def build_source_hashes(paths: list[Path]) -> dict[str, dict[str, Any]]:
    return {repo_relative(path): file_record(path) for path in paths}


def source_hash_paths(
    *,
    stage5_root: Path,
    stage6_root: Path,
    stage9_root: Path,
    controlled_vocab_path: Path,
    document_manifest: dict[str, Any],
    clinical_source_path: Path,
) -> list[Path]:
    paths = [
        controlled_vocab_path,
        DEFAULT_VOCABULARY_POLICY,
        ESSAY_OVERVIEW,
        REVIEW_RUBRIC,
        REVIEW_STATUS,
        Path("manuscript/walkthrough_config.yaml"),
        Path("config/reporting_contract.yaml"),
        RESULT_REGISTRY,
        Path("formal/lean_module_map.md"),
        Path("formal/lean_fingerprint.json"),
        Path("formal/lean_olean_fingerprint.json"),
        stage5_root / "audit" / "signoff.json",
        stage5_root / "audit" / "validation.json",
        stage5_root / "quantities" / "quantities.json",
        stage5_root / "reporter" / "document_manifest.json",
        Path("runs/stage9-exact-threshold-atlas/audit/summary.json"),
        Path("runs/stage8-panel32/audit/publication_status.json"),
        stage5_root / "inputs" / "formal" / "theorem_crosswalk.json",
        stage6_root / "audit" / "failure_atlas_signoff.json",
        stage6_root / "audit" / "full_atlas_summary.json",
        stage6_root / "audit" / "full_modal_validation.json",
        stage6_root / "audit" / "artifact_manifest.json",
        clinical_source_path,
        stage6_root / "projections" / "row_projection_manifest.json",
        stage6_root / "exact" / "full_exact_modal.csv",
        stage9_root / "audit" / "signoff.json",
        stage9_root / "audit" / "result_registry_check.json",
        stage9_root / "audit" / "quantity_result_membership.json",
        stage9_root / "audit" / "representation_result_links.json",
        stage9_root / "audit" / "order_dependent_identity_check.json",
    ]
    if clinical_source_path == PUBLIC_CLINICAL_SUMMARY:
        paths.append(PUBLIC_RELEASE_MANIFEST)
    for directory in (stage5_root / "quantities", stage5_root / "reporter/sections"):
        paths.extend(path for path in directory.rglob("*") if path.is_file())
    paths.extend(path for path in Path("manuscript").glob("*.md") if path.name != controlled_vocab_path.name)
    paths.extend(sorted(Path("formal/theorem_cards").glob("*.md")))
    if document_manifest:
        paths.extend(Path("manuscript/sections") / section["file"] for section in document_manifest["sections"])
    # Retain declared-but-absent inputs as explicit exists=False records.
    # In particular a historical compiled-cache fingerprint is not distributed;
    # silently omitting it would hide the provenance gap, not repair it.
    return sorted(set(paths), key=lambda path: repo_relative(path))


def load_review_status(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "schema_id": "stage7_manual_review_status_v1",
            "stage7a_signed_off": False,
            "manual_review_status": "PENDING",
            "sections": {},
            "data_tables": {},
            "figures": {},
        }
    payload = load_yaml(path) or {}
    payload.setdefault("sections", {})
    payload.setdefault("data_tables", {})
    payload.setdefault("figures", {})
    payload.setdefault("manual_review_status", "PENDING")
    payload.setdefault("stage7a_signed_off", False)
    return payload


def build_content_findings(
    *,
    top_atlas_rows: list[dict[str, Any]],
    clinical: dict[str, Any],
    stage6_signoff: dict[str, Any],
    stage6_summary: dict[str, Any],
) -> dict[str, Any]:
    high_n_near_neutral = [
        row
        for row in top_atlas_rows
        if float(row.get("n", 0.0)) >= 800.0 and float(row.get("x", 0.0)) <= 1.2
    ]
    sparse_moderate_or = [
        row
        for row in top_atlas_rows
        if float(row.get("n", 0.0)) <= 25.0 and float(row.get("x", 0.0)) >= 3.0
    ]
    myh7 = clinical.get("tier_shift_by_gene", {}).get("MYH7", {})
    tier_shift_count = clinical.get("tier_shift_count") or 0
    comparison_rows = clinical.get("comparison_scoreable_rows") or 0
    mc_rows = stage6_signoff.get("summary", {}).get("mc_rows")
    findings = [
        {
            "id": "stage6_top_cells_two_regimes",
            "severity": "integration_required",
            "applicability": {
                "scope_id": "stage6_historical_positive_tier_atlas",
                "section_id": "tier_distortion",
                "superseding_result_id": "exact_signed_tier_atlas",
                "superseding_estimand_id": "signed_tavtigian_ep_base_2p08_v1",
            },
            "finding": (
                "The Stage 6 top-discordance table shows two regimes that should both be represented "
                "in post-review integration prose: sparse carrier counts with moderate-to-high target OR thresholds, "
                "and large carrier counts with near-neutral target OR thresholds."
            ),
            "evidence": {
                "top12_rows": len(top_atlas_rows),
                "top12_high_n_near_neutral_rows": len(high_n_near_neutral),
                "top12_sparse_moderate_or_rows": len(sparse_moderate_or),
                "max_tier_discordance": stage6_summary.get("direction_summary", {}).get("max_tier_discordance"),
            },
            "stage7b_action": (
                "Do not summarize Stage 6 as sparse-count-only. State the near-cutpoint mechanism and name "
                "both visible regimes when integrating atlas results."
            ),
        },
        {
            "id": "clinical_shift_gene_concentration",
            "severity": "integration_required",
            "applicability": {
                "scope_id": "stage6_historical_clinical_probe_rows",
                "section_id": "clinical_overlap",
                "superseding_result_id": "stage6_stage8_clinical_overlay",
                "superseding_estimand_id": "full_panel_unique_comparison_tavtigian_tier_change",
            },
            "finding": (
                "MYH7 contributes a large share of observed clinical tier-shift probe rows and should be "
                "reported with row-denominator context."
            ),
            "evidence": {
                "myh7_tier_shift_count": myh7.get("tier_shift_count"),
                "all_gene_tier_shift_count": tier_shift_count,
                "myh7_shift_share": (
                    myh7.get("tier_shift_count", 0) / tier_shift_count if tier_shift_count else None
                ),
                "myh7_probe_rows": myh7.get("comparison_scoreable_rows"),
                "all_probe_rows": comparison_rows,
                "myh7_probe_row_share": (
                    myh7.get("comparison_scoreable_rows", 0) / comparison_rows if comparison_rows else None
                ),
            },
            "stage7b_action": (
                "When reporting clinical consequences, say whether MYH7 concentration reflects row-count "
                "exposure, geometry, or both."
            ),
        },
        {
            "id": "mc_parity_sampling_rule",
            "severity": "methods_detail_required",
            "finding": (
                "The Stage 6 Monte Carlo parity audit is a subset check and should disclose its row count, "
                "replicate count, and selection rule in methods text."
            ),
            "evidence": {
                "mc_rows": mc_rows,
                "full_atlas_rows": stage6_summary.get("rows"),
                "mc_reps": stage6_signoff.get("summary", {}).get("mc_reps"),
            },
            "stage7b_action": (
                "Describe the parity sample selection rule before treating the parity audit as validation evidence."
            ),
        },
        {
            "id": "stage7b_numeric_registry",
            "severity": "build_rule_required",
            "finding": (
                "Stage 6 numbers in future analytical units need a Stage 6 or Stage 7 numeric registry "
                "rather than hand-typed prose values."
            ),
            "evidence": {
                "stage5_quantity_source": "runs/contract-check/quantities/quantities.json",
                "stage6_summary_source": "runs/stage6-failure-atlas/audit/full_atlas_summary.json",
            },
            "stage7b_action": "Create a Stage 7 quantity registry before final drafting interpolation.",
        },
    ]
    return {
        "schema_id": "stage7_content_findings_v1",
        "status": "NEEDS_STAGE7B_INTEGRATION",
        "finding_count": len(findings),
        "findings": findings,
    }


def figure_review_payload(stage5_root: Path, stem: str) -> dict[str, Any]:
    manifest_path = stage5_root / "reporter" / "manifests" / f"{stem}.json"
    legend_path = stage5_root / "reporter" / "legends" / f"{stem}.json"
    manifest = load_json(manifest_path)
    legend = load_json(legend_path)
    render_path = stage5_root / "figures" / f"{stem}.render.json"
    render = load_json(render_path)
    image_path = Path(render["image_path"])
    return {
        "schema_id": "stage7_figure_review_v1",
        "stem": stem,
        "figure_id": manifest["figure_id"],
        "stable_id": manifest.get("stable_id", ""),
        "result_ids": manifest.get("result_ids", []),
        "heading": manifest["heading"],
        "source_analysis_ids": manifest.get("source_analysis_ids", []),
        "quantity_refs": sorted(set(legend.get("quantity_refs", manifest.get("quantity_refs", [])))),
        "image": file_record(image_path),
        "manifest": file_record(manifest_path),
        "legend": file_record(legend_path),
        "render_metadata": file_record(render_path),
        "caption_text": {
            "description": legend.get("description", ""),
            "stats": legend.get("stats", ""),
            "worked_example": legend.get("worked_example", ""),
            "abbreviations": legend.get("abbreviations", ""),
        },
        "allowed_claim": "Use only with the linked section claim type and locked Stage 5 quantity references.",
        "review_status": "needs_review",
    }


def section_review_payload(
    *,
    section: dict[str, Any],
    section_payload: dict[str, Any],
    quantities: dict[str, Any],
    language_status: str,
    source_path: Path,
    stage5_root: Path,
    review_status: str = "needs_review",
) -> dict[str, Any]:
    quantity_refs = sorted(set(section_payload.get("quantity_refs", [])))
    missing_quantities = [key for key in quantity_refs if key not in quantities]
    theorem_hints = SECTION_THEOREM_HINTS.get(section["id"], [])
    hard_failures = []
    if section["id"] not in CLAIM_TYPES:
        hard_failures.append("missing_claim_type")
    if missing_quantities:
        hard_failures.append("missing_quantity_refs")
    if language_status != "PASS":
        hard_failures.append("language_gate_failed")
    return {
        "schema_id": "stage7_section_review_v1",
        "section_id": section["id"],
        "title": section["title"],
        "placement": section["placement"],
        "review_group": section.get("review_group", "core_sequence"),
        "review_group_label": section.get("review_group_label", "Core analytical sequence"),
        "display_id": section.get("display_id", section["id"]),
        "stable_id": section_payload.get("stable_id", section.get("stable_id", section["id"])),
        "result_ids": section_payload.get("result_ids", section.get("result_ids", [])),
        "source_markdown": file_record(source_path),
        "stage5_section_json": file_record(
            stage5_root / "reporter" / "sections" / f"{section['id']}.json"
        ),
        "claim_type": CLAIM_TYPES.get(section["id"], "unmapped"),
        "theorem_hints": theorem_hints,
        "quantity_refs": quantity_refs,
        "missing_quantity_refs": missing_quantities,
        "figures": section_payload.get("figures", []),
        "language_status": language_status,
        "automated_status": "PASS" if not hard_failures else "FAIL",
        "hard_failures": hard_failures,
        "review_status": review_status,
    }


def copy_section_payloads(
    *,
    stage5_root: Path,
    out_root: Path,
    document_manifest: dict[str, Any],
    quantities: dict[str, Any],
    language_report: dict[str, Any],
    review_status: dict[str, Any],
) -> list[dict[str, Any]]:
    source_violations = {
        (violation["path"], violation["line"])
        for violation in language_report.get("violations", [])
        if violation.get("path")
    }
    sections: list[dict[str, Any]] = []
    for section in document_manifest["sections"]:
        section_json_path = stage5_root / "reporter" / "sections" / f"{section['id']}.json"
        section_payload = load_json(section_json_path)
        source_path = Path("manuscript/sections") / section["file"]
        section_language_status = "FAIL" if any(item[0] == repo_relative(source_path) for item in source_violations) else "PASS"
        payload = section_review_payload(
            section=section,
            section_payload=section_payload,
            quantities=quantities,
            language_status=section_language_status,
            source_path=source_path,
            stage5_root=stage5_root,
            review_status=str(review_status.get("sections", {}).get(section["id"], "needs_review")),
        )
        write_output_json(out_root / "reporter" / "sections" / f"{section['id']}.json", payload)
        sections.append(payload)
    return sections


def write_figure_payloads(stage5_root: Path, out_root: Path, document_manifest: dict[str, Any]) -> list[dict[str, Any]]:
    stems = sorted({stem for section in document_manifest["sections"] for stem in section.get("figures", [])})
    payloads: list[dict[str, Any]] = []
    for stem in stems:
        payload = figure_review_payload(stage5_root, stem)
        write_output_json(out_root / "reporter" / "figures" / f"{stem}.json", payload)
        payloads.append(payload)
    return payloads


def write_data_table_payloads(
    *,
    stage5_root: Path,
    stage6_root: Path,
    out_root: Path,
    quantities: dict[str, Any],
    stage6_summary: dict[str, Any],
    clinical: dict[str, Any],
    clinical_source_path: Path,
    top_atlas_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    payloads = [
        {
            "schema_id": "stage7_data_table_review_v1",
            "id": "stage5_quantities",
            "title": "Stage 5 quantity registry",
            "source": file_record(stage5_root / "quantities" / "quantities.json"),
            "row_count": len(quantities),
            "allowed_claim": "Single numeric source for frozen Stage 5 review-facing numbers.",
            "review_status": "needs_review",
        },
        {
            "schema_id": "stage7_data_table_review_v1",
            "id": "stage6_full_atlas_summary",
            "title": "Stage 6 exact failure-space atlas summary",
            "source": file_record(stage6_root / "audit" / "full_atlas_summary.json"),
            "row_count": stage6_summary.get("rows"),
            "allowed_claim": "Exact finite-sample atlas probabilities by declared grid, carrier count, target OR threshold, and truth regime.",
            "review_status": "needs_review",
        },
        {
            "schema_id": "stage7_data_table_review_v1",
            "id": "stage6_top_discordant_cells",
            "title": "Top Stage 6 tier-discordant atlas cells",
            "source": file_record(stage6_root / "exact" / "full_exact_modal.csv"),
            "row_count": len(top_atlas_rows),
            "allowed_claim": "Ranked review table only; not a standalone global-failure claim.",
            "rows": top_atlas_rows,
            "review_status": "needs_review",
        },
        {
            "schema_id": "stage7_data_table_review_v1",
            "id": "clinical_consequences",
            "title": "Clinical consequence summary",
            "source": file_record(clinical_source_path),
            "row_count": clinical.get("comparison_scoreable_rows"),
            "allowed_claim": "Probe-row and unique-row denominators must be reported separately.",
            "review_status": "needs_review",
        },
    ]
    for payload in payloads:
        write_output_json(out_root / "reporter" / "data_tables" / f"{payload['id']}.json", payload)
    return payloads


def stage_status_badge(status: str) -> str:
    css = "pass" if status == "PASS" else "pending" if status in {"READY_FOR_REVIEW", "PENDING"} else "blocked"
    return f'<span class="badge {css}">{escape(status)}</span>'


def render_section_html(
    *,
    section: dict[str, Any],
    stage5_root: Path,
    figure_payloads_by_stem: dict[str, dict[str, Any]],
) -> str:
    section_json = load_json(stage5_root / "reporter" / "sections" / f"{section['section_id']}.json")
    review_status = str(section.get("review_status", "needs_review"))
    review_badge = (
        '<span class="badge pass">author reviewed</span>'
        if review_status == "signed_off"
        else f'<span class="badge pending">{escape(review_status)}</span>'
    )
    parts = [
        f'<section class="card section-card" id="section-{escape(section["section_id"])}">',
        f"<h3>{escape(str(section.get('display_id', section['section_id'])))}. {escape(section['title'])}</h3>",
        '<div class="section-meta">',
        f'<span class="badge info">{escape(section["claim_type"])}</span>',
        review_badge,
        stage_status_badge(section["automated_status"]),
        f'<span class="badge info">{escape(str(section.get("review_group_label", "Core analytical sequence")))}</span>',
        "</div>",
        "<h4>Review Contract</h4>",
        "<table>",
        f"<tr><th>Review unit</th><td>{escape(str(section.get('display_id', section['section_id'])))}</td></tr>",
        f"<tr><th>Stable ID</th><td><code>{escape(str(section.get('stable_id', section['section_id'])))}</code></td></tr>",
        f"<tr><th>Result IDs</th><td>{escape(', '.join(section.get('result_ids', [])) or 'none')}</td></tr>",
        f"<tr><th>Source</th><td><code>{escape(section['source_markdown']['path'])}</code></td></tr>",
        f"<tr><th>Quantities</th><td>{escape(', '.join(section['quantity_refs']) or 'none')}</td></tr>",
        f"<tr><th>Theorem hints</th><td>{escape(', '.join(section['theorem_hints']) or 'none')}</td></tr>",
        f"<tr><th>Figures</th><td>{escape(', '.join(section['figures']) or 'none')}</td></tr>",
        "</table>",
        "<h4>Rendered Analytical Unit Text</h4>",
    ]
    for block in section_json.get("blocks", []):
        if not block.get("present"):
            continue
        parts.append('<div class="block">')
        parts.append(f'<span class="block-label">{escape(block.get("label", "block"))}</span>')
        parts.append(block.get("html", ""))
        parts.append("</div>")
    for stem in section.get("figures", []):
        figure = figure_payloads_by_stem[stem]
        image_path = Path(figure["image"]["path"])
        rel = Path("../..") / image_path.relative_to("runs")
        parts.extend(
            [
                '<div class="card">',
                f"<h4>{escape(figure['heading'])}</h4>",
                f'<img src="{escape(rel.as_posix())}" alt="{escape(figure["heading"])}">',
                f"<p class='small muted'>{escape(figure['caption_text']['description'])}</p>",
                "</div>",
            ]
        )
    parts.append("</section>")
    return "\n".join(parts)


def render_review_html(
    *,
    out_path: Path,
    document_manifest: dict[str, Any],
    section_payloads: list[dict[str, Any]],
    figure_payloads: list[dict[str, Any]],
    data_tables: list[dict[str, Any]],
    stage5_signoff: dict[str, Any],
    stage6_signoff: dict[str, Any],
    stage6_summary: dict[str, Any],
    stage6_validation: dict[str, Any],
    stage9_signoff: dict[str, Any],
    clinical: dict[str, Any],
    top_atlas_rows: list[dict[str, Any]],
    content_findings: dict[str, Any],
    source_hashes: dict[str, dict[str, Any]],
    language_gate: dict[str, Any],
    controlled_vocab_record: dict[str, Any],
    essay_overview_path: Path,
    review_rubric_path: Path,
    theorem_crosswalk: list[dict[str, Any]],
    out_root: Path,
    stage5_root: Path,
) -> None:
    figure_by_stem = {payload["stem"]: payload for payload in figure_payloads}
    grouped_sections: list[tuple[str, str, list[dict[str, Any]]]] = []
    for item in section_payloads:
        group_key = str(item.get("review_group", "core_sequence"))
        group_label = str(item.get("review_group_label", group_key.replace("_", " ").title()))
        if not grouped_sections or grouped_sections[-1][0] != group_key:
            grouped_sections.append((group_key, group_label, []))
        grouped_sections[-1][2].append(item)
    source_rows = [
        {"path": path, "sha256": record.get("sha256", "missing"), "bytes": record.get("bytes", "missing")}
        for path, record in sorted(source_hashes.items())
    ]
    stage6_top_columns = [
        ("grid_id", "Grid"),
        ("truth", "Truth"),
        ("n", "n"),
        ("x", "x"),
        ("pr_tier_discordant", "Pr(tier discordance)"),
        ("pr_tier_plug_gt_fixed", "Pr(plug-in tier > fixed)"),
        ("pr_tier_plug_lt_fixed", "Pr(plug-in tier < fixed)"),
        ("mean_tier_diff", "Mean tier difference"),
    ]
    by_grid_columns = [
        ("grid_id", "Grid"),
        ("rows", "Rows"),
        ("nonzero_discordance_cells", "Nonzero cells"),
        ("cells_ge_0_01", "Cells >= 0.01"),
        ("cells_ge_0_05", "Cells >= 0.05"),
        ("max_tier_discordance", "Max Pr(discordance)"),
    ]
    clinical_rows = [
        {"metric": "Probe rows", "value": clinical.get("comparison_scoreable_rows")},
        {"metric": "Probe-row tier shifts", "value": clinical.get("tier_shift_count")},
        {"metric": "Probe-row tier-shift rate", "value": clinical.get("tier_shift_rate_probe_rows")},
        {"metric": "Unique row ids with any shift", "value": clinical.get("unique_row_ids_with_any_shift")},
        {
            "metric": "Unique row-id any-shift rate",
            "value": clinical.get("unique_row_id_any_shift_rate", "Unavailable in the released aggregate"),
        },
    ]
    theorem_rows = [
        {
            "claim": item.get("claim", ""),
            "theorems": ", ".join(item.get("theorem_names", [])),
            "status": item.get("verification", item.get("status", "")),
        }
        for item in theorem_crosswalk
    ]

    essay_html = ""
    if essay_overview_path.exists():
        essay_html = md_to_html(essay_overview_path.read_text(encoding="utf-8"))
    review_rubric_html = ""
    if review_rubric_path.exists():
        review_rubric_html = md_to_html(review_rubric_path.read_text(encoding="utf-8"))

    parts = [
        "<!doctype html>",
        "<html lang='en'>",
        "<head>",
        "<meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        f"<title>{escape(document_manifest.get('title', 'Stage 7 Analytical Review Walkthrough'))}</title>",
        f"<style>{CSS}</style>",
        "</head>",
        "<body>",
        "<div class='layout'>",
        "<nav>",
        "<p class='nav-title'>Stage 7A Review</p>",
        "<p class='small muted'>Deterministic analytical package for content review.</p>",
        "<p class='nav-section'>Overview</p>",
        "<ul class='nav-list'>",
        "<li><a href='#overview'>Status</a></li>",
        "<li><a href='#review-protocol'>Review protocol</a></li>",
        "<li><a href='#essay'>Essay alignment</a></li>",
        "<li><a href='#language'>Language lock</a></li>",
        "<li><a href='#stage6'>Stage 6 atlas</a></li>",
        "<li><a href='#content-findings'>Content findings</a></li>",
        "<li><a href='#figures'>Figures</a></li>",
        "<li><a href='#sources'>Source hashes</a></li>",
        "</ul>",
        "<p class='nav-section'>Analytical Units</p>",
    ]
    for _group_key, group_label, group_sections in grouped_sections:
        parts.append(f"<p class='nav-section'>{escape(group_label)}</p><ul class='nav-list'>")
        for section in group_sections:
            parts.append(
                f"<li><a href='#section-{escape(section['section_id'])}'>"
                f"{escape(str(section.get('display_id', section['section_id'])))}</a></li>"
            )
        parts.append("</ul>")
    parts.extend(
        [
            "</nav>",
            "<main>",
            "<section id='overview'>",
            f"<h1>{escape(document_manifest.get('title', 'Stage 7 Analytical Review Walkthrough'))}</h1>",
            "<p class='muted'>Stage 7A analytical evidence review surface. This is not a completed manuscript, does not set main/supplement placement, and does not create new scientific results.</p>",
            "<div class='grid grid-3'>",
            "<div class='card'><h3>Stage 5 Baseline</h3>"
            + stage_status_badge(str(stage5_signoff.get("status", "UNKNOWN")))
            + f"<p class='small muted'>Source: <code>{escape(repo_relative(stage5_root))}</code></p></div>",
            "<div class='card'><h3>Stage 6 Atlas</h3>"
            + stage_status_badge(str(stage6_signoff.get("status", "UNKNOWN")))
            + f"<p class='small muted'>Rows: {escape(format_value(stage6_summary.get('rows', 'unknown')))}</p></div>",
            "<div class='card'><h3>Stage 9A Result Crosscheck</h3>"
            + stage_status_badge(str(stage9_signoff.get("status", "UNKNOWN")))
            + f"<p class='small muted'>Hard failures: {escape(format_value(stage9_signoff.get('hard_fail_count', 'unknown')))}</p></div>",
            "<div class='card'><h3>Stage 7A Package</h3>"
            + stage_status_badge("READY_FOR_REVIEW")
            + "<p class='small muted'>Author content signoff remains pending until every analytical unit is reviewed.</p></div>",
            "</div>",
            "<div class='card'><h3>Claim Discipline</h3>",
            "<p>The review package keeps four evidence layers separate: theorem-backed algebra, Stage 5 simulation-backed baseline results, Stage 6 exact finite-sample atlas results, and clinical-overlay summaries. It does not claim that all disease-gene settings fail, and it reports both failure and non-failure regions.</p>",
            "</div>",
            "</section>",
            "<section id='review-protocol'>",
            "<h2>Review Protocol</h2>",
            "<div class='card'>",
            f"<p>Source: <code>{escape(repo_relative(review_rubric_path))}</code></p>",
            review_rubric_html if review_rubric_html else "<p class='blocked'>Review rubric source is missing.</p>",
            "</div>",
            "</section>",
            "<section id='essay'>",
            "<h2>Essay Alignment</h2>",
            "<div class='card'>",
            f"<p>Source: <code>{escape(repo_relative(essay_overview_path))}</code></p>",
            "<p class='small muted'>This panel is included to keep the HTML review surface aligned with the prose essay and analytical unit structure. The cards below remain the authoritative rendered review units.</p>",
            "<details>",
            "<summary>Show essay overview source render</summary>",
            essay_html if essay_html else "<p class='blocked'>Essay overview source is missing.</p>",
            "</details>",
            "</div>",
            "</section>",
            "<section id='language'>",
            "<h2>Language Lock</h2>",
            "<div class='card'>",
            "<h3>Controlled Vocabulary Gate</h3>",
            stage_status_badge(str(language_gate["status"])),
            f"<p>Controlled vocabulary: <code>{escape(controlled_vocab_record['path'])}</code></p>",
            f"<p class='small muted'>SHA-256: <code>{escape(controlled_vocab_record.get('sha256', 'missing'))}</code></p>",
            f"<p>Checked files: {language_gate['checked_file_count']}; automated banned-term violations: {language_gate['violation_count']}.</p>",
            "<p class='small muted'>Contextual policy terms such as plain \"boundary\" are not automatically failed; they remain reviewer checks under the controlled vocabulary.</p>",
            "</div>",
            "</section>",
            "<section id='sections'>",
            "<h2>Analytical Unit Review Panels</h2>",
            "<p class='small muted'>PASS means automated gates are satisfied for the unit payload; author review is still required before any gated package build or manuscript drafting step.</p>",
        ]
    )
    for section in section_payloads:
        parts.append(
            render_section_html(
                section=section,
                stage5_root=stage5_root,
                figure_payloads_by_stem=figure_by_stem,
            )
        )
    parts.extend(
        [
            "</section>",
            "<section id='stage6'>",
            "<h2>Stage 6 Exact Failure-Space Atlas</h2>",
            "<div class='card'>",
            "<h3>Atlas Summary</h3>",
            "<p>The Stage 6 atlas is an exact finite-sum consequence map. Monte Carlo appears only as a parity audit, not as the primary source of the atlas probabilities.</p>",
            html_table(stage6_summary.get("by_grid", []), by_grid_columns),
            "</div>",
            "<div class='card'>",
            "<h3>Direction Summary</h3>",
            html_table(
                [{"metric": key, "value": value} for key, value in sorted(stage6_summary.get("direction_summary", {}).items())],
                [("metric", "Metric"), ("value", "Value")],
            ),
            "</div>",
            "<div class='card'>",
            "<h3>Top Tier-Discordant Cells</h3>",
            html_table(top_atlas_rows, stage6_top_columns),
            "<p class='small muted'>Top rows are ranked from <code>runs/stage6-failure-atlas/exact/full_exact_modal.csv</code> by exact tier-discordance probability.</p>",
            "</div>",
            "<div class='card'>",
            "<h3>Local-vs-Modal Validation</h3>",
            stage_status_badge(str(stage6_validation.get("status", "UNKNOWN"))),
            f"<p>Soft warnings: {len(stage6_validation.get('soft_warnings', []))}. These are secondary descriptor warnings; primary probability and tier fields remain strict.</p>",
            "</div>",
            "<div class='card'>",
            "<h3>Clinical Consequence Summary</h3>",
            "<p>Probe-row denominators and unique-row denominators are reported separately.</p>",
            html_table(clinical_rows, [("metric", "Metric"), ("value", "Value")]),
            "</div>",
            "</section>",
            "<section id='content-findings'>",
            "<h2>Content Findings For Post-Review Integration</h2>",
            "<div class='card'>",
            "<p>These are non-blocking review findings surfaced by Stage 7A so later package integration and manuscript drafting do not lose important interpretation details.</p>",
            html_table(
                [
                    {
                        "id": item["id"],
                        "severity": item["severity"],
                        "finding": item["finding"],
                        "stage7b_action": item["stage7b_action"],
                    }
                    for item in content_findings.get("findings", [])
                ],
                [
                    ("id", "ID"),
                    ("severity", "Severity"),
                    ("finding", "Finding"),
                    ("stage7b_action", "Post-review action"),
                ],
            ),
            "</div>",
            "</section>",
            "<section id='figures'>",
            "<h2>Analytical Figure Review Panels</h2>",
        ]
    )
    for figure in figure_payloads:
        image_path = Path(figure["image"]["path"])
        rel = Path("../..") / image_path.relative_to("runs")
        parts.extend(
            [
                "<div class='card figure-row'>",
                f"<div><img src='{escape(rel.as_posix())}' alt='{escape(figure['heading'])}'></div>",
                "<div>",
                f"<h3>{escape(figure['heading'])}</h3>",
                f"<p>{escape(figure['caption_text']['description'])}</p>",
                f"<p class='small muted'>{escape(figure['caption_text']['stats'])}</p>",
                f"<p class='small muted'>Quantities: {escape(', '.join(figure['quantity_refs']) or 'none')}</p>",
                f"<p class='small muted'>Image SHA-256: <code>{escape(figure['image'].get('sha256', 'missing'))}</code></p>",
                "</div>",
                "</div>",
            ]
        )
    parts.extend(
        [
            "</section>",
            "<section id='data-tables'>",
            "<h2>Data Table Review Contracts</h2>",
            html_table(
                [
                    {
                        "id": table["id"],
                        "title": table["title"],
                        "source": table["source"]["path"],
                        "row_count": table.get("row_count", ""),
                        "review_status": table["review_status"],
                    }
                    for table in data_tables
                ],
                [
                    ("id", "ID"),
                    ("title", "Title"),
                    ("source", "Source"),
                    ("row_count", "Rows"),
                    ("review_status", "Review"),
                ],
            ),
            "</section>",
            "<section id='theorems'>",
            "<h2>Theorem Crosswalk</h2>",
            html_table(theorem_rows, [("claim", "Claim"), ("theorems", "Theorems"), ("status", "Status")]),
            "</section>",
            "<section id='sources'>",
            "<h2>Source Hashes</h2>",
            html_table(source_rows, [("path", "Path"), ("sha256", "SHA-256"), ("bytes", "Bytes")]),
            "</section>",
            "</main>",
            "</div>",
            "</body>",
            "</html>",
        ]
    )
    write_text(out_path, "\n".join(parts))


def build(args: argparse.Namespace) -> dict[str, Any]:
    stage5_root = Path(args.stage5_root)
    stage6_root = Path(args.stage6_root)
    stage9_root = Path(args.stage9_root)
    out_root = Path(args.out_root)
    controlled_vocab_path = Path(args.controlled_vocab)
    ensure_not_locked_root(out_root, [stage5_root, stage6_root])

    failures: list[str] = []
    stage5_signoff = load_required_json(stage5_root / "audit" / "signoff.json", failures)
    stage5_validation = load_required_json(stage5_root / "audit" / "validation.json", failures)
    stage6_signoff = load_required_json(stage6_root / "audit" / "failure_atlas_signoff.json", failures)
    stage6_summary = load_required_json(stage6_root / "audit" / "full_atlas_summary.json", failures)
    stage6_validation = load_required_json(stage6_root / "audit" / "full_modal_validation.json", failures)
    stage6_manifest = load_required_json(stage6_root / "audit" / "artifact_manifest.json", failures)
    stage9_signoff = load_required_json(stage9_root / "audit" / "signoff.json", failures)
    clinical, clinical_source_path = load_clinical_summary(stage6_root, stage6_manifest, failures)
    projection_manifest = load_required_json(stage6_root / "projections" / "row_projection_manifest.json", failures)
    document_manifest = load_required_json(stage5_root / "reporter" / "document_manifest.json", failures)
    quantities = load_required_json(stage5_root / "quantities" / "quantities.json", failures)
    theorem_crosswalk = load_required_json(stage5_root / "inputs" / "formal" / "theorem_crosswalk.json", failures)

    if stage5_signoff.get("status") != "PASS":
        failures.append("Stage 5 baseline signoff is not PASS")
    if stage5_validation.get("hard_fail_count", 1) != 0:
        failures.append("Stage 5 validation has hard failures")
    if stage6_signoff.get("status") != "PASS":
        failures.append("Stage 6 atlas signoff is not PASS")
    if stage6_summary.get("status") != "PASS":
        failures.append("Stage 6 full atlas summary is not PASS")
    if stage6_manifest.get("status") != "PASS":
        failures.append("Stage 6 artifact manifest is not PASS")
    if stage9_signoff.get("status") != "PASS":
        failures.append("Stage 9A result crosscheck signoff is not PASS")
    if stage9_signoff.get("hard_fail_count", 1) != 0:
        failures.append("Stage 9A result crosscheck has hard failures")

    language_scan_paths = []
    if document_manifest:
        for section in document_manifest.get("sections", []):
            language_scan_paths.append(Path("manuscript/sections") / section["file"])
    if ESSAY_OVERVIEW.exists():
        language_scan_paths.append(ESSAY_OVERVIEW)
    if REVIEW_RUBRIC.exists():
        language_scan_paths.append(REVIEW_RUBRIC)
    language_scan_paths.extend(path for path in Path("manuscript").glob("*.md") if path.name != controlled_vocab_path.name)
    language_scan_paths.extend(
        [
            Path("manuscript/walkthrough_config.yaml"),
            Path("config/reporting_contract.yaml"),
            stage5_root / "document" / "walkthrough.html",
        ]
    )
    language_scan_paths.extend(sorted((stage5_root / "document").glob("*.pandoc.md")))
    language_scan_paths.extend(sorted((stage5_root / "reporter" / "legends").glob("*.json")))
    language_scan_paths.extend(sorted((stage5_root / "reporter" / "sections").glob("*.json")))
    language_scan_paths = sorted({path for path in language_scan_paths if path.exists()}, key=repo_relative)
    banned_terms = parse_banned_terms(controlled_vocab_path)
    language_gate = scan_language(language_scan_paths, banned_terms)
    language_gate["controlled_vocabulary"] = file_record(controlled_vocab_path)
    language_gate["scanned_paths"] = [repo_relative(path) for path in language_scan_paths]
    if language_gate["status"] != "PASS":
        failures.append("controlled vocabulary language gate failed")

    top_atlas_rows = read_top_atlas_rows(stage6_root / "exact" / "full_exact_modal.csv", count=12)

    source_paths = source_hash_paths(
        stage5_root=stage5_root,
        stage6_root=stage6_root,
        stage9_root=stage9_root,
        controlled_vocab_path=controlled_vocab_path,
        document_manifest=document_manifest,
        clinical_source_path=clinical_source_path,
    )
    source_hashes = build_source_hashes(source_paths)
    content_findings = build_content_findings(
        top_atlas_rows=top_atlas_rows,
        clinical=clinical,
        stage6_signoff=stage6_signoff,
        stage6_summary=stage6_summary,
    )
    review_status = load_review_status(REVIEW_STATUS)

    section_payloads = []
    figure_payloads = []
    data_tables = []
    if document_manifest and quantities:
        section_payloads = copy_section_payloads(
            stage5_root=stage5_root,
            out_root=out_root,
            document_manifest=document_manifest,
            quantities=quantities,
            language_report=language_gate,
            review_status=review_status,
        )
        figure_payloads = write_figure_payloads(stage5_root, out_root, document_manifest)
        data_tables = write_data_table_payloads(
            stage5_root=stage5_root,
            stage6_root=stage6_root,
            out_root=out_root,
            quantities=quantities,
            stage6_summary=stage6_summary,
            clinical=clinical,
            clinical_source_path=clinical_source_path,
            top_atlas_rows=top_atlas_rows,
        )

    section_hard_failures = [
        f"{section['section_id']}:{failure}"
        for section in section_payloads
        for failure in section.get("hard_failures", [])
    ]
    failures.extend(section_hard_failures)

    section_status = {
        "schema_id": "stage7_section_status_v1",
        "section_count": len(section_payloads),
        "mapped_section_count": sum(1 for section in section_payloads if section["claim_type"] != "unmapped"),
        "automated_pass_count": sum(1 for section in section_payloads if section["automated_status"] == "PASS"),
        "needs_review_count": sum(1 for section in section_payloads if section["review_status"] != "signed_off"),
        "sections": [
            {
                "section_id": section["section_id"],
                "title": section["title"],
                "claim_type": section["claim_type"],
                "automated_status": section["automated_status"],
                "review_status": section["review_status"],
                "hard_failures": section["hard_failures"],
            }
            for section in section_payloads
        ],
    }

    hard_failures = sorted(set(failures))
    automated_status = "PASS" if not hard_failures else "FAIL"
    needs_review_count = section_status["needs_review_count"]
    stage7a_signed_off = (
        automated_status == "PASS"
        and bool(review_status.get("stage7a_signed_off"))
        and str(review_status.get("manual_review_status")) == "PASS"
        and needs_review_count == 0
    )
    signoff = {
        "schema_id": "stage7_review_signoff_v1",
        "review_scope": "historical_stage5_stage6_control",
        "current_publication_qualification": False,
        "status": "PASS" if stage7a_signed_off else "READY_FOR_REVIEW" if automated_status == "PASS" else "BLOCKED",
        "automated_status": automated_status,
        "stage7a_signed_off": stage7a_signed_off,
        "manual_review_status": str(review_status.get("manual_review_status", "PENDING")),
        "document_ready_for_review": automated_status == "PASS",
        "hard_fail_count": len(hard_failures),
        "hard_failures": hard_failures,
        "run_root": repo_relative(out_root),
        "document": repo_relative(out_root / "document" / "walkthrough.html"),
        "stage5": {
            "root": repo_relative(stage5_root),
            "signoff_status": stage5_signoff.get("status"),
            "validation_hard_fail_count": stage5_validation.get("hard_fail_count"),
        },
        "stage6": {
            "root": repo_relative(stage6_root),
            "signoff_status": stage6_signoff.get("status"),
            "summary_status": stage6_summary.get("status"),
            "rows": stage6_summary.get("rows"),
            "artifact_manifest_file_count": stage6_manifest.get("file_count"),
            "projection_rows": projection_manifest.get("rows"),
        },
        "stage9a": {
            "root": repo_relative(stage9_root),
            "signoff_status": stage9_signoff.get("status"),
            "hard_fail_count": stage9_signoff.get("hard_fail_count"),
            "advisory_count": stage9_signoff.get("advisory_count"),
        },
        "language_gate": {
            "status": language_gate["status"],
            "violation_count": language_gate["violation_count"],
            "controlled_vocabulary_sha256": language_gate["controlled_vocabulary"].get("sha256"),
        },
        "section_status": {
            "section_count": section_status["section_count"],
            "mapped_section_count": section_status["mapped_section_count"],
            "needs_review_count": needs_review_count,
        },
        "review_status_source": repo_relative(REVIEW_STATUS) if REVIEW_STATUS.exists() else None,
    }

    write_output_json(out_root / "audit" / "language_gate.json", language_gate)
    write_output_json(out_root / "audit" / "source_hashes.json", source_hashes)
    write_output_json(out_root / "audit" / "section_status.json", section_status)
    write_output_json(out_root / "audit" / "content_findings.json", content_findings)
    source_hashes_record = file_record(out_root / "audit" / "source_hashes.json")
    signoff["source_hashes"] = source_hashes_record
    signoff["source_hash_count"] = len(source_hashes)
    signoff["content_findings"] = {
        **file_record(out_root / "audit" / "content_findings.json"),
        "status": content_findings["status"],
        "finding_count": content_findings["finding_count"],
        "finding_ids": sorted(item["id"] for item in content_findings["findings"]),
        "path": repo_relative(out_root / "audit" / "content_findings.json"),
    }
    write_output_json(out_root / "audit" / "signoff.json", signoff)

    if document_manifest and section_payloads:
        render_review_html(
            out_path=out_root / "document" / "walkthrough.html",
            document_manifest=document_manifest,
            section_payloads=section_payloads,
            figure_payloads=figure_payloads,
            data_tables=data_tables,
            stage5_signoff=stage5_signoff,
            stage6_signoff=stage6_signoff,
            stage6_summary=stage6_summary,
            stage6_validation=stage6_validation,
            stage9_signoff=stage9_signoff,
            clinical=clinical,
            top_atlas_rows=top_atlas_rows,
            content_findings=content_findings,
            source_hashes=source_hashes,
            language_gate=language_gate,
            controlled_vocab_record=file_record(controlled_vocab_path),
            essay_overview_path=ESSAY_OVERVIEW,
            review_rubric_path=REVIEW_RUBRIC,
            theorem_crosswalk=theorem_crosswalk,
            out_root=out_root,
            stage5_root=stage5_root,
        )
        output_language_gate = scan_language([out_root / "document" / "walkthrough.html"], banned_terms)
        write_output_json(out_root / "audit" / "rendered_language_gate.json", output_language_gate)
        if output_language_gate["status"] != "PASS":
            signoff["status"] = "BLOCKED"
            signoff["automated_status"] = "FAIL"
            signoff["document_ready_for_review"] = False
            signoff["hard_failures"] = sorted(
                set([*signoff["hard_failures"], "rendered Stage 7 walkthrough language gate failed"])
            )
            signoff["hard_fail_count"] = len(signoff["hard_failures"])
            write_output_json(out_root / "audit" / "signoff.json", signoff)

    return signoff


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage5-root", default=str(STAGE5_ROOT))
    parser.add_argument("--stage6-root", default=str(STAGE6_ROOT))
    parser.add_argument("--stage9-root", default=str(STAGE9_RESULT_ROOT))
    parser.add_argument("--out-root", default=str(OUT_ROOT))
    parser.add_argument("--controlled-vocab", default=str(CONTROLLED_VOCAB))
    args = parser.parse_args()
    signoff = build(args)
    if signoff["automated_status"] != "PASS":
        raise SystemExit("Stage 7 review blocked: " + "; ".join(signoff["hard_failures"]))


if __name__ == "__main__":
    main()
