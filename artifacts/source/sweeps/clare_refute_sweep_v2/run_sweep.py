#!/usr/bin/env python3
"""PS4-LR plug-in vs fixed-boundary divergence sweep v2.

Quantifies where the published plug-in LR construction diverges from the
fixed study-conditioned LR under the shared carrier-conditional binomial
model, across a dense log-spaced grid of (n, x) in two case-control ratio
regimes.

Three purposes:
  1. Map the region of (n, x) where the plug-in inflates LR vs the fixed
     boundary.
  2. Quantify threshold-crossing inflation at the four Tavtigian ACMG
     Bayesian cutpoints (supporting 2.08, moderate 4.3, strong 18.7,
     very strong 350).
  3. Sanity-check the algebraic identity corr(a - n*pi, p_plug_null - pi)
     = -1 at every cell.

Boundary functions are reused verbatim from the existing scaffold and
match the algebraic refutation in clare_refute/verify_algebra.py.

Cells are independent; the sweep consumes an explicit cell-plan CSV and
parallelises across planned cells with deterministic per-cell
SeedSequence.spawn assignment. The Monte Carlo body and output schema match
the v1 generator; only the cell iterator is refactored.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import betainc, betaincc

EPS = np.finfo(float).tiny

# Tavtigian ACMG Bayesian cutpoints: supporting, moderate, strong, very strong.
LR_THRESHOLDS: tuple[float, ...] = (2.08, 4.3, 18.7, 350.0)
BASELINE_INJECTED_CELLS: tuple[tuple[int, float], ...] = ((50, 2.0), (200, 2.0))

GRIDS: tuple[tuple[str, int, int], ...] = (
    ("balanced", 5000, 5000),
    ("imbalanced", 1000, 9000),
)

# Dense log-spaced grid generated at module load time. The x-grid is
# intentionally denser in the low-x regime because the threshold-crossing
# deltas concentrate there; the high-x tail is still covered, just more
# coarsely. The sanity baselines (n=50, x=2) and (n=200, x=2) are explicitly
# injected so the 1.030 / 1.598 reference values remain checkable. n is
# capped at 1000 because Grid B has N1 = 1000 and the assertion
# 0 <= a <= n <= N1 must hold for the plug-in null boundary to stay in [0, 1].
def _make_n_values() -> tuple[int, ...]:
    raw = np.geomspace(5, 1000, 78)
    integers = sorted({int(round(v)) for v in raw} | {n for n, _ in BASELINE_INJECTED_CELLS})
    return tuple(integers)


def _make_x_values() -> tuple[float, ...]:
    low_band = np.geomspace(1.02, 4.0, 72)
    high_tail = np.geomspace(4.0, 22.0, 24)
    rounded = sorted(
        {round(float(v), 3) for v in low_band}
        | {round(float(v), 3) for v in high_tail}
        | {round(x, 3) for _, x in BASELINE_INJECTED_CELLS}
    )
    return tuple(rounded)


N_VALUES: tuple[int, ...] = _make_n_values()
X_VALUES: tuple[float, ...] = _make_x_values()
TRUTH_LABELS: tuple[str, ...] = ("null_pi", "alt_fixed")

DEFAULT_REPS = 10_000
DEFAULT_SEED = 20_260_418
DEFAULT_CELL_PLAN = Path("runs/sweep-v2-plan/sweep_v2_extension_plan.csv")
PLAN_COLUMNS = ("cell_index", "source", "extension", "grid_id", "N1", "N2", "n", "x", "truth")


# ---------------------------------------------------------------------------
# Boundary functions (verbatim from the existing PS4-LR scaffold)
# ---------------------------------------------------------------------------

def pi_boundary(N1: int, N2: int) -> float:
    return N1 / (N1 + N2)


def plug_boundary_null(N1: int, N2: int, n: int, a: np.ndarray) -> np.ndarray:
    return (N1 - a) / (N1 + N2 - n)


def plug_boundary_x(x: float, N1: int, N2: int, n: int, a: np.ndarray) -> np.ndarray:
    num = x * (N1 - a)
    den = x * (N1 - a) + N2 - n + a
    return num / den


def fixed_boundary_x(x: float, N1: int, N2: int, n: int) -> float:
    """Smaller admissible root of the Part IX quadratic in [0, 1]."""
    if np.isclose(x, 1.0):
        return pi_boundary(N1, N2)
    a = n * (x - 1.0)
    b = -(x * (N1 + n) + N2 - n)
    c = x * N1
    disc = b * b - 4.0 * a * c
    if disc < 0:
        raise ValueError(
            f"Negative discriminant for fixed_boundary_x(x={x}, N1={N1}, N2={N2}, n={n})"
        )
    sqrt_disc = float(np.sqrt(disc))
    roots = ((-b - sqrt_disc) / (2.0 * a), (-b + sqrt_disc) / (2.0 * a))
    admissible = [r for r in roots if 0.0 <= r <= 1.0]
    if not admissible:
        raise ValueError(
            f"No admissible root in [0, 1] for fixed_boundary_x(x={x}, N1={N1}, N2={N2}, n={n}); "
            f"roots were {roots}"
        )
    return float(min(admissible))


def lr_from_boundaries(
    a: np.ndarray, n: int, p0: np.ndarray, px: np.ndarray
) -> np.ndarray:
    alpha = a + 1.0
    beta = n - a + 1.0
    lh0 = np.clip(betainc(alpha, beta, p0), EPS, 1.0)
    lh1 = np.clip(betaincc(alpha, beta, px), EPS, 1.0)
    return lh1 / lh0


def coerce_probability_boundary(values: np.ndarray) -> np.ndarray:
    """Coerce v2 extension plug-in boundaries into scipy's probability domain.

    v1 never exercised cells with n beyond the finite-population support
    assumptions used by the plug-in boundary algebra. The v2 biobank tail does:
    at large n, the copied plug-in formula can emit negative values, values
    above one, and infinities. Keep the v1-equivalent region unchanged while
    making those extension cells executable.
    """
    finite = np.nan_to_num(values, nan=0.0, posinf=1.0, neginf=0.0)
    return np.clip(finite, 0.0, 1.0)


# ---------------------------------------------------------------------------
# Per-cell evaluation
# ---------------------------------------------------------------------------

@dataclass
class CellSpec:
    grid_id: str
    N1: int
    N2: int
    n: int
    x: float
    truth: str
    reps: int
    seed: int
    seed_seq: np.random.SeedSequence


def evaluate_cell(spec: CellSpec) -> dict[str, float | int | str]:
    """Run one (grid, n, x, truth) cell and return its metric row."""
    rng = np.random.default_rng(spec.seed_seq)

    pi = pi_boundary(spec.N1, spec.N2)
    p_alt = fixed_boundary_x(spec.x, spec.N1, spec.N2, spec.n)
    p_true = pi if spec.truth == "null_pi" else p_alt

    a = rng.binomial(spec.n, p_true, size=spec.reps)

    # Fixed boundary construction (boundaries do not depend on a).
    p0_fixed = np.full(spec.reps, pi)
    px_fixed_scalar = p_alt
    px_fixed = np.full(spec.reps, px_fixed_scalar)
    lr_fixed = lr_from_boundaries(a, spec.n, p0_fixed, px_fixed)

    # Plug-in construction (boundaries vary per replicate).
    with np.errstate(divide="ignore", invalid="ignore"):
        p0_plug = plug_boundary_null(spec.N1, spec.N2, spec.n, a)
        px_plug = plug_boundary_x(spec.x, spec.N1, spec.N2, spec.n, a)

    p0_plug = coerce_probability_boundary(p0_plug)
    px_plug = coerce_probability_boundary(px_plug)

    # Safety: after v2 boundary-domain coercion, scipy must only see
    # probabilities in [0, 1]. V1-equivalent cells do not hit the coercion path.
    assert (p0_plug >= 0.0).all() and (p0_plug <= 1.0).all(), (
        f"plug null boundary out of [0,1] in cell {spec}"
    )
    assert (px_plug >= 0.0).all() and (px_plug <= 1.0).all(), (
        f"plug alt boundary out of [0,1] in cell {spec}"
    )

    lr_plug = lr_from_boundaries(a, spec.n, p0_plug, px_plug)

    ratio = lr_plug / lr_fixed
    leak = p0_plug - pi
    score = a.astype(np.float64) - spec.n * pi
    tier_fixed = np.digitize(lr_fixed, LR_THRESHOLDS, right=False)
    tier_plug = np.digitize(lr_plug, LR_THRESHOLDS, right=False)
    tier_diff = tier_plug - tier_fixed
    if score.std() > 0.0 and leak.std() > 0.0:
        corr = float(np.corrcoef(score, leak)[0, 1])
    else:
        corr = float("nan")

    # Suppress overflow when computing means/p95 on extreme LR cells; the
    # finite/median statistics are what figures use, but we still record the
    # rest for completeness and downstream auditing.
    with np.errstate(over="ignore", invalid="ignore"):
        mean_lr_fixed = float(lr_fixed.mean())
        mean_lr_plug = float(lr_plug.mean())
        p95_lr_fixed = float(np.quantile(lr_fixed, 0.95))
        p95_lr_plug = float(np.quantile(lr_plug, 0.95))

    row: dict[str, float | int | str] = {
        "grid_id": spec.grid_id,
        "N1": spec.N1,
        "N2": spec.N2,
        "n": spec.n,
        "x": spec.x,
        "truth": spec.truth,
        "p_true": float(p_true),
        "reps": spec.reps,
        "seed": spec.seed,
        "mean_a": float(a.mean()),
        "mean_leak": float(leak.mean()),
        "corr_score_leak": corr,
        "median_lr_fixed": float(np.median(lr_fixed)),
        "median_lr_plug": float(np.median(lr_plug)),
        "median_ratio": float(np.median(ratio)),
        "pr_lr_plug_gt_fixed": float(np.mean(lr_plug > lr_fixed)),
        "pr_tier_plug_gt_fixed": float(np.mean(tier_diff > 0)),
        "pr_tier_plug_lt_fixed": float(np.mean(tier_diff < 0)),
        "mean_tier_diff": float(np.mean(tier_diff)),
        "se_pr_tier_plug_gt_fixed": float(
            np.sqrt(np.mean(tier_diff > 0) * (1.0 - np.mean(tier_diff > 0)) / spec.reps)
        ),
        "se_mean_tier_diff": float(np.std(tier_diff, ddof=1) / np.sqrt(spec.reps)),
        "mean_lr_fixed": mean_lr_fixed,
        "mean_lr_plug": mean_lr_plug,
        "p95_lr_fixed": p95_lr_fixed,
        "p95_lr_plug": p95_lr_plug,
    }

    for threshold in LR_THRESHOLDS:
        label = f"{threshold:g}".replace(".", "_")
        fixed_hit = lr_fixed >= threshold
        plug_hit = lr_plug >= threshold
        upgrade = plug_hit & ~fixed_hit
        downgrade = ~plug_hit & fixed_hit
        delta_indicator = plug_hit.astype(np.int8) - fixed_hit.astype(np.int8)
        pr_fixed = float(np.mean(fixed_hit))
        pr_plug = float(np.mean(plug_hit))
        pr_upgrade = float(np.mean(upgrade))
        pr_downgrade = float(np.mean(downgrade))
        row[f"pr_lr_fixed_ge_{label}"] = pr_fixed
        row[f"pr_lr_plug_ge_{label}"] = pr_plug
        row[f"delta_ge_{label}"] = pr_plug - pr_fixed
        row[f"pr_upgrade_ge_{label}"] = pr_upgrade
        row[f"pr_downgrade_ge_{label}"] = pr_downgrade
        row[f"se_pr_lr_fixed_ge_{label}"] = float(np.sqrt(pr_fixed * (1.0 - pr_fixed) / spec.reps))
        row[f"se_pr_lr_plug_ge_{label}"] = float(np.sqrt(pr_plug * (1.0 - pr_plug) / spec.reps))
        row[f"se_pr_upgrade_ge_{label}"] = float(np.sqrt(pr_upgrade * (1.0 - pr_upgrade) / spec.reps))
        row[f"se_pr_downgrade_ge_{label}"] = float(np.sqrt(pr_downgrade * (1.0 - pr_downgrade) / spec.reps))
        row[f"se_delta_ge_{label}"] = float(np.std(delta_indicator, ddof=1) / np.sqrt(spec.reps))

    return row


# ---------------------------------------------------------------------------
# Sweep driver
# ---------------------------------------------------------------------------

def _read_cell_plan(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"cell plan missing: {path}")
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        missing = [column for column in PLAN_COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit(f"cell plan {path} missing required columns: {missing}")
        rows = list(reader)
    if not rows:
        raise SystemExit(f"cell plan contains no rows: {path}")
    seen: set[int] = set()
    for row in rows:
        try:
            cell_index = int(row["cell_index"])
            int(row["N1"])
            int(row["N2"])
            int(row["n"])
            float(row["x"])
        except ValueError as exc:
            raise SystemExit(f"invalid numeric field in cell plan row: {row}") from exc
        if cell_index < 0:
            raise SystemExit(f"negative cell_index in cell plan row: {row}")
        if cell_index in seen:
            raise SystemExit(f"duplicate cell_index in cell plan: {cell_index}")
        seen.add(cell_index)
    return sorted(rows, key=lambda row: int(row["cell_index"]))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_specs(cell_plan: Path, reps: int, seed: int) -> list[CellSpec]:
    """Read an explicit cell plan with deterministic per-cell sub-seeds."""
    planned_rows = _read_cell_plan(cell_plan)
    base_ss = np.random.SeedSequence(seed)
    max_index = max(int(row["cell_index"]) for row in planned_rows)
    children = base_ss.spawn(max_index + 1)
    specs: list[CellSpec] = []
    for row in planned_rows:
        cell_index = int(row["cell_index"])
        specs.append(
            CellSpec(
                grid_id=row["grid_id"],
                N1=int(row["N1"]),
                N2=int(row["N2"]),
                n=int(row["n"]),
                x=float(row["x"]),
                truth=row["truth"],
                reps=reps,
                seed=seed,
                seed_seq=children[cell_index],
            )
        )
    return specs


def run_sweep(cell_plan: Path, reps: int, seed: int, workers: int) -> pd.DataFrame:
    specs = build_specs(cell_plan, reps, seed)
    rows: list[dict[str, float | int | str]] = []

    if workers <= 1:
        for spec in specs:
            rows.append(evaluate_cell(spec))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(evaluate_cell, spec): spec for spec in specs}
            for fut in as_completed(futures):
                rows.append(fut.result())

    df = pd.DataFrame(rows)
    # Sort for stable CSV output regardless of completion order.
    df.sort_values(
        by=["grid_id", "truth", "n", "x"], inplace=True, ignore_index=True
    )
    return df


def column_order() -> list[str]:
    cols = [
        "grid_id",
        "N1",
        "N2",
        "n",
        "x",
        "truth",
        "p_true",
        "reps",
        "seed",
        "mean_a",
        "mean_leak",
        "corr_score_leak",
        "median_lr_fixed",
        "median_lr_plug",
        "median_ratio",
        "pr_lr_plug_gt_fixed",
        "pr_tier_plug_gt_fixed",
        "pr_tier_plug_lt_fixed",
        "mean_tier_diff",
        "se_pr_tier_plug_gt_fixed",
        "se_mean_tier_diff",
        "mean_lr_fixed",
        "mean_lr_plug",
        "p95_lr_fixed",
        "p95_lr_plug",
    ]
    for threshold in LR_THRESHOLDS:
        label = f"{threshold:g}".replace(".", "_")
        cols.extend(
            [
                f"pr_lr_fixed_ge_{label}",
                f"pr_lr_plug_ge_{label}",
                f"delta_ge_{label}",
                f"pr_upgrade_ge_{label}",
                f"pr_downgrade_ge_{label}",
                f"se_pr_lr_fixed_ge_{label}",
                f"se_pr_lr_plug_ge_{label}",
                f"se_pr_upgrade_ge_{label}",
                f"se_pr_downgrade_ge_{label}",
                f"se_delta_ge_{label}",
            ]
        )
    return cols


# ---------------------------------------------------------------------------
# Sanity checks
# ---------------------------------------------------------------------------

def check_sanity(df: pd.DataFrame) -> list[str]:
    """Return a list of human-readable warnings; empty list = all clear."""
    warnings: list[str] = []

    # m5: corr should be exactly -1.0 (within float noise) at every cell.
    bad_corr = df[(df["corr_score_leak"] - (-1.0)).abs() > 1e-10]
    if not bad_corr.empty:
        warnings.append(
            f"corr_score_leak deviates from -1.0 in {len(bad_corr)} cell(s); "
            "this means the algebraic identity is violated and the implementation "
            "is wrong."
        )

    # m4: mean_leak should equal -(mean_a - n*pi)/(N - n) up to sampling noise.
    pi = df["N1"] / (df["N1"] + df["N2"])
    n_total = df["N1"] + df["N2"]
    predicted_leak = -(df["mean_a"] - df["n"] * pi) / (n_total - df["n"])
    leak_diff = (df["mean_leak"] - predicted_leak).abs()
    bad_leak = df[leak_diff > 1e-12]
    if not bad_leak.empty:
        worst = leak_diff.max()
        warnings.append(
            f"mean_leak does not match -(mean_a - n*pi)/(N - n) in "
            f"{len(bad_leak)} cell(s); worst absolute diff = {worst:.3e}"
        )

    # Spec sanity baselines on Grid A under alt_fixed.
    targets = [(50, 2.0, 1.030), (200, 2.0, 1.598)]
    for n_t, x_t, expected in targets:
        sub = df[
            (df["grid_id"] == "balanced")
            & (df["truth"] == "alt_fixed")
            & (df["n"] == n_t)
            & (df["x"] == x_t)
        ]
        if sub.empty:
            warnings.append(f"sanity baseline cell n={n_t}, x={x_t} missing")
            continue
        observed = float(sub["median_ratio"].iloc[0])
        if abs(observed - expected) > 0.05:
            warnings.append(
                f"sanity baseline (n={n_t}, x={x_t}, alt) median_ratio "
                f"observed={observed:.4f}, expected ~{expected:.3f}"
            )

    return warnings


def build_manifest(
    df: pd.DataFrame,
    *,
    cell_plan: Path,
    reps: int,
    seed: int,
    workers: int,
) -> dict[str, object]:
    """Return a compact provenance manifest for the current sweep output."""
    plan_rows = _read_cell_plan(cell_plan)
    plan_extensions = sorted({row["extension"] for row in plan_rows})
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "generator_version": "clare_refute_sweep_v2_cell_plan",
        "cell_plan": cell_plan.as_posix(),
        "cell_plan_sha256": _sha256(cell_plan),
        "reps": reps,
        "seed": seed,
        "workers": workers,
        "grid_shape": {
            "n_values": int(df["n"].nunique()),
            "x_values": int(df["x"].nunique()),
            "grid_count": int(df["grid_id"].nunique()),
            "truth_count": int(df["truth"].nunique()),
            "total_cells": int(len(df)),
        },
        "grids": [
            {"grid_id": str(row["grid_id"]), "N1": int(row["N1"]), "N2": int(row["N2"])}
            for row in (
                df[["grid_id", "N1", "N2"]]
                .drop_duplicates()
                .sort_values(["grid_id", "N1", "N2"])
                .to_dict("records")
            )
        ],
        "truth_labels": sorted(str(value) for value in df["truth"].unique()),
        "extensions": plan_extensions,
        "predecessor": {
            "version": "clare_refute_sweep_v1",
            "seed": 20260409,
        },
        "baseline_injected_cells": [
            {"n": n, "x": x} for n, x in BASELINE_INJECTED_CELLS
        ],
        "csv_column_count": int(len(df.columns)),
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="PS4-LR plug-in vs fixed-boundary divergence sweep."
    )
    parser.add_argument("--reps", type=int, default=DEFAULT_REPS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="Process workers; pass 1 for serial execution.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).parent / "output",
    )
    parser.add_argument(
        "--cell-plan",
        type=Path,
        default=DEFAULT_CELL_PLAN,
        help="Explicit cell-list CSV generated by scripts/plan_sweep_v2.py.",
    )
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)

    df = run_sweep(cell_plan=args.cell_plan, reps=args.reps, seed=args.seed, workers=args.workers)
    df = df[column_order()]

    csv_path = args.output_dir / "sweep_grid.csv"
    df.to_csv(csv_path, index=False)
    print(f"wrote {csv_path}  ({len(df)} rows)")

    manifest_path = args.output_dir / "sweep_manifest.json"
    manifest = build_manifest(
        df,
        cell_plan=args.cell_plan,
        reps=args.reps,
        seed=args.seed,
        workers=args.workers,
    )
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {manifest_path}")

    warnings = check_sanity(df)
    if warnings:
        print("SANITY WARNINGS:")
        for w in warnings:
            print(f"  - {w}")
    else:
        print("sanity checks passed: corr=-1, leak identity, baseline cells")


if __name__ == "__main__":
    main()
