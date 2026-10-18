#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from scripts.heavy.failure_atlas_exact import OUTPUT_COLUMNS
from scripts.pipeline_common import sha256_file

DEFAULT_LARGE_RUN_CELL_THRESHOLD = 1000
DEFAULT_LARGE_RUN_SUPPORT_THRESHOLD = 250_000

try:
    import modal
except ImportError:  # pragma: no cover - exercised only when Modal is installed.
    modal = None


if modal is not None:
    image = modal.Image.debian_slim().uv_sync().add_local_python_source("scripts")
    app = modal.App("ps4lr-stage6-failure-atlas-exact", image=image)

    @app.function(cpu=2.0, memory=4096, timeout=3600)
    def score_chunk(rows):
        from scripts.heavy.failure_atlas_exact import score_plan_rows

        return score_plan_rows(rows)

    @app.local_entrypoint()
    def run(
        plan_csv: str,
        out_csv: str,
        manifest_out: str,
        chunk_size: int = 250,
        max_cells: int = 0,
        dry_run: bool = False,
        confirm_large_run: bool = False,
        large_run_cell_threshold: int = DEFAULT_LARGE_RUN_CELL_THRESHOLD,
        large_run_support_threshold: int = DEFAULT_LARGE_RUN_SUPPORT_THRESHOLD,
    ) -> None:
        run_modal(
            plan_csv=plan_csv,
            out_csv=out_csv,
            manifest_out=manifest_out,
            chunk_size=chunk_size,
            max_cells=max_cells or None,
            dry_run=dry_run,
            confirm_large_run=confirm_large_run,
            large_run_cell_threshold=large_run_cell_threshold,
            large_run_support_threshold=large_run_support_threshold,
            app_context_already_running=True,
        )
else:
    app = None


def chunk_rows(rows: list[dict[str, str]], *, chunk_size: int) -> list[list[dict[str, str]]]:
    return [rows[idx : idx + chunk_size] for idx in range(0, len(rows), chunk_size)]


def read_plan(path: Path, *, max_cells: int | None) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row.get("status") != "unsupported"]
    return rows[:max_cells] if max_cells is not None else rows


def support_cost(rows: list[dict[str, str]]) -> int:
    total = 0
    for row in rows:
        if row.get("estimated_support"):
            total += int(row["estimated_support"])
        else:
            total += int(row["n"]) + 1
    return total


def submission_summary(
    *,
    plan_path: Path,
    out_csv: str,
    rows: list[dict[str, str]],
    chunks: list[list[dict[str, str]]],
    chunk_size: int,
    dry_run: bool,
) -> dict[str, Any]:
    return {
        "schema_id": "failure_atlas_modal_submission_v1",
        "plan_csv": plan_path.as_posix(),
        "plan_sha256": sha256_file(plan_path),
        "out_csv": out_csv,
        "rows": len(rows),
        "chunk_size": chunk_size,
        "chunk_count": len(chunks),
        "estimated_support_total": support_cost(rows),
        "modal_app": "ps4lr-stage6-failure-atlas-exact",
        "dry_run": dry_run,
        "large_run_cell_threshold": DEFAULT_LARGE_RUN_CELL_THRESHOLD,
        "large_run_support_threshold": DEFAULT_LARGE_RUN_SUPPORT_THRESHOLD,
        "run_ladder_policy": "smoke <=100 cells, pilot <=1000 cells, larger runs require --confirm-large-run",
    }


def enforce_large_run_guard(
    *,
    summary: dict[str, Any],
    confirm_large_run: bool,
    large_run_cell_threshold: int,
    large_run_support_threshold: int,
) -> None:
    too_many_cells = int(summary["rows"]) > large_run_cell_threshold
    too_much_support = int(summary["estimated_support_total"]) > large_run_support_threshold
    if confirm_large_run or not (too_many_cells or too_much_support):
        return
    raise SystemExit(
        "Refusing large Modal submission without --confirm-large-run. "
        f"rows={summary['rows']} threshold={large_run_cell_threshold}; "
        f"estimated_support_total={summary['estimated_support_total']} threshold={large_run_support_threshold}. "
        "Run a dry-run and validate the previous smaller tier first."
    )


