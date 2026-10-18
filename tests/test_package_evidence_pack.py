from __future__ import annotations

import importlib.util
from pathlib import Path


def load_package_evidence_pack_module(repo_root: Path):
    module_path = repo_root / "scripts" / "pipeline" / "package_evidence_pack.py"
    spec = importlib.util.spec_from_file_location("package_evidence_pack", module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_iter_files_skips_transient_lean_build_dirs(repo_root: Path, tmp_path: Path):
    module = load_package_evidence_pack_module(repo_root)

    (tmp_path / "formal" / "lean" / ".lake" / "packages").mkdir(parents=True)
    (tmp_path / "formal" / "lean" / "build" / "ir").mkdir(parents=True)
    (tmp_path / "formal" / "lean" / ".git").mkdir(parents=True)
    (tmp_path / "formal" / "lean" / "CarfProofs" / "Projects").mkdir(parents=True)

    included = tmp_path / "formal" / "lean" / "CarfProofs" / "Projects" / "PS4LR.lean"
    excluded_lake = tmp_path / "formal" / "lean" / ".lake" / "packages" / "Mathlib.lean"
    excluded_build = tmp_path / "formal" / "lean" / "build" / "ir" / "PS4LR.olean"
    excluded_git = tmp_path / "formal" / "lean" / ".git" / "HEAD"

    included.write_text("-- lean source\n", encoding="utf-8")
    excluded_lake.write_text("-- cache\n", encoding="utf-8")
    excluded_build.write_text("compiled\n", encoding="utf-8")
    excluded_git.write_text("ref: refs/heads/main\n", encoding="utf-8")

    collected = {
        path.relative_to(tmp_path).as_posix()
        for path in module.iter_files(tmp_path / "formal")
    }

    assert "formal/lean/CarfProofs/Projects/PS4LR.lean" in collected
    assert "formal/lean/.lake/packages/Mathlib.lean" not in collected
    assert "formal/lean/build/ir/PS4LR.olean" not in collected
    assert "formal/lean/.git/HEAD" not in collected
