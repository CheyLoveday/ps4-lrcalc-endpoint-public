#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path
from typing import Any

import matplotlib

# Inline contour labels use the active renderer before savefig. Pin the batch
# backend so desktop/backend defaults cannot change label placement or pixels.
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

from scripts.pipeline_common import load_json, sha256_file, write_json


GRID_LABELS = {
    "balanced": "Grid A — balanced (N1=5000, N2=5000)",
    "imbalanced": "Grid B — imbalanced (N1=1000, N2=9000)",
}
TRUTH_LABELS = {
    "alt_fixed": "Alternative",
    "null_pi": "Null",
}
THRESHOLD_SPECS = [
    (2.08, "2_08", "Supporting ≥ 2.08"),
    (4.3, "4_3", "Moderate ≥ 4.3"),
    (18.7, "18_7", "Strong ≥ 18.7"),
    (350.0, "350", "Very strong ≥ 350"),
]


def load_run_sweep(path: str) -> Any:
    spec = importlib.util.spec_from_file_location("run_sweep_runtime", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"failed to load run_sweep source from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def log_edges(values: list[float]) -> np.ndarray:
    vals = np.asarray(sorted(values), dtype=float)
    mids = np.sqrt(vals[:-1] * vals[1:])
    first = vals[0] ** 2 / mids[0]
    last = vals[-1] ** 2 / mids[-1]
    return np.concatenate(([first], mids, [last]))


def grid_matrix(sub: pd.DataFrame, value_col: str, x_values: list[float], n_values: list[int]) -> np.ndarray:
    return (
        sub.pivot(index="x", columns="n", values=value_col)
        .reindex(index=x_values, columns=n_values)
        .to_numpy()
    )


def contour_grid(ax: Any, sub: pd.DataFrame, value_col: str, levels: list[float], x_values: list[float], n_values: list[int], **kwargs: Any) -> Any:
    xx, yy = np.meshgrid(n_values, x_values)
    return ax.contour(xx, yy, grid_matrix(sub, value_col, x_values, n_values), levels=levels, **kwargs)


def style_grid_axes(ax: Any, n_values: list[int], x_values: list[float], *, n_max: float | None = None, x_max: float | None = None) -> None:
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("carrier pool size n")
    ax.set_ylabel("target odds ratio x")
    ax.set_xlim(min(n_values) * 0.95, max(n_values) if n_max is None else n_max)
    ax.set_ylim(min(x_values) * 0.99, max(x_values) if x_max is None else x_max)
    ax.grid(True, which="both", linewidth=0.25, alpha=0.3)


def heatmap_grid(
    ax: Any,
    sub: pd.DataFrame,
    *,
    value_col: str,
    title: str,
    x_values: list[float],
    n_values: list[int],
    n_edges: np.ndarray,
    x_edges: np.ndarray,
    cmap: str = "magma",
    norm: Any | None = None,
    vmin: float | None = None,
    vmax: float | None = None,
    n_max: float | None = None,
    x_max: float | None = None,
    mask_below: float | None = None,
) -> Any:
    data = grid_matrix(sub, value_col, x_values, n_values)
    cmap_obj: Any = cmap
    if mask_below is not None:
        data = np.ma.masked_less_equal(data, mask_below)
        cmap_obj = plt.get_cmap(cmap).copy()
        cmap_obj.set_bad((1.0, 1.0, 1.0, 1.0))
    mesh = ax.pcolormesh(
        n_edges,
        x_edges,
        data,
        shading="auto",
        cmap=cmap_obj,
        norm=norm,
        vmin=vmin if norm is None else None,
        vmax=vmax if norm is None else None,
        rasterized=True,
    )
    style_grid_axes(ax, n_values, x_values, n_max=n_max, x_max=x_max)
    ax.set_title(title)
    return mesh


def weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    if np.all(weights == 0.0):
        return float(np.max(values))
    order = np.argsort(values)
    values = values[order]
    weights = weights[order]
    csum = np.cumsum(weights)
    csum /= csum[-1]
    return float(np.interp(q, csum, values))


def focus_from_support(df: pd.DataFrame, truth: str, value_col: str, *, cutoff: float = 0.01, n_cap: float | None = None, x_cap: float | None = None) -> tuple[float, float]:
    sub = df[(df["truth"] == truth) & (df[value_col] >= cutoff)]
    if sub.empty:
        return float(df["n"].max()), float(df["x"].max())
    n_max = float(sub["n"].max()) * 1.08
    x_max = float(sub["x"].max()) * 1.08
    if n_cap is not None:
        n_max = min(n_max, n_cap)
    if x_cap is not None:
        x_max = min(x_max, x_cap)
    return max(30.0, n_max), max(1.2, x_max)


def focus_from_weight(df: pd.DataFrame, truth: str, value_col: str, *, q: float = 0.99, n_cap: float | None = None, x_cap: float | None = None) -> tuple[float, float]:
    sub = df[df["truth"] == truth]
    weights = np.abs(sub[value_col].to_numpy(dtype=float))
    n_max = 1.12 * weighted_quantile(sub["n"].to_numpy(dtype=float), weights, q)
    x_max = 1.12 * weighted_quantile(sub["x"].to_numpy(dtype=float), weights, q)
    if n_cap is not None:
        n_max = min(n_max, n_cap)
    if x_cap is not None:
        x_max = min(x_max, x_cap)
    return max(30.0, n_max), max(1.2, x_max)


def overlay_level_contours(ax: Any, sub: pd.DataFrame, value_col: str, levels: list[float], x_values: list[float], n_values: list[int], *, color: str, linestyle: str, linewidth: float) -> Any | None:
    vmin = float(sub[value_col].min())
    vmax = float(sub[value_col].max())
    usable = [level for level in levels if vmin <= level <= vmax]
    if not usable:
        return None
    return contour_grid(ax, sub, value_col, usable, x_values, n_values, colors=color, linestyles=linestyle, linewidths=linewidth)


def validate_observed_example(render: dict[str, Any]) -> None:
    """Reject worked examples whose declared totals contradict their observed cells."""
    count_fields = (
        "observed_case_carriers", "observed_control_carriers",
        "observed_case_non_carriers", "observed_control_non_carriers",
        "N1", "N2", "n",
    )
    counts = {key: float(render[key]) for key in count_fields}
    for key, value in counts.items():
        if not np.isfinite(value) or value < 0 or not value.is_integer():
            raise ValueError(f"worked example {key} must be a finite non-negative integer")
    a, b, c, d = (counts[key] for key in count_fields[:4])
    for key, expected, identity in (
        ("n", a + b, "a + b"),
        ("N1", a + c, "a + c"),
        ("N2", b + d, "b + d"),
    ):
        if counts[key] != expected:
            raise ValueError(f"worked example {key} must equal {identity}: {counts[key]:g} != {expected:g}")
    if counts["n"] <= 0 or counts["N1"] <= 0 or counts["N2"] <= 0 or c <= 0 or d <= 0:
        raise ValueError("worked example requires carriers, positive cohort sizes and positive non-carrier cells")


def render_clare_check(
    manifest: dict[str, Any], output_path: Path, *, show_heading: bool = True,
) -> list[str]:
    render = manifest["render"]
    validate_observed_example(render)
    a = float(render["observed_case_carriers"])
    b = float(render["observed_control_carriers"])
    c = float(render["observed_case_non_carriers"])
    d = float(render["observed_control_non_carriers"])
    n = float(render["n"])
    N1 = a + c
    N2 = b + d
    pi = N1 / (N1 + N2)

    full = pd.DataFrame(
        {
            "Cases": [n * pi, N1 - n * pi],
            "Controls": [n * (1 - pi), N2 - n * (1 - pi)],
        },
        index=["Carriers (expected)", "Non-carriers (expected)"],
    )
    mixed = pd.DataFrame(
        {
            "Cases": [n * pi, c],
            "Controls": [n * (1 - pi), d],
        },
        index=["Carriers (expected)", "Non-carriers (observed)"],
    )
    or_full = (full.iloc[0, 0] * full.iloc[1, 1]) / (full.iloc[0, 1] * full.iloc[1, 0])
    or_mixed = (mixed.iloc[0, 0] * mixed.iloc[1, 1]) / (mixed.iloc[0, 1] * mixed.iloc[1, 0])

    fig, axes = plt.subplots(2, 1, figsize=(7.0, 5.6))
    fig.subplots_adjust(left=0.025, right=0.975, top=0.90 if show_heading else 0.96, bottom=0.04, hspace=0.42)
    panels = [
        (
            axes[0],
            "Panel A — fully expected neutral-boundary table",
            full,
            or_full,
            "Valid neutral-boundary check.\nIf the endpoint is fixed at π, the expected-table OR is 1.",
        ),
        (
            axes[1],
            "Panel B — mixed expected/observed table",
            mixed,
            or_mixed,
            "Published mixed-table check: neutral-boundary-expected\ncarriers are mixed with observed non-carriers.",
        ),
    ]
    for ax, title, table_df, or_value, claim in panels:
        ax.axis("off")
        table = ax.table(
            cellText=[
                [label, *[f"{value:.4f}" if value < 1000 else f"{value:,.0f}" for value in row]]
                for label, row in zip(table_df.index, table_df.to_numpy(), strict=True)
            ],
            colLabels=["", *table_df.columns.tolist()],
            colWidths=[0.48, 0.26, 0.26],
            cellLoc="center",
            rowLoc="center",
            bbox=[0.015, 0.34, 0.97, 0.50],
        )
        table.auto_set_font_size(False)
        table.set_fontsize(11)
        ax.set_title(title, fontsize=11, pad=6)
        ax.text(0.5, 0.22, f"OR = {or_value:.4f}", transform=ax.transAxes, ha="center", fontsize=11, fontweight="bold")
        ax.text(0.5, 0.02, claim, transform=ax.transAxes, ha="center", va="bottom", fontsize=10)
    if show_heading:
        fig.suptitle(manifest["heading"], fontsize=14)
    fig.savefig(output_path, bbox_inches="tight", dpi=180)
    from scripts.pipeline.figure_text_record import record_figure_text
    record_figure_text(fig, output_path)
    plt.close(fig)
    return [title for _, title, _, _, _ in panels]


def render_leak_lines(manifest: dict[str, Any], output_path: Path) -> list[str]:
    fig, ax = plt.subplots(figsize=(10, 6))
    for scenario in manifest["render"]["scenarios"]:
        N1 = float(scenario["N1"])
        N2 = float(scenario["N2"])
        n = float(scenario["n"])
        pi = N1 / (N1 + N2)
        signal = np.linspace(-n * pi, n * (1 - pi), 200)
        leak = -signal / (N1 + N2 - n)
        slope = -1.0 / (N1 + N2 - n)
        ax.plot(signal, leak, linewidth=2.0, label=f"{scenario['label']}   slope = {slope:.2e}")
    ax.axhline(0.0, color="black", linewidth=0.8, linestyle="--")
    ax.axvline(0.0, color="black", linewidth=0.8, linestyle="--")
    ax.set_xlabel(r"signal  $a - n\pi$")
    ax.set_ylabel(r"neutral-cutoff displacement  $p_{plug}(1) - \pi$")
    ax.set_title(manifest["heading"])
    ax.grid(True, linewidth=0.25, alpha=0.3)
    ax.legend(fontsize=8)
    fig.savefig(output_path, bbox_inches="tight", dpi=180)
    from scripts.pipeline.figure_text_record import record_figure_text
    record_figure_text(fig, output_path)
    plt.close(fig)
    return [scenario["label"] for scenario in manifest["render"]["scenarios"]]


def render_fixed_boundary(manifest: dict[str, Any], output_path: Path, run_sweep: Any) -> list[str]:
    x_grid = np.concatenate(([1.0], np.geomspace(1.02, float(manifest["render"].get("x_max", 22.0)), 250)))
    fig, axes = plt.subplots(1, 2, figsize=(15, 5.5), constrained_layout=True)
    for ax, panel in zip(axes, manifest["render"]["panels"]):
        N1 = int(panel["N1"])
        N2 = int(panel["N2"])
        pi = run_sweep.pi_boundary(N1, N2)
        for n_value in panel["n_values"]:
            y = [run_sweep.fixed_boundary_x(float(xv), N1, N2, int(n_value)) for xv in x_grid]
            ax.plot(x_grid, y, linewidth=2.0, label=f"n = {n_value}")
        ax.plot([1.0], [pi], marker="o", markersize=5, color="black")
        ax.axhline(pi, color="grey", linewidth=0.8, linestyle=":")
        ax.set_xscale("log")
        ax.set_xlabel("target odds ratio x")
        ax.set_ylabel(r"fixed boundary  $p_{fixed}(x)$")
        ax.set_title(panel["label"])
        ax.grid(True, which="both", linewidth=0.25, alpha=0.3)
        ax.legend()
    fig.suptitle(manifest["heading"], fontsize=14)
    fig.savefig(output_path, bbox_inches="tight", dpi=180)
    from scripts.pipeline.figure_text_record import record_figure_text
    record_figure_text(fig, output_path)
    plt.close(fig)
    return [panel["label"] for panel in manifest["render"]["panels"]]


def render_lr_geometry(manifest: dict[str, Any], sweep_df: pd.DataFrame, decision_df: pd.DataFrame, output_path: Path) -> list[str]:
    alt = sweep_df[sweep_df["truth"] == "alt_fixed"].copy()
    z_abs = np.abs(alt["log2_median_ratio"].to_numpy())
    vmax = max(0.5, float(np.quantile(z_abs, 0.995)))
    norm = TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax)
    n_values = sorted(sweep_df["n"].unique().tolist())
    x_values = sorted(sweep_df["x"].unique().tolist())
    n_edges = log_edges(n_values)
    x_edges = log_edges(x_values)

    fig, axes = plt.subplots(1, 2, figsize=(16, 6.6), constrained_layout=True)
    meshes = []
    for ax, grid_id in zip(axes, ("balanced", "imbalanced")):
        sub = alt[alt["grid_id"] == grid_id].copy()
        mesh = heatmap_grid(
            ax,
            sub,
            value_col="log2_median_ratio",
            title=GRID_LABELS[grid_id],
            x_values=x_values,
            n_values=n_values,
            n_edges=n_edges,
            x_edges=x_edges,
            cmap="RdBu_r",
            norm=norm,
        )
        meshes.append(mesh)
        if sub["log2_median_ratio"].min() <= 0.0 <= sub["log2_median_ratio"].max():
            cs = contour_grid(ax, sub, "log2_median_ratio", [0.0], x_values, n_values, colors="black", linewidths=1.0)
            ax.clabel(cs, fmt={0.0: "no distortion"}, fontsize=7)
        reps = []
        for n_value, x_value in ((50, 2.0), (200, 2.0)):
            row = sub[(sub["n"] == n_value)].copy()
            row["distance"] = (row["x"] - x_value).abs()
            if not row.empty:
                reps.append((row.sort_values(["distance", "x"]).iloc[0], f"({n_value}, {x_value:g})"))
        top = decision_df[decision_df["grid_id"] == grid_id].sort_values("net_lambda1", ascending=False).iloc[0]
        reps.append((top, "top net"))
        for row, label in reps:
            ax.plot(row["n"], row["x"], marker="o", markersize=4, markerfacecolor="white", markeredgecolor="black")
            ax.text(float(row["n"]) * 1.03, float(row["x"]) * 1.05, label, fontsize=7, ha="left", va="bottom")

    cbar = fig.colorbar(meshes[-1], ax=axes, shrink=0.92, pad=0.02)
    cbar.set_label(r"log$_2$(median LR inflation factor)")
    fig.suptitle(manifest["heading"], fontsize=14)
    fig.savefig(output_path, bbox_inches="tight", dpi=180)
    from scripts.pipeline.figure_text_record import record_figure_text
    record_figure_text(fig, output_path)
    plt.close(fig)
    return [GRID_LABELS["balanced"], GRID_LABELS["imbalanced"]]


