"""
Regression tests for the local formal proof home.

These tests lock the self-contained proof-home contract without requiring a
full Lean build inside pytest.
"""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import yaml


LOCAL_PROOF_HOME = "formal/lean"
CHECKED_FORMAL_FILES = [
    "lean-toolchain",
    "lakefile.toml",
    "CarfProofs.lean",
    "CarfProofs/Projects/PS4LR.lean",
    "CarfProofs/Projects/PS4LR/Definitions.lean",
    "CarfProofs/Projects/PS4LR/NullBoundary.lean",
    "CarfProofs/Projects/PS4LR/MixedValidation.lean",
    "CarfProofs/Projects/PS4LR/DirectionalBias.lean",
    "CarfProofs/Projects/PS4LR/FixedBoundary.lean",
]


def load_proof_reference_check_module(repo_root: Path):
    module_path = repo_root / "scripts" / "validators" / "proof_reference_check.py"
    spec = importlib.util.spec_from_file_location("proof_reference_check", module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestLocalProofHomeConfig:
    def test_main_config_defaults_to_local_proof_home(self, repo_root: Path):
        config = yaml.safe_load((repo_root / "config" / "config.yaml").read_text())
        assert config["proof_repo"] == LOCAL_PROOF_HOME

    def test_cadence_profile_defaults_to_local_proof_home(self, repo_root: Path):
        config = yaml.safe_load((repo_root / "config" / "cadence.yaml").read_text())
        assert config["proof_repo"] == LOCAL_PROOF_HOME

    def test_local_proof_home_exists(self, repo_root: Path):
        assert (repo_root / LOCAL_PROOF_HOME).exists()


class TestLocalProofHomeFiles:
    def test_checked_formal_files_exist(self, repo_root: Path):
        proof_home = repo_root / LOCAL_PROOF_HOME
        missing = [
            relative_path
            for relative_path in CHECKED_FORMAL_FILES
            if not (proof_home / relative_path).exists()
        ]
        assert missing == [], f"Missing local proof-home files: {missing}"

    def test_theorem_cards_no_longer_reference_carf_proofs(self, repo_root: Path):
        for card_path in (repo_root / "formal" / "theorem_cards").glob("*.md"):
            text = card_path.read_text(encoding="utf-8")
            assert "carf-proofs/" not in text

    def test_formal_module_map_no_longer_references_carf_proofs(self, repo_root: Path):
        text = (repo_root / "formal" / "lean_module_map.md").read_text(encoding="utf-8")
        assert "carf-proofs" not in text

    def test_publication_path_prefers_repo_relative_form(self, repo_root: Path):
        module = load_proof_reference_check_module(repo_root)
        published = module.publication_path(repo_root / LOCAL_PROOF_HOME, cwd=repo_root)
        assert published == LOCAL_PROOF_HOME

    def test_proof_home_status_is_path_limited(self, repo_root: Path, monkeypatch):
        module = load_proof_reference_check_module(repo_root)
        calls = []

        def fake_run(repo: Path, *args: str):
            calls.append((repo, args))
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

        monkeypatch.setattr(module, "run", fake_run)

        proof_home = repo_root / LOCAL_PROOF_HOME
        module.proof_home_git_status(proof_home)

        assert calls == [(proof_home, ("git", "status", "--short", "--", "."))]
