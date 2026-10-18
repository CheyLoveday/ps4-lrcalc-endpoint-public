#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from scripts.heavy.failure_atlas_exact import (
    fixed_boundary_x,
    log_lr_from_boundaries,
    pi_boundary,
    plug_boundary_null,
    plug_boundary_x,
)
from scripts.pipeline.evidence_thresholds import tier_from_log_lr
from scripts.pipeline_common import sha256_file


OUTPUT_COLUMNS = (
    "cell_id",
    "grid_id",
    "N1",
    "N2",
    "n",
    "x",
    "truth",
    "reps",
    "seed",
    "cell_seed",
    "p_hat_tier_discordant",
    "se_tier_discordant",
)


def cell_seed(base_seed: int, cell_id: str) -> int:
    digest = hashlib.sha256(f"{base_seed}:{cell_id}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "little") % (2**32)


def score_mc(row: dict[str, str], *, seed: int, reps: int) -> dict[str, Any]:
    n1 = int(row["N1"])
    n2 = int(row["N2"])
    n = int(row["n"])
    x = float(row["x"])
    truth = row["truth"]
    pi = pi_boundary(n1, n2)
    p_alt = fixed_boundary_x(x, n1, n2, n)
    p_true = pi if truth == "null_pi" else p_alt
    seed_value = cell_seed(seed, row["cell_id"])
    rng = np.random.default_rng(seed_value)
    a = rng.binomial(n, p_true, size=reps)
    p0_fixed = np.full(reps, pi)
    px_fixed = np.full(reps, p_alt)
    p0_plug = plug_boundary_null(n1, n2, n, a)
    px_plug = plug_boundary_x(x, n1, n2, n, a)
    log_lr_fixed = log_lr_from_boundaries(a, n, p0_fixed, px_fixed)
    log_lr_plug = log_lr_from_boundaries(a, n, p0_plug, px_plug)
    tier_fixed = tier_from_log_lr(log_lr_fixed)
    tier_plug = tier_from_log_lr(log_lr_plug)
    indicator = tier_plug != tier_fixed
    p_hat = float(indicator.mean())
    return {
        "cell_id": row["cell_id"],
        "grid_id": row["grid_id"],
        "N1": n1,
        "N2": n2,
        "n": n,
        "x": x,
        "truth": truth,
        "reps": reps,
        "seed": seed,
        "cell_seed": seed_value,
        "p_hat_tier_discordant": p_hat,
        "se_tier_discordant": float(np.sqrt(p_hat * (1.0 - p_hat) / reps)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Monte Carlo parity audit cells for the Stage 6 atlas.")
    parser.add_argument("--plan-csv", required=True)
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--manifest-out", required=True)
    parser.add_argument("--seed", type=int, default=20260428)
    parser.add_argument("--reps", type=int, default=10000)
    parser.add_argument("--max-cells", type=int)
    args = parser.parse_args()

    plan_path = Path(args.plan_csv)
    with plan_path.open("r", encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row.get("status") != "unsupported"]
    if args.max_cells is not None:
        rows = rows[: args.max_cells]
    scored = [score_mc(row, seed=args.seed, reps=args.reps) for row in rows]
    out_csv = Path(args.out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(scored)
    manifest = {
        "schema_id": "failure_atlas_mc_parity_v1",
        "plan_csv": plan_path.as_posix(),
        "plan_sha256": sha256_file(plan_path),
        "out_csv": out_csv.as_posix(),
        "out_sha256": sha256_file(out_csv),
        "rows": len(scored),
        "seed": args.seed,
        "reps": args.reps,
        "statistic": "P(tier_plug != tier_fixed)",
        "cell_seed_policy": "sha256(base_seed:cell_id) first 64 bits modulo 2^32",
    }
    Path(args.manifest_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.manifest_out).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