def render_alt_upgrade(manifest: dict[str, Any], sweep_df: pd.DataFrame, output_path: Path) -> list[str]:
    contour_levels = [0.01, 0.05, 0.10, 0.20]
    alt_df = sweep_df[sweep_df["truth"] == "alt_fixed"].copy()
    alt_vmax = max(float(alt_df[f"pr_upgrade_ge_{label}"].max()) for _, label, _ in THRESHOLD_SPECS)
    n_values = sorted(sweep_df["n"].unique().tolist())
    x_values = sorted(sweep_df["x"].unique().tolist())
    n_edges = log_edges(n_values)
    x_edges = log_edges(x_values)

    fig, axes = plt.subplots(2, 2, figsize=(15, 11), constrained_layout=True)
    meshes = []
    for ax, (_, label, panel_title) in zip(axes.flat, THRESHOLD_SPECS):
        value_col = f"pr_upgrade_ge_{label}"
        bg = alt_df[alt_df["grid_id"] == "balanced"].copy()
        overlay = alt_df[alt_df["grid_id"] == "imbalanced"].copy()
        _, x_max = focus_from_support(sweep_df, "alt_fixed", value_col, cutoff=0.01, x_cap=12.0)
        mesh = heatmap_grid(
            ax,
            bg,
            value_col=value_col,
            title=panel_title,
            x_values=x_values,
            n_values=n_values,
            n_edges=n_edges,
            x_edges=x_edges,
            cmap="magma",
            vmin=0.0,
            vmax=alt_vmax,
            x_max=x_max,
            mask_below=0.0,
        )
        meshes.append(mesh)
        cs_bg = overlay_level_contours(ax, bg, value_col, contour_levels, x_values, n_values, color="black", linestyle="-", linewidth=1.0)
        cs_ov = overlay_level_contours(ax, overlay, value_col, contour_levels, x_values, n_values, color="#00D5FF", linestyle="--", linewidth=1.1)
        if cs_bg is not None:
            ax.clabel(cs_bg, fmt=lambda value: f"{100 * value:.0f}%", fontsize=7)
        if cs_ov is not None:
            pass

    legend_handles = [
        Line2D([0], [0], color="black", linewidth=1.2, linestyle="-", label="Grid A contours"),
        Line2D([0], [0], color="#00D5FF", linewidth=1.2, linestyle="--", label="Grid B contours"),
    ]
    axes[0, 0].legend(handles=legend_handles, loc="upper right", fontsize=8, framealpha=0.9)
    cbar = fig.colorbar(meshes[-1], ax=axes, shrink=0.92, pad=0.02)
    cbar.set_label(r"P(LR$_{plug}$ ≥ T, LR$_{fixed}$ < T | alt)")
    fig.suptitle(manifest["heading"], fontsize=14)
    fig.savefig(output_path, bbox_inches="tight", dpi=180)
    from scripts.pipeline.figure_text_record import record_figure_text
    record_figure_text(fig, output_path)
    plt.close(fig)
    return [panel_title for _, _, panel_title in THRESHOLD_SPECS]


