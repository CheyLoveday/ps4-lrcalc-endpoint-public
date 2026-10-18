from __future__ import annotations

import pytest

pytest.importorskip("numpy")

import csv
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "artifacts" / "source" / "sweeps" / "clare_refute_sweep_v2" / "run_sweep.py"
pytestmark = pytest.mark.skipif(
    not GENERATOR.is_file(),
    reason="optional sweep-v2 generator is not part of the public replication release",
)


def _write_tiny_plan(path: Path) -> None:
    rows = [
        {
            "cell_index": "0",
            "source": "v1",
            "extension": "baseline_v1",
            "grid_id": "balanced",
            "N1": "5000",
            "N2": "5000",
            "n": "5",
            "x": "1.02",
            "truth": "null_pi",
        },
        {
            "cell_index": "1",
            "source": "v1",
            "extension": "baseline_v1",
            "grid_id": "balanced",
            "N1": "5000",
            "N2": "5000",
            "n": "5",
            "x": "1.02",
            "truth": "alt_fixed",
        },
    ]
    with path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def test_sweep_v2_generator_consumes_explicit_cell_plan_without_schema_drift(tmp_path: Path) -> None:
    plan_path = tmp_path / "cell_plan.csv"
    out_dir = tmp_path / "out"
    _write_tiny_plan(plan_path)

    result = subprocess.run(
        [
            sys.executable,
            str(GENERATOR),
            "--cell-plan",
            str(plan_path),
            "--output-dir",
            str(out_dir),
            "--workers",
            "1",
            "--reps",
            "5",
            "--seed",
            "20260418",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr + result.stdout
    with (out_dir / "sweep_grid.csv").open("r", encoding="utf-8", newline="") as fp:
        rows = list(csv.DictReader(fp))
    manifest = json.loads((out_dir / "sweep_manifest.json").read_text(encoding="utf-8"))

    assert len(rows) == 2
    assert len(rows[0]) == 65
    assert manifest["generator_version"] == "clare_refute_sweep_v2_cell_plan"
    assert manifest["seed"] == 20260418
    assert manifest["grid_shape"]["total_cells"] == 2
    assert manifest["csv_column_count"] == 65


def test_sweep_v2_generator_rejects_missing_cell_index(tmp_path: Path) -> None:
    plan_path = tmp_path / "bad_plan.csv"
    plan_path.write_text(
        "source,extension,grid_id,N1,N2,n,x,truth\nv1,baseline_v1,balanced,5000,5000,5,1.02,null_pi\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            sys.executable,
            str(GENERATOR),
            "--cell-plan",
            str(plan_path),
            "--output-dir",
            str(tmp_path / "out"),
            "--workers",
            "1",
            "--reps",
            "5",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "missing required columns" in result.stderr + result.stdout
