from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from scripts.release import export_public_repo
from scripts.release.export_public_repo import include_path


def test_public_export_includes_replication_contract() -> None:
    included = {
        "DATA_DICTIONARY.md",
        "README.md",
        "artifacts/raw/legal/AZ_PHEWAS_DATA_LICENSE_v1.2.txt",
        "artifacts/source/manuscript_public_v1/numerical_stability_summary.json",
        "artifacts/source/sweeps/clare_refute_sweep_v1/sweep_grid.csv",
        "formal/lean/CarfProofs.lean",
        "manuscript/versions/medrxiv/main_manuscript.md",
        "manuscript/versions/medrxiv/prepublication_checklist.md",
        "runs/stage6-failure-atlas/plan/full_cells.csv",
        "runs/stage6-failure-atlas/audit/artifact_manifest.json",
        "runs/stage6-failure-atlas/projections/row_projection_manifest.json",
        "runs/stage8-panel32/audit/publication_status.json",
        "runs/stage9-exact-threshold-atlas/exact/full_exact.csv",
        "runs/stage9-manuscript-checks/tables/target_rule_sensitivity.json",
        "scripts/legacy_current/run_gatekeeper.py",
        "scripts/validators/validate_medrxiv_pdf.py",
        "tests/test_stage9b_manuscript_checks.py",
        "workpacks/ps4lr_profile_run/methods.py",
    }
    assert all(include_path(path) for path in included)


def test_public_export_requires_stage7_metadata_without_row_payloads() -> None:
    required = {
        "runs/stage6-failure-atlas/audit/artifact_manifest.json",
        "runs/stage6-failure-atlas/projections/row_projection_manifest.json",
        "artifacts/source/manuscript_public_v1/clinical_consequences_summary.json",
    }
    assert required <= export_public_repo.REQUIRED_EXPORT_PATHS
    assert not include_path("runs/stage6-failure-atlas/audit/clinical_consequences.json")
    assert not include_path("runs/stage6-failure-atlas/projections/row_projection.csv")


@pytest.mark.parametrize("name", sorted(export_public_repo.CLINICAL_METADATA_NAMES))
def test_clinical_metadata_is_required_without_restoring_record_payloads(name: str) -> None:
    required_path = f"artifacts/source/clinical_analysis_v1/{name}"
    assert include_path(required_path)
    entries = [{"path": path} for path in export_public_repo.REQUIRED_EXPORT_PATHS if path != required_path]
    with pytest.raises(ValueError, match=name.replace(".", r"\.")):
        export_public_repo.validate_entries(Path("."), entries)
    assert not include_path("artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv")
    assert not include_path("artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv")
    assert not include_path("artifacts/source/clinical_analysis_v1/azphewas/snapshot_normalized.csv")


PUBLIC_FIGURE_DESCRIPTION_HASHES = {
    "runs/contract-check/reporter/manifests/figure01_clare_check.json":
        "437791a58e62f8d675a8408b70c87bfa4a01f035d9d7573747c63fdc07933726",
    "runs/contract-check/reporter/manifests/figureS01_leak_residual_validation.json":
        "5483e6aab6dab5c7d2c130dca1b346516a4e528c5e943e887e6e895284a6cabb",
}


def test_public_figure_description_exceptions_are_exact_and_required() -> None:
    allowed = set(PUBLIC_FIGURE_DESCRIPTION_HASHES)
    assert allowed <= export_public_repo.PUBLIC_SUPPORT_FILES
    assert allowed <= export_public_repo.REQUIRED_EXPORT_PATHS
    assert all(include_path(path) for path in allowed)
    neighbors = {
        "runs/contract-check/reporter/manifests/figure02_boundary_correction.json",
        "runs/contract-check/reporter/manifests/figure01_clare_check.private.json",
        "runs/contract-check/reporter/document_manifest.json",
        "runs/contract-check/figures/figure01_clare_check.png",
        "runs/contract-check/quantities/quantities.json",
        "runs/contract-check/analysis/decision_table.csv",
        "runs/contract-check/analysis/clinical/geometry_computed.csv",
        "runs/contract-check/inputs/sweep/sweep_grid.csv",
    }
    assert not any(include_path(path) for path in neighbors)


