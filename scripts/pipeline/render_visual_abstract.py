#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from matplotlib.axes import Axes
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import matplotlib.pyplot as plt
import numpy as np

from scripts.pipeline.evidence_thresholds import (
    LR_AXIS_CUTPOINTS,
    LR_AXIS_DISPLAY_LABELS,
    PATHOGENIC_LR_CUTPOINTS,
    RECIPROCAL_LR_CUTPOINTS,
)
from scripts.pipeline_common import sha256_file, write_json

SCHEMA_ID = "visual_abstract_render_v1"
DEFAULT_OUTPUT_ROOT = Path("manuscript/figures/visual_abstract")
DEFAULT_STEM = "visual_abstract"


def add_panel(ax: Axes, title: str) -> None:
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    panel = FancyBboxPatch(
        (0.02, 0.02),
        0.96,
        0.96,
        boxstyle="round,pad=0.012,rounding_size=0.025",
        linewidth=1.4,
        edgecolor="#263238",
        facecolor="#ffffff",
    )
    ax.add_patch(panel)
    ax.text(0.06, 0.92, title, fontsize=13, fontweight="bold", color="#102027", va="top")


def add_box(ax: Axes, xy: tuple[float, float], text: str, *, fc: str, width: float = 0.34) -> None:
    x, y = xy
    box = FancyBboxPatch(
        (x, y),
        width,
        0.16,
        boxstyle="round,pad=0.018,rounding_size=0.02",
        linewidth=1.0,
        edgecolor="#37474f",
        facecolor=fc,
    )
    ax.add_patch(box)
    ax.text(x + width / 2, y + 0.08, text, ha="center", va="center", fontsize=9.4, color="#102027")


def add_arrow(ax: Axes, start: tuple[float, float], end: tuple[float, float]) -> None:
    ax.add_patch(
        FancyArrowPatch(
            start,
            end,
            arrowstyle="-|>",
            mutation_scale=12,
            linewidth=1.2,
            color="#455a64",
        )
    )


def render_panel_a(ax: Axes) -> None:
    add_panel(ax, "A. PS4-LRCalc target")
    add_box(ax, (0.08, 0.64), "case/control\ncarrier counts", fc="#e3f2fd")
    add_box(ax, (0.56, 0.64), "PS4 evidence\ncutoff models", fc="#e8f5e9")
    add_box(ax, (0.08, 0.33), "integrated\nLR score", fc="#fff8e1")
    add_box(ax, (0.56, 0.33), "Tavtigian\nPS4 evidence", fc="#f3e5f5")
    add_arrow(ax, (0.42, 0.72), (0.56, 0.72))
    add_arrow(ax, (0.26, 0.64), (0.26, 0.49))
    add_arrow(ax, (0.42, 0.41), (0.56, 0.41))
    ax.text(
        0.50,
        0.16,
        "Requirement: define the compared models\nbefore scoring the observed row",
        fontsize=9.2,
        color="#37474f",
        ha="center",
    )


def render_panel_b(ax: Axes) -> None:
    add_panel(ax, "B. Observed-count-dependent cutoff shift")
    ax.text(0.08, 0.73, "Fixed neutral anchor", fontsize=10, fontweight="bold", color="#0d47a1")
    ax.text(0.08, 0.66, "pi = N1 / N", fontsize=11, color="#0d47a1")
    ax.text(
        0.08,
        0.50,
        "Implemented lower-OR comparator cutoff",
        fontsize=10,
        fontweight="bold",
        color="#b71c1c",
    )
    ax.text(0.08, 0.43, "p_impl(1) = (N1 - a) / (N - n)", fontsize=10.5, color="#b71c1c")
    ax.text(
        0.08,
        0.25,
        "Cutoff identity: p_impl(1) - pi = -(a - n*pi)/(N - n)",
        fontsize=10.2,
        color="#263238",
    )
    ax.text(
        0.08,
        0.14,
        "The observed case-carrier statistic helps move\nthe cutoff used to score that row.",
        fontsize=9.2,
        color="#37474f",
    )


def render_panel_c(ax: Axes) -> None:
    add_panel(ax, "C. Validation stack")
    add_box(ax, (0.08, 0.64), "independent\nalgebra", fc="#e0f2f1", width=0.26)
    add_box(ax, (0.38, 0.64), "Lean 4\nvalidation", fc="#ede7f6", width=0.24)
    add_box(ax, (0.66, 0.64), "simulation +\nempirical checks", fc="#fff3e0", width=0.26)
    add_arrow(ax, (0.34, 0.72), (0.38, 0.72))
    add_arrow(ax, (0.62, 0.72), (0.66, 0.72))
    ax.text(0.50, 0.47, "validation, not derivation", ha="center", fontsize=11, fontweight="bold")
    ax.text(
        0.50,
        0.25,
        "Algebra identifies the cutoff dependence.\nDownstream analyses quantify changes in PS4 evidence strength.",
        fontsize=9.5,
        color="#37474f",
        ha="center",
    )


