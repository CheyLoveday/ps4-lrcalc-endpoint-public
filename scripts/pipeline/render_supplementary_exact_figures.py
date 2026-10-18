#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
from matplotlib.colors import TwoSlopeNorm
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from scripts.heavy.failure_atlas_exact import (
    binomial_pmf,
    fixed_boundary_x,
    log_lr_from_boundaries,
    pi_boundary,
    plug_boundary_null,
    plug_boundary_x,
)
from scripts.pipeline.evidence_thresholds import (
    LR_AXIS_CUTPOINTS,
    THRESHOLD_CONVENTION_ID,
    TIER_CONTRACT_ID,
    tier_from_log_lr,
)
from scripts.pipeline_common import sha256_file, write_json

EXACT_ATLAS = Path("runs/stage9-exact-threshold-atlas/exact/full_exact.csv")
OUTPUT_ROOT = Path("manuscript/figures/supplement_exact_v1")
GRID_ORDER = (
    "balanced_10k",
    "imbalance_1_4_10k",
    "imbalance_1_9_10k",
    "imbalance_1_19_20k",
    "imbalance_1_49_50k",
)
GRID_LABELS = {
    "balanced_10k": "1:1, N=10,000",
    "imbalance_1_4_10k": "1:4, N=10,000",
    "imbalance_1_9_10k": "1:9, N=10,000",
    "imbalance_1_19_20k": "1:19, N=20,000",
    "imbalance_1_49_50k": "1:49, N=50,000",
}
TRUTH_LABELS = {
    "alt_fixed": "Fixed target-cutoff generation",
    "null_pi": "Neutral-cutoff generation",
}
FIXED_COLOR = "#2A7F62"
IMPLEMENTED_COLOR = "#B33A3A"
ORANGE = "#D9822B"
GREY = "#777777"
PNG_DPI = 600
FIGURE_WIDTH_INCHES = 7.0
MIN_FONT_SIZE_PT = 10.0


