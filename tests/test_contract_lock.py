from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import yaml

NON_TEN_GENE_SCOPE_TERMS = (
    "81-gene",
    "81 gene",
    "all 81",
    "81 unique",
    "81 official",
    "full 81",
    "complete 81",
    "future 81",
    "azphewas_ukb_500k_wgs_",
    "full_acmg_sf_v32_81_gene_snapshot",
    "58-gene",
    "58 genes",
)


def test_default_run_id_is_contract_check(repo_root: Path) -> None:
    config = yaml.safe_load((repo_root / "config" / "config.yaml").read_text())
    assert config["run_id"] == "contract-check"


def test_walkthrough_config_is_structure_only(repo_root: Path, walkthrough_config: dict) -> None:
    text = (repo_root / "manuscript" / "walkthrough_config.yaml").read_text()
    assert "runs/contract-check/" not in text
    assert "figures" not in walkthrough_config


def test_snakemake_notebook_ref_validation_is_strict(repo_root: Path) -> None:
    snakefile = (repo_root / "Snakefile").read_text()
    assert "NB_VALIDATE_NOTEBOOK_STRICT" not in snakefile
    assert "validate_notebook_refs" in snakefile
    assert "--strict " in snakefile
    assert "--stray-digits {input.stray_digits}" in snakefile


def test_clinical_analysis_freeze_contract_declares_required_artifacts(repo_root: Path) -> None:
    workflow_config = yaml.safe_load((repo_root / "workflow" / "clinical_analysis" / "config.example.yaml").read_text())
    required = workflow_config["required_sources"]
    for key in (
        "freeze_manifest",
        "az_row_universe",
        "az_row_universe_manifest",
        "anchor_table",
        "anchor_table_manifest",
        "selection_config",
    ):
        assert key in required

    freeze_manifest = json.loads(
        (repo_root / "artifacts" / "source" / "clinical_analysis_v1" / "freeze_manifest.json").read_text()
    )
    assert freeze_manifest["artifacts"]["az_row_universe"]["status"] == "frozen"
    assert freeze_manifest["artifacts"]["anchor_table"]["status"] == "frozen"
    selection_path = repo_root / freeze_manifest["artifacts"]["selection_config"]["path"]
    actual_sha = hashlib.sha256(selection_path.read_bytes()).hexdigest()
    assert freeze_manifest["artifacts"]["selection_config"]["sha256"] == actual_sha