def render_panel_d(ax: Axes) -> None:
    add_panel(ax, "D. Load-bearing PS4 evidence")
    y = 0.42
    ax.plot([0.09, 0.91], [y, y], color="#263238", linewidth=1.2)

    log_min = float(np.log10(LR_AXIS_CUTPOINTS[0]))
    log_max = float(np.log10(LR_AXIS_CUTPOINTS[-1]))
    for value, display_label in zip(
        LR_AXIS_CUTPOINTS,
        LR_AXIS_DISPLAY_LABELS,
        strict=True,
    ):
        x = 0.09 + 0.82 * ((np.log10(value) - log_min) / (log_max - log_min))
        ax.plot([x, x], [y - 0.035, y + 0.035], color="#263238", linewidth=1.0)
        if value == 1.0:
            ax.text(
                x,
                y - 0.055,
                "LR=1",
                ha="center",
                va="top",
                fontsize=7.3,
                color="#263238",
                fontweight="bold",
            )
            continue
        if value < 1.0:
            color = "#6a1b9a"
            label_y = y + 0.065
            va = "bottom"
            rotation = 45
            ha = "left"
        else:
            color = "#b71c1c"
            label_y = y - 0.065
            va = "top"
            rotation = 45
            ha = "right"
        ax.text(
            x,
            label_y,
            display_label,
            ha=ha,
            va=va,
            fontsize=7.2,
            color=color,
            rotation=rotation,
        )

    add_box(ax, (0.07, 0.64), "rare/moderate\nVUS context", fc="#fce4ec", width=0.25)
    add_box(ax, (0.38, 0.64), "target OR near\nobserved OR", fc="#fff8e1", width=0.25)
    add_box(ax, (0.68, 0.64), "LR near a\ncutpoint", fc="#e8f5e9", width=0.24)
    ax.text(
        0.50,
        0.18,
        "Selective risk: PS4 becomes load-bearing\nwhen sparse evidence sits near a Tavtigian threshold.",
        ha="center",
        fontsize=9.1,
        color="#37474f",
    )


def render_visual_abstract(out_root: Path = DEFAULT_OUTPUT_ROOT, stem: str = DEFAULT_STEM) -> dict[str, Any]:
    out_root.mkdir(parents=True, exist_ok=True)
    png_path = out_root / f"{stem}.png"
    pdf_path = out_root / f"{stem}.pdf"
    manifest_path = out_root / f"{stem}.render.json"

    fig, axes = plt.subplots(2, 2, figsize=(13.2, 7.5), dpi=220)
    fig.patch.set_facecolor("#f6f8fa")
    render_panel_a(axes[0, 0])
    render_panel_b(axes[0, 1])
    render_panel_c(axes[1, 0])
    render_panel_d(axes[1, 1])
    fig.suptitle(
        "Observed-count-dependent PS4 evidence cutoffs and fixed-cutoff repair",
        x=0.5,
        y=0.985,
        fontsize=15,
        fontweight="bold",
        color="#102027",
    )
    fig.tight_layout(rect=(0.02, 0.02, 0.98, 0.95), h_pad=1.2, w_pad=1.0)
    fig.savefig(png_path, bbox_inches="tight", facecolor=fig.get_facecolor())
    fig.savefig(pdf_path, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)

    manifest = {
        "schema_id": SCHEMA_ID,
        "outputs": {
            "png": {
                "path": png_path.as_posix(),
                "sha256": sha256_file(png_path),
                "bytes": png_path.stat().st_size,
            },
            "pdf": {
                "path": pdf_path.as_posix(),
                "sha256": sha256_file(pdf_path),
                "bytes": pdf_path.stat().st_size,
            },
        },
        "lr_axis": {
            "scale": "continuous log10 LR axis centered at LR=1",
            "center": "LR=1 neutral evidence, not benign",
            "display_labels": list(LR_AXIS_DISPLAY_LABELS),
            "pathogenic_side_cutpoints": list(PATHOGENIC_LR_CUTPOINTS),
            "comparator_side_reciprocal_markers": list(reversed(RECIPROCAL_LR_CUTPOINTS)),
            "forbidden_axis_labels": ["generic evidence bins", "LR=1 benign"],
        },
        "visible_text_contract": {
            "clinical_front_door": "PS4 evidence strength",
            "cutoff_language": "observed-count-dependent cutoff shift",
            "formal_scope": "validation, not derivation",
        },
    }
    write_json(manifest_path, manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-root", default=DEFAULT_OUTPUT_ROOT.as_posix())
    parser.add_argument("--stem", default=DEFAULT_STEM)
    args = parser.parse_args()
    render_visual_abstract(Path(args.out_root), args.stem)


if __name__ == "__main__":
    main()
