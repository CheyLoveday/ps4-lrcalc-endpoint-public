from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _manifest_for(source_root: Path, *relative_paths: str) -> dict[str, object]:
    return {
        "files": {
            rel_path: {
                "bytes": (source_root / rel_path).stat().st_size,
                "sha256": _sha256(source_root / rel_path),
            }
            for rel_path in relative_paths
        }
    }


def test_strict_sweep_integrity_rejects_extra_files(tmp_path: Path) -> None:
    source_root = tmp_path / "sweep"
    source_root.mkdir()
    (source_root / "tracked.csv").write_text("tracked\n", encoding="utf-8")
    (source_root / "unexpected.csv").write_text("unexpected\n", encoding="utf-8")
    manifest = tmp_path / "sweep_integrity.json"
    manifest.write_text(json.dumps(_manifest_for(source_root, "tracked.csv")), encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.validators.verify_sweep_integrity",
            "--manifest",
            str(manifest),
            "--root",
            str(source_root),
            "--strict",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "extra file unexpected.csv" in result.stderr


def test_regenerate_sweep_mismatch_does_not_mutate_canonical_outputs(tmp_path: Path) -> None:
    source_root = tmp_path / "sweep"
    source_root.mkdir()
    run_sweep = source_root / "run_sweep.py"
    run_sweep.write_text(
        "\n".join(
            [
                "from pathlib import Path",
                "Path('sweep_grid.csv').write_text('changed\\n', encoding='utf-8')",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    canonical_output = source_root / "sweep_grid.csv"
    canonical_output.write_text("canonical\n", encoding="utf-8")
    manifest = tmp_path / "sweep_integrity.json"
    manifest.write_text(
        json.dumps(_manifest_for(source_root, "run_sweep.py", "sweep_grid.csv")),
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.heavy.regenerate_sweep",
            "--manifest",
            str(manifest),
            "--source-root",
            str(source_root),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "mismatched hash for sweep_grid.csv" in result.stderr
    assert canonical_output.read_text(encoding="utf-8") == "canonical\n"
