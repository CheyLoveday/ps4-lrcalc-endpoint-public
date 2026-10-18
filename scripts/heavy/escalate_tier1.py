#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from run_tier1 import (
    _build_conditions,
    _expand_to_output_rows,
    _load_pdf_cells,
    _load_variants,
    _read_plan,
    _summarize_condition,
    _write_outputs,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Tier 1 escalation driver.")
    parser.add_argument("--run-dir", type=Path, default=Path("runs/tier1_smoke"))
    parser.add_argument("--plan", type=Path, default=Path("runs/tier1_preflight/output_row_plan.csv"))
    parser.add_argument("--variant-dir", type=Path, default=Path("artifacts/source/variants"))
    parser.add_argument("--reps", type=int, default=2000)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    queue_path = args.run_dir / "escalation_queue.json"
    manifest_path = args.run_dir / "run_manifest.json"
    if not queue_path.exists():
        raise SystemExit(f"missing escalation queue: {queue_path}")
    if not manifest_path.exists():
        raise SystemExit(f"missing run manifest: {manifest_path}")
    queue = json.loads(queue_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    flagged = queue.get("conditions", [])
    if not flagged:
        print(json.dumps({"status": "PASS", "run_dir": args.run_dir.as_posix(), "flagged_condition_count": 0}, indent=2, sort_keys=True))
        return 0

    plan_rows = _read_plan(args.plan)
    variants = _load_variants(args.variant_dir)
    pdf_cells = _load_pdf_cells(REPO_ROOT / "artifacts/source/rowlands_2024/rowlands_published_cells.csv")
    conditions = _build_conditions(plan_rows, variants, pdf_cells)
    flagged_indices = {int(item["condition_index"]) for item in flagged}
    master_seed = int(manifest["master_seed"])
    exploratory = bool(manifest.get("exploratory"))

    summaries = {}
    payloads = [(conditions[index], args.reps, master_seed, exploratory) for index in sorted(flagged_indices)]
    if args.workers <= 1:
        for payload in payloads:
            summary = _summarize_condition(payload)
            summaries[int(summary["condition_index"])] = summary
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(_summarize_condition, payload) for payload in payloads]
            for future in as_completed(futures):
                summary = future.result()
                summaries[int(summary["condition_index"])] = summary

    old_df = pd.read_parquet(args.run_dir / "combined.parquet")
    old_summaries = {
        int(row.condition_index): row._asdict()
        for row in old_df.drop_duplicates("condition_index").itertuples(index=False)
    }
    old_summaries.update(summaries)
    output_rows = _expand_to_output_rows(old_summaries, plan_rows)
    _write_outputs(output_rows, args.run_dir)

    for item in flagged:
        item["escalated"] = True
        item["escalation_reps"] = args.reps
    queue["status"] = "PASS"
    queue["escalated_condition_count"] = len(flagged)
    queue_path.write_text(json.dumps(queue, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    manifest["escalated_condition_count"] = len(flagged)
    manifest["escalation_reps"] = args.reps
    manifest["simulated_dataset_count_after_escalation"] = int(manifest.get("simulated_dataset_count_before_escalation", 0)) + len(flagged) * 2 * (args.reps - int(manifest.get("reps", 500)))
    manifest["profile_row_counts"] = {
        profile: int(sum(1 for row in output_rows if row["profile"] == profile))
        for profile in sorted({row["profile"] for row in output_rows})
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(json.dumps({"status": "PASS", "run_dir": args.run_dir.as_posix(), "flagged_condition_count": len(flagged), "reps": args.reps}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
