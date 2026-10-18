from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

from scripts.validators.verify_lean_fingerprint import _build_lean_manifest, _build_olean_manifest


def _write_proof_home(root: Path) -> None:
    root.mkdir(parents=True)
    (root / "lean-toolchain").write_text("leanprover/lean4:v4.29.0\n", encoding="utf-8")
    (root / "lakefile.toml").write_text(
        'name = "TinyProofs"\n[[lean_lib]]\nname = "TinyProofs"\n',
        encoding="utf-8",
    )
    (root / "TinyProofs.lean").write_text("def one : Nat := 1\n", encoding="utf-8")


def _write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def test_olean_collector_includes_lake_build_artifacts(tmp_path: Path) -> None:
    proof_home = tmp_path / "formal" / "lean"
    _write_proof_home(proof_home)
    olean = proof_home / ".lake" / "build" / "lib" / "lean" / "TinyProofs.olean"
    olean.parent.mkdir(parents=True)
    olean.write_bytes(b"compiled")

    manifest = _build_olean_manifest(proof_home)

    assert list(manifest) == ["lib/lean/TinyProofs.olean"]
    assert manifest["lib/lean/TinyProofs.olean"]["bytes"] == 8


def test_check_olean_rejects_empty_expected_manifest(tmp_path: Path) -> None:
    proof_home = tmp_path / "formal" / "lean"
    _write_proof_home(proof_home)
    olean = proof_home / ".lake" / "build" / "lib" / "lean" / "TinyProofs.olean"
    olean.parent.mkdir(parents=True)
    olean.write_bytes(b"compiled")

    lean_manifest = tmp_path / "lean_fingerprint.json"
    olean_manifest = tmp_path / "lean_olean_fingerprint.json"
    _write_json(lean_manifest, _build_lean_manifest(proof_home))
    _write_json(olean_manifest, {"generated_at": "test", "olean_files": {}})

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.validators.verify_lean_fingerprint",
            "--proof-home",
            str(proof_home),
            "--manifest",
            str(lean_manifest),
            "--olean-manifest",
            str(olean_manifest),
            "--check-olean",
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode != 0
    assert "expected manifest is empty" in completed.stderr


def test_check_olean_rejects_missing_actual_artifacts(tmp_path: Path) -> None:
    proof_home = tmp_path / "formal" / "lean"
    _write_proof_home(proof_home)

    lean_manifest = tmp_path / "lean_fingerprint.json"
    olean_manifest = tmp_path / "lean_olean_fingerprint.json"
    _write_json(lean_manifest, _build_lean_manifest(proof_home))
    _write_json(
        olean_manifest,
        {
            "generated_at": "test",
            "olean_files": {
                "lib/lean/TinyProofs.olean": {
                    "bytes": 8,
                    "sha256": "not-used-before-empty-actual-check",
                }
            },
        },
    )

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.validators.verify_lean_fingerprint",
            "--proof-home",
            str(proof_home),
            "--manifest",
            str(lean_manifest),
            "--olean-manifest",
            str(olean_manifest),
            "--check-olean",
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode != 0
    assert "actual artifact set is empty" in completed.stderr