def write_scored(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in OUTPUT_COLUMNS})


def run_modal(
    *,
    plan_csv: str,
    out_csv: str,
    manifest_out: str,
    chunk_size: int,
    max_cells: int | None,
    dry_run: bool,
    confirm_large_run: bool,
    large_run_cell_threshold: int,
    large_run_support_threshold: int,
    app_context_already_running: bool,
) -> dict[str, Any]:
    if not dry_run and (modal is None or app is None):
        raise SystemExit("modal is not installed; run `uv pip install modal` and authenticate with `modal token new`")
    if chunk_size <= 0:
        raise SystemExit("--chunk-size must be positive")

    plan_path = Path(plan_csv)
    rows = read_plan(plan_path, max_cells=max_cells)
    chunks = chunk_rows(rows, chunk_size=chunk_size)
    summary = submission_summary(
        plan_path=plan_path,
        out_csv=out_csv,
        rows=rows,
        chunks=chunks,
        chunk_size=chunk_size,
        dry_run=dry_run,
    )
    summary["large_run_cell_threshold"] = large_run_cell_threshold
    summary["large_run_support_threshold"] = large_run_support_threshold
    summary["requires_large_run_confirmation"] = bool(
        int(summary["rows"]) > large_run_cell_threshold
        or int(summary["estimated_support_total"]) > large_run_support_threshold
    )
    if dry_run:
        Path(manifest_out).parent.mkdir(parents=True, exist_ok=True)
        Path(manifest_out).write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2, sort_keys=True))
        return summary

    enforce_large_run_guard(
        summary=summary,
        confirm_large_run=confirm_large_run,
        large_run_cell_threshold=large_run_cell_threshold,
        large_run_support_threshold=large_run_support_threshold,
    )

    scored: list[dict[str, Any]] = []
    if app_context_already_running:
        for chunk_result in score_chunk.map(chunks):
            scored.extend(chunk_result)
    else:
        with app.run():
            for chunk_result in score_chunk.map(chunks):
                scored.extend(chunk_result)
    scored.sort(key=lambda row: int(row["cell_id"]))
    out_path = Path(out_csv)
    write_scored(out_path, scored)
    manifest = {
        "schema_id": "failure_atlas_modal_exact_v1",
        "plan_csv": plan_path.as_posix(),
        "plan_sha256": sha256_file(plan_path),
        "out_csv": out_path.as_posix(),
        "rows": len(scored),
        "chunk_size": chunk_size,
        "chunk_count": len(chunks),
        "estimated_support_total": support_cost(rows),
        "modal_app": "ps4lr-stage6-failure-atlas-exact",
        "map_limits_note": "plan submissions must stay below Modal map pending/running limits; chunked inputs are used",
        "large_run_confirmed": confirm_large_run,
    }
    Path(manifest_out).parent.mkdir(parents=True, exist_ok=True)
    Path(manifest_out).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 6 exact atlas chunks on Modal CPU.")
    parser.add_argument("--plan-csv", required=True)
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--manifest-out", required=True)
    parser.add_argument("--chunk-size", type=int, default=250)
    parser.add_argument("--max-cells", type=int)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--confirm-large-run", action="store_true")
    parser.add_argument("--large-run-cell-threshold", type=int, default=DEFAULT_LARGE_RUN_CELL_THRESHOLD)
    parser.add_argument("--large-run-support-threshold", type=int, default=DEFAULT_LARGE_RUN_SUPPORT_THRESHOLD)
    args = parser.parse_args()
    run_modal(
        plan_csv=args.plan_csv,
        out_csv=args.out_csv,
        manifest_out=args.manifest_out,
        chunk_size=args.chunk_size,
        max_cells=args.max_cells,
        dry_run=args.dry_run,
        confirm_large_run=args.confirm_large_run,
        large_run_cell_threshold=args.large_run_cell_threshold,
        large_run_support_threshold=args.large_run_support_threshold,
        app_context_already_running=False,
    )


if __name__ == "__main__":
    main()
