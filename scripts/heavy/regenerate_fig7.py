#!/usr/bin/env python3
"""Regenerate figure07_net_distortion.png as a one-off helper.

Reads the frozen sweep CSV and replots Figure 7 (net decision distortion)
matching the original build_notebook.py styling. The active pipeline already
renders this figure as part of `make reproduce` (via
`scripts.pipeline.render_figure`); this script is for ad-hoc replotting
only.

Run:
    python -m scripts.heavy.regenerate_fig7
    python -m scripts.heavy.regenerate_fig7 --sweep-csv <path> --out <path>
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm
from matplotlib.patches import Rectangle

DEFAULT_SWEEP_CSV = Path("artifacts/source/sweeps/clare_refute_sweep_v1/sweep_grid.csv")
DEFAULT_FIG_OUT = Path("runs/contract-check/figures/figure07_net_distortion.png")

GRID_LABELS = {
    "balanced": "Grid A \u2014 balanced (N1=5000, N2=5000)",
    "imbalanced": "Grid B \u2014 imbalanced (N1=1000, N2=9000)",
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--sweep-csv", type=Path, default=DEFAULT_SWEEP_CSV,
                        help=f"Sweep grid CSV (default: {DEFAULT_SWEEP_CSV})")
    parser.add_argument("--out", type=Path, default=DEFAULT_FIG_OUT,
                        help=f"Output PNG path (default: {DEFAULT_FIG_OUT})")
    args = parser.parse_args()
    sweep_csv = args.sweep_csv
    fig_out = args.out
    df = pd.read_csv(sweep_csv)
    N_VALUES = sorted(df["n"].unique().tolist())
    X_VALUES = sorted(df["x"].unique().tolist())

    def log_edges(values):
        vals = np.asarray(sorted(values), dtype=float)
        mids = np.sqrt(vals[:-1] * vals[1:])
        first = vals[0] ** 2 / mids[0]
        last = vals[-1] ** 2 / mids[-1]
        return np.concatenate(([first], mids, [last]))

    N_EDGES = log_edges(N_VALUES)
    X_EDGES = log_edges(X_VALUES)

    def grid_matrix(sub: pd.DataFrame, value_col: str) -> np.ndarray:
        return (
            sub.pivot(index="x", columns="n", values=value_col)
            .reindex(index=X_VALUES, columns=N_VALUES)
            .to_numpy()
        )

    def contour_grid(ax, sub, value_col, levels, **kwargs):
        xx, yy = np.meshgrid(N_VALUES, X_VALUES)
        return ax.contour(xx, yy, grid_matrix(sub, value_col), levels=levels, **kwargs)

    def style_grid_axes(ax, *, n_max=None, x_max=None):
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("carrier pool size n")
        ax.set_ylabel("target odds ratio x")
        ax.set_xlim(min(N_VALUES) * 0.95, max(N_VALUES) if n_max is None else n_max)
        ax.set_ylim(min(X_VALUES) * 0.99, max(X_VALUES) if x_max is None else x_max)
        ax.grid(True, which="both", linewidth=0.25, alpha=0.3)

    def heatmap_grid(ax, sub, *, value_col, title, cmap, norm, n_max=None, x_max=None):
        data = grid_matrix(sub, value_col)
        mesh = ax.pcolormesh(
            N_EDGES, X_EDGES, data,
            shading="auto", cmap=cmap, norm=norm, rasterized=True,
        )
        style_grid_axes(ax, n_max=n_max, x_max=x_max)
        ax.set_title(title)
        return mesh

    def weighted_quantile(values, weights, q):
        values = np.asarray(values, dtype=float)
        weights = np.asarray(weights, dtype=float)
        if np.all(weights == 0.0):
            return float(np.max(values))
        order = np.argsort(values)
        values = values[order]
        weights = weights[order]
        csum = np.cumsum(weights)
        csum /= csum[-1]
        return float(np.interp(q, csum, values))

    def focus_from_weight(truth, value_col, *, q=0.99, x_cap=None):
        sub = df[df.truth == truth]
        weights = np.abs(sub[value_col].to_numpy(dtype=float))
        n_max = 1.12 * weighted_quantile(sub["n"].to_numpy(dtype=float), weights, q)
        x_max = 1.12 * weighted_quantile(sub["x"].to_numpy(dtype=float), weights, q)
        if x_cap is not None:
            x_max = min(x_max, x_cap)
        return max(30.0, n_max), max(1.2, x_max)

    # Build decision table
    alt = (
        df[df.truth == "alt_fixed"][["grid_id", "n", "x", "median_ratio", "pr_tier_plug_gt_fixed"]]
        .rename(columns={"median_ratio": "median_ratio_alt", "pr_tier_plug_gt_fixed": "u_alt"})
        .reset_index(drop=True)
    )
    null = (
        df[df.truth == "null_pi"][["grid_id", "n", "x", "pr_tier_plug_gt_fixed"]]
        .rename(columns={"pr_tier_plug_gt_fixed": "u_null"})
        .reset_index(drop=True)
    )
    decision = alt.merge(null, on=["grid_id", "n", "x"])
    decision["net_lambda1"] = decision["u_alt"] - decision["u_null"]

    # Colour scale
    net_abs = np.abs(decision["net_lambda1"].to_numpy())
    vmax = max(0.05, float(np.quantile(net_abs, 0.995)))
    norm = TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax)

    fig, axes = plt.subplots(1, 2, figsize=(16, 6.6), constrained_layout=True)
    meshes = []
    n_max, x_max = focus_from_weight("alt_fixed", "pr_tier_plug_gt_fixed", q=0.995, x_cap=12.0)

    for ax, grid_id in zip(axes, ("balanced", "imbalanced")):
        sub = decision[decision.grid_id == grid_id].copy()
        mesh = heatmap_grid(
            ax, sub,
            value_col="net_lambda1",
            title=GRID_LABELS[grid_id],
            cmap="RdBu_r",
            norm=norm,
            n_max=n_max,
            x_max=x_max,
        )
        meshes.append(mesh)

        # Break-even contour: D_1 = 0 boundary, no inline label
        # (the structured legend explains its meaning)
        if sub["net_lambda1"].min() <= 0.0 <= sub["net_lambda1"].max():
            contour_grid(ax, sub, "net_lambda1", levels=[0.0],
                         colors="black", linewidths=1.0)

        # Dyad anchor boxes (imbalanced panel only)
        if grid_id == "imbalanced":
            dyad_boxes = [
                {
                    "xmin": 5.0, "xmax": 50.0,
                    "ymin": 1.15, "ymax": 4.2,
                    "color": "#2CA02C",
                    "text_x": 6.0, "text_y": 3.7,
                    "text": (
                        "KCNQ1/LQTS anchor\n"
                        "N1\u22481847, N2\u224856885\n"
                        "meaningful mass at n\u22485\u201350,\n"
                        "including recurrent n\u224815\u201330"
                    ),
                },
                {
                    "xmin": 6.0, "xmax": 18.0,
                    "ymin": 1.6, "ymax": 6.5,
                    "color": "#9467BD",
                    "text_x": 7.0, "text_y": 5.8,
                    "text": (
                        "MYH7/HCM anchor\n"
                        "N1\u22486179, N2\u224860706\n"
                        "cluster at n\u22486\u201315 plus\n"
                        "higher-count examples"
                    ),
                },
            ]
            for spec in dyad_boxes:
                rect = Rectangle(
                    (spec["xmin"], spec["ymin"]),
                    spec["xmax"] - spec["xmin"],
                    spec["ymax"] - spec["ymin"],
                    fill=False, linestyle="--", linewidth=1.2, edgecolor=spec["color"],
                )
                ax.add_patch(rect)
                ax.text(
                    spec["text_x"], spec["text_y"], spec["text"],
                    fontsize=7, va="top", ha="left",
                    bbox=dict(boxstyle="round", facecolor="white", alpha=0.88,
                              edgecolor=spec["color"]),
                )

    cbar = fig.colorbar(meshes[-1], ax=axes, shrink=0.92, pad=0.02)
    cbar.set_label(r"$D_1 = U_{alt} - U_{null}$")

    fig.suptitle("Figure 7. What is the net decision distortion?", fontsize=14)
    fig_out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(fig_out, bbox_inches="tight", dpi=180)
    print(f"Saved: {fig_out} ({fig_out.stat().st_size:,} bytes)")
    plt.close(fig)


if __name__ == "__main__":
    main()
