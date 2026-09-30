#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import re
from typing import Any

from scripts.pipeline_common import load_json, load_yaml, sha256_file, write_json

ORDER_DEPENDENT_RE = re.compile(
    r"\b(?:Fig\.|Figure|Figures|Table|Tables)\s+S?\d+\b",
    re.IGNORECASE,
)
ORDER_DEPENDENT_CONSTANT_RE = re.compile(
    r"^\s*(?:SECTION|FIGURE|TABLE|DISPLAY)_[A-Z0-9_]*(?:NUMBERS|ORDER|LABELS)\s*=",
    re.MULTILINE,
)
LEGACY_FIGURE_STEM_RE = re.compile(r"\bfigureS?\d{2}_[A-Za-z0-9_]+\b")
LEGACY_STABLE_ID_RE = re.compile(r"^(?:fig|figure)S?\d+", re.IGNORECASE)
POSITIONAL_RESULT_ID_RE = re.compile(
    r"(?:^|[._-])(?:figure|fig|section|sec|table|tbl|supp|supplement)S?\d+(?:$|[._-])",
    re.IGNORECASE,
)
FINAL_MANUSCRIPT_LAYER_FILES = {
    "main_manuscript.md",
}
ORDER_DEPENDENT_LABEL_CONTRACT_FILES = {
    "figure_captions.md",
    "figure_style_guide.md",
    "release_freeze_checklist.md",
}


