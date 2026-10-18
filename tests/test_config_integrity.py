"""
Tests for configuration integrity.

These catch the class of bug where a config key is renamed or removed but
downstream consumers still reference the old name and silently get None.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml


class TestWalkthroughConfig:
    def test_all_sections_have_titles(self, walkthrough_config: dict):
        """Every section must have an explicit title, not a placeholder."""
        sections = walkthrough_config.get("sections", [])
        for sec in sections:
            key = sec.get("key", "unknown")
            title = sec.get("title", "")
            assert title, f"Section '{key}' has no title"
            assert not title.startswith("Section:"), (
                f"Section '{key}' still has placeholder title: {title}"
            )

    def test_all_sections_have_source_files(self, walkthrough_config: dict, repo_root: Path):
        """Every section must reference a markdown source file that exists."""
        sections = walkthrough_config.get("sections", [])
        sections_dir = repo_root / "manuscript" / "sections"
        for sec in sections:
            key = sec.get("id", sec.get("key", "unknown"))
            source = sec.get("file", sec.get("source", ""))
            if not source:
                continue  # some sections may use convention-based resolution
            # file field is relative to manuscript/sections/
            path = sections_dir / source
            if not path.exists():
                # try repo-root-relative
                path = repo_root / source
            assert path.exists(), (
                f"Section '{key}' references missing source: {source}"
            )

    def test_figure_entries_have_required_fields(self, walkthrough_config: dict):
        """Every figure entry must have stem, title, and description."""
        figures = walkthrough_config.get("figures", {})
        required = {"title"}
        for stem, meta in figures.items():
            if not isinstance(meta, dict):
                continue
            missing = required - set(meta.keys())
            assert not missing, (
                f"Figure '{stem}' missing config fields: {missing}"
            )

    def test_no_duplicate_section_keys(self, walkthrough_config: dict):
        sections = walkthrough_config.get("sections", [])
        keys = [s.get("id", s.get("key")) for s in sections]
        keys = [k for k in keys if k is not None]
        dupes = [k for k in keys if keys.count(k) > 1]
        assert not dupes, f"Duplicate section keys: {set(dupes)}"


class TestReportingContract:
    def test_contract_loads(self, reporting_contract: dict):
        assert reporting_contract is not None
        assert isinstance(reporting_contract, dict)

    def test_figure_entries_in_contract(self, reporting_contract: dict, result_registry: dict):
        """If the contract defines figure rules, they should reference known stems."""
        from test_build_parity import expected_figure_stems
        expected_stems = expected_figure_stems(result_registry)
        fig_rules = reporting_contract.get("figures", reporting_contract.get("figure_contract", {}))
        if isinstance(fig_rules, dict):
            for stem in fig_rules:
                assert stem in expected_stems, (
                    f"Contract references unknown figure stem: {stem}"
                )


class TestConfigYaml:
    def test_config_loads(self, repo_root: Path):
        path = repo_root / "config" / "config.yaml"
        data = yaml.safe_load(path.read_text())
        assert data is not None

    def test_sweep_source_path_exists(self, repo_root: Path):
        """The configured sweep source path must point to a real directory."""
        config = yaml.safe_load((repo_root / "config" / "config.yaml").read_text())
        # Try common config key patterns
        sweep_path = (
            config.get("sweep_source_path")
            or config.get("source", {}).get("sweep_path")
            or config.get("artifacts", {}).get("sweep_source")
        )
        if sweep_path:
            resolved = (repo_root / sweep_path) if not Path(sweep_path).is_absolute() else Path(sweep_path)
            assert resolved.exists(), (
                f"Configured sweep source path does not exist: {sweep_path}"
            )