def test_removed_clinical_analysis_byproducts_are_not_promoted_in_source_manifests(
    repo_root: Path,
) -> None:
    removed_byproducts = {
        "coverage.csv",
        "failures.csv",
        "source_reconciliation.csv",
        "schema_reconciliation.csv",
        "snapshot_audit.json",
        "snapshot_audit_reconciliation.csv",
    }
    gitignore = (repo_root / ".gitignore").read_text(encoding="utf-8")
    for byproduct in removed_byproducts:
        assert f"artifacts/source/clinical_analysis_v1/azphewas/*/{byproduct}" in gitignore

    clinical_source = repo_root / "artifacts" / "source" / "clinical_analysis_v1"
    manifest_paths = [
        path
        for path in clinical_source.rglob("*.json")
        if path.name == "freeze_manifest.json" or "manifest" in path.name
    ]
    offenders: list[tuple[str, str]] = []
    for manifest_path in manifest_paths:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        for value in _json_strings(payload):
            for byproduct in removed_byproducts:
                if byproduct in value:
                    offenders.append((str(manifest_path.relative_to(repo_root)), value))

    assert offenders == []

    tracked = subprocess.run(
        ["git", "ls-files", "artifacts/source/clinical_analysis_v1"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    assert not any(Path(path).name in removed_byproducts for path in tracked)
    assert not any("clinical_analysis_v1_pending_freeze" in path for path in tracked)


def _json_strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        strings: list[str] = []
        for item in value.values():
            strings.extend(_json_strings(item))
        return strings
    if isinstance(value, list):
        strings = []
        for item in value:
            strings.extend(_json_strings(item))
        return strings
    return []


def test_clinical_analysis_default_workflow_keeps_live_fetches_out_of_rule_all(
    repo_root: Path,
) -> None:
    workflow_config = yaml.safe_load((repo_root / "workflow" / "clinical_analysis" / "config.example.yaml").read_text())
    assert workflow_config["acquisition"]["dry_run"] is True
    assert workflow_config["acquisition"]["live_api_enabled"] is False

    snakefile = (repo_root / "workflow" / "clinical_analysis" / "Snakefile").read_text()
    rule_all = snakefile.split("rule all:", 1)[1].split("rule acquisition:", 1)[0]
    assert "ADMISSIBILITY_DECISIONS" in rule_all
    assert "GEOMETRY_COMPUTED" in rule_all
    assert "A02_GENE_LEVEL_CSV" not in rule_all
    assert "A03_VARIANT_LEVEL_CSV" not in rule_all
    assert "Refusing clinical-analysis acquisition with dry_run=false" in snakefile
    assert 'FETCH_DRY_RUN_FLAG = "--dry-run" if ACQ_DRY_RUN else "--no-dry-run"' in snakefile

    makefile = (repo_root / "Makefile").read_text()
    assert "CLINICAL_DRY_RUN ?= 0" in makefile
    assert "CLINICAL_SNAKEMAKE_FLAGS += --dry-run" in makefile
    assert "$(CLINICAL_SNAKEMAKE_FLAGS) acquisition" in makefile

    active_docs = "\n".join(
        [
            (repo_root / "scripts/clinical_analysis/README.md").read_text(),
            (repo_root / "workflow/clinical_analysis/README.md").read_text(),
            (repo_root / "workflow/clinical_analysis/leaky_boundary_demo_spec.md").read_text(),
            (repo_root / "workflow/clinical_analysis/seeds/README.md").read_text(),
            (repo_root / "workflow/clinical_analysis/prompts/perplexity_az_phewas_gene_panel_fetch.md").read_text(),
            (repo_root / "artifacts/source/clinical_analysis_v1/README.md").read_text(),
        ]
    )
    for term in NON_TEN_GENE_SCOPE_TERMS:
        assert term not in active_docs


def test_public_clinical_analysis_contract_is_ten_gene_scoped(repo_root: Path) -> None:
    checked_paths = [
        repo_root / "scripts" / "clinical_analysis" / "README.md",
        repo_root / "workflow" / "clinical_analysis" / "README.md",
        repo_root / "workflow" / "clinical_analysis" / "leaky_boundary_demo_spec.md",
        repo_root / "workflow" / "clinical_analysis" / "config.example.yaml",
        repo_root / "artifacts" / "source" / "clinical_analysis_v1" / "README.md",
        repo_root / "artifacts" / "source" / "clinical_analysis_v1" / "selection_config.yaml",
        repo_root / "artifacts" / "source" / "clinical_analysis_v1" / "freeze_manifest.json",
    ]
    assert all(path.exists() for path in checked_paths)

    offenders: list[tuple[str, str]] = []
    for path in checked_paths:
        text = path.read_text(encoding="utf-8")
        for term in NON_TEN_GENE_SCOPE_TERMS:
            if term in text:
                offenders.append((str(path.relative_to(repo_root)), term))

    assert offenders == []


def test_selection_config_uses_gate_ids_not_figure_ids(repo_root: Path) -> None:
    selection_config = yaml.safe_load(
        (repo_root / "artifacts" / "source" / "clinical_analysis_v1" / "selection_config.yaml").read_text()
    )
    assert selection_config["notation"] == {
        "a": "case_carriers",
        "b": "control_carriers",
        "c": "case_noncarriers",
        "d": "control_noncarriers",
        "N1": "a + c",
        "N2": "b + d",
        "n": "a + b",
        "p_plug_1": "c / (c + d)",
        "pi": "N1 / (N1 + N2)",
    }
    assert all(gate_id.startswith("G") for gate_id in selection_config["gate_order"])
    assert not any(gate_id.startswith("F") for gate_id in selection_config["gate_order"])


def test_clinical_analysis_config_schemas_and_artifacts(repo_root: Path) -> None:
    selection_config = yaml.safe_load(
        (repo_root / "artifacts" / "source" / "clinical_analysis_v1" / "selection_config.yaml").read_text()
    )

    # Required schema IDs
    required_schemas = {
        "az_row_universe_frozen_v1",
        "anchor_table_frozen_v1",
        "admissibility_decisions_v1",
    }
    assert required_schemas <= set(selection_config["schemas"].keys())

    # Minimal machine shape for schemas
    for schema_id in required_schemas:
        schema = selection_config["schemas"][schema_id]
        assert "format" in schema
        assert "required_columns" in schema

    # Stage artifacts declared
    stage_artifacts = selection_config["stage_artifacts"]
    assert "stage1_row_universe" in stage_artifacts
    assert "stage2_anchor_table" in stage_artifacts

    # Invariants must be machine-parseable (list of strings) and not prose
    for schema_id, schema in selection_config["schemas"].items():
        if "invariants" in schema:
            assert isinstance(schema["invariants"], list)
            for inv in schema["invariants"]:
                assert isinstance(inv, str)
                # Heuristic: prose often has spaces and 'for', 'the', etc.
                # Machine-parseable invariants usually use ==, >, <, etc.
                # If it looks too much like prose, it should be in description/notes.
                prose_keywords = {" for ", " the ", " should ", " must "}
                for kw in prose_keywords:
                    assert kw not in inv, f"Invariant {inv!r} in {schema_id} looks like prose"


def test_freeze_manifest_integrity(repo_root: Path) -> None:
    manifest_path = repo_root / "artifacts" / "source" / "clinical_analysis_v1" / "freeze_manifest.json"
    manifest = json.loads(manifest_path.read_text())

    assert manifest["status"] == "locked_freeze"
    assert "notation" in manifest
    assert manifest["notation"]["a"] == "case_carriers"

    # Check artifacts are declared
    required_artifacts = {"az_row_universe", "anchor_table", "selection_config"}
    assert required_artifacts <= set(manifest["artifacts"].keys())

    # Check declared artifact SHA256 values match actual files, including
    # nested manifest pins such as the AZ PheWAS snapshot freeze manifest.
    for artifact_id, artifact in manifest["artifacts"].items():
        for path_key, sha_key in (("path", "sha256"), ("manifest_path", "manifest_sha256")):
            if path_key not in artifact or sha_key not in artifact:
                continue
            artifact_path = repo_root / artifact[path_key]
            expected_sha = artifact[sha_key]
            assert len(expected_sha) == 64
            int(expected_sha, 16)
            if artifact_path.exists():
                actual_sha = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
                assert expected_sha == actual_sha, f"{artifact_id}.{sha_key} is stale"
            else:
                assert artifact.get("distribution") == "not_redistributed", (
                    f"missing {artifact_id}.{path_key} lacks a fail-closed distribution record"
                )


def test_signoff_fails_when_stray_digit_report_fails(tmp_path: Path, repo_root: Path) -> None:
    validation = tmp_path / "validation.json"
    validation.write_text(json.dumps({"hard_fail_count": 0}), encoding="utf-8")
    stray = tmp_path / "stray_digits_report.json"
    stray.write_text(json.dumps({"hard_fail_count": 1}), encoding="utf-8")
    out = tmp_path / "signoff.json"

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.validators.signoff_run",
            "--validation",
            str(validation),
            "--stray-digits",
            str(stray),
            "--out",
            str(out),
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode != 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["status"] == "FAIL"
    assert payload["stray_digits_hard_fail_count"] == 1