def test_default_figure_description_serializer_preserves_frozen_hashes_and_hygiene(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts.pipeline import build_manifests
    from scripts.validators.release_hygiene import scan_files

    # Exercise the default manifest producer and its actual serializer only.
    # The numeric contract is read; no data retrieval, analysis or plot runs.
    reporter = tmp_path / "reporter"
    monkeypatch.setattr(sys, "argv", [
        "build-manifests",
        "--structure-config", str(repo_root / "manuscript/walkthrough_config.yaml"),
        "--reporting-contract", str(repo_root / "config/reporting_contract.yaml"),
        "--result-registry", str(repo_root / "config/result_registry.yaml"),
        "--quantities", str(repo_root / "runs/contract-check/quantities/quantities.json"),
        "--reporter-root", str(reporter),
    ])
    build_manifests.main()
    package = json.loads((repo_root / "manuscript/figures/figure_package_manifest.json").read_text())
    bound_sources = {source["path"]: source for figure in package["figures"]
                     for source in figure.get("sources", [])}
    for name, expected_hash in PUBLIC_FIGURE_DESCRIPTION_HASHES.items():
        original = repo_root / name
        generated = reporter / "manifests" / Path(name).name
        assert hashlib.sha256(original.read_bytes()).hexdigest() == expected_hash
        assert generated.read_bytes() == original.read_bytes()
        assert bound_sources[name]["sha256"] == expected_hash
        assert bound_sources[name]["bytes"] == generated.stat().st_size
        assert scan_files([generated], repo_root=tmp_path) == []
        payload = json.loads(generated.read_text())
        assert payload["cohort_refs"] == []
        assert payload["source_analysis_ids"] in (["analytic_reference"], ["leak_residual"])
        assert "rows" not in payload and "inputs" not in payload
        assert not any(key.endswith("path") for key in payload)


@pytest.mark.parametrize("include_neighbor", [False, True])
def test_public_hygiene_accepts_only_exact_baseline_description_paths(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch, include_neighbor: bool,
) -> None:
    from scripts.validators import release_hygiene

    bodies = {name: (repo_root / name).read_bytes() for name in PUBLIC_FIGURE_DESCRIPTION_HASHES}
    neighbor = "runs/contract-check/reporter/manifests/figure02_boundary_correction.json"
    if include_neighbor:
        bodies[neighbor] = b"{}\n"
    records = []
    for name, body in bodies.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        records.append({"path": name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()})
    (tmp_path / "PUBLIC_RELEASE_MANIFEST.json").write_text(json.dumps({"files": records}))
    tracked = sorted([*bodies, "PUBLIC_RELEASE_MANIFEST.json"])
    monkeypatch.setattr(release_hygiene, "_tracked_paths", lambda _root: tracked)
    monkeypatch.setattr(release_hygiene.subprocess, "run",
                        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0, "", ""))
    findings = release_hygiene.scan_public_manifest(repo_root=tmp_path)
    if include_neighbor:
        assert [(item["check"], item["path"]) for item in findings] == [
            ("NO_FORBIDDEN_PUBLIC_PATHS", neighbor)
        ]
    else:
        assert findings == []


def test_public_export_excludes_private_history_and_row_payloads() -> None:
    excluded = {
        "artifacts/source/manuscript_public_v1/clinical_grid_reporting.json",
        "artifacts/source/manuscript_public_v1/clinical_grid_reporting_baseline.md",
        "scripts/pipeline/reconcile_publication_selection.py",
        "tests/test_publication_selection_reporting.py",
        "manuscript/figures/main_redesign_v2/figure5_supplementary_table_s9_preview.json",
        "manuscript/figures/main_redesign_v2/figure5_supplementary_table_s9_preview.md",
        "manuscript/versions/medrxiv/final/main_manuscript.html",
        "manuscript/versions/medrxiv/final/combined_manuscript_with_supplement.html",
        ".dev/plans/rebuild.md",
        ".gitattributes",
        "artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv",
        "artifacts/source/clinical_analysis_v1/azphewas/source/snapshot_normalized.csv",
        "artifacts/source/clinical_analysis_v1/azphewas/source/fetch_manifest.json",
        "artifacts/source/azphewas_panel32/by_gene/BRCA1.csv",
        "manuscript/citation_insertion_plan.md",
        "manuscript/figures/main_redesign_v1/figure1.png",
        "formal/per_variant_dataset_extraction_ledger.md",
        "formal/per_variant_dataset_research_rollup.md",
        "formal/published_boundary_variant_dependence_note.md",
        "runs/contract-check/quantities/quantities.json",
        "runs/manuscript_derivation/contour_lattice/lattice.npz",
        "runs/stage6-failure-atlas/audit/clinical_consequences.json",
        "runs/stage6-failure-atlas/projections/row_projection.csv",
        "runs/stage8-panel32/audit/beta_tail_oracle.json",
        "runs/stage8-panel32/audit/endpoint_decomposition_rows.csv",
        "scripts/legacy_current/plot_contour_map.py",
        "scripts/restore_private_s3_archive.sh",
        "scripts/release/modal_candidate.py",
        "scripts/release/modal_candidate_iam.py",
        "scripts/release/modal_candidate_stage.py",
        "scripts/release/campaign_accounting.py",
        "tests/test_campaign_accounting.py",
        "manuscript/versions/medrxiv/candidates/paper-first-20260930/main_manuscript.pdf",
        "manuscript/versions/medrxiv/candidates/paper-first-20260930/previous-closeout-control.json",
        "tests/test_modal_candidate_stage.py",
        "tests/test_modal_candidate.py",
        "workpacks/retired_profile/Snakefile",
    }
    assert not any(include_path(path) for path in excluded)


def test_validate_entries_accepts_exact_compatibility_exceptions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entries = [
        {
            "path": path,
            "mode": "100644",
            "object_type": "blob",
            "object_id": "dummy",
            "bytes": 2,
        }
        for path in sorted(export_public_repo.REQUIRED_EXPORT_PATHS)
    ]
    monkeypatch.setattr(export_public_repo, "git_output", lambda *_args, **_kwargs: b"ok")
    export_public_repo.validate_entries(Path("."), entries)


def test_validate_entries_rejects_missing_release_contract() -> None:
    with pytest.raises(ValueError, match="missing required paths"):
        export_public_repo.validate_entries(
            Path("."),
            [
                {
                    "path": "README.md",
                    "mode": "100644",
                    "object_type": "blob",
                    "object_id": "dummy",
                    "bytes": 2,
                }
            ],
        )