def render_null_upgrade(manifest: dict[str, Any], sweep_df: pd.DataFrame, output_path: Path) -> list[str]:
    contour_levels = [0.01, 0.02, 0.05, 0.10]
    null_df = sweep_df[sweep_df["truth"] == "null_pi"].copy()
    null_vmax = max(float(null_df[f"pr_upgrade_ge_{label}"].max()) for _, label, _ in THRESHOLD_SPECS)
    n_values = sorted(sweep_df["n"].unique().tolist())
    x_values = sorted(sweep_df["x"].unique().tolist())
    n_edges = log_edges(n_values)
    x_edges = log_edges(x_values)

    fig, axes = plt.subplots(2, 2, figsize=(15, 11), constrained_layout=True)
    meshes = []
    for ax, (_, label, panel_title) in zip(axes.flat, THRESHOLD_SPECS):
        value_col = f"pr_upgrade_ge_{label}"
        bg = null_df[null_df["grid_id"] == "imbalanced"].copy()
        overlay = null_df[null_df["grid_id"] == "balanced"].copy()
        panel_max = float(null_df[value_col].max())
        cutoff = 0.05 if panel_max >= 0.05 else 0.01
        n_max, x_max = focus_from_support(sweep_df, "null_pi", value_col, cutoff=cutoff, n_cap=220.0, x_cap=4.2)
        mesh = heatmap_grid(
            ax,
            bg,
            value_col=value_col,
            title=panel_title,
            x_values=x_values,
            n_values=n_values,
            n_edges=n_edges,
            x_edges=x_edges,
            cmap="magma",
            vmin=0.0,
            vmax=null_vmax,
            n_max=n_max,
            x_max=x_max,
            mask_below=0.0,
        )
        meshes.append(mesh)
        cs_bg = overlay_level_contours(ax, bg, value_col, contour_levels, x_values, n_values, color="black", linestyle="-", linewidth=1.0)
        cs_ov = overlay_level_contours(ax, overlay, value_col, contour_levels, x_values, n_values, color="#00D5FF", linestyle="--", linewidth=1.1)
        if cs_bg is not None:
            ax.clabel(cs_bg, fmt=lambda value: f"{100 * value:.0f}%", fontsize=7)
        if cs_ov is not None:
            pass

    legend_handles = [
        Line2D([0], [0], color="black", linewidth=1.2, linestyle="-", label="Grid B contours"),
        Line2D([0], [0], color="#00D5FF", linewidth=1.2, linestyle="--", label="Grid A contours"),
    ]
    axes[0, 0].legend(handles=legend_handles, loc="upper right", fontsize=8, framealpha=0.9)
    cbar = fig.colorbar(meshes[-1], ax=axes, shrink=0.92, pad=0.02)
    cbar.set_label(r"P(LR$_{plug}$ ≥ T, LR$_{fixed}$ < T | null)")
    fig.suptitle(manifest["heading"], fontsize=14)
    fig.savefig(output_path, bbox_inches="tight", dpi=180)
    from scripts.pipeline.figure_text_record import record_figure_text
    record_figure_text(fig, output_path)
    plt.close(fig)
    return [panel_title for _, _, panel_title in THRESHOLD_SPECS]