def save_png_and_pdf(fig: plt.Figure, output: Path) -> Path:
    from scripts.pipeline.figure_text_record import record_figure_text
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(
        output,
        dpi=PNG_DPI,
        bbox_inches="tight",
        facecolor="white",
    )
    pdf_output = output.with_suffix(".pdf")
    record_figure_text(fig, output)
    fig.savefig(pdf_output, bbox_inches="tight", facecolor="white", metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
    return pdf_output


def axis_index(values: pd.Series) -> tuple[list[float], dict[float, int]]:
    ordered = sorted(float(value) for value in values.unique())
    return ordered, {value: index for index, value in enumerate(ordered)}


def clipped_log10_ratio(ratio: float, bound: float) -> float:
    """Apply the declared colour limits before logging an exponentiated ratio.

    An underflowed zero and an overflowed infinity are outside the displayed
    range. Clipping in ratio space gives the same colour as clipping their
    resolved log-ratios, without changing any saved scientific value.
    """
    if math.isnan(ratio) or ratio < 0 or not math.isfinite(bound) or bound <= 0:
        raise ValueError("invalid ratio or colour bound")
    return math.log10(min(max(ratio, 10.0 ** -bound), 10.0 ** bound))


def render_geometry(exact: pd.DataFrame, output: Path) -> None:
    n_values, n_index = axis_index(exact["n"])
    x_values, x_index = axis_index(exact["x"])
    bound = 2.0
    norm = TwoSlopeNorm(vmin=-bound, vcenter=0.0, vmax=bound)

    fig, axes = plt.subplots(
        5,
        2,
        figsize=(FIGURE_WIDTH_INCHES, 8.4),
        dpi=220,
        sharex=True,
        sharey=True,
        constrained_layout=True,
    )
    image = None
    for row_index, grid_id in enumerate(GRID_ORDER):
        for column_index, truth in enumerate(("alt_fixed", "null_pi")):
            ax = axes[row_index, column_index]
            subset = exact.loc[exact["truth"].eq(truth) & exact["grid_id"].eq(grid_id)]
            matrix = np.full((len(n_values), len(x_values)), np.nan)
            for row in subset.itertuples(index=False):
                matrix[n_index[float(row.n)], x_index[float(row.x)]] = clipped_log10_ratio(
                    float(row.median_ratio), bound,
                )
            image = ax.imshow(
                matrix,
                origin="lower",
                aspect="auto",
                cmap="BrBG",
                norm=norm,
                interpolation="nearest",
            )
            title = GRID_LABELS[grid_id]
            if row_index == 0:
                title = f"{TRUTH_LABELS[truth]}\n{title}"
            ax.set_title(title, fontsize=MIN_FONT_SIZE_PT)
            if column_index == 0:
                ax.set_ylabel("Carrier total n", fontsize=MIN_FONT_SIZE_PT)
            ax.set_xticks(
                [0, 4, 8, 13],
                [f"{x_values[index]:g}" for index in (0, 4, 8, 13)],
                fontsize=MIN_FONT_SIZE_PT,
            )
            ax.set_yticks(
                [0, 4, 9, 14],
                [f"{n_values[index]:g}" for index in (0, 4, 9, 14)],
                fontsize=MIN_FONT_SIZE_PT,
            )
            ax.tick_params(length=2)
    for ax in axes[-1, :]:
        ax.set_xlabel("Target odds ratio x", fontsize=MIN_FONT_SIZE_PT)
    if image is not None:
        colorbar = fig.colorbar(image, ax=axes, shrink=0.80, pad=0.025, fraction=0.035)
        colorbar.ax.tick_params(labelsize=MIN_FONT_SIZE_PT)
        colorbar.set_label(
            "Median LR displacement: log10(implemented / fixed), clipped at +/-2",
            fontsize=MIN_FONT_SIZE_PT,
        )
    save_png_and_pdf(fig, output)


def score_support(row: pd.Series) -> dict[str, np.ndarray | float]:
    n1 = int(row["N1"])
    n2 = int(row["N2"])
    n = int(row["n"])
    x = float(row["x"])
    truth = str(row["truth"])
    a = np.arange(n + 1, dtype=float)
    pi = pi_boundary(n1, n2)
    p_target = fixed_boundary_x(x, n1, n2, n)
    p_true = p_target if truth == "alt_fixed" else pi
    weights = binomial_pmf(n, p_true)
    fixed_log = log_lr_from_boundaries(
        a,
        n,
        np.full_like(a, pi),
        np.full_like(a, p_target),
    )
    implemented_log = log_lr_from_boundaries(
        a,
        n,
        plug_boundary_null(n1, n2, n, a),
        plug_boundary_x(x, n1, n2, n, a),
    )
    return {
        "a": a,
        "weights": weights,
        "fixed_log": fixed_log,
        "implemented_log": implemented_log,
    }


def select_exemplar_cells(exact: pd.DataFrame) -> list[tuple[str, pd.Series]]:
    target = exact.loc[exact["truth"].eq("alt_fixed")].sort_values("pr_tier_discordant", ascending=False).iloc[0]
    neutral = exact.loc[exact["truth"].eq("null_pi")].sort_values("pr_tier_discordant", ascending=False).iloc[0]
    downgrade = exact.sort_values("pr_tier_plug_lt_fixed", ascending=False).iloc[0]
    return [
        ("A  Highest target-generated change", target),
        ("B  Highest neutral-generated change", neutral),
        ("C  Highest downgrade probability", downgrade),
    ]


def central_support_mask(weights: np.ndarray, minimum_mass: float = 0.9999) -> np.ndarray:
    order = np.argsort(weights)[::-1]
    cumulative = np.cumsum(weights[order])
    chosen = order[cumulative <= minimum_mass]
    if chosen.size < order.size:
        chosen = np.append(chosen, order[chosen.size])
    lower = max(0, int(chosen.min()) - 2)
    upper = min(len(weights) - 1, int(chosen.max()) + 2)
    mask = np.zeros(len(weights), dtype=bool)
    mask[lower : upper + 1] = True
    return mask


def render_support_exemplars(exact: pd.DataFrame, output: Path) -> None:
    fig, axes = plt.subplots(
        3,
        1,
        figsize=(FIGURE_WIDTH_INCHES, 8.2),
        dpi=220,
        constrained_layout=True,
    )
    for ax, (label, row) in zip(axes, select_exemplar_cells(exact), strict=True):
        support = score_support(row)
        a = np.asarray(support["a"])
        weights = np.asarray(support["weights"])
        fixed_log = np.asarray(support["fixed_log"])
        implemented_log = np.asarray(support["implemented_log"])
        mask = central_support_mask(weights)
        tier_fixed = tier_from_log_lr(fixed_log)
        tier_implemented = tier_from_log_lr(implemented_log)
        changed = tier_fixed != tier_implemented
        ax.plot(a[mask], fixed_log[mask] / math.log(10.0), color=FIXED_COLOR, linewidth=1.8)
        ax.plot(
            a[mask],
            implemented_log[mask] / math.log(10.0),
            color=IMPLEMENTED_COLOR,
            linewidth=1.8,
            linestyle="--",
        )
        sizes = 10 + 90 * weights[mask] / max(float(weights[mask].max()), 1e-15)
        ax.scatter(
            a[mask],
            fixed_log[mask] / math.log(10.0),
            s=sizes,
            facecolor="white",
            edgecolor=FIXED_COLOR,
            linewidth=0.8,
            zorder=3,
        )
        ax.scatter(
            a[mask],
            implemented_log[mask] / math.log(10.0),
            s=sizes,
            marker="s",
            facecolor="white",
            edgecolor=IMPLEMENTED_COLOR,
            linewidth=0.8,
            zorder=3,
        )
        if changed[mask].any():
            ax.scatter(
                a[mask][changed[mask]],
                implemented_log[mask][changed[mask]] / math.log(10.0),
                s=sizes[changed[mask]] + 35,
                marker="s",
                facecolor="none",
                edgecolor=ORANGE,
                linewidth=1.5,
                zorder=4,
            )
        for threshold in LR_AXIS_CUTPOINTS:
            if threshold == 1.0:
                continue
            ax.axhline(
                math.log10(threshold),
                color="#B8B8B8",
                linewidth=0.7,
                linestyle=":",
                zorder=0,
            )
        scenario = (
            f"{GRID_LABELS[str(row['grid_id'])]}; "
            f"n={int(row['n']):,}; x={float(row['x']):g}; "
            f"P(change)={float(row['pr_tier_discordant']):.3f}"
        )
        ax.set_title(f"{label}\n{scenario}", loc="left", fontsize=MIN_FONT_SIZE_PT, pad=7)
        ax.set_ylabel("log10 likelihood ratio", fontsize=MIN_FONT_SIZE_PT)
        ax.tick_params(labelsize=MIN_FONT_SIZE_PT)
        ax.grid(axis="x", color="#E5E5E5", linewidth=0.6)
    axes[-1].set_xlabel("Possible case-carrier count a", fontsize=MIN_FONT_SIZE_PT)
    axes[0].plot([], [], color=FIXED_COLOR, label="Fixed cutoff")
    axes[0].plot(
        [],
        [],
        color=IMPLEMENTED_COLOR,
        linestyle="--",
        label="Implemented cutoff",
    )
    axes[0].scatter(
        [],
        [],
        marker="s",
        facecolor="none",
        edgecolor=ORANGE,
        label="Tier-changing allocation",
    )
    axes[0].legend(frameon=False, fontsize=MIN_FONT_SIZE_PT, loc="upper left")
    save_png_and_pdf(fig, output)


def render_truth_contrast(exact: pd.DataFrame, output: Path) -> None:
    keys = ["grid_id", "N1", "N2", "n", "x"]
    paired = exact.pivot(index=keys, columns="truth", values="pr_tier_discordant").reset_index()
    paired["contrast"] = paired["alt_fixed"] - paired["null_pi"]
    bound = max(0.02, float(np.nanquantile(np.abs(paired["contrast"]), 0.99)))
    norm = TwoSlopeNorm(vmin=-bound, vcenter=0.0, vmax=bound)

    fig, axes = plt.subplots(
        3,
        2,
        figsize=(FIGURE_WIDTH_INCHES, 7.0),
        dpi=220,
        sharex=True,
        sharey=True,
        constrained_layout=True,
    )
    scatter = None
    plot_axes = axes.flat[:len(GRID_ORDER)]
    axes[-1, -1].set_visible(False)
    for index, (ax, grid_id) in enumerate(zip(plot_axes, GRID_ORDER, strict=True)):
        subset = paired.loc[paired["grid_id"].eq(grid_id)]
        scatter = ax.scatter(
            subset["x"],
            subset["n"],
            c=subset["contrast"],
            cmap="PuOr_r",
            norm=norm,
            s=22,
            marker="s",
            linewidth=0,
        )
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(GRID_LABELS[grid_id], fontsize=MIN_FONT_SIZE_PT)
        ax.set_xlabel("Target odds ratio x", fontsize=MIN_FONT_SIZE_PT)
        ax.tick_params(labelsize=MIN_FONT_SIZE_PT, labelbottom=True)
        if index % 2 == 0:
            ax.set_ylabel("Carrier total n", fontsize=MIN_FONT_SIZE_PT)
        ax.grid(color="#E6E6E6", linewidth=0.5)
    if scatter is not None:
        colorbar = fig.colorbar(scatter, ax=plot_axes.tolist(), shrink=0.85, pad=0.025, fraction=0.035)
        colorbar.ax.tick_params(labelsize=MIN_FONT_SIZE_PT)
        colorbar.set_label(
            "P(tier change | fixed target) - P(tier change | neutral)",
            fontsize=MIN_FONT_SIZE_PT,
        )
    save_png_and_pdf(fig, output)


def build(args: argparse.Namespace) -> None:
    exact_path = Path(args.exact_atlas)
    output_root = Path(args.output_root)
    exact = pd.read_csv(exact_path)
    exact = exact.loc[exact["status"].eq("ok")].copy()
    outputs: dict[str, tuple[Any, dict[str, Any]]] = {
        "supplementary_figure_s2_exact_lr_geometry.png": (
            render_geometry,
            {
                "figure": "Supplementary Figure S2",
                "claim": "Median implemented-to-fixed LR displacement varies across the declared exact-atlas geometry.",
                "plot_type": "heatmap",
                "display_transform": "log10 ratio clipped to +/-2 for color mapping",
            },
        ),
        "supplementary_figure_s3_exact_support_exemplars.png": (
            render_support_exemplars,
            {
                "figure": "Supplementary Figure S3",
                "claim": "Exact binomial support shows which case-carrier allocations cross signed Tavtigian cutpoints.",
                "plot_type": "support_trajectory",
                "display_transform": "central 99.99% probability support plus two allocations on each side",
            },
        ),
        "supplementary_figure_s4_exact_truth_contrast.png": (
            render_truth_contrast,
            {
                "figure": "Supplementary Figure S4",
                "claim": "Paired exact cells separate fixed-target-generated and neutral-generated tier-change probabilities.",
                "plot_type": "signed_probability_contrast",
                "display_transform": "color normalization at the 99th percentile of absolute contrast",
            },
        ),
    }
    records = []
    for filename, (renderer, metadata) in outputs.items():
        path = output_root / filename
        renderer(exact, path)
        pdf_path = path.with_suffix(".pdf")
        records.append(
            {
                **metadata,
                "source": exact_path.as_posix(),
                "png_dpi": PNG_DPI,
                "canvas_width_inches": FIGURE_WIDTH_INCHES,
                "minimum_font_size_pt": MIN_FONT_SIZE_PT,
                "outputs": {
                    "png": {
                        "path": path.as_posix(),
                        "sha256": sha256_file(path),
                        "bytes": path.stat().st_size,
                    },
                    "pdf": {
                        "path": pdf_path.as_posix(),
                        "sha256": sha256_file(pdf_path),
                        "bytes": pdf_path.stat().st_size,
                    },
                },
            }
        )
    write_json(
        output_root / "supplementary_exact_figures.render.json",
        {
            "schema_id": "supplementary_exact_figures_v1",
            "source": exact_path.as_posix(),
            "source_sha256": sha256_file(exact_path),
            "threshold_convention_id": THRESHOLD_CONVENTION_ID,
            "tier_contract_id": TIER_CONTRACT_ID,
            "outputs": records,
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--exact-atlas", default=EXACT_ATLAS.as_posix())
    parser.add_argument("--output-root", default=OUTPUT_ROOT.as_posix())
    build(parser.parse_args())


if __name__ == "__main__":
    main()