def as_string_list(value: object, *, context: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{context} must be a list of strings")
    return list(value)


def registry_results(registry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    results = registry.get("results", {})
    if not isinstance(results, dict):
        raise ValueError("registry must contain a `results` mapping")
    return results


def registry_quantity_map(results: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    quantity_map: dict[str, list[str]] = {}
    for result_id, result in results.items():
        for quantity_key in as_string_list(result.get("quantity_keys", []), context=f"{result_id}.quantity_keys"):
            quantity_map.setdefault(quantity_key, []).append(result_id)
    return {key: sorted(value) for key, value in sorted(quantity_map.items())}


def registry_exemptions(registry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    exemptions = registry.get("quantity_exemptions", {})
    if not isinstance(exemptions, dict):
        raise ValueError("registry `quantity_exemptions` must be a mapping")
    return exemptions


def collect_registry_representations(  # noqa: C901
    results: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    maps: dict[str, dict[str, Any]] = {
        "sections": {},
        "figures": {},
        "figure_aliases": {},
        "notebooks": {},
        "visual_nodes": {},
        "tables": {},
    }

    def add(kind: str, identifier: str, result_id: str, extra: dict[str, Any] | None = None) -> None:
        entry = maps[kind].setdefault(identifier, {"result_ids": set()})
        entry["result_ids"].add(result_id)
        if extra:
            for key, value in extra.items():
                if key not in entry or not entry[key]:
                    entry[key] = value
                elif entry[key] != value:
                    entry.setdefault("conflicts", []).append({key: [entry[key], value]})

    def add_figure(*, stable_id: str, stem: str, result_id: str) -> None:
        identifier = stable_id or stem
        entry = maps["figures"].setdefault(
            identifier,
            {
                "result_ids": set(),
                "legacy_stems": set(),
            },
        )
        entry["result_ids"].add(result_id)
        if stem:
            entry["legacy_stems"].add(stem)

        if stem:
            alias = maps["figure_aliases"].setdefault(
                stem,
                {
                    "stable_id": identifier,
                    "result_ids": set(),
                },
            )
            alias["result_ids"].add(result_id)
            if alias.get("stable_id") != identifier:
                alias.setdefault("conflicts", []).append(
                    {"stable_id": [alias.get("stable_id"), identifier]}
                )

    for result_id, result in results.items():
        representations = result.get("representations", {})
        if not isinstance(representations, dict):
            continue

        for section_id in representations.get("sections", []) or []:
            add("sections", str(section_id), result_id)
        for notebook_id in representations.get("notebooks", []) or []:
            add("notebooks", str(notebook_id), result_id)
        for node_id in representations.get("visual_nodes", []) or []:
            add("visual_nodes", str(node_id), result_id)
        for table_id in representations.get("tables", []) or []:
            add("tables", str(table_id), result_id)

        for figure in representations.get("figures", []) or []:
            if isinstance(figure, str):
                add_figure(stable_id="", stem=figure, result_id=result_id)
                continue
            if not isinstance(figure, dict):
                continue
            stem = str(figure.get("stem", ""))
            stable_id = str(figure.get("stable_id", ""))
            if not stem and not stable_id:
                continue
            add_figure(stable_id=stable_id, stem=stem, result_id=result_id)

    normalized: dict[str, dict[str, Any]] = {}
    for kind, mapping in maps.items():
        normalized[kind] = {}
        for identifier, entry in sorted(mapping.items()):
            row = {
                key: sorted(value) if isinstance(value, set) else value
                for key, value in entry.items()
            }
            if "result_ids" in row:
                row["result_ids"] = sorted(row["result_ids"])
            normalized[kind][identifier] = row
    return normalized


def active_source_paths(repo_root: Path, run_root: Path) -> list[Path]:
    paths = [
        repo_root / "config" / "reporting_contract.yaml",
        repo_root / "config" / "result_registry.yaml",
        repo_root / "manuscript" / "walkthrough_config.yaml",
        *sorted(
            path
            for path in (repo_root / "manuscript").glob("*.md")
            if path.name != "controlled_vocabulary.md"
            and path.name not in FINAL_MANUSCRIPT_LAYER_FILES
            and path.name not in ORDER_DEPENDENT_LABEL_CONTRACT_FILES
        ),
        *sorted((repo_root / "manuscript" / "sections").glob("*.md")),
        *sorted((repo_root / "notebooks").glob("*.py")),
    ]
    for generated in (
        run_root / "document" / "analysis_package.pandoc.md",
        run_root / "document" / "walkthrough.html",
    ):
        if generated.exists():
            paths.append(generated)
    return [path for path in paths if path.exists()]


def compatibility_scan_paths(repo_root: Path) -> list[Path]:
    paths = [
        repo_root / "README.md",
        repo_root / "RESULTS.md",
        repo_root / "REPRODUCE.md",
        *sorted((repo_root / "tests").glob("test_*.py")),
    ]
    return [path for path in paths if path.exists()]


def classify_legacy_stem_context(text: str, start: int, end: int) -> str:
    context = text[max(0, start - 160) : min(len(text), end + 160)].lower()
    compatibility_terms = (
        "compatibility",
        "filename",
        "filenames",
        "file",
        "files",
        "path",
        "paths",
        "stem",
        "stems",
        "output",
        "outputs",
        "manifest",
        "manifests",
        "glob",
        "expected_figure_stems",
        "png",
        "render.json",
    )
    if any(term in context for term in compatibility_terms):
        return "compatibility_path_key"
    return "unclassified_legacy_stem"


def quantity_refs_for(payload: dict[str, Any]) -> list[str]:
    refs = payload.get("quantity_refs", [])
    if isinstance(refs, list):
        return [str(item) for item in refs if isinstance(item, str)]
    return []


def artifact_quantity_status(
    *,
    artifact_result_ids: list[str],
    quantity_refs: list[str],
    result_quantities: dict[str, set[str]],
    exempt_quantities: set[str],
) -> dict[str, Any]:
    allowed: set[str] = set(exempt_quantities)
    for result_id in artifact_result_ids:
        allowed.update(result_quantities.get(result_id, set()))
    unaccounted = sorted(set(quantity_refs) - allowed)
    return {
        "quantity_refs": sorted(set(quantity_refs)),
        "unaccounted_quantity_refs": unaccounted,
        "quantity_refs_accounted": len(unaccounted) == 0,
    }


def compare_expected(
    *,
    actual_result_ids: list[str],
    expected_result_ids: list[str],
    known_result_ids: set[str],
) -> dict[str, Any]:
    actual = sorted(set(actual_result_ids))
    expected = sorted(set(expected_result_ids))
    unknown = sorted(set(actual) - known_result_ids)
    missing = sorted(set(expected) - set(actual))
    unexpected = sorted(set(actual) - set(expected)) if expected else []
    return {
        "actual_result_ids": actual,
        "expected_result_ids": expected,
        "unknown_result_ids": unknown,
        "missing_expected_result_ids": missing,
        "unexpected_result_ids": unexpected,
        "result_ids_match_registry": not unknown and not missing and not unexpected,
    }


def main() -> None:  # noqa: C901
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-root", default="runs/contract-check")
    parser.add_argument("--result-registry", default="config/result_registry.yaml")
    parser.add_argument("--out-root", default="runs/stage9-result-crosscheck")
    args = parser.parse_args()

    repo_root = Path.cwd()
    run_root = Path(args.run_root)
    registry_path = Path(args.result_registry)
    out_root = Path(args.out_root)
    audit_root = out_root / "audit"
    audit_root.mkdir(parents=True, exist_ok=True)

    registry = load_yaml(registry_path)
    quantities = load_json(run_root / "quantities" / "quantities.json")
    results = registry_results(registry)
    known_result_ids = set(results)
    quantity_map = registry_quantity_map(results)
    exemptions = registry_exemptions(registry)
    exempt_quantity_keys = set(exemptions)
    representations = collect_registry_representations(results)
    result_quantities = {
        result_id: set(as_string_list(result.get("quantity_keys", []), context=f"{result_id}.quantity_keys"))
        for result_id, result in results.items()
    }

    registry_failures: list[dict[str, Any]] = []
    for result_id, result in sorted(results.items()):
        if POSITIONAL_RESULT_ID_RE.search(result_id):
            registry_failures.append({"result_id": result_id, "error": "positional_result_id"})
        if not result.get("title"):
            registry_failures.append({"result_id": result_id, "error": "missing_title"})
        if not result.get("evidence_class"):
            registry_failures.append({"result_id": result_id, "error": "missing_evidence_class"})

    for stable_id, figure in representations["figures"].items():
        if not stable_id:
            registry_failures.append(
                {
                    "stable_id": stable_id,
                    "result_ids": figure.get("result_ids", []),
                    "error": "missing_figure_stable_id",
                }
            )
        if stable_id and LEGACY_STABLE_ID_RE.search(stable_id):
            registry_failures.append(
                {
                    "stable_id": stable_id,
                    "result_ids": figure.get("result_ids", []),
                    "error": "order_dependent_stable_id",
                }
            )
        legacy_stems = list(figure.get("legacy_stems", []))
        if stable_id in legacy_stems:
            registry_failures.append(
                {
                    "stable_id": stable_id,
                    "result_ids": figure.get("result_ids", []),
                    "legacy_stems": legacy_stems,
                    "error": "stable_id_reuses_legacy_stem",
                }
            )
    for stem, alias in representations["figure_aliases"].items():
        if alias.get("conflicts"):
            registry_failures.append(
                {
                    "figure_stem": stem,
                    "error": "legacy_stem_alias_conflict",
                    "conflicts": alias["conflicts"],
                }
            )

    missing_registry_quantities = sorted(set(quantity_map) - set(quantities))
    unowned_quantities = sorted(set(quantities) - set(quantity_map) - exempt_quantity_keys)
    quantity_report = {
        "schema_id": "stage9a_quantity_result_membership_v1",
        "quantity_count": len(quantities),
        "result_quantity_count": len(quantity_map),
        "exempt_quantity_count": len(exemptions),
        "missing_registry_quantities": missing_registry_quantities,
        "unowned_quantities": unowned_quantities,
        "quantity_to_result_ids": quantity_map,
        "quantity_exemptions": exemptions,
        "hard_fail_count": len(missing_registry_quantities) + len(unowned_quantities),
    }

    figure_rows = []
    manifest_dir = run_root / "reporter" / "manifests"
    legend_dir = run_root / "reporter" / "legends"
    figure_meta_dir = run_root / "figures"
    for manifest_path in sorted(manifest_dir.glob("*.json")):
        manifest = load_json(manifest_path)
        stem = str(manifest.get("stem") or manifest_path.stem)
        stable_id = str(manifest.get("stable_id", ""))
        expected = representations["figures"].get(stable_id, {})
        alias_expected = representations["figure_aliases"].get(stem, {})
        result_ids = as_string_list(manifest.get("result_ids", []), context=f"{stem}.result_ids")
        row = {
            "stem": stem,
            "stable_id": stable_id,
            "legacy_stem": stem,
            "registry_join_key": "stable_id",
            "stable_id_in_registry": bool(expected),
            "expected_legacy_stems": expected.get("legacy_stems", []),
            "legacy_stem_matches_registry_alias": alias_expected.get("stable_id", "") == stable_id,
            "legacy_stem_is_compatibility_alias": stem in expected.get("legacy_stems", []),
            **compare_expected(
                actual_result_ids=result_ids,
                expected_result_ids=expected.get("result_ids", []),
                known_result_ids=known_result_ids,
            ),
            "stable_id_matches_registry": bool(expected),
            "stable_id_is_order_independent": bool(stable_id)
            and stable_id != stem
            and not LEGACY_STABLE_ID_RE.search(stable_id),
        }
        quantity_refs = set(quantity_refs_for(manifest))
        legend_path = legend_dir / f"{stem}.json"
        if legend_path.exists():
            legend = load_json(legend_path)
            quantity_refs.update(quantity_refs_for(legend))
            row["legend_result_ids_match"] = sorted(legend.get("result_ids", [])) == sorted(result_ids)
            row["legend_stable_id_match"] = legend.get("stable_id", "") == manifest.get("stable_id", "")
        render_path = figure_meta_dir / f"{stem}.render.json"
        if render_path.exists():
            render = load_json(render_path)
            row["render_result_ids_match"] = sorted(render.get("result_ids", [])) == sorted(result_ids)
            row["render_stable_id_match"] = render.get("stable_id", "") == manifest.get("stable_id", "")
        row.update(
            artifact_quantity_status(
                artifact_result_ids=result_ids,
                quantity_refs=sorted(quantity_refs),
                result_quantities=result_quantities,
                exempt_quantities=exempt_quantity_keys,
            )
        )
        row["passed"] = all(
            [
                bool(result_ids),
                row["result_ids_match_registry"],
                row["stable_id_matches_registry"],
                row["stable_id_is_order_independent"],
                row["legacy_stem_matches_registry_alias"],
                row["legacy_stem_is_compatibility_alias"],
                row.get("legend_result_ids_match", True),
                row.get("legend_stable_id_match", True),
                row.get("render_result_ids_match", True),
                row.get("render_stable_id_match", True),
                row["quantity_refs_accounted"],
            ]
        )
        figure_rows.append(row)

    section_rows = []
    section_manifest_dir = run_root / "reporter" / "section_manifests"
    section_payload_dir = run_root / "reporter" / "sections"
    for manifest_path in sorted(section_manifest_dir.glob("*.json")):
        manifest = load_json(manifest_path)
        section_id = str(manifest.get("section_id") or manifest_path.stem)
        expected = representations["sections"].get(section_id, {})
        result_ids = as_string_list(manifest.get("result_ids", []), context=f"{section_id}.result_ids")
        stable_id = str(manifest.get("stable_id", ""))
        row = {
            "section_id": section_id,
            "stable_id": stable_id,
            **compare_expected(
                actual_result_ids=result_ids,
                expected_result_ids=expected.get("result_ids", []),
                known_result_ids=known_result_ids,
            ),
            "stable_id_matches_registry": stable_id == section_id,
            "stable_id_is_order_independent": bool(stable_id) and not LEGACY_STABLE_ID_RE.search(stable_id),
        }
        quantity_refs = set(quantity_refs_for(manifest))
        payload_path = section_payload_dir / f"{section_id}.json"
        if payload_path.exists():
            payload = load_json(payload_path)
            row["section_payload_result_ids_match"] = sorted(payload.get("result_ids", [])) == sorted(result_ids)
            row["section_payload_stable_id_match"] = payload.get("stable_id", "") == stable_id
            quantity_refs.update(quantity_refs_for(payload))
        row.update(
            artifact_quantity_status(
                artifact_result_ids=result_ids,
                quantity_refs=sorted(quantity_refs),
                result_quantities=result_quantities,
                exempt_quantities=exempt_quantity_keys,
            )
        )
        row["passed"] = all(
            [
                bool(result_ids),
                row["result_ids_match_registry"],
                row["stable_id_matches_registry"],
                row["stable_id_is_order_independent"],
                row.get("section_payload_result_ids_match", True),
                row.get("section_payload_stable_id_match", True),
                row["quantity_refs_accounted"],
            ]
        )
        section_rows.append(row)

    notebook_rows = []
    notebook_ref_dir = run_root / "reporter" / "notebook_refs"
    for ref_path in sorted(notebook_ref_dir.glob("*.json")):
        ref = load_json(ref_path)
        notebook = str(ref.get("notebook_name") or ref_path.stem)
        expected = representations["notebooks"].get(notebook, {})
        result_ids = as_string_list(ref.get("result_ids", []), context=f"{notebook}.result_ids")
        row = {
            "notebook": notebook,
            "section_id": ref.get("section_id"),
            **compare_expected(
                actual_result_ids=result_ids,
                expected_result_ids=expected.get("result_ids", []),
                known_result_ids=known_result_ids,
            ),
        }
        row.update(
            artifact_quantity_status(
                artifact_result_ids=result_ids,
                quantity_refs=quantity_refs_for(ref),
                result_quantities=result_quantities,
                exempt_quantities=exempt_quantity_keys,
            )
        )
        row["passed"] = bool(result_ids) and row["result_ids_match_registry"] and row["quantity_refs_accounted"]
        notebook_rows.append(row)

    visual_rows = []
    visual_path = run_root / "reporter" / "visual_abstract.json"
    if visual_path.exists():
        visual = load_json(visual_path)
        for node in visual.get("nodes", []):
            node_id = str(node.get("id", ""))
            expected = representations["visual_nodes"].get(node_id, {})
            result_ids = as_string_list(node.get("result_ids", []), context=f"visual.{node_id}.result_ids")
            row = {
                "node_id": node_id,
                **compare_expected(
                    actual_result_ids=result_ids,
                    expected_result_ids=expected.get("result_ids", []),
                    known_result_ids=known_result_ids,
                ),
            }
            row.update(
                artifact_quantity_status(
                    artifact_result_ids=result_ids,
                    quantity_refs=quantity_refs_for(node),
                    result_quantities=result_quantities,
                    exempt_quantities=exempt_quantity_keys,
                )
            )
            row["passed"] = bool(result_ids) and row["result_ids_match_registry"] and row["quantity_refs_accounted"]
            visual_rows.append(row)

    representation_report = {
        "schema_id": "stage9a_representation_result_links_v1",
        "figures": figure_rows,
        "sections": section_rows,
        "notebooks": notebook_rows,
        "visual_nodes": visual_rows,
    }
    representation_report["hard_fail_count"] = sum(
        1
        for rows in (figure_rows, section_rows, notebook_rows, visual_rows)
        for row in rows
        if not row.get("passed")
    )

    source_findings: list[dict[str, Any]] = []
    checked_source_paths = active_source_paths(repo_root, run_root)
    for path in checked_source_paths:
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in ORDER_DEPENDENT_RE.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            source_findings.append(
                {
                    "finding_type": "order_dependent_label_reference",
                    "path": path.relative_to(repo_root).as_posix()
                    if path.is_relative_to(repo_root)
                    else path.as_posix(),
                    "line": line,
                    "value": match.group(0),
                }
            )
        for match in ORDER_DEPENDENT_CONSTANT_RE.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            source_findings.append(
                {
                    "finding_type": "order_dependent_constant_mapping",
                    "path": path.relative_to(repo_root).as_posix()
                    if path.is_relative_to(repo_root)
                    else path.as_posix(),
                    "line": line,
                    "value": match.group(0).strip(),
                }
            )

    compatibility_findings: list[dict[str, Any]] = []
    for path in compatibility_scan_paths(repo_root):
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in LEGACY_FIGURE_STEM_RE.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            compatibility_findings.append(
                {
                    "path": path.relative_to(repo_root).as_posix(),
                    "line": line,
                    "value": match.group(0),
                    "classification": classify_legacy_stem_context(text, match.start(), match.end()),
                }
            )
    unclassified_compatibility_findings = [
        finding
        for finding in compatibility_findings
        if finding["classification"] != "compatibility_path_key"
    ]

    order_report = {
        "schema_id": "stage9a_order_dependent_identity_check_v1",
        "checked_source_paths": [
            path.relative_to(repo_root).as_posix() if path.is_relative_to(repo_root) else path.as_posix()
            for path in checked_source_paths
        ],
        "compatibility_scan_paths": [
            path.relative_to(repo_root).as_posix() for path in compatibility_scan_paths(repo_root)
        ],
        "compatibility_findings": compatibility_findings,
        "unclassified_compatibility_findings": unclassified_compatibility_findings,
        "source_findings": source_findings,
        "hard_fail_count": len(source_findings) + len(unclassified_compatibility_findings),
        "advisory_count": len(compatibility_findings) - len(unclassified_compatibility_findings),
    }

    registry_report = {
        "schema_id": "stage9a_result_registry_check_v1",
        "registry_path": registry_path.as_posix(),
        "registry_sha256": sha256_file(registry_path),
        "result_count": len(results),
        "result_ids": sorted(results),
        "representation_index": representations,
        "failures": registry_failures,
        "hard_fail_count": len(registry_failures),
    }

    manifest = {
        "schema_id": "stage9a_result_crosscheck_manifest_v1",
        "run_root": run_root.as_posix(),
        "result_registry": registry_path.as_posix(),
        "outputs": {
            "result_registry_check": (audit_root / "result_registry_check.json").as_posix(),
            "quantity_result_membership": (audit_root / "quantity_result_membership.json").as_posix(),
            "representation_result_links": (audit_root / "representation_result_links.json").as_posix(),
            "order_dependent_identity_check": (audit_root / "order_dependent_identity_check.json").as_posix(),
            "signoff": (audit_root / "signoff.json").as_posix(),
        },
    }

    hard_fail_count = (
        registry_report["hard_fail_count"]
        + quantity_report["hard_fail_count"]
        + representation_report["hard_fail_count"]
        + order_report["hard_fail_count"]
    )
    advisory_count = order_report["advisory_count"]
    signoff = {
        "schema_id": "stage9a_result_crosscheck_signoff_v1",
        "status": "PASS" if hard_fail_count == 0 else "BLOCKED",
        "hard_fail_count": hard_fail_count,
        "advisory_count": advisory_count,
        "registry_hard_fail_count": registry_report["hard_fail_count"],
        "quantity_hard_fail_count": quantity_report["hard_fail_count"],
        "representation_hard_fail_count": representation_report["hard_fail_count"],
        "order_dependent_identity_hard_fail_count": order_report["hard_fail_count"],
        "compatibility_path_key_advisory_count": advisory_count,
    }

    write_json(audit_root / "manifest.json", manifest)
    write_json(audit_root / "result_registry_check.json", registry_report)
    write_json(audit_root / "quantity_result_membership.json", quantity_report)
    write_json(audit_root / "representation_result_links.json", representation_report)
    write_json(audit_root / "order_dependent_identity_check.json", order_report)
    write_json(audit_root / "signoff.json", signoff)

    if hard_fail_count:
        raise SystemExit(f"Stage 9A result crosscheck blocked with {hard_fail_count} hard failures")


if __name__ == "__main__":
    main()
