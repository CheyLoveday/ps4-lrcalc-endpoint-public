#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any


V1_SWEEP_ROOT = Path("artifacts/source/sweeps/clare_refute_sweep_v1")
DEFAULT_SEED = 20260418
DEFAULT_REPS = 10000
EXPECTED_A_CELLS = 7680
EXPECTED_B_CELLS = 5920
V1_SEED = 20260409
V1_GRID_ORDER = ("balanced", "imbalanced")
V1_TRUTH_ORDER = ("null_pi", "alt_fixed")
PLAN_COLUMNS = ("cell_index", "source", "extension", "grid_id", "N1", "N2", "n", "x", "truth")


def _read_v1_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"v1 sweep grid missing: {path}")
    with path.open("r", encoding="utf-8", newline="") as fp:
        return list(csv.DictReader(fp))


def _unique_grids(rows: list[dict[str, str]]) -> list[dict[str, int | str]]:
    grids = {
        (row["grid_id"], int(row["N1"]), int(row["N2"]))
        for row in rows
    }
    grid_map = {grid_id: {"grid_id": grid_id, "N1": n1, "N2": n2} for grid_id, n1, n2 in grids}
    ordered = [grid_map.pop(grid_id) for grid_id in V1_GRID_ORDER if grid_id in grid_map]
    ordered.extend(grid_map[grid_id] for grid_id in sorted(grid_map))
    return ordered


def _unique_truths(rows: list[dict[str, str]]) -> list[str]:
    truth_set = {row["truth"] for row in rows}
    ordered = [truth for truth in V1_TRUTH_ORDER if truth in truth_set]
    ordered.extend(sorted(truth_set - set(ordered)))
    return ordered


def _unique_n(rows: list[dict[str, str]]) -> list[int]:
    return sorted({int(row["n"]) for row in rows})


