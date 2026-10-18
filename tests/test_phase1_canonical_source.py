"""
Regression tests for Phase 1 canonical sweep-source normalization.

These tests lock the repo-local contract that staged sweep inputs come only
from the normalized frozen source tree and that the legacy `output/` fallback
has been removed from active staging code.
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml


CANONICAL_SWEEP_DIR = "artifacts/source/sweeps/clare_refute_sweep_v1"
REQUIRED_CANONICAL_FILES = [
    "sweep_grid.csv",
    "sweep_manifest.json",
    "run_sweep.py",
    "checksums.sha256",
    "benchmark.json",
    "provenance.yaml",
]


class TestCanonicalSweepConfig:
    def test_config_points_to_normalized_sweep_dir(self, repo_root: Path):
        config = yaml.safe_load((repo_root / "config" / "config.yaml").read_text())
        assert config["artifacts"]["source_sweep_dir"] == CANONICAL_SWEEP_DIR

    def test_canonical_sweep_dir_contains_required_files(self, repo_root: Path):
        canonical_dir = repo_root / CANONICAL_SWEEP_DIR
        missing = [
            relative_path
            for relative_path in REQUIRED_CANONICAL_FILES
            if not (canonical_dir / relative_path).exists()
        ]
        assert missing == [], f"Missing canonical sweep files: {missing}"


class TestStageRunInputsContract:
    def test_stage_run_inputs_sources_are_canonical_in_baseline_run(self, baseline_run: Path):
        staged = json.loads((baseline_run / "inputs" / "staged.json").read_text())
        sweep_sources = [
            item["source"]
            for item in staged["copied_files"]
            if "/sweep/" in item["dest"] or item["dest"].endswith("/analysis_source/run_sweep.py")
        ]
        assert sweep_sources == [
            f"{CANONICAL_SWEEP_DIR}/sweep_grid.csv",
            f"{CANONICAL_SWEEP_DIR}/sweep_manifest.json",
            f"{CANONICAL_SWEEP_DIR}/run_sweep.py",
        ]

    def test_active_staging_code_has_no_legacy_output_fallback(self, repo_root: Path):
        snakefile = (repo_root / "Snakefile").read_text()
        stage_run_inputs = (repo_root / "scripts" / "pipeline" / "stage_run_inputs.py").read_text()
        forbidden_snippets = [
            "/output/sweep_grid.csv",
            "/output/sweep_manifest.json",
            "SOURCE_SWEEP_GRID_LEGACY",
            "SOURCE_SWEEP_MANIFEST_LEGACY",
            "resolve_existing(",
        ]
        for snippet in forbidden_snippets:
            assert snippet not in snakefile
            assert snippet not in stage_run_inputs
