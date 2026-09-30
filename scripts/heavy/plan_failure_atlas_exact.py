#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from scripts.pipeline_common import sha256_file


DEFAULT_GRIDS: tuple[tuple[str, int, int], ...] = (
    ("balanced_10k", 5000, 5000),
    ("imbalance_1_4_10k", 2000, 8000),
    ("imbalance_1_9_10k", 1000, 9000),
    ("imbalance_1_19_20k", 1000, 19000),
    ("imbalance_1_49_50k", 1000, 49000),
)
PILOT_N_VALUES = (5, 10, 25, 50, 100)
PILOT_X_VALUES = (1.05, 1.2, 2.0, 4.3)
FULL_N_VALUES = (5, 7, 10, 15, 22, 33, 50, 75, 110, 160, 240, 360, 540, 800, 1000)
FULL_X_VALUES = (
    1.01,
    1.025,
    1.05,
    1.075,
    1.1,
    1.2,
    1.5,
    2.0,
    3.0,
    4.3,
    8.0,
    18.7,
    50.0,
    350.0,
)
TRUTH_LABELS = ("null_pi", "alt_fixed")
PLAN_COLUMNS = (
    "cell_id",
    "plan_role",
    "grid_id",
    "N1",
    "N2",
    "n",
    "x",
    "truth",
    "status",
    "unsupported_reason",
    "estimated_support",
)
STAGE5_HASH_PATHS = (
    "runs/contract-check/audit/signoff.json",
    "runs/contract-check/audit/validation.json",
    "runs/contract-check/audit/stray_digits_report.json",
    "runs/contract-check/quantities/quantities.json",
)


def parse_number_list(text: str, *, cast: type) -> list[Any]:
    values = []
    for piece in text.split(","):
        piece = piece.strip()
        if piece:
            values.append(cast(piece))
    return values


def stage5_hashes(root: Path) -> dict[str, dict[str, Any]]:
    hashes: dict[str, dict[str, Any]] = {}
    for rel in STAGE5_HASH_PATHS:
        path = root / rel
        if path.exists():
            hashes[rel] = {"sha256": sha256_file(path), "bytes": path.stat().st_size}
        else:
            hashes[rel] = {"missing": True}
    return hashes


def build_rows(
    *,
    role: str,
    grids: tuple[tuple[str, int, int], ...],
    n_values: list[int],
    x_values: list[float],
    max_cells: int | None = None,
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    cell_id = 0
    for grid_id, n1, n2 in grids:
        for n in n_values:
            for x in x_values:
                for truth in TRUTH_LABELS:
                    unsupported = n > min(n1, n2)
                    rows.append(
                        {
                            "cell_id": str(cell_id),
                            "plan_role": role,
                            "grid_id": grid_id,
                            "N1": str(n1),
                            "N2": str(n2),
                            "n": str(n),
                            "x": f"{x:g}",
                            "truth": truth,
                            "status": "unsupported" if unsupported else "planned",
                            "unsupported_reason": "n_exceeds_case_or_control_total" if unsupported else "",
                            "estimated_support": str(n + 1),
                        }
                    )
                    cell_id += 1
                    if max_cells is not None and len(rows) >= max_cells:
                        return rows
    return rows


def write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=PLAN_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def build_manifest(
    *,
    mode: str,
    rows: list[dict[str, str]],
    n_values: list[int],
    x_values: list[float],
    repo_root: Path,
) -> dict[str, Any]:
    unsupported = sum(row["status"] == "unsupported" for row in rows)
    return {
        "schema_id": "failure_atlas_exact_plan_v1",
        "status": "planned_not_scored",
        "mode": mode,
        "method": "exact_finite_sum_carrier_conditional_binomial",
        "cell_count": len(rows),
        "unsupported_cell_count": unsupported,
        "estimated_support_total": sum(int(row["estimated_support"]) for row in rows if row["status"] == "planned"),
        "truth_labels": list(TRUTH_LABELS),
        "tier_cutpoint_convention": "LR >= threshold; exact equality counts as meeting a cutpoint",
        "model_validity_rule": "current atlas plan scores only cells with n <= min(N1, N2)",
        "grids": [
            {"grid_id": grid_id, "N1": n1, "N2": n2}
            for grid_id, n1, n2 in DEFAULT_GRIDS
        ],
        "n_values": n_values,
        "x_values": x_values,
        "stage5_non_regression_hashes": stage5_hashes(repo_root),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Plan Stage 6 exact failure-space atlas cells.")
    parser.add_argument("--mode", choices=("pilot", "full"), default="pilot")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--max-cells", type=int)
    parser.add_argument("--n-values", default="")
    parser.add_argument("--x-values", default="")
    args = parser.parse_args()

    n_values = (
        parse_number_list(args.n_values, cast=int)
        if args.n_values
        else list(PILOT_N_VALUES if args.mode == "pilot" else FULL_N_VALUES)
    )
    x_values = (
        parse_number_list(args.x_values, cast=float)
        if args.x_values
        else list(PILOT_X_VALUES if args.mode == "pilot" else FULL_X_VALUES)
    )
    rows = build_rows(
        role=args.mode,
        grids=DEFAULT_GRIDS,
        n_values=n_values,
        x_values=x_values,
        max_cells=args.max_cells,
    )
    out_dir = Path(args.out_dir)
    plan_csv = out_dir / f"{args.mode}_cells.csv"
    manifest_path = out_dir / f"{args.mode}_plan_manifest.json"
    write_rows(plan_csv, rows)
    manifest = build_manifest(
        mode=args.mode,
        rows=rows,
        n_values=n_values,
        x_values=x_values,
        repo_root=Path.cwd(),
    )
    manifest["plan_csv"] = plan_csv.as_posix()
    manifest["plan_sha256"] = sha256_file(plan_csv)
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