def _format_x(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _unique_x(rows: list[dict[str, str]]) -> list[str]:
    return sorted({_format_x(float(row["x"])) for row in rows}, key=float)


def _logspace(start: float, stop: float, count: int) -> list[float]:
    if count <= 1:
        return [start]
    log_start = math.log(start)
    log_stop = math.log(stop)
    step = (log_stop - log_start) / (count - 1)
    return [math.exp(log_start + step * idx) for idx in range(count)]


def _new_log_int_values(
    *,
    start: float,
    stop: float,
    count: int,
    exclude: set[int],
) -> list[int]:
    candidates: list[int] = []
    sample_count = count + 1
    while len(candidates) < count:
        values = [int(round(value)) for value in _logspace(start, stop, sample_count)]
        candidates = sorted({value for value in values if value not in exclude and start <= value <= stop})
        sample_count += count
        if sample_count > 1000:
            raise SystemExit("could not generate enough unique v2 n values")
    return candidates[:count]


def _new_log_float_values(
    *,
    start: float,
    stop: float,
    count: int,
    exclude: set[str],
) -> list[str]:
    candidates: list[str] = []
    sample_count = count
    while len(candidates) < count:
        values = [_format_x(value) for value in _logspace(start, stop, sample_count)]
        candidates = sorted({value for value in values if value not in exclude and start <= float(value) <= stop}, key=float)
        sample_count += count
        if sample_count > 1000:
            raise SystemExit("could not generate enough unique v2 x values")
    return candidates[:count]


def _v1_plan_rows(
    rows: list[dict[str, str]],
    *,
    grids: list[dict[str, int | str]],
    truths: list[str],
    n_values: list[int],
    x_values: list[str],
) -> list[dict[str, str]]:
    row_map = {
        (row["grid_id"], int(row["n"]), _format_x(float(row["x"])), row["truth"]): row
        for row in rows
    }
    plan_rows: list[dict[str, str]] = []
    cell_index = 0
    for grid in grids:
        for n_value in n_values:
            for x_value in x_values:
                for truth in truths:
                    key = (str(grid["grid_id"]), n_value, x_value, truth)
                    row = row_map.get(key)
                    if row is None:
                        raise SystemExit(f"v1 sweep row missing for cell {key}")
                    plan_rows.append(
                        {
                            "cell_index": str(cell_index),
                            "source": "v1",
                            "extension": "baseline_v1",
                            "grid_id": row["grid_id"],
                            "N1": row["N1"],
                            "N2": row["N2"],
                            "n": row["n"],
                            "x": _format_x(float(row["x"])),
                            "truth": row["truth"],
                        }
                    )
                    cell_index += 1
    return plan_rows


def _extension_rows(
    *,
    extension: str,
    start_index: int,
    grids: list[dict[str, int | str]],
    truths: list[str],
    n_values: list[int],
    x_values: list[str],
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    cell_index = start_index
    for grid in grids:
        for n_value in n_values:
            for x_value in x_values:
                for truth in truths:
                    rows.append(
                        {
                            "cell_index": str(cell_index),
                            "source": "v2",
                            "extension": extension,
                            "grid_id": str(grid["grid_id"]),
                            "N1": str(grid["N1"]),
                            "N2": str(grid["N2"]),
                            "n": str(n_value),
                            "x": x_value,
                            "truth": truth,
                        }
                    )
                    cell_index += 1
    return rows


def build_plan(v1_root: Path, *, seed: int, reps: int) -> tuple[list[dict[str, str]], dict[str, Any]]:
    v1_rows = _read_v1_rows(v1_root / "sweep_grid.csv")
    grids = _unique_grids(v1_rows)
    truths = _unique_truths(v1_rows)
    existing_n = _unique_n(v1_rows)
    existing_x = _unique_x(v1_rows)
    new_n = _new_log_int_values(start=1000, stop=10000, count=20, exclude=set(existing_n))
    new_x = _new_log_float_values(start=1.001, stop=1.10, count=20, exclude=set(existing_x))

    v1_plan = _v1_plan_rows(
        v1_rows,
        grids=grids,
        truths=truths,
        n_values=existing_n,
        x_values=existing_x,
    )
    extension_a = _extension_rows(
        extension="biobank_n_extension",
        start_index=len(v1_plan),
        grids=grids,
        truths=truths,
        n_values=new_n,
        x_values=existing_x,
    )
    extension_b = _extension_rows(
        extension="null_x_densification",
        start_index=len(v1_plan) + len(extension_a),
        grids=grids,
        truths=truths,
        n_values=existing_n,
        x_values=new_x,
    )

    if len(extension_a) != EXPECTED_A_CELLS:
        raise SystemExit(f"unexpected A cell count: {len(extension_a)} != {EXPECTED_A_CELLS}")
    if len(extension_b) != EXPECTED_B_CELLS:
        raise SystemExit(f"unexpected B cell count: {len(extension_b)} != {EXPECTED_B_CELLS}")

    plan_rows = [*v1_plan, *extension_a, *extension_b]
    manifest: dict[str, Any] = {
        "plan_version": "sweep_v2_ab_dry_run",
        "status": "planned_not_run",
        "seed": seed,
        "reps": reps,
        "predecessor": {
            "version": "clare_refute_sweep_v1",
            "root": v1_root.as_posix(),
            "seed": V1_SEED,
            "cells": len(v1_plan),
        },
        "grids": grids,
        "truth_labels": truths,
        "existing_axis": {
            "n_values": len(existing_n),
            "x_values": len(existing_x),
        },
        "extensions": {
            "biobank_n_extension": {
                "new_n_values": new_n,
                "existing_x_values": len(existing_x),
                "cells": len(extension_a),
            },
            "null_x_densification": {
                "existing_n_values": len(existing_n),
                "new_x_values": new_x,
                "cells": len(extension_b),
            },
        },
        "total_cells": len(plan_rows),
        "plan_files": {
            "full": "sweep_v2_cell_plan.csv",
            "v1_equivalence": "sweep_v2_v1_equivalence_plan.csv",
            "v2_extension": "sweep_v2_extension_plan.csv",
        },
        "monte_carlo_executed": False,
    }
    return plan_rows, manifest


def _write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=PLAN_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def write_plan(out_dir: Path, rows: list[dict[str, str]], manifest: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_rows(out_dir / "sweep_v2_cell_plan.csv", rows)
    _write_rows(out_dir / "sweep_v2_v1_equivalence_plan.csv", [row for row in rows if row["source"] == "v1"])
    _write_rows(out_dir / "sweep_v2_extension_plan.csv", [row for row in rows if row["source"] == "v2"])
    (out_dir / "sweep_v2_plan_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Plan the v2 A+B sweep cells without running Monte Carlo.")
    parser.add_argument("--v1-root", default=V1_SWEEP_ROOT.as_posix())
    parser.add_argument("--out-dir", default="", help="Optional output directory for dry-run plan artifacts.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--reps", type=int, default=DEFAULT_REPS)
    args = parser.parse_args()

    rows, manifest = build_plan(Path(args.v1_root), seed=args.seed, reps=args.reps)
    if args.out_dir:
        write_plan(Path(args.out_dir), rows, manifest)
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