def render_net_distortion(manifest: dict[str, Any], sweep_df: pd.DataFrame, decision_df: pd.DataFrame, output_path: Path) -> list[str]:
    net_abs = np.abs(decision_df["net_lambda1"].to_numpy())
    vmax = max(0.05, float(np.quantile(net_abs, 0.995)))
    norm = TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax)
    n_values = sorted(sweep_df["n"].unique().tolist())
    x_values = sorted(sweep_df["x"].unique().tolist())
    n_edges = log_edges(n_values)
    x_edges = log_edges(x_values)

    fig, axes = plt.subplots(1, 2, figsize=(16, 6.6), constrained_layout=True)
    meshes = []
    n_max, x_max = focus_from_weight(sweep_df, "alt_fixed", "pr_tier_plug_gt_fixed", q=0.995, x_cap=12.0)
    for ax, grid_id in zip(axes, ("balanced", "imbalanced")):
        sub = decision_df[decision_df["grid_id"] == grid_id].copy()
        mesh = heatmap_grid(
            ax,
            sub,
            value_col="net_lambda1",
            title=GRID_LABELS[grid_id],
            x_values=x_values,
            n_values=n_values,
            n_edges=n_edges,
            x_edges=x_edges,
            cmap="RdBu_r",
            norm=norm,
            n_max=n_max,
            x_max=x_max,
        )
        meshes.append(mesh)
        if sub["net_lambda1"].min() <= 0.0 <= sub["net_lambda1"].max():
            contour_grid(ax, sub, "net_lambda1", [0.0], x_values, n_values, colors="black", linewidths=1.0)
        if grid_id == "imbalanced":
            for spec in manifest["render"].get("dyad_boxes", []):
                rect = Rectangle(
                    (spec["xmin"], spec["ymin"]),
                    spec["xmax"] - spec["xmin"],
                    spec["ymax"] - spec["ymin"],
                    fill=False,
                    linestyle="--",
                    linewidth=1.2,
                    edgecolor=spec["color"],
                )
                ax.add_patch(rect)
                ax.text(
                    spec["text_x"],
                    spec["text_y"],
                    spec["text"],
                    fontsize=7,
                    va="top",
                    ha="left",
                    bbox=dict(boxstyle="round", facecolor="white", alpha=0.88, edgecolor=spec["color"]),
                )

    cbar = fig.colorbar(meshes[-1], ax=axes, shrink=0.92, pad=0.02)
    cbar.set_label(r"$D_1 = U_{alt} - U_{null}$")
    fig.suptitle(manifest["heading"], fontsize=14)
    fig.savefig(output_path, bbox_inches="tight", dpi=180)
    from scripts.pipeline.figure_text_record import record_figure_text
    record_figure_text(fig, output_path)
    plt.close(fig)
    return [GRID_LABELS["balanced"], GRID_LABELS["imbalanced"]]


