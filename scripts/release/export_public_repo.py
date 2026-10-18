#!/usr/bin/env python3
"""Export the manuscript replication repository from one committed source tree."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import tempfile
import shutil
from typing import Any

SCHEMA_ID = "ps4_lrcalc_public_export_manifest_v1"
MAX_FILE_BYTES = 95 * 1024 * 1024
LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/v1\n"

ROOT_FILES = {
    ".gitignore",
    "AGENTS.md",
    "CITATION.cff",
    "DATA_DICTIONARY.md",
    "LICENSE",
    "LICENSE-MANUSCRIPT.md",
    "Makefile",
    "PIPELINE.md",
    "README.md",
    "REPRODUCE.md",
    "RESULTS.md",
    "Snakefile",
    "THIRD_PARTY_NOTICES.md",
    "pyproject.toml",
    "uv.lock",
}

PUBLIC_SUPPORT_FILES = {
    # The public wrapper at scripts/run_gatekeeper.py delegates here.
    "scripts/legacy_current/run_gatekeeper.py",
    # Source only, used by the tiny synthetic regression; no sweep rerun or
    # promotion and no v2 data payload is included.
    "artifacts/source/sweeps/clare_refute_sweep_v2/run_sweep.py",
    # The exact DOCX-to-PDF coverage receipt is required by final-root review.
    "release/medrxiv/pdf_export_manifest.json",
    # These two deterministic, synthetic figure-description records complete
    # the frozen supplementary figure text inventory. No other baseline run
    # outputs or record-level inputs are exported.
    "runs/contract-check/reporter/manifests/figure01_clare_check.json",
    "runs/contract-check/reporter/manifests/figureS01_leak_residual_validation.json",
}

PUBLIC_WORKPACK_FILES = {
    "workpacks/ps4lr_profile_run/Snakefile",
    "workpacks/ps4lr_profile_run/__init__.py",
    "workpacks/ps4lr_profile_run/config.schema.yaml",
    "workpacks/ps4lr_profile_run/config.yaml",
    "workpacks/ps4lr_profile_run/methods.py",
}

PUBLIC_SUPPORT_PREFIXES = (
    # Small optional runner needed by the guarded Snakefile include and heavy
    # profile-run entrypoints. External publication inputs are not bundled.
    "workpacks/ps4lr_profile_run/",
)

REQUIRED_EXPORT_PATHS = ROOT_FILES | {
    "artifacts/raw/legal/AZ_PHEWAS_DATA_LICENSE_v1.2.txt",
    "artifacts/raw/legal/AZ_PHEWAS_DATA_LICENSE_v1.2.metadata.json",
    "artifacts/source/manuscript_public_v1/clinical_consequences_summary.json",
    "artifacts/source/manuscript_public_v1/numerical_stability_summary.json",
    "artifacts/source/sweep_integrity.json",
    "formal/lean_fingerprint.json",
    "manuscript/manuscript_manifest.yaml",
    "manuscript/references.bib",
    "manuscript/supplementary/supplementary_material.md",
    "manuscript/versions/medrxiv/main_manuscript.md",
    "manuscript/versions/medrxiv/prepublication_checklist.md",
    "runs/stage6-failure-atlas/audit/failure_atlas_signoff.json",
    "runs/stage6-failure-atlas/audit/full_atlas_summary.json",
    "runs/stage8-panel32/audit/publication_status.json",
    "runs/stage9-exact-threshold-atlas/audit/summary.json",
}

FORBIDDEN_FILES = {
    # Private source-row indices and uncurated preview rows are not publication
    # metadata. The exact reviewed Table S9 Markdown is exported separately.
    "manuscript/figures/main_redesign_v2/figure5_supplementary_table_s9_preview.json",
    "manuscript/figures/main_redesign_v2/figure5_supplementary_table_s9_preview.md",
    # Private reconciliation retains source-row identities and the previous
    # presentation as evidence. Only the reviewed Table S9 text is exported.
    "artifacts/source/manuscript_public_v1/clinical_grid_reporting.json",
    "artifacts/source/manuscript_public_v1/clinical_grid_reporting_baseline.md",
    "scripts/pipeline/reconcile_publication_selection.py",
    "tests/test_publication_selection_reporting.py",
    "formal/per_variant_dataset_extraction_ledger.md",
    "formal/per_variant_dataset_research_rollup.md",
    "formal/published_boundary_variant_dependence_note.md",
    # Private recovery and cloud-runner authority stay in the private source
    # repository; the clean-history export contains only the release contract.
    "scripts/restore_private_s3_archive.sh",
    "scripts/release/modal_candidate.py",
    "scripts/release/modal_candidate_iam.py",
    "scripts/release/modal_candidate_stage.py",
    "scripts/release/artifact_contract.py",
    "scripts/release/replay_contract.py",
    "scripts/release/campaign_accounting.py",
    "tests/test_modal_candidate.py",
    "tests/test_modal_candidate_stage.py",
    "tests/test_closeout_contracts.py",
    "tests/test_campaign_accounting.py",
}

MANUSCRIPT_ROOT_FILES = {
    "manuscript/README.md",
    "manuscript/controlled_vocabulary.md",
    "manuscript/controlled_vocabulary_policy.yaml",
    "manuscript/essay_overview_v1.md",
    "manuscript/figure_captions.md",
    "manuscript/figures/figure_package_manifest.json",
    "manuscript/figure_style_guide.md",
    "manuscript/formal_validation_layer.md",
    "manuscript/main_manuscript.md",
    "manuscript/manuscript_manifest.yaml",
    "manuscript/manuscript_versions.yaml",
    "manuscript/references.bib",
    "manuscript/stage7_review_rubric.md",
    "manuscript/stage7_review_status.yaml",
    "manuscript/theorem_to_figure_map.md",
    "manuscript/visual_abstract.md",
    "manuscript/walkthrough_config.yaml",
}

MANUSCRIPT_PREFIXES = (
    "manuscript/sections/",
    "manuscript/supplementary/",
    "manuscript/versions/jce/",
    "manuscript/versions/medrxiv/",
    "manuscript/figures/main/",
    "manuscript/figures/main_redesign_v2/",
    "manuscript/figures/supplement/",
    "manuscript/figures/supplement_exact_v1/",
    "manuscript/figures/visual_abstract/",
)

GENERAL_PREFIXES = (
    "assets/pandoc/",
    "config/",
    "formal/",
    "notebooks/",
    "profiles/default/",
    "scripts/",
    "tests/",
    "workflow/clinical_analysis/",
)

CLINICAL_METADATA_NAMES = {
    "README.md",
    "freeze_manifest.json",
    "selection_config.yaml",
    "anchor_table_frozen.manifest.json",
    "az_row_universe_frozen.manifest.json",
}

STAGE6_AUDIT_FILES = {
    # Metadata only: needed by the supported Stage 7 review gate. The clinical
    # audit and row projection payload remain excluded; the review reads the
    # separately released aggregate summary with its exact provenance hash.
    "runs/stage6-failure-atlas/audit/artifact_manifest.json",
    "runs/stage6-failure-atlas/audit/failure_atlas_signoff.json",
    "runs/stage6-failure-atlas/audit/full_atlas_summary.json",
    "runs/stage6-failure-atlas/audit/full_local_validation.json",
    "runs/stage6-failure-atlas/audit/full_modal_dry_run.json",
    "runs/stage6-failure-atlas/audit/full_modal_validation.json",
    "runs/stage6-failure-atlas/audit/medium_local_1000_validation.json",
    "runs/stage6-failure-atlas/audit/medium_modal_1000_dry_run.json",
    "runs/stage6-failure-atlas/audit/medium_modal_1000_validation.json",
    "runs/stage6-failure-atlas/audit/modal_dry_run_probe.json",
    "runs/stage6-failure-atlas/audit/pilot_exact_validation.json",
    "runs/stage6-failure-atlas/audit/pilot_mc_parity.csv",
    "runs/stage6-failure-atlas/audit/pilot_mc_parity_manifest.json",
    "runs/stage6-failure-atlas/audit/pilot_modal_200_validation.json",
    "runs/stage6-failure-atlas/audit/pilot_modal_smoke_validation.json",
}

STAGE8_FILES = {
    "runs/stage8-panel32/audit/endpoint_decomposition.json",
    "runs/stage8-panel32/audit/empirical_provenance_private.json",
    "runs/stage8-panel32/audit/panel32_input_contract.json",
    "runs/stage8-panel32/audit/publication_status.json",
    "runs/stage8-panel32/audit/target_policy_invariant.json",
    "runs/stage8-panel32/full_panel_stage8/summary/full_panel_summary_manifest.json",
    "runs/stage8-panel32/full_panel_stage8/summary/s2_policy.json",
}

RUN_FILES = (
    STAGE6_AUDIT_FILES
    | STAGE8_FILES
    | {
        "runs/stage6-failure-atlas/projections/row_projection_manifest.json",
        "runs/stage9-manuscript-checks/audit/triple_check_report.md",
        "runs/stage9-manuscript-checks/tables/target_rule_sensitivity.json",
        "runs/stage9-manuscript-checks/tables/endpoint_component_decomposition.json",
        "runs/stage9-exact-threshold-atlas/audit/provenance.json",
        "runs/stage9-exact-threshold-atlas/audit/numerical_hardening_before_after.json",
    }
)
RUN_FILES |= {f"runs/stage9-manuscript-checks/tables/{stem}.md" for stem in ("clinical_endpoint_grid", "endpoint_component_decomposition", "full_endpoint_component_decomposition", "target_rule_sensitivity", "numerical_stability_validation", "exact_ranked_cells", "exact_neutral_top_cells", "exact_target_top_cells")}

REQUIRED_EXPORT_PATHS |= RUN_FILES | PUBLIC_SUPPORT_FILES | PUBLIC_WORKPACK_FILES
REQUIRED_EXPORT_PATHS |= {
    f"artifacts/source/clinical_analysis_v1/{name}" for name in CLINICAL_METADATA_NAMES
}

FORBIDDEN_PREFIXES = (
    ".dev/",
    ".cadence/",
    ".ai/",
    ".qodo/",
    "artifacts/raw/azphewas/",
    "artifacts/source/azphewas_",
    "artifacts/source/profile_run/",
    "artifacts/source/rowlands_2024/",
    "artifacts/source/variants/",
    "artifacts/source/walsh_2021/",
    "manuscript/language_rewrite_v1/",
    "manuscript/panel_expansion/",
    "manuscript/figures/main_redesign_v1/",
    "manuscript/versions/medrxiv/candidates/",
    "profiles/cadence/",
    "runs/contract-check/",
    "runs/manuscript_derivation/",
    "scripts/legacy_current/",
    "workpacks/",
)


def is_public_support(path: str) -> bool:
    """Return whether a narrow compatibility exception is release-approved."""
    return path in PUBLIC_SUPPORT_FILES or path.startswith(PUBLIC_SUPPORT_PREFIXES)


def include_path(path: str) -> bool:  # noqa: C901 - explicit allowlist is intentionally flat
    """Return whether one tracked source path belongs in the public repository."""
    if path in FORBIDDEN_FILES:
        return False
    final = "manuscript/versions/medrxiv/final/"
    if path.startswith(final):
        return path in {final + name for name in ("main_manuscript.docx", "supplementary_material.docx", "main_manuscript.pdf", "supplementary_material.pdf", "release_artifacts_manifest.json")}
    if path in ROOT_FILES or path in MANUSCRIPT_ROOT_FILES or path in RUN_FILES or is_public_support(path):
        return True
    if path.startswith(FORBIDDEN_PREFIXES):
        return False
    if path.startswith(GENERAL_PREFIXES):
        return True
    if path.startswith(MANUSCRIPT_PREFIXES):
        return True
    if path.startswith("artifacts/raw/legal/"):
        return True
    if path == "artifacts/source/sweep_integrity.json":
        return True
    if path.startswith("artifacts/source/sweeps/clare_refute_sweep_v1/"):
        return True
    if path.startswith("artifacts/source/manuscript_public_v1/"):
        return True
    clinical_prefix = "artifacts/source/clinical_analysis_v1/"
    if path.startswith(clinical_prefix):
        relative = path.removeprefix(clinical_prefix)
        return "/" not in relative and relative in CLINICAL_METADATA_NAMES
    if path.startswith("runs/stage6-failure-atlas/exact/"):
        return True
    if path.startswith("runs/stage6-failure-atlas/plan/"):
        return True
    return path.startswith("runs/stage9-exact-threshold-atlas/")


def git_output(repo_root: Path, *args: str, text: bool = False) -> bytes | str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=text,
    )
    return result.stdout


def tracked_entries(repo_root: Path, source_ref: str) -> list[dict[str, Any]]:
    raw = git_output(repo_root, "ls-tree", "-r", "-z", "--long", source_ref)
    assert isinstance(raw, bytes)
    entries: list[dict[str, Any]] = []
    for record in raw.split(b"\0"):
        if not record:
            continue
        metadata, raw_path = record.split(b"\t", 1)
        mode, object_type, object_id, size = metadata.decode("ascii").split()
        path = raw_path.decode("utf-8")
        if include_path(path):
            entries.append(
                {
                    "path": path,
                    "mode": mode,
                    "object_type": object_type,
                    "object_id": object_id,
                    "bytes": int(size),
                }
            )
    return sorted(entries, key=lambda item: str(item["path"]))


def validate_entries(repo_root: Path, entries: list[dict[str, Any]]) -> None:
    if not entries:
        raise ValueError("public export selection is empty")
    paths = [str(item["path"]) for item in entries]
    if len(paths) != len(set(paths)):
        raise ValueError("public export selection contains duplicate paths")
    missing = sorted(REQUIRED_EXPORT_PATHS - set(paths))
    if missing:
        raise ValueError(f"public export is missing required paths: {missing}")
    for entry in entries:
        path = str(entry["path"])
        pure = PurePosixPath(path)
        if pure.is_absolute() or ".." in pure.parts:
            raise ValueError(f"unsafe export path: {path}")
        if path in FORBIDDEN_FILES:
            raise ValueError(f"forbidden export path: {path}")
        if path.startswith(FORBIDDEN_PREFIXES) and not is_public_support(path):
            raise ValueError(f"forbidden export path: {path}")
        if entry["object_type"] != "blob" or entry["mode"] not in {"100644", "100755"}:
            raise ValueError(f"unsupported Git entry: {path} ({entry['mode']})")
        if int(entry["bytes"]) > MAX_FILE_BYTES:
            raise ValueError(f"file exceeds public size ceiling: {path}")
        blob = git_output(repo_root, "cat-file", "blob", str(entry["object_id"]))
        assert isinstance(blob, bytes)
        if blob.startswith(LFS_POINTER_PREFIX):
            raise ValueError(f"Git LFS pointer selected for public export: {path}")
        entry["sha256"] = hashlib.sha256(blob).hexdigest()


def extract_archive(
    repo_root: Path,
    source_ref: str,
    paths: list[str],
    destination: Path,
    *,
    expected_entries: list[dict[str, Any]],
    storage_budget: Any = None,
) -> None:
    if destination.exists() or destination.is_symlink():
        raise ValueError("refusing to replace an existing export destination")
    destination.parent.mkdir(parents=True, exist_ok=True)
    expected = {entry["path"]: entry for entry in expected_entries}
    with tempfile.NamedTemporaryFile(suffix=".tar", dir=destination.parent) as handle:
        subprocess.run(
            ["git", "archive", "--format=tar", f"--output={handle.name}", source_ref, "--", *paths],
            cwd=repo_root,
            check=True,
        )
        with tarfile.open(handle.name, mode="r") as archive:
            members, seen = archive.getmembers(), set()
            for member in members:
                name = member.name.removesuffix("/") if member.isdir() else member.name
                pure = PurePosixPath(name)
                if pure.is_absolute() or any(part in {"", ".", ".."} for part in name.split("/")) or "\\" in name or "\x00" in name or name in seen:
                    raise ValueError("unsafe or duplicate export archive member")
                seen.add(name)
                if member.isdir():
                    if not any(p.startswith(name + "/") for p in expected):
                        raise ValueError("unexpected export archive directory")
                elif not member.isfile() or name not in expected or member.size != expected[name]["bytes"]:
                    raise ValueError("unexpected, linked or mis-sized export archive member")
            if {m.name for m in members if m.isfile()} != set(expected):
                raise ValueError("export archive inventory differs")
            if storage_budget:
                storage_budget.check(sum(entry["bytes"] for entry in expected.values()))
            destination.mkdir(parents=True, exist_ok=False)
            try:
                for member in members:
                    if not member.isfile():
                        continue
                    path = destination / member.name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    digest, total = hashlib.sha256(), 0
                    with archive.extractfile(member) as reader, path.open("xb") as writer:
                        while block := reader.read(1024 * 1024):
                            total += len(block)
                            if total > expected[member.name]["bytes"]:
                                raise ValueError("export file exceeds declared size")
                            if storage_budget:
                                storage_budget.check(len(block))
                            writer.write(block)
                            digest.update(block)
                            if storage_budget:
                                storage_budget.expanded_bytes += len(block)
                                storage_budget.check()
                    if total != expected[member.name]["bytes"] or digest.hexdigest() != expected[member.name]["sha256"]:
                        raise ValueError("export file size/hash differs")
                    path.chmod(member.mode & 0o777)
            except BaseException:
                shutil.rmtree(destination)  # this operation exclusively created it
                raise


def write_generated_files(
    destination: Path,
    *,
    source_commit: str,
    entries: list[dict[str, Any]],
) -> None:
    attributes = (
        "* text=auto eol=lf\n*.docx binary\n*.npz binary\n*.pdf binary\n*.png binary\n*.tif binary\n*.tiff binary\n"
    )
    attributes_path = destination / ".gitattributes"
    attributes_path.write_text(attributes, encoding="utf-8")
    attributes_sha = hashlib.sha256(attributes.encode("utf-8")).hexdigest()

    digest = hashlib.sha256()
    for entry in entries:
        digest.update(str(entry["path"]).encode("utf-8"))
        digest.update(b"\0")
        digest.update(str(entry["sha256"]).encode("ascii"))
        digest.update(b"\0")
        digest.update(str(entry["bytes"]).encode("ascii"))
        digest.update(b"\n")

    payload = {
        "schema_id": SCHEMA_ID,
        "source_commit": source_commit,
        "selection_policy": "scripts.release.export_public_repo.include_path/v1",
        "repository_name": "ps4-lrcalc-endpoint-public",
        "visibility_at_creation": "private",
        "source_file_count": len(entries),
        "source_bytes": sum(int(entry["bytes"]) for entry in entries),
        "source_tree_digest": digest.hexdigest(),
        "generated_files": [
            {
                "path": ".gitattributes",
                "bytes": len(attributes.encode("utf-8")),
                "sha256": attributes_sha,
                "purpose": "text normalization and explicit non-LFS binary handling",
            }
        ],
        "files": entries,
        "excluded_contract": {
            "source_rows": "not redistributed",
            "individual_level_data": "not included",
            "git_lfs": "not used",
            "prior_git_history": "not included",
        },
    }
    (destination / "PUBLIC_RELEASE_MANIFEST.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def export(repo_root: Path, source_ref: str, destination: Path, *, storage_budget: Any = None) -> dict[str, Any]:
    resolved_ref = git_output(repo_root, "rev-parse", f"{source_ref}^{{commit}}", text=True)
    assert isinstance(resolved_ref, str)
    source_commit = resolved_ref.strip()
    entries = tracked_entries(repo_root, source_commit)
    validate_entries(repo_root, entries)
    extract_archive(
        repo_root,
        source_commit,
        [str(entry["path"]) for entry in entries],
        destination,
        expected_entries=entries,
        storage_budget=storage_budget,
    )
    write_generated_files(destination, source_commit=source_commit, entries=entries)
    return {
        "source_commit": source_commit,
        "file_count": len(entries) + 2,
        "bytes": sum(int(entry["bytes"]) for entry in entries),
        "destination": destination.as_posix(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-ref", default="HEAD")
    parser.add_argument("--destination", required=True)
    parser.add_argument("--repo-root", default=".")
    args = parser.parse_args()
    result = export(
        Path(args.repo_root).resolve(),
        args.source_ref,
        Path(args.destination).resolve(),
    )
    print(json.dumps(result, indent=2, sort_keys=True))  # noqa: T201


if __name__ == "__main__":
    main()
