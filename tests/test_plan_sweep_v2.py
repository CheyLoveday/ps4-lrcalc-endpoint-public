from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_plan_sweep_v2_emits_ab_strip_union_without_running_monte_carlo(tmp_path: Path) -> None:
    out_dir = tmp_path / "plan"
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "heavy" / "plan_sweep_v2.py"),
            "--out-dir",
            str(out_dir),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    manifest = json.loads((out_dir / "sweep_v2_plan_manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "planned_not_run"
    assert manifest["monte_carlo_executed"] is False
    assert manifest["predecessor"]["cells"] == 28416
    assert manifest["extensions"]["biobank_n_extension"]["cells"] == 7680
    assert manifest["extensions"]["null_x_densification"]["cells"] == 5920
    assert manifest["total_cells"] == 42016
    assert manifest["predecessor"]["seed"] == 20260409
    assert manifest["seed"] == 20260418

    with (out_dir / "sweep_v2_cell_plan.csv").open("r", encoding="utf-8", newline="") as fp:
        rows = list(csv.DictReader(fp))

    assert len(rows) == 42016
    assert [int(row["cell_index"]) for row in rows] == list(range(42016))
    extensions = {row["extension"] for row in rows}
    assert extensions == {"baseline_v1", "biobank_n_extension", "null_x_densification"}
    assert rows[0]["source"] == "v1"
    assert rows[0]["extension"] == "baseline_v1"
    assert rows[0]["grid_id"] == "balanced"
    assert rows[0]["truth"] == "null_pi"
    assert rows[0]["cell_index"] == "0"

    new_n_values = {str(value) for value in manifest["extensions"]["biobank_n_extension"]["new_n_values"]}
    new_x_values = set(manifest["extensions"]["null_x_densification"]["new_x_values"])
    assert not any(
        row["n"] in new_n_values and row["x"] in new_x_values
        for row in rows
        if row["source"] == "v2"
    )

    with (out_dir / "sweep_v2_v1_equivalence_plan.csv").open("r", encoding="utf-8", newline="") as fp:
        v1_rows = list(csv.DictReader(fp))
    with (out_dir / "sweep_v2_extension_plan.csv").open("r", encoding="utf-8", newline="") as fp:
        extension_rows = list(csv.DictReader(fp))

    assert len(v1_rows) == 28416
    assert len(extension_rows) == 13600
    assert v1_rows[-1]["cell_index"] == "28415"
    assert extension_rows[0]["cell_index"] == "28416"