def render_replicate_scatter(manifest: dict[str, Any], sweep_df: pd.DataFrame, replicate_summary: dict[str, Any], run_sweep: Any, output_path: Path) -> list[str]:
    exemplar_specs = [
        ("Near-no-effect control", replicate_summary["alt_control"]),
        ("High pathogenic-enrichment-side upgrade", replicate_summary["alt_hot"]),
        ("Low-n neutral-boundary harm", replicate_summary["null_hot"]),
    ]
    rep_seed = np.random.SeedSequence(int(replicate_summary["seed"]))
    rep_rngs = [np.random.default_rng(seed) for seed in rep_seed.spawn(len(exemplar_specs))]
    reps_per_cell = int(replicate_summary["reps_per_cell"])

    fig, axes = plt.subplots(1, 3, figsize=(17, 5.6), constrained_layout=True)
    for ax, (label, row), rng in zip(axes, exemplar_specs, rep_rngs):
        N1 = int(row["N1"])
        N2 = int(row["N2"])
        n = int(row["n"])
        x = float(row["x"])
        truth = row["truth"]
        pi = run_sweep.pi_boundary(N1, N2)
        p_alt = run_sweep.fixed_boundary_x(x, N1, N2, n)
        p_true = pi if truth == "null_pi" else p_alt

        a = rng.binomial(n, p_true, size=reps_per_cell)
        p0_fixed = np.full(a.shape, pi)
        px_fixed = np.full(a.shape, p_alt)
        lr_fix = run_sweep.lr_from_boundaries(a, n, p0_fixed, px_fixed)
        p0_plug = run_sweep.plug_boundary_null(N1, N2, n, a)
        px_plug = run_sweep.plug_boundary_x(x, N1, N2, n, a)
        lr_plg = run_sweep.lr_from_boundaries(a, n, p0_plug, px_plug)

        lo = np.quantile(np.concatenate([lr_fix, lr_plg]), 0.01)
        hi = np.quantile(np.concatenate([lr_fix, lr_plg]), 0.99)
        lo = max(lo / 1.15, 1e-8)
        hi = hi * 1.15

        above = lr_plg > lr_fix
        ax.scatter(
            lr_fix,
            lr_plg,
            c=np.where(above, "#C44E52", "#4C72B0"),
            s=24,
            alpha=0.65,
            marker="o",
            linewidths=0,
            rasterized=True,
        )
        ax.plot([lo, hi], [lo, hi], color="black", linewidth=0.9, linestyle="--")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_aspect("equal")
        ax.grid(True, which="both", linewidth=0.25, alpha=0.3)
        ax.set_xlabel(r"LR$_{fixed}$")
        ax.set_ylabel(r"LR$_{plug}$")
        ax.set_title(
            f"{label}\n{GRID_LABELS[row['grid_id']].split(' — ')[0]}, {TRUTH_LABELS[truth].lower()}, n={n}, x={x:g}"
        )
        ax.text(
            0.03,
            0.04,
            f"U = {float(row['value']):.3f}\nmedian LR inflation factor = {float(row['median_ratio']):.3f}x",
            transform=ax.transAxes,
            fontsize=8,
            bbox=dict(boxstyle="round", facecolor="white", alpha=0.9),
        )

    legend_handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#C44E52", markersize=6, label="LR_plug > LR_fixed"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#4C72B0", markersize=6, label="LR_plug ≤ LR_fixed"),
    ]
    axes[0].legend(handles=legend_handles, loc="upper left", fontsize=8, framealpha=0.9)
    fig.suptitle(manifest["heading"], fontsize=14)
    fig.savefig(output_path, bbox_inches="tight", dpi=180)
    from scripts.pipeline.figure_text_record import record_figure_text
    record_figure_text(fig, output_path)
    plt.close(fig)
    return [label for label, _ in exemplar_specs]


def render_leak_residual(
    manifest: dict[str, Any], sweep_df: pd.DataFrame, output_path: Path, *, show_heading: bool = True,
) -> list[str]:
    pi = sweep_df["N1"] / (sweep_df["N1"] + sweep_df["N2"])
    n_total = sweep_df["N1"] + sweep_df["N2"]
    residual = sweep_df["mean_leak"] + (sweep_df["mean_a"] - sweep_df["n"] * pi) / (n_total - sweep_df["n"])

    fig, ax = plt.subplots(figsize=(10, 4.5))
    bins = np.linspace(float(residual.min()), float(residual.max()), 60)
    for grid_id, color, label in (
        ("balanced", "#4C72B0", "Grid A"),
        ("imbalanced", "#C44E52", "Grid B"),
    ):
        ax.hist(residual[sweep_df["grid_id"] == grid_id], bins=bins, alpha=0.7, color=color, label=label)
    ax.axvline(0.0, color="black", linewidth=0.9, linestyle="--")
    ax.set_xlabel("mean_leak_sim - mean_leak_pred")
    ax.set_ylabel("cell count")
    if show_heading:
        ax.set_title(manifest["heading"])
    ax.grid(True, linewidth=0.25, alpha=0.3)
    ax.legend()
    ax.text(
        0.98,
        0.95,
        f"max |residual| = {float(np.abs(residual).max()):.2e}",
        transform=ax.transAxes,
        ha="right",
        va="top",
        bbox=dict(boxstyle="round", facecolor="white", alpha=0.9),
    )
    fig.savefig(output_path, bbox_inches="tight", dpi=180)
    from scripts.pipeline.figure_text_record import record_figure_text
    record_figure_text(fig, output_path)
    plt.close(fig)
    return ["Residual histogram"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--sweep-csv", required=True)
    parser.add_argument("--decision-csv", required=True)
    parser.add_argument("--run-sweep", required=True)
    parser.add_argument("--replicate-summary", required=True)
    parser.add_argument("--out-png", required=True)
    parser.add_argument("--out-meta", required=True)
    args = parser.parse_args()

    plt.rcParams.update(
        {
            "figure.dpi": 110,
            "savefig.dpi": 150,
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
        }
    )

    manifest = load_json(args.manifest)
    sweep_df = pd.read_csv(args.sweep_csv)
    sweep_df["log2_median_ratio"] = np.log2(np.clip(sweep_df["median_ratio"], 2.0 ** -20, 2.0 ** 20))
    decision_df = pd.read_csv(args.decision_csv)
    replicate_summary = load_json(args.replicate_summary)
    run_sweep = load_run_sweep(args.run_sweep)
    output_path = Path(args.out_png)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    figure_class = manifest["figure_class"]
    if figure_class == "clare_check_table":
        panel_labels = render_clare_check(manifest, output_path)
    elif figure_class == "leak_identity_lines":
        panel_labels = render_leak_lines(manifest, output_path)
    elif figure_class == "fixed_boundary_lines":
        panel_labels = render_fixed_boundary(manifest, output_path, run_sweep)
    elif figure_class == "lr_geometry_heatmap":
        panel_labels = render_lr_geometry(manifest, sweep_df, decision_df, output_path)
    elif figure_class == "alt_upgrade_heatmap":
        panel_labels = render_alt_upgrade(manifest, sweep_df, output_path)
    elif figure_class == "null_upgrade_heatmap":
        panel_labels = render_null_upgrade(manifest, sweep_df, output_path)
    elif figure_class == "net_distortion_heatmap":
        panel_labels = render_net_distortion(manifest, sweep_df, decision_df, output_path)
    elif figure_class == "replicate_scatter":
        panel_labels = render_replicate_scatter(manifest, sweep_df, replicate_summary, run_sweep, output_path)
    elif figure_class == "leak_residual_histogram":
        panel_labels = render_leak_residual(manifest, sweep_df, output_path)
    else:
        raise SystemExit(f"unsupported figure class: {figure_class}")

    write_json(
        args.out_meta,
        {
            "figure_id": manifest["figure_id"],
            "display_number": manifest["display_number"],
            "stable_id": manifest.get("stable_id", ""),
            "result_ids": manifest.get("result_ids", []),
            "heading": manifest["heading"],
            "image_path": str(output_path),
            "image_sha256": sha256_file(output_path),
            "figure_class": figure_class,
            "panel_labels": panel_labels,
            "panel_count": len(panel_labels),
        },
    )


if __name__ == "__main__":
    main()
