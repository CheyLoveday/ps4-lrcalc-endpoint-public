#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
from matplotlib import gridspec
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap
from matplotlib.text import Text
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

from scripts.pipeline.delta_EP_kernel import tier_from_ep
from scripts.pipeline.evidence_thresholds import (
    LR_AXIS_CUTPOINTS,
    LR_AXIS_DISPLAY_LABELS,
    PATHOGENIC_LR_CUTPOINTS,
    SIGNED_TAVTIGIAN_LR_CUTPOINTS,
    THRESHOLD_CONVENTION_ID,
)
from scripts.pipeline.fixed_boundary import fixed_boundary_x as shared_fixed_boundary_x
from scripts.pipeline_common import sha256_file, write_json
from scripts.pipeline.figure_text_record import record_figure_text

LOGGER = logging.getLogger(__name__)

DEFAULT_OUT = Path("manuscript/figures/main_redesign_v2")
SWEEP_DECISION_TABLE = Path("runs/contract-check/analysis/decision_table.csv")
QUANTITIES = Path("runs/contract-check/quantities/quantities.json")
EXACT_ATLAS = Path("runs/stage9-exact-threshold-atlas/exact/full_exact.csv")
EXACT_ATLAS_SUMMARY = Path("runs/stage9-exact-threshold-atlas/audit/summary.json")
TARGET_RULE_TABLE = Path("runs/stage9-manuscript-checks/tables/target_rule_sensitivity.json")
DECOMPOSITION_TABLE = Path("runs/stage9-manuscript-checks/tables/endpoint_component_decomposition.json")
DECOMPOSITION_ROWS = Path("runs/stage8-panel32/audit/endpoint_decomposition_rows.csv")
CLINICAL_ENDPOINT_GRID = Path("runs/stage9-manuscript-checks/tables/clinical_endpoint_grid.json")
FIGURE5_S9_PREVIEW_STEM = "figure5_supplementary_table_s9_preview"

BLUE = "#2B6E9F"
CYAN = "#2AA7B8"
GREEN = "#3B8C5A"
ORANGE = "#D9822B"
RED = "#C84C3E"
PURPLE = "#6A5FA0"
INK = "#1F2933"
MUTED = "#52606D"
GRID = "#D9E2EC"
GREY = "#9AA5B1"

SIGNED_THRESHOLDS = np.asarray(SIGNED_TAVTIGIAN_LR_CUTPOINTS, dtype=float)
LR_SCALE_TICKS = np.asarray(LR_AXIS_CUTPOINTS, dtype=float)
LR_SCALE_LABELS = list(LR_AXIS_DISPLAY_LABELS)
LR_GRID_TICKS = LR_SCALE_TICKS
LR_GRID_LABELS = LR_SCALE_LABELS
FIGURE5_LR_MIN = 1 / 800
FIGURE5_LR_MAX = 800
FIGURE5_LOG_LR_MIN = np.log10(FIGURE5_LR_MIN)
FIGURE5_LOG_LR_MAX = np.log10(FIGURE5_LR_MAX)
STYLE_GUIDE = Path("manuscript/figure_style_guide.md")
CAPTION_FILE = Path("manuscript/figure_captions.md")
RENDER_SCHEMA_ID = "main_figure_render_metadata_v1"
# Native publication-scale canvases avoid shrinking 13-inch, 6–9-point labels
# into unreadable text in a 5.833–6.5-inch manuscript column. This floor applies
# only to typography; data, marker-size encodings and numerical limits are intact.
PUBLICATION_MIN_FONT_PT = 8.4
PUBLICATION_WIDTH_IN = 6.8
_RENDER_TYPOGRAPHY: dict[str, dict[str, float]] = {}
CLINICAL_VARIANT_CLASSES = {
    "ptv",
    "missense_or_damaging_proxy",
    "raredmg",
    "raredmg_mtr",
    "flexdmg",
    "flexnonsynmtr",
}

FIGURE_METADATA: dict[int, dict[str, Any]] = {
    1: {
        "message": "PS4 evidence-cutoff shift is a deterministic function of the scored row.",
        "caption_title": "Observed-count-dependent shift in PS4 evidence cutoffs.",
        "plot_types": ["identity_plot", "scatter"],
        "data_sources": [DECOMPOSITION_ROWS.as_posix(), SWEEP_DECISION_TABLE.as_posix()],
        "panels": [
            {
                "panel": "A",
                "claim": "The lower-OR comparator cutoff shift follows the exact identity line in generated carrier-count outcomes.",
                "data_source": SWEEP_DECISION_TABLE.as_posix(),
                "x_variable": "centered case-carrier signal",
                "y_variable": "scaled comparator displacement",
                "encoding_variable": "simulation grid",
                "highlighted_subset": "all feasible carrier outcomes in each grid",
                "caption_sentence": "Generated outcomes lie on the identity line linking scored-row signal and lower-OR comparator cutoff shift.",
            },
            {
                "panel": "B",
                "claim": "Empirical tier-disagreement rows occupy the same deterministic identity geometry.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "identity_x",
                "y_variable": "identity_y",
                "encoding_variable": "tier disagreement status",
                "highlighted_subset": "full-panel rows with a Tavtigian tier change",
                "caption_sentence": "Open markers show empirical disagreement rows on the same identity scale.",
            },
            {
                "panel": "C",
                "claim": "Pathogenicity-cutoff shift varies with the target gap and target family.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "target_gap_log2",
                "y_variable": "target_endpoint_displacement",
                "encoding_variable": "target_family",
                "highlighted_subset": "full-panel rows with a Tavtigian tier change",
                "caption_sentence": "Percentile clipping exposes pathogenic-enrichment-cutoff movement that would otherwise be visually flattened.",
            },
        ],
    },
    2: {
        "message": "Threshold-level disagreement concentrates in structured simulation regimes.",
        "caption_title": "Finite-sample conditions where cutoff shifts change PS4 evidence strength.",
        "plot_types": ["heatmap", "contour", "scatter"],
        "data_sources": [EXACT_ATLAS.as_posix(), EXACT_ATLAS_SUMMARY.as_posix()],
        "panels": [
            {
                "panel": "A",
                "claim": "Target-boundary upward disagreement is concentrated in sparse-carrier and moderate/high target-OR cells.",
                "data_source": EXACT_ATLAS.as_posix(),
                "x_variable": "x",
                "y_variable": "n",
                "encoding_variable": "pr_tier_plug_gt_fixed under alt_fixed",
                "highlighted_subset": "maximum balanced target-boundary exact cell",
                "caption_sentence": "The target-boundary heatmap maps where an implemented cutoff shift crosses evidence thresholds.",
            },
            {
                "panel": "B",
                "claim": "Neutral-boundary upward disagreement is concentrated in a different carrier-count regime.",
                "data_source": EXACT_ATLAS.as_posix(),
                "x_variable": "x",
                "y_variable": "n",
                "encoding_variable": "pr_tier_plug_gt_fixed under null_pi",
                "highlighted_subset": "maximum balanced neutral-boundary exact cell",
                "caption_sentence": "The neutral-boundary heatmap separates the near-neutral regime from target-boundary behavior.",
            },
            {
                "panel": "C",
                "claim": "Design imbalance changes the finite-sample disagreement geometry.",
                "data_source": EXACT_ATLAS.as_posix(),
                "x_variable": "x",
                "y_variable": "n",
                "encoding_variable": "pr_tier_plug_gt_fixed under alt_fixed",
                "highlighted_subset": "1:4 imbalanced-grid target-boundary exact cells",
                "caption_sentence": "The imbalanced design panel checks that the structure is not a single-grid artifact.",
            },
            {
                "panel": "D",
                "claim": "Top-ranked target-boundary and neutral-boundary cells occupy distinct regions of x and n.",
                "data_source": EXACT_ATLAS.as_posix(),
                "x_variable": "x",
                "y_variable": "n",
                "encoding_variable": "regime and disagreement probability",
                "highlighted_subset": "top 350 nonzero cells per regime",
                "caption_sentence": "A filtered overlay shows the geometry of the highest-probability cells without reproducing the full table.",
            },
        ],
    },
    3: {
        "message": "Empirical vulnerability localizes by target gap and threshold proximity.",
        "caption_title": "Empirical target-gap and threshold-proximity vulnerability landscape.",
        "plot_types": ["scatter", "tile_matrix"],
        "data_sources": [DECOMPOSITION_ROWS.as_posix(), TARGET_RULE_TABLE.as_posix()],
        "threshold_cutpoints": list(SIGNED_TAVTIGIAN_LR_CUTPOINTS),
        "panels": [
            {
                "panel": "A",
                "claim": "Tier disagreement localizes where the target is above the observed row and fixed-cutoff LR is near a Tavtigian cutpoint.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "target_gap_log2",
                "y_variable": "threshold_proximity",
                "axis_label_lock": {
                    "x_label": "Target OR relative to observed OR",
                    "x_formula": "D_obs = log2(target OR / observed-row OR)",
                    "y_label": "Distance to nearest Tavtigian cutpoint",
                    "y_formula": "min |log10(LR_fixed) - log10(c)|",
                },
                "encoding_variable": "analysis level and tier disagreement status",
                "highlighted_subset": "full-panel rows with a Tavtigian tier change",
                "caption_sentence": "The full landscape shows concordant rows as background and disagreement rows as open markers.",
            },
            {
                "panel": "B",
                "claim": "Tier changes localize to a neighborhood rather than shifting all rows.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "target_gap_log2",
                "y_variable": "threshold_proximity",
                "axis_label_lock": {
                    "x_label": "Target OR relative to observed OR",
                    "x_formula": "D_obs = log2(target OR / observed-row OR)",
                    "y_label": "Distance to nearest Tavtigian cutpoint",
                    "y_formula": "min |log10(LR_fixed) - log10(c)|",
                },
                "encoding_variable": "analysis level and tier disagreement status",
                "highlighted_subset": "target_gap_log2 from -0.25 to 2.0 and threshold_proximity below 0.30",
                "caption_sentence": "The zoom panel isolates the region where target placement and cutpoint proximity combine.",
            },
            {
                "panel": "C",
                "claim": "Target-rule sensitivity supplies denominator-based context without replacing the landscape geometry.",
                "data_source": TARGET_RULE_TABLE.as_posix(),
                "x_variable": "analysis_level",
                "y_variable": "target_rule",
                "encoding_variable": "fraction_disagree",
                "highlighted_subset": "all generated Stage 9B target-rule rows",
                "caption_sentence": "The tile matrix carries the compact denominator context while the main geometry shows mechanism.",
            },
        ],
    },
    4: {
        "message": "Cutoff-effect decomposition separates lower-OR comparator and pathogenic-enrichment contributions.",
        "caption_title": "Lower-OR-comparator versus pathogenic-enrichment cutoff decomposition phase plane.",
        "plot_types": ["phase_plane", "scatter"],
        "data_sources": [DECOMPOSITION_ROWS.as_posix()],
        "panels": [
            {
                "panel": "A",
                "claim": "Lower-OR-comparator-cutoff-dominated, mixed, and pathogenic-enrichment-cutoff-dominated disagreements occupy separable phase-plane regions.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "delta_comp",
                "y_variable": "delta_target",
                "encoding_variable": "target rule and analysis level",
                "highlighted_subset": "full-panel tier-change rows with finite decomposition components",
                "caption_sentence": "Dashed reference lines make lower-OR-comparator-cutoff, pathogenic-enrichment-cutoff, and mixed contributions visible.",
            },
            {
                "panel": "B",
                "claim": "The target component share changes with the target gap and target selection rule.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "target_gap_log2",
                "y_variable": "component_balance",
                "encoding_variable": "target rule",
                "highlighted_subset": "full-panel rows with a Tavtigian tier change",
                "caption_sentence": "Component balance shows whether the disagreement is pathogenic-enrichment-cutoff-heavy or lower-OR-comparator-cutoff-heavy.",
            },
        ],
    },
    5: {
        "message": "Clinical PS4 evidence-cutoff shifts vary by target placement and cutpoint proximity.",
        "caption_title": "Clinical PS4 evidence-cutoff shift grid on a shared LR scale.",
        "plot_types": ["lr_axis_trajectory_grid", "shared_lr_axis_trajectory"],
        "data_sources": [DECOMPOSITION_ROWS.as_posix()],
        "lr_axis_labels": LR_SCALE_LABELS,
        "threshold_cutpoints": list(SIGNED_TAVTIGIAN_LR_CUTPOINTS),
        "display_constraints": {
            "lr_min": FIGURE5_LR_MIN,
            "lr_max": FIGURE5_LR_MAX,
            "censor_indicator": "left/right open triangle at display boundary",
            "threshold_crossing_marker": "open diamond",
        },
        "panels": [
            {
                "panel": "A",
                "claim": "Near-cutpoint rows with target below or at the observed enrichment can cross PS4 thresholds.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "fixed-cutoff LR and implemented LR",
                "y_variable": "selected trajectory row position",
                "encoding_variable": "PS4 evidence-strength shift status and cutoff formulation",
                "highlighted_subset": "near cutpoint and target below or at observed OR",
                "caption_sentence": "The upper-left cell shows selected high-contrast trajectories from the full near-cutpoint, below/at-observed cell.",
            },
            {
                "panel": "B",
                "claim": "Near-cutpoint rows with target just above the observed enrichment contain both overcalls and undercalls.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "fixed-cutoff LR and implemented LR",
                "y_variable": "selected trajectory row position",
                "encoding_variable": "PS4 evidence-strength shift status and cutoff formulation",
                "highlighted_subset": "near cutpoint and target just above observed OR",
                "caption_sentence": "The upper-middle cell shows that target placement just above observed enrichment can move evidence in either direction.",
            },
            {
                "panel": "C",
                "claim": "Near-cutpoint rows with targets far above observed enrichment show threshold-crossing movement.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "fixed-cutoff LR and implemented LR",
                "y_variable": "selected trajectory row position",
                "encoding_variable": "PS4 evidence-strength shift status and cutoff formulation",
                "highlighted_subset": "near cutpoint and target more than two-fold above observed OR",
                "caption_sentence": "The upper-right cell shows selected trajectories from the near-cutpoint, far-above-observed regime.",
            },
            {
                "panel": "D",
                "claim": "Intermediate-distance rows with target below or at observed enrichment still contain threshold-crossing PS4 evidence-strength shifts.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "fixed-cutoff LR and implemented LR",
                "y_variable": "selected trajectory row position",
                "encoding_variable": "PS4 evidence-strength shift status and cutoff formulation",
                "highlighted_subset": "intermediate cutpoint distance and target below or at observed OR",
                "caption_sentence": "The middle-left cell shows intermediate-distance rows with selected threshold-crossing examples.",
            },
            {
                "panel": "E",
                "claim": "Intermediate-distance rows with target just above observed enrichment retain mixed overcall and undercall behavior.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "fixed-cutoff LR and implemented LR",
                "y_variable": "selected trajectory row position",
                "encoding_variable": "PS4 evidence-strength shift status and cutoff formulation",
                "highlighted_subset": "intermediate cutpoint distance and target just above observed OR",
                "caption_sentence": "The center cell shows selected examples where intermediate proximity still permits tier movement.",
            },
            {
                "panel": "F",
                "claim": "Intermediate-distance rows with targets far above observed enrichment show cutoff-induced LR shifts.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "fixed-cutoff LR and implemented LR",
                "y_variable": "selected trajectory row position",
                "encoding_variable": "PS4 evidence-strength shift status and cutoff formulation",
                "highlighted_subset": "intermediate cutpoint distance and target more than two-fold above observed OR",
                "caption_sentence": "The middle-right cell shows far-above-observed target rows away from immediate cutpoints.",
            },
            {
                "panel": "G",
                "claim": "Far-from-cutpoint rows with target below or at observed enrichment mostly show cutoff shifts that leave assigned PS4 evidence strength unchanged.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "fixed-cutoff LR and implemented LR",
                "y_variable": "selected trajectory row position",
                "encoding_variable": "PS4 evidence-strength shift status and cutoff formulation",
                "highlighted_subset": "far from cutpoint and target below or at observed OR",
                "caption_sentence": "The lower-left cell demonstrates that a large cutoff-induced LR shift can leave PS4 evidence strength unchanged far from thresholds.",
            },
            {
                "panel": "H",
                "claim": "Far-from-cutpoint rows with target just above observed enrichment can still include selected tier shifts.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "fixed-cutoff LR and implemented LR",
                "y_variable": "selected trajectory row position",
                "encoding_variable": "PS4 evidence-strength shift status and cutoff formulation",
                "highlighted_subset": "far from cutpoint and target just above observed OR",
                "caption_sentence": "The lower-middle cell contrasts unchanged evidence strength with threshold-crossing shifts at larger cutpoint distance.",
            },
            {
                "panel": "I",
                "claim": "Far-from-cutpoint rows with targets far above observed enrichment are summarized with their observed movement directions.",
                "data_source": DECOMPOSITION_ROWS.as_posix(),
                "x_variable": "fixed-cutoff LR and implemented LR",
                "y_variable": "selected trajectory row position",
                "encoding_variable": "PS4 evidence-strength shift status and cutoff formulation",
                "highlighted_subset": "far from cutpoint and target more than two-fold above observed OR",
                "caption_sentence": "The lower-right cell shows high-contrast examples from the far-above-observed regime far from cutpoints.",
            },
        ],
    },
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def ensure_out(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def as_bool(series: pd.Series) -> pd.Series:
    return series.astype(str).str.lower().isin({"true", "1", "yes"})


def policy_label(policy: str) -> str:
    return {
        "MLE": "observed MLE",
        "MLE_CI_upper": "upper-bound observed",
        "MLE_CI_lower": "lower-bound observed",
        "MLE_x2": "doubled MLE",
        "MLE_x0.5": "half MLE",
        "anchor_chained": "dataset-derived anchor",
        "anchor_canonical_only": "canonical-class anchor",
        "anchor_gene_pooled": "gene-pooled anchor",
    }.get(policy, policy)


def policy_manuscript_label(policy: str) -> str:
    return {
        "MLE": "Observed-row MLE target",
        "MLE_CI_upper": "Upper-bound observed-row target",
        "MLE_CI_lower": "Lower-bound observed-row target",
        "MLE_x2": "Doubled-MLE target",
        "MLE_x0.5": "Half-MLE target",
        "anchor_chained": "Dataset-derived gene/dyad anchor",
        "anchor_canonical_only": "Dataset-derived canonical-class anchor",
        "anchor_gene_pooled": "Dataset-derived gene-pooled anchor",
    }.get(policy, policy)


def target_rule_short(label: str) -> str:
    return {
        "Upper-bound observed-row target": "Upper-bound\nobserved",
        "Observed-row MLE target": "Observed\nMLE",
        "Lower-bound observed-row target": "Lower-bound\nobserved",
        "Doubled-MLE target": "Doubled\nMLE",
        "Half-MLE target": "Half\nMLE",
        "Dataset-derived gene/dyad anchor": "Dataset-derived\nanchor",
        "Dataset-derived canonical-class anchor": "Canonical-class\nanchor",
        "Dataset-derived gene-pooled anchor": "Gene-pooled\nanchor",
        "ClinVar external-anchor target": "ClinVar\nanchor",
        "Dataset-derived anchor": "Dataset-derived\nanchor",
    }.get(label, label)


def analysis_label(value: str) -> str:
    return "Variant" if value == "variant_level" or value == "variant level" else "Class burden"


def target_family(row: pd.Series) -> str:
    if row.get("granularity") == "class_burden":
        return "class-burden targets"
    policy = str(row.get("policy", ""))
    if policy.startswith("anchor"):
        return "dataset-derived anchors"
    return "observed-row targets"


def family_colors() -> dict[str, str]:
    return {
        "observed-row targets": BLUE,
        "dataset-derived anchors": GREEN,
        "class-burden targets": ORANGE,
    }


def policy_colors() -> dict[str, str]:
    return {
        "MLE": BLUE,
        "MLE_CI_upper": RED,
        "MLE_CI_lower": CYAN,
        "MLE_x2": ORANGE,
        "MLE_x0.5": GREY,
        "anchor_chained": GREEN,
        "anchor_canonical_only": PURPLE,
        "anchor_gene_pooled": "#8A6E2F",
    }


def policy_markers() -> dict[str, str]:
    return {
        "MLE": "o",
        "MLE_CI_upper": "s",
        "MLE_CI_lower": "v",
        "MLE_x2": "D",
        "MLE_x0.5": "P",
        "anchor_chained": "X",
        "anchor_canonical_only": "<",
        "anchor_gene_pooled": ">",
    }


def style_axis(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#9FB3C8")
    ax.spines["bottom"].set_color("#9FB3C8")
    ax.tick_params(colors="#334E68", labelsize=8)


def add_panel_label(ax: plt.Axes, label: str, title: str) -> None:
    ax.text(
        -0.02,
        1.04,
        label,
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=11,
        fontweight="bold",
        color=INK,
    )
    ax.text(
        0.10,
        1.04,
        title,
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=9.2,
        color=INK,
    )


def strip_trailing_whitespace(path: Path) -> None:
    cleaned = "\n".join(line.rstrip() for line in path.read_text().splitlines())
    path.write_text(f"{cleaned}\n")


def save_figure(fig: plt.Figure, path: Path) -> None:
    ensure_out(path.parent)
    # Materialize locator-generated ticks before enforcing the floor.
    fig.canvas.draw()
    for item in fig.findobj(match=Text):
        if item.get_visible() and item.get_text():
            item.set_fontsize(max(PUBLICATION_MIN_FONT_PT, item.get_fontsize()))
    fig.canvas.draw()
    min_font = min(
        item.get_fontsize() for item in fig.findobj(match=Text)
        if item.get_visible() and item.get_text()
    )
    fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    record_figure_text(fig, path)
    # Use the actual 300-dpi PNG used by manuscript export, not an estimate
    # from the interactive canvas, whose font metrics may differ slightly.
    with Image.open(path) as rendered:
        saved_width = rendered.width / 300
    _RENDER_TYPOGRAPHY[path.as_posix()] = {
        "minimum_native_font_pt": min_font,
        "saved_width_inches": saved_width,
        "minimum_font_at_5_833_inches_pt": min_font * 5.833 / saved_width,
        "minimum_font_at_6_5_inches_pt": min_font * 6.5 / saved_width,
    }
    svg_path = path.with_suffix(".svg")
    with matplotlib.rc_context({"svg.hashsalt": "ps4lr-main-figures-v1"}):
        fig.savefig(svg_path, bbox_inches="tight", facecolor="white", metadata={"Date": None})
    strip_trailing_whitespace(svg_path)
    plt.close(fig)


def write_render_metadata(path: Path, figure_number: int, *, generated_sources: list[Path] | None = None) -> None:
    spec = FIGURE_METADATA[figure_number]
    svg_path = path.with_suffix(".svg")
    generated_sources = generated_sources or []
    data_sources = [*spec["data_sources"], *(source.as_posix() for source in generated_sources)]
    with Image.open(path) as image:
        width_px, height_px = image.size
    panels = []
    for panel in spec["panels"]:
        normalized_panel = dict(panel)
        normalized_panel.setdefault("plot_type", spec["plot_types"][0])
        normalized_panel.setdefault("x", normalized_panel.get("x_variable"))
        normalized_panel.setdefault("y", normalized_panel.get("y_variable"))
        normalized_panel.setdefault(
            "foreground_definition",
            normalized_panel.get("highlighted_subset", "panel-specific foreground subset"),
        )
        normalized_panel.setdefault(
            "background_definition",
            "remaining eligible source rows or reference geometry for the panel",
        )
        panels.append(normalized_panel)
    payload = {
        "schema_id": RENDER_SCHEMA_ID,
        "figure": f"Figure {figure_number}",
        "message": spec["message"],
        "caption_title": spec["caption_title"],
        "caption_file": CAPTION_FILE.as_posix(),
        "style_guide": STYLE_GUIDE.as_posix(),
        "plot_types": spec["plot_types"],
        "forbidden_encodings_used": False,
        "axis_labels_checked": True,
        "internal_title": False,
        "table_duplication_ban_checked": True,
        "analysis_run": "full_panel_stage8" if figure_number in {1, 3, 4, 5} else "simulation",
        "counting_unit": ("policy-row evaluation" if figure_number in {1, 3, 4, 5} else "simulation cell"),
        "primary_outcome": (
            "tavtigian_tier_change" if figure_number in {1, 3, 4, 5} else "tier disagreement probability"
        ),
        "threshold_convention_id": THRESHOLD_CONVENTION_ID,
        "data_sources": data_sources,
        "data_source_hashes": {
            source: sha256_file(Path(source)) if Path(source).is_file() else None
            for source in data_sources
        },
        "axis_label_locks": spec.get("axis_label_locks", {}),
        "lr_axis_labels": spec.get("lr_axis_labels", []),
        "threshold_cutpoints": spec.get("threshold_cutpoints", []),
        "display_constraints": spec.get("display_constraints", {}),
        "generated_artifacts": [source.as_posix() for source in generated_sources],
        "visibility_standards": {
            "publication_typography": _RENDER_TYPOGRAPHY.get(path.as_posix(), {}),
            "foreground_visible_at_50_percent": "manual_review_required",
            "open_marker_linewidth_min_pt": 1.3,
            "background_alpha_max": 0.15,
            "grayscale_colorblind_check": "manual_review_required",
        },
        "panels": panels,
        "outputs": {
            "png": {
                "path": path.as_posix(),
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
                "width_px": width_px,
                "height_px": height_px,
            },
            "svg": {
                "path": svg_path.as_posix(),
                "sha256": sha256_file(svg_path),
                "bytes": svg_path.stat().st_size,
            },
        },
    }
    write_json(path.with_suffix(".render.json"), payload)


def fixed_endpoint_probability(n1: float, n2: float, n: float, target_or: float) -> float:
    # Figure geometry must use the same exact-x=1 branch and stable quadratic
    # root as the scorer; the figure is not a separate implementation.
    try:
        return shared_fixed_boundary_x(target_or, int(n1), int(n2), int(n))
    except ValueError:
        return np.nan


def implemented_target_probability(n1: float, n2: float, n: float, a: float, target_or: float) -> float:
    denominator = target_or * (n1 - a) + n2 - n + a
    if denominator <= 0:
        return np.nan
    return target_or * (n1 - a) / denominator


def row_or_hat(row: pd.Series) -> float:
    a = float(row["a"])
    b = float(row["b"])
    n1 = float(row["N1"])
    n2 = float(row["N2"])
    if a <= 0 or b <= 0 or a >= n1 or b >= n2:
        return np.nan
    return (a / (n1 - a)) / (b / (n2 - b))


def load_empirical_rows() -> pd.DataFrame:
    df = pd.read_csv(DECOMPOSITION_ROWS, low_memory=False).copy()
    df = df[df["run"] == "full_panel_stage8"].copy()
    df = df[~df["policy"].isin({"anchor_canonical_only", "anchor_gene_pooled"})].copy()
    df["tier_implemented"] = tier_from_ep(df["S_PP_EP"].to_numpy(dtype=float))
    df["tier_fixed"] = tier_from_ep(df["S_FF_EP"].to_numpy(dtype=float))
    df["tier_delta"] = df["tier_implemented"] - df["tier_fixed"]
    df["tier_flip_bool"] = df["tier_delta"] != 0
    df["n"] = df["a"] + df["b"]
    df["N"] = df["N1"] + df["N2"]
    df["pi"] = df["N1"] / df["N"]
    df["identity_x"] = -(df["a"] - (df["n"] * df["pi"]))
    df["p_impl_1"] = (df["N1"] - df["a"]) / (df["N"] - df["n"])
    df["identity_y"] = (df["N"] - df["n"]) * (df["p_impl_1"] - df["pi"])
    df["or_hat"] = df.apply(row_or_hat, axis=1)
    df["target_gap_log2"] = np.log2(df["target_or"] / df["or_hat"])
    df["log10_lr_fixed"] = df["S_FF_log10_LR"]
    df["log10_lr_implemented"] = df["S_PP_log10_LR"]
    df["threshold_proximity"] = np.min(
        np.abs(df["log10_lr_fixed"].to_numpy()[:, None] - np.log10(SIGNED_THRESHOLDS)[None, :]),
        axis=1,
    )
    df["target_family"] = df.apply(target_family, axis=1)
    df["p_fixed_x"] = [
        fixed_endpoint_probability(n1, n2, n, x)
        for n1, n2, n, x in zip(df["N1"], df["N2"], df["n"], df["target_or"], strict=True)
    ]
    df["p_impl_x"] = [
        implemented_target_probability(n1, n2, n, a, x)
        for n1, n2, n, a, x in zip(df["N1"], df["N2"], df["n"], df["a"], df["target_or"], strict=True)
    ]
    df["target_endpoint_displacement"] = df["p_impl_x"] - df["p_fixed_x"]
    df["delta_target"] = df["S_PF_EP"] - df["S_FF_EP"]
    df["delta_comp"] = df["S_PP_EP"] - df["S_PF_EP"]
    df["delta_total"] = df["S_PP_EP"] - df["S_FF_EP"]
    denom = df["delta_target"].abs() + df["delta_comp"].abs()
    df["component_balance"] = np.where(denom > 0, df["delta_target"].abs() / denom, np.nan)
    return df


def generated_identity_lattice() -> pd.DataFrame:
    design = pd.read_csv(SWEEP_DECISION_TABLE)[["grid_id", "N1", "N2", "n"]].drop_duplicates()
    records: list[dict[str, float | str]] = []
    for row in design.itertuples(index=False):
        n1 = int(row.N1)
        n2 = int(row.N2)
        n = int(row.n)
        total = n1 + n2
        pi = n1 / total
        lo = max(0, n - n2)
        hi = min(n, n1)
        for a in range(lo, hi + 1):
            x_val = -(a - (n * pi))
            p_impl = (n1 - a) / (total - n)
            y_val = (total - n) * (p_impl - pi)
            records.append({"grid_id": row.grid_id, "n": n, "a": a, "identity_x": x_val, "identity_y": y_val})
    return pd.DataFrame.from_records(records)


def robust_symmetric_limit(values: pd.Series | np.ndarray, quantile: float = 0.995) -> float:
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return 1.0
    return max(1.0, float(np.nanquantile(np.abs(arr), quantile)) * 1.08)


def render_figure_1(out: Path) -> Path:
    path = out / "figure1_endpoint_identity_displacement.png"
    empirical = load_empirical_rows()
    lattice = generated_identity_lattice()
    usable = empirical[
        np.isfinite(empirical["target_gap_log2"]) & np.isfinite(empirical["target_endpoint_displacement"])
    ]

    fig = plt.figure(figsize=(PUBLICATION_WIDTH_IN, 7.1))
    gs = gridspec.GridSpec(2, 2, figure=fig, height_ratios=[1.0, 0.95],
                          left=0.13, right=0.97, top=0.91, bottom=0.18,
                          hspace=0.70, wspace=0.48)

    ax_a = fig.add_subplot(gs[0, 0])
    add_panel_label(ax_a, "A", "Generated carrier-count\noutcomes")
    for grid_id, color, label in [("balanced", BLUE, "Grid A"), ("imbalanced", ORANGE, "Grid B")]:
        sub = lattice[lattice["grid_id"] == grid_id]
        ax_a.scatter(sub["identity_x"], sub["identity_y"], s=5, alpha=0.14, color=color, label=label, rasterized=True)
    lim = robust_symmetric_limit(lattice[["identity_x", "identity_y"]].to_numpy().ravel())
    ax_a.plot([-lim, lim], [-lim, lim], color=MUTED, lw=1.1, linestyle="--", label="identity y = x")
    ax_a.set_xlim(-lim, lim)
    ax_a.set_ylim(-lim, lim)
    ax_a.set_xlabel("Centered case-carrier signal\n" + r"$-(a-n\pi)$", fontsize=9)
    ax_a.set_ylabel("Scaled comparator displacement\n" + r"$(N-n)\{p_{\rm impl}(1)-\pi\}$", fontsize=9)
    ax_a.legend(frameon=False, fontsize=8, loc="upper left")
    ax_a.grid(color=GRID, linewidth=0.7)
    style_axis(ax_a)

    ax_b = fig.add_subplot(gs[0, 1])
    add_panel_label(ax_b, "B", "Empirical rows:\nsame identity")
    ok = empirical[np.isfinite(empirical["identity_x"]) & np.isfinite(empirical["identity_y"])]
    lim = robust_symmetric_limit(ok[["identity_x", "identity_y"]].to_numpy().ravel())
    concord = ok[~ok["tier_flip_bool"]]
    discord = ok[ok["tier_flip_bool"]]
    ax_b.scatter(concord["identity_x"], concord["identity_y"], s=8, alpha=0.09, color="#9BB7D4", rasterized=True)
    ax_b.scatter(
        discord["identity_x"],
        discord["identity_y"],
        s=46,
        facecolors="none",
        edgecolors=RED,
        linewidths=1.35,
        rasterized=True,
    )
    ax_b.plot([-lim, lim], [-lim, lim], color=MUTED, lw=1.1, linestyle="--")
    if len(discord):
        target = discord.iloc[len(discord) // 2]
        ax_b.annotate(
            "tier disagreement",
            xy=(target["identity_x"], target["identity_y"]),
            xytext=(-0.88 * lim, 0.70 * lim),
            arrowprops={"arrowstyle": "->", "color": RED, "lw": 1.1},
            fontsize=8.5,
            color=RED,
        )
    ax_b.text(0.95, 0.05, "pale = concordant", ha="right", transform=ax_b.transAxes, fontsize=8.2, color=MUTED)
    ax_b.set_xlim(-lim, lim)
    ax_b.set_ylim(-lim, lim)
    ax_b.set_xlabel("Centered case-carrier signal\n" + r"$-(a-n\pi)$", fontsize=9)
    ax_b.set_ylabel("Scaled comparator displacement\n" + r"$(N-n)\{p_{\rm impl}(1)-\pi\}$", fontsize=9)
    ax_b.grid(color=GRID, linewidth=0.7)
    style_axis(ax_b)

    ax_c = fig.add_subplot(gs[1, :])
    add_panel_label(ax_c, "C", "Pathogenic-enrichment-cutoff shift")
    colors = family_colors()
    for family, color in colors.items():
        sub = usable[usable["target_family"] == family]
        ax_c.scatter(
            sub["target_gap_log2"].clip(-5, 5),
            sub["target_endpoint_displacement"],
            s=9,
            alpha=0.14,
            color=color,
            label=family,
            rasterized=True,
        )
    discord = usable[usable["tier_flip_bool"]]
    ax_c.scatter(
        discord["target_gap_log2"].clip(-5, 5),
        discord["target_endpoint_displacement"],
        s=42,
        facecolors="none",
        edgecolors=RED,
        linewidths=1.4,
        label="tier disagreement",
        rasterized=True,
    )
    ax_c.axhline(0, color=MUTED, lw=1.0, linestyle="--")
    ax_c.axvline(0, color=MUTED, lw=1.0, linestyle="--")
    y_values = np.asarray(usable["target_endpoint_displacement"], dtype=float)
    y_values = y_values[np.isfinite(y_values)]
    y_lim = max(0.04, float(np.nanquantile(np.abs(y_values), 0.985)) * 1.10)
    ax_c.set_ylim(-y_lim, y_lim)
    ax_c.text(
        0.01, 0.04, "98.5% absolute-displacement display limit", transform=ax_c.transAxes, fontsize=8, color=MUTED
    )
    ax_c.set_xlim(-5, 5)
    ax_c.set_xlabel(
        "Target gap: target OR relative to observed OR\n" + r"$D_{\rm obs}=\log_2(x/\widehat{OR}_{\rm row})$",
        fontsize=9,
    )
    ax_c.set_ylabel(
        "Pathogenic-enrichment-cutoff shift\n"
        + r"$p_{\rm impl}(x)-p_{\rm fixed}(x)$",
        fontsize=9,
    )
    ax_c.legend(
        frameon=False, fontsize=8.4, ncol=2, loc="upper center",
        bbox_to_anchor=(0.5, -0.42), borderaxespad=0,
    )
    ax_c.grid(color=GRID, linewidth=0.7)
    style_axis(ax_c)

    save_figure(fig, path)
    write_render_metadata(path, 1)
    return path


def pivot_heatmap(
    df: pd.DataFrame,
    value: str,
    grid_id: str,
    *,
    truth: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    subset = df[(df["grid_id"] == grid_id) & (df["truth"] == truth)].copy()
    x_values = np.sort(subset["x"].unique())
    n_values = np.sort(subset["n"].unique())
    pivot = subset.pivot(index="n", columns="x", values=value).reindex(index=n_values, columns=x_values)
    return pivot.to_numpy(), x_values, n_values


def render_heatmap_panel(
    ax: plt.Axes,
    data: np.ndarray,
    x_values: np.ndarray,
    n_values: np.ndarray,
    *,
    title: str,
    cmap: LinearSegmentedColormap,
    norm: BoundaryNorm,
    top: dict[str, Any] | None,
) -> Any:
    im = ax.imshow(data, origin="lower", aspect="auto", cmap=cmap, norm=norm)
    ax.text(
        0.03,
        0.97,
        title,
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=8.2,
        color=INK,
        bbox={"boxstyle": "round,pad=0.22", "facecolor": "white", "edgecolor": "#D9E2EC", "alpha": 0.92},
    )
    ax.contour(data, levels=[0.02, 0.05, 0.10, 0.20], colors="white", linewidths=0.65, alpha=0.78)
    ax.set_xlabel("Target odds-ratio x", fontsize=8)
    ax.set_ylabel("Carrier count n", fontsize=8)
    xticks = np.linspace(0, len(x_values) - 1, 5).round().astype(int)
    yticks = np.linspace(0, len(n_values) - 1, 5).round().astype(int)
    ax.set_xticks(xticks, [f"{x_values[i]:.1f}" for i in xticks], fontsize=7)
    ax.set_yticks(yticks, [str(int(n_values[i])) for i in yticks], fontsize=7)
    if top:
        coords = top["coords"]
        x_idx = int(np.argmin(np.abs(x_values - float(coords["x"]))))
        y_idx = int(np.argmin(np.abs(n_values - int(coords["n"]))))
        ax.scatter([x_idx], [y_idx], s=130, facecolors="none", edgecolors=INK, linewidths=2.0)
        # Blank right-hand space preserves the maximum marker and heatmap data.
        text_x = 0.52
        text_y = 0.63
        ax.text(
            text_x,
            text_y,
            f"max {top['percent_1dp']}\nn={coords['n']}, x={coords['x_display']}",
            transform=ax.transAxes,
            fontsize=8.2,
            color=INK,
            bbox={"boxstyle": "round,pad=0.25", "facecolor": "white", "edgecolor": "#BCCCDC"},
        )
    return im


def render_figure_2(out: Path) -> Path:
    path = out / "figure2_simulation_failure_space_geometry.png"
    df = pd.read_csv(EXACT_ATLAS)

    def top_cell(*, grid_id: str, truth: str) -> dict[str, Any]:
        subset = df[(df["grid_id"] == grid_id) & (df["truth"] == truth)]
        row = subset.loc[subset["pr_tier_plug_gt_fixed"].idxmax()]
        value = float(row["pr_tier_plug_gt_fixed"])
        return {
            "coords": {
                "n": int(row["n"]),
                "x": float(row["x"]),
                "x_display": f"{float(row['x']):g}",
            },
            "percent_1dp": f"{100 * value:.1f}%",
        }

    cmap = LinearSegmentedColormap.from_list(
        "failure_bins", ["#F7FAFC", "#DDEBF7", "#9ECAE1", "#4292C6", "#08519C", "#08306B"]
    )
    boundaries = [0, 0.005, 0.02, 0.05, 0.10, 0.20, 0.40]
    norm = BoundaryNorm(boundaries, cmap.N, clip=True)

    fig = plt.figure(figsize=(PUBLICATION_WIDTH_IN, 7.2))
    gs = gridspec.GridSpec(2, 2, figure=fig, left=0.12, right=0.97,
                          top=0.93, bottom=0.23, hspace=0.55, wspace=0.42)

    ax_a = fig.add_subplot(gs[0, 0])
    add_panel_label(ax_a, "A", "Target boundary")
    data, xs, ns = pivot_heatmap(
        df,
        "pr_tier_plug_gt_fixed",
        "balanced_10k",
        truth="alt_fixed",
    )
    im = render_heatmap_panel(
        ax_a,
        data,
        xs,
        ns,
        title=r"Grid A; $p=p_{\rm fixed}(x)$",
        cmap=cmap,
        norm=norm,
        top=top_cell(grid_id="balanced_10k", truth="alt_fixed"),
    )

    ax_b = fig.add_subplot(gs[0, 1])
    add_panel_label(ax_b, "B", "Neutral boundary")
    data_b, xs_b, ns_b = pivot_heatmap(
        df,
        "pr_tier_plug_gt_fixed",
        "balanced_10k",
        truth="null_pi",
    )
    render_heatmap_panel(
        ax_b,
        data_b,
        xs_b,
        ns_b,
        title=r"Grid A; $p=\pi$",
        cmap=cmap,
        norm=norm,
        top=top_cell(grid_id="balanced_10k", truth="null_pi"),
    )

    ax_c = fig.add_subplot(gs[1, 0])
    add_panel_label(ax_c, "C", "Imbalanced design")
    data_c, xs_c, ns_c = pivot_heatmap(
        df,
        "pr_tier_plug_gt_fixed",
        "imbalance_1_4_10k",
        truth="alt_fixed",
    )
    render_heatmap_panel(
        ax_c,
        data_c,
        xs_c,
        ns_c,
        title=r"1:4 design; $p=p_{\rm fixed}(x)$",
        cmap=cmap,
        norm=norm,
        top=top_cell(grid_id="imbalance_1_4_10k", truth="alt_fixed"),
    )
    cbar_ax = fig.add_axes([0.15, 0.10, 0.75, 0.025])
    cbar = fig.colorbar(im, cax=cbar_ax, orientation="horizontal", boundaries=boundaries)
    cbar.ax.set_xlabel("Probability of upward tier disagreement (A–C)", fontsize=8.4)
    cbar.ax.tick_params(labelsize=7)

    ax_d = fig.add_subplot(gs[1, 1])
    add_panel_label(ax_d, "D", "Top-cell geometry")
    long_rows = []
    for regime, truth, color in [
        ("target-boundary", "alt_fixed", BLUE),
        ("neutral-boundary", "null_pi", ORANGE),
    ]:
        sub = (
            df[(df["truth"] == truth) & (df["pr_tier_plug_gt_fixed"] > 0)].nlargest(350, "pr_tier_plug_gt_fixed").copy()
        )
        sub["regime"] = regime
        sub["probability"] = sub["pr_tier_plug_gt_fixed"]
        sub["color"] = color
        long_rows.append(sub)
    geom = pd.concat(long_rows, ignore_index=True)
    for regime, color in [("target-boundary", BLUE), ("neutral-boundary", ORANGE)]:
        sub = geom[geom["regime"] == regime]
        sizes = 20 + 1100 * np.sqrt(sub["probability"])
        ax_d.scatter(
            sub["x"],
            sub["n"],
            s=sizes,
            color=color,
            alpha=0.34,
            label=regime,
            edgecolors="white",
            linewidths=0.25,
            rasterized=True,
        )
    ax_d.set_xscale("log")
    ax_d.set_yscale("log")
    ax_d.set_xlim(1.0, 24)
    ax_d.set_ylim(4.5, 1100)
    ax_d.set_xlabel("Target odds-ratio x", fontsize=9)
    ax_d.set_ylabel("Carrier count n", fontsize=9)
    ax_d.grid(color=GRID, linewidth=0.7, which="both")
    ax_d.text(3.7, 7.4, "sparse carriers;\nhigher target OR", fontsize=8.4, color=BLUE)
    ax_d.text(1.12, 48, "more carriers;\nnear-neutral OR", fontsize=8.4, color=ORANGE)
    ax_d.legend(frameon=False, fontsize=8.4, loc="upper right", handlelength=0.9)
    style_axis(ax_d)

    save_figure(fig, path)
    write_render_metadata(path, 2)
    return path


def render_target_rule_tile(ax: plt.Axes) -> None:
    rows = load_json(TARGET_RULE_TABLE)["rows"]
    ordered = [
        "Upper-bound observed-row target",
        "Observed-row MLE target",
        "Lower-bound observed-row target",
        "Doubled-MLE target",
        "Half-MLE target",
        "Dataset-derived gene/dyad anchor",
        "ClinVar external-anchor target",
    ]
    levels = ["variant level", "class-burden level"]
    lookup = {(row["target_rule"], row["analysis_level"]): row for row in rows}
    matrix = np.full((len(ordered), len(levels)), np.nan)
    labels: dict[tuple[int, int], str] = {}
    for i, rule in enumerate(ordered):
        for j, level in enumerate(levels):
            row = lookup[(rule, level)]
            if row["estimable"]:
                matrix[i, j] = 100 * float(row["fraction_disagree"])
                labels[(i, j)] = f"{row['n_disagree']}/{row['n_admissible']}"
            else:
                labels[(i, j)] = "not est."
    cmap = LinearSegmentedColormap.from_list("tile", ["#F7FAFC", "#DDEBF7", "#9ECAE1", "#3182BD", "#08519C"])
    im = ax.imshow(np.nan_to_num(matrix), cmap=cmap, vmin=0, vmax=16, aspect="auto")
    ax.set_xticks(range(len(levels)), ["Variant", "Class\nburden"], fontsize=8.4)
    ax.set_yticks(range(len(ordered)), ["Upper bound", "Observed MLE", "Lower bound", "Doubled MLE",
                                       "Half MLE", "Dataset anchor", "ClinVar anchor"], fontsize=8.4)
    for i in range(len(ordered)):
        for j in range(len(levels)):
            color = "white" if np.nan_to_num(matrix[i, j]) > 9 else INK
            ax.text(j, i, labels[(i, j)], ha="center", va="center", fontsize=8.4, color=color)
    ax.set_xticks(np.arange(-0.5, len(levels), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(ordered), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1)
    ax.tick_params(which="minor", bottom=False, left=False)
    cbar = plt.colorbar(im, ax=ax, orientation="horizontal", shrink=0.95, pad=0.26, fraction=0.055)
    cbar.ax.set_xlabel("% disagreement", fontsize=8.4)
    cbar.ax.tick_params(labelsize=8.4)


def render_figure_3(out: Path) -> Path:
    path = out / "figure3_empirical_vulnerability_landscape.png"
    df = load_empirical_rows()
    df = df[np.isfinite(df["target_gap_log2"]) & np.isfinite(df["threshold_proximity"])].copy()
    fig = plt.figure(figsize=(PUBLICATION_WIDTH_IN, 7.5))
    gs = gridspec.GridSpec(
        2, 2, figure=fig, width_ratios=[1.0, 1.10], height_ratios=[1.0, 1.0],
        left=0.13, right=0.97, top=0.94, bottom=0.13, hspace=0.54, wspace=0.90
    )

    ax_a = fig.add_subplot(gs[0, :])
    add_panel_label(ax_a, "A", "Target gap by threshold proximity")
    concord = df[~df["tier_flip_bool"]]
    discord = df[df["tier_flip_bool"]]
    ax_a.axvspan(0, 1.5, ymin=0, ymax=0.24, color="#FFF0D9", alpha=0.78, zorder=0)
    ax_a.annotate("tier-change zone", xy=(0.58, 0.10), xycoords="axes fraction",
                  xytext=(0.67, 0.43), textcoords="axes fraction", fontsize=8.4, color=INK,
                  arrowprops={"arrowstyle": "->", "color": INK, "lw": 0.9})
    ax_a.scatter(
        concord["target_gap_log2"].clip(-5, 5),
        concord["threshold_proximity"].clip(0, 1.2),
        s=10,
        color="#A7B7C8",
        alpha=0.10,
        edgecolors="none",
        rasterized=True,
    )
    variant_dis = discord[discord["granularity"] == "variant_level"]
    burden_dis = discord[discord["granularity"] == "class_burden"]
    ax_a.scatter(
        variant_dis["target_gap_log2"].clip(-5, 5),
        variant_dis["threshold_proximity"].clip(0, 1.2),
        s=50,
        marker="o",
        facecolors="none",
        edgecolors=RED,
        linewidths=1.4,
        rasterized=True,
    )
    ax_a.scatter(
        burden_dis["target_gap_log2"].clip(-5, 5),
        burden_dis["threshold_proximity"].clip(0, 1.2),
        s=58,
        marker="^",
        facecolors="none",
        edgecolors=ORANGE,
        linewidths=1.4,
        rasterized=True,
    )
    ax_a.axvline(0, color=MUTED, lw=1.0, linestyle="--")
    ax_a.axhline(0.15, color=ORANGE, lw=1.0, linestyle="--")
    ax_a.annotate(
        "variant-level\ntier disagreement",
        xy=(0.28, 0.22),
        xycoords="axes fraction",
        xytext=(0.05, 0.88),
        textcoords="axes fraction",
        arrowprops={"arrowstyle": "->", "color": RED, "lw": 1.1},
        fontsize=8.6,
        color=RED,
    )
    ax_a.annotate(
        "class-burden\ntier disagreement",
        xy=(0.72, 0.23),
        xycoords="axes fraction",
        xytext=(0.58, 0.88),
        textcoords="axes fraction",
        arrowprops={"arrowstyle": "->", "color": ORANGE, "lw": 1.1},
        fontsize=8.6,
        color=ORANGE,
    )
    ax_a.text(0.03, 0.43, "pale = concordant", transform=ax_a.transAxes, fontsize=8.4, color=MUTED)
    ax_a.set_xlim(-5, 5)
    ax_a.set_ylim(0, 1.2)
    ax_a.set_xlabel(
        "Target gap: target OR relative to observed OR\n" + r"$D_{\rm obs}=\log_2(x/\widehat{OR}_{\rm row})$",
        fontsize=9,
    )
    ax_a.set_ylabel(
        "Distance to nearest Tavtigian cutpoint\n" + r"$\min_c|\log_{10}(LR_{\rm fixed})-\log_{10}(c)|$", fontsize=9
    )
    ax_a.grid(color=GRID, linewidth=0.7)
    style_axis(ax_a)

    ax_b = fig.add_subplot(gs[1, 0])
    add_panel_label(ax_b, "B", "Tier-change-zone\nzoom")
    zoom = df[(df["target_gap_log2"].between(-0.25, 2.0)) & (df["threshold_proximity"].between(0, 0.30))].copy()
    zoom_concord = zoom[~zoom["tier_flip_bool"]]
    zoom_variant = zoom[zoom["tier_flip_bool"] & (zoom["granularity"] == "variant_level")]
    zoom_burden = zoom[zoom["tier_flip_bool"] & (zoom["granularity"] == "class_burden")]
    ax_b.axvspan(0, 1.5, color="#FFF0D9", alpha=0.75, zorder=0)
    ax_b.axhspan(0, 0.15, color="#EEF7F2", alpha=0.72, zorder=0)
    ax_b.scatter(
        zoom_concord["target_gap_log2"],
        zoom_concord["threshold_proximity"],
        s=12,
        color="#A7B7C8",
        alpha=0.12,
        edgecolors="none",
        rasterized=True,
    )
    ax_b.scatter(
        zoom_variant["target_gap_log2"],
        zoom_variant["threshold_proximity"],
        s=56,
        marker="o",
        facecolors="none",
        edgecolors=RED,
        linewidths=1.4,
        rasterized=True,
    )
    ax_b.scatter(
        zoom_burden["target_gap_log2"],
        zoom_burden["threshold_proximity"],
        s=64,
        marker="^",
        facecolors="none",
        edgecolors=ORANGE,
        linewidths=1.4,
        rasterized=True,
    )
    ax_b.axvline(0, color=MUTED, lw=0.9, linestyle="--")
    ax_b.axhline(0.15, color=ORANGE, lw=0.9, linestyle="--")
    ax_b.set_xlim(-0.25, 2.0)
    ax_b.set_ylim(0, 0.30)
    ax_b.set_xlabel("Target gap", fontsize=8)
    ax_b.set_ylabel("Cutpoint distance", fontsize=8)
    ax_b.grid(color=GRID, linewidth=0.65)
    style_axis(ax_b)

    ax_c = fig.add_subplot(gs[1, 1])
    add_panel_label(ax_c, "C", "Target-rule\ncontext")
    render_target_rule_tile(ax_c)

    save_figure(fig, path)
    write_render_metadata(path, 3)
    return path


def render_figure_4(out: Path) -> Path:
    path = out / "figure4_endpoint_decomposition_phase_plane.png"
    df = load_empirical_rows()
    dis = df[df["tier_flip_bool"] & np.isfinite(df["delta_comp"]) & np.isfinite(df["delta_target"])].copy()
    colors = policy_colors()
    markers = policy_markers()
    size_scale = 52 + 680 * (dis["delta_total"].abs() / max(dis["delta_total"].abs().max(), 1e-9))

    fig = plt.figure(figsize=(PUBLICATION_WIDTH_IN, 8.0))
    gs = gridspec.GridSpec(2, 1, figure=fig, height_ratios=[1.15, 0.85],
                          left=0.16, right=0.97, top=0.94, bottom=0.20, hspace=0.52)

    ax_a = fig.add_subplot(gs[0, 0])
    add_panel_label(ax_a, "A", "Four-way cutoff-effect decomposition")
    for policy, color in colors.items():
        marker = markers[policy]
        for granularity in ("variant_level", "class_burden"):
            sub = dis[(dis["policy"] == policy) & (dis["granularity"] == granularity)]
            if len(sub) == 0:
                continue
            sizes = size_scale.loc[sub.index]
            is_variant = granularity == "variant_level"
            ax_a.scatter(
                sub["delta_comp"],
                sub["delta_target"],
                s=sizes,
                marker=marker,
                facecolors=color if is_variant else "none",
                edgecolors=color,
                alpha=0.62 if is_variant else 0.82,
                linewidths=0.55 if is_variant else 1.35,
                label=f"{policy_label(policy)}; {analysis_label(granularity)}",
                rasterized=True,
            )
    lim = robust_symmetric_limit(dis[["delta_comp", "delta_target"]].to_numpy().ravel(), quantile=0.995)
    ax_a.plot([-lim, lim], [0, 0], color=MUTED, lw=1.0, linestyle="--")
    ax_a.plot([0, 0], [-lim, lim], color=MUTED, lw=1.0, linestyle="--")
    ax_a.plot([-lim, lim], [-lim, lim], color=MUTED, lw=0.9, linestyle="--")
    ax_a.text(
        lim * 0.35,
        lim * 0.08,
        "observed-row MLE:\ncomparator dominated",
        fontsize=8.8,
        color=PURPLE,
    )
    ax_a.text(
        lim * -0.88,
        lim * 0.60,
        "doubled-MLE / anchors:\ntarget dominated",
        fontsize=8.8,
        color=GREEN,
    )
    ax_a.text(lim * 0.57, lim * 0.63, "upper-bound:\nmixed", fontsize=8.8, color=MUTED, rotation=30)
    ax_a.set_xlim(-lim, lim)
    ax_a.set_ylim(-lim, lim)
    ax_a.set_xlabel(
        "Lower-OR comparator contribution\n"
        + r"$\Delta_{\rm comp}=EP_{PP}-EP_{PF}$",
        fontsize=9,
    )
    ax_a.set_ylabel(
        "Pathogenic-enrichment contribution\n"
        + r"$\Delta_{\rm target}=EP_{PF}-EP_{FF}$",
        fontsize=9,
    )
    ax_a.text(
        0.02,
        0.02,
        "filled = variant; open = class burden",
        transform=ax_a.transAxes,
        fontsize=7.5,
        color=MUTED,
    )
    ax_a.grid(color=GRID, linewidth=0.7)
    style_axis(ax_a)

    ax_b = fig.add_subplot(gs[1, 0])
    add_panel_label(ax_b, "B", "Component balance by target gap")
    for policy, color in colors.items():
        sub = dis[
            (dis["policy"] == policy) & np.isfinite(dis["component_balance"]) & np.isfinite(dis["target_gap_log2"])
        ]
        if len(sub) == 0:
            continue
        ax_b.scatter(
            sub["target_gap_log2"].clip(-5, 5),
            sub["component_balance"],
            s=44 + 280 * (sub["delta_total"].abs() / max(dis["delta_total"].abs().max(), 1e-9)),
            marker=markers[policy],
            color=color,
            alpha=0.55,
            edgecolors=INK,
            linewidths=0.25,
            label=policy_label(policy),
            rasterized=True,
        )
    ax_b.axhline(0.5, color=MUTED, lw=0.9, linestyle="--")
    ax_b.axvline(0, color=MUTED, lw=1.0, linestyle="--")
    ax_b.set_xlim(-5, 5)
    ax_b.set_ylim(-0.05, 1.05)
    ax_b.set_xlabel(
        "Target gap: target OR relative to observed OR\n" + r"$D_{\rm obs}=\log_2(x/\widehat{OR}_{\rm row})$",
        fontsize=9,
    )
    ax_b.set_ylabel(
        "Pathogenic-enrichment share\n"
        + r"$|\Delta_{\rm target}|/(|\Delta_{\rm target}|+|\Delta_{\rm comp}|)$",
        fontsize=8.5,
    )
    ax_b.text(
        -4.7,
        0.09,
        "lower-OR comparator heavy",
        fontsize=8,
        color=PURPLE,
    )
    ax_b.text(
        -4.7,
        0.91,
        "pathogenic enrichment heavy",
        fontsize=8,
        color=GREEN,
    )
    ax_b.grid(color=GRID, linewidth=0.7)
    ax_b.legend(frameon=False, fontsize=8.4, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.42))
    style_axis(ax_b)

    save_figure(fig, path)
    write_render_metadata(path, 4)
    return path


FIGURE5_COLUMNS = (
    ("below_at_observed", "target below / at\nobserved OR"),
    ("just_above_observed", "target just above\nobserved OR"),
    ("far_above_observed", "target far above\nobserved OR"),
)
FIGURE5_ROWS = (
    ("near_cutpoint", "near Tavtigian\ncutpoint"),
    ("intermediate_distance", "intermediate\ncutpoint distance"),
    ("far_from_cutpoint", "far from\ncutpoint"),
)
FIGURE5_PANEL_LETTERS = {
    (row_key, col_key): chr(ord("A") + row_idx * 3 + col_idx)
    for row_idx, (row_key, _) in enumerate(FIGURE5_ROWS)
    for col_idx, (col_key, _) in enumerate(FIGURE5_COLUMNS)
}
FIGURE5_LOG_CUTPOINTS = np.log10(SIGNED_THRESHOLDS)
# Treat floating-point roundoff at exact one- and two-fold target ratios as equality.
# This tolerance is in log2(target OR / observed OR), for figure grouping only.
FIGURE5_TARGET_GAP_TOLERANCE = 1e-12


def style_shared_lr_axis(ax: plt.Axes, *, show_ticks: bool) -> None:
    ax.set_xscale("log")
    ax.set_xlim(0.002, 500)
    ax.set_ylim(0, 1)
    ax.set_yticks([])
    ax.spines[["left", "right", "top"]].set_visible(False)
    ax.spines["bottom"].set_color("#9FB3C8")
    ax.set_xticks(LR_SCALE_TICKS, LR_SCALE_LABELS)
    ax.tick_params(axis="x", labelsize=8, length=3, labelbottom=show_ticks)
    if show_ticks:
        for tick_label in ax.get_xticklabels():
            tick_label.set_rotation(42)
            tick_label.set_ha("right")
    for tick in LR_SCALE_TICKS:
        ax.plot([tick, tick], [0.24, 0.78], color=GRID, lw=0.85, zorder=0)
    ax.plot([0.002, 500], [0.50, 0.50], color="#BCCCDC", lw=0.9, zorder=0)
    ax.plot([1, 1], [0.15, 0.88], color=MUTED, lw=1.0, linestyle="--", zorder=0)


def style_lr_grid_cell(ax: plt.Axes, *, show_ticks: bool) -> None:
    ax.set_xscale("log")
    ax.set_xlim(FIGURE5_LR_MIN, FIGURE5_LR_MAX)
    ax.set_ylim(0, 1)
    ax.set_yticks([])
    ax.spines[["left", "right", "top"]].set_visible(False)
    ax.spines["bottom"].set_color("#9FB3C8")
    ax.set_xticks(LR_GRID_TICKS, LR_GRID_LABELS)
    ax.tick_params(axis="x", labelsize=8.4, length=3, labelbottom=show_ticks)
    if show_ticks:
        for tick_label in ax.get_xticklabels():
            tick_label.set_rotation(90)
            tick_label.set_va("top")
            tick_label.set_ha("center")
    for tick in LR_SCALE_TICKS:
        ax.axvline(tick, color=GRID, lw=0.72, zorder=0)
    ax.axvline(1, color=MUTED, lw=0.9, linestyle="--", zorder=0)
    ax.axhline(0.08, color="#EFF4F8", lw=0.8, zorder=0)


def figure5_target_placement(row: pd.Series) -> str:
    gap = float(row["target_gap_log2"])
    if gap > 1.0 + FIGURE5_TARGET_GAP_TOLERANCE:
        return "far_above_observed"
    if gap > FIGURE5_TARGET_GAP_TOLERANCE:
        return "just_above_observed"
    return "below_at_observed"


def figure5_threshold_row(distance: float) -> str:
    if distance <= 0.15:
        return "near_cutpoint"
    if distance <= 0.45:
        return "intermediate_distance"
    return "far_from_cutpoint"


def format_lr_from_log10(log10_lr: float) -> str:
    if not np.isfinite(log10_lr):
        return "not available"
    if abs(log10_lr) > 6:
        return f"10^{log10_lr:.2f}"
    return f"{10**log10_lr:.3g}"


def format_target_gap_display(gap: float) -> str:
    """Round only the display, suppressing a misleading negative zero."""
    return f"{0.0 if round(gap, 2) == 0 else gap:.2f}"


def prepare_figure5_grid_rows() -> pd.DataFrame:
    rows = load_empirical_rows().copy()
    rows = rows[rows["scored_variant_class"].isin(CLINICAL_VARIANT_CLASSES)].copy()
    rows = rows[
        np.isfinite(rows["target_gap_log2"])
        & np.isfinite(rows["S_PP_log10_LR"])
        & np.isfinite(rows["S_FF_log10_LR"])
        & np.isfinite(rows["S_PP_EP"])
        & np.isfinite(rows["S_FF_EP"])
    ].copy()
    rows["tier_implemented"] = tier_from_ep(rows["S_PP_EP"].to_numpy(dtype=float))
    rows["tier_fixed"] = tier_from_ep(rows["S_FF_EP"].to_numpy(dtype=float))
    rows["tier_delta"] = rows["tier_implemented"] - rows["tier_fixed"]
    rows["abs_log10_lr_delta"] = (rows["S_PP_log10_LR"] - rows["S_FF_log10_LR"]).abs()
    fixed_log = rows["S_FF_log10_LR"].to_numpy(dtype=float)
    implemented_log = rows["S_PP_log10_LR"].to_numpy(dtype=float)
    rows["threshold_proximity_figure5"] = np.minimum(
        np.min(np.abs(fixed_log[:, None] - FIGURE5_LOG_CUTPOINTS[None, :]), axis=1),
        np.min(np.abs(implemented_log[:, None] - FIGURE5_LOG_CUTPOINTS[None, :]), axis=1),
    )
    rows["figure5_column"] = rows.apply(figure5_target_placement, axis=1)
    rows["figure5_row"] = rows["threshold_proximity_figure5"].map(figure5_threshold_row)
    rows["source_row_key"] = rows["granularity"].astype(str) + ":" + rows["source_row_index"].astype(str)
    return rows


def summarize_figure5_cell(rows: pd.DataFrame, row_key: str, col_key: str) -> dict[str, Any]:
    cell = rows[(rows["figure5_row"] == row_key) & (rows["figure5_column"] == col_key)]
    overcalls = int((cell["tier_delta"] > 0).sum())
    undercalls = int((cell["tier_delta"] < 0).sum())
    return {
        "threshold_proximity_bin": row_key,
        "target_placement_bin": col_key,
        "policy_evaluations": len(cell),
        "unique_source_rows": int(cell["source_row_key"].nunique()),
        "tier_shifts": int((cell["tier_delta"] != 0).sum()),
        "overcalls": overcalls,
        "undercalls": undercalls,
        "assigned_strength_unchanged": int((cell["tier_delta"] == 0).sum()),
    }


def select_figure5_examples(cell: pd.DataFrame, *, max_examples: int = 5) -> pd.DataFrame:
    if cell.empty:
        return cell
    choices: list[pd.DataFrame] = []
    for predicate in (cell["tier_delta"] > 0, cell["tier_delta"] < 0, cell["tier_delta"] == 0):
        subset = cell[predicate].sort_values(
            ["abs_log10_lr_delta", "threshold_proximity_figure5", "source_row_index"],
            ascending=[False, True, True],
            kind="mergesort",
        )
        choices.append(subset.head(1 if predicate.any() and (cell[predicate]["tier_delta"] != 0).any() else 2))
    selected = pd.concat([choice for choice in choices if not choice.empty], axis=0)
    selected = selected[~selected.index.duplicated(keep="first")]
    if len(selected) < max_examples:
        remainder = cell.drop(index=selected.index, errors="ignore").copy()
        remainder["shift_priority"] = (remainder["tier_delta"] != 0).astype(int)
        remainder = remainder.sort_values(
            ["shift_priority", "abs_log10_lr_delta", "threshold_proximity_figure5", "source_row_index"],
            ascending=[False, False, True, True],
            kind="mergesort",
        )
        selected = pd.concat([selected, remainder.head(max_examples - len(selected))], axis=0)
    return selected.head(max_examples)


def figure5_selected_records(
    rows: pd.DataFrame,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[tuple[str, str], pd.DataFrame]]:
    summaries: list[dict[str, Any]] = []
    selected_records: list[dict[str, Any]] = []
    selected_by_cell: dict[tuple[str, str], pd.DataFrame] = {}
    for row_key, row_label in FIGURE5_ROWS:
        for col_key, col_label in FIGURE5_COLUMNS:
            cell = rows[(rows["figure5_row"] == row_key) & (rows["figure5_column"] == col_key)]
            summary = summarize_figure5_cell(rows, row_key, col_key)
            summary.update(
                {
                    "panel": FIGURE5_PANEL_LETTERS[(row_key, col_key)],
                    "threshold_proximity_label": row_label.replace("\n", " "),
                    "target_placement_label": col_label.replace("\n", " "),
                }
            )
            summaries.append(summary)
            selected = select_figure5_examples(cell)
            selected_by_cell[(row_key, col_key)] = selected
            for rank, (_, item) in enumerate(selected.iterrows(), start=1):
                selected_records.append(
                    {
                        "panel": summary["panel"],
                        "selected_rank": rank,
                        "threshold_proximity_label": summary["threshold_proximity_label"],
                        "target_placement_label": summary["target_placement_label"],
                        "analysis_level": analysis_label(str(item["granularity"])),
                        "analysis_run": str(item["run"]),
                        "counting_unit": "policy-row evaluation",
                        "target_rule": policy_manuscript_label(str(item["policy"])),
                        "anonymized_row_id": f"Figure 5 {summary['panel']}.{rank}",
                        "source_row_index": int(item["source_row_index"]),
                        "case_carriers": int(item["a"]),
                        "control_carriers": int(item["b"]),
                        "observed_or": float(item["or_hat"]),
                        "target_or": float(item["target_or"]),
                        "target_gap_log2": float(item["target_gap_log2"]),
                        "fixed_lr": format_lr_from_log10(float(item["S_FF_log10_LR"])),
                        "implemented_lr": format_lr_from_log10(float(item["S_PP_log10_LR"])),
                        "fixed_log10_lr": float(item["S_FF_log10_LR"]),
                        "implemented_log10_lr": float(item["S_PP_log10_LR"]),
                        "fixed_display_censor": censor_side_from_log10(float(item["S_FF_log10_LR"])),
                        "implemented_display_censor": censor_side_from_log10(float(item["S_PP_log10_LR"])),
                        "threshold_proximity": float(item["threshold_proximity_figure5"]),
                        "tier_fixed": int(item["tier_fixed"]),
                        "tier_implemented": int(item["tier_implemented"]),
                        "tier_delta": int(item["tier_delta"]),
                        "trajectory_role": (
                            "PS4 overcall"
                            if item["tier_delta"] > 0
                            else "PS4 undercall"
                            if item["tier_delta"] < 0
                            else "PS4 evidence strength unchanged"
                        ),
                    }
                )
    return summaries, selected_records, selected_by_cell


def write_figure5_s9_preview(
    out: Path, summaries: list[dict[str, Any]], selected_rows: list[dict[str, Any]]
) -> tuple[Path, Path]:
    json_path = out / f"{FIGURE5_S9_PREVIEW_STEM}.json"
    md_path = out / f"{FIGURE5_S9_PREVIEW_STEM}.md"
    payload = {
        "schema_id": "figure5_supplementary_table_s9_preview_v1",
        "note": "Displayed trajectories are deliberately selected, high-contrast examples; they are illustrative rather than representative and are not used to estimate rates.",
        "full_cell_summaries": summaries,
        "selected_rows": selected_rows,
    }
    write_json(json_path, payload)

    lines = [
        "# Figure 5 Supplementary Table S9 Preview",
        "",
        "Displayed trajectories are deliberately selected, high-contrast examples; they are illustrative rather than representative and are not used to estimate rates.",
        "",
        "## Full Cell Summaries",
        "",
        "| Panel | Threshold proximity | Target placement | Target-rule evaluations | Unique source rows | Tier shifts | Overcalls | Undercalls | Assigned strength unchanged |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in summaries:
        lines.append(
            f"| {row['panel']} | {row['threshold_proximity_label']} | {row['target_placement_label']} | "
            f"{row['policy_evaluations']:,} | {row['unique_source_rows']:,} | "
            f"{row['tier_shifts']:,} | {row['overcalls']:,} | "
            f"{row['undercalls']:,} | {row['assigned_strength_unchanged']:,} |"
        )
    lines.extend(
        [
            "",
            "## Selected Displayed Rows",
            "",
            "| Panel | Selected row | Analysis level | Target rule | Case carriers | Control carriers | Observed OR | Target OR | Target gap log2 | Fixed LR | Implemented LR | Threshold proximity | Tier delta | Role |",
            "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for row in selected_rows:
        lines.append(
            f"| {row['panel']} | {row['anonymized_row_id']} | {row['analysis_level']} | {row['target_rule']} | "
            f"{row['case_carriers']:,} | {row['control_carriers']:,} | {row['observed_or']:.3g} | "
            f"{row['target_or']:.3g} | {format_target_gap_display(row['target_gap_log2'])} | {row['fixed_lr']} | "
            f"{row['implemented_lr']} | {row['threshold_proximity']:.3g} | {row['tier_delta']} | "
            f"{row['trajectory_role']} |"
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path


def censor_side_from_log10(log10_lr: float) -> str:
    if log10_lr < FIGURE5_LOG_LR_MIN:
        return "left"
    if log10_lr > FIGURE5_LOG_LR_MAX:
        return "right"
    return "none"


def clipped_lr_from_log10(log10_lr: float) -> float:
    return float(10 ** np.clip(log10_lr, FIGURE5_LOG_LR_MIN, FIGURE5_LOG_LR_MAX))


def render_figure5_cell(
    ax: plt.Axes,
    selected: pd.DataFrame,
    summary: dict[str, Any],
    *,
    row_idx: int,
) -> None:
    style_lr_grid_cell(ax, show_ticks=row_idx == len(FIGURE5_ROWS) - 1)
    ax.text(
        0.00,
        1.08,
        f"{summary['panel']}",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=11,
        fontweight="bold",
        color=INK,
    )
    ax.text(
        0.97,
        0.98,
        f"eval={summary['policy_evaluations']:,}; rows={summary['unique_source_rows']:,}\n"
        f"shift={summary['tier_shifts']:,}; +{summary['overcalls']:,}/-{summary['undercalls']:,}",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=8.4,
        color=INK,
        bbox={"boxstyle": "round,pad=0.18", "facecolor": "white", "edgecolor": "#D9E2EC", "alpha": 0.9},
    )
    if selected.empty:
        ax.text(0.5, 0.45, "no eligible rows", transform=ax.transAxes, ha="center", fontsize=8, color=MUTED)
        return
    y_positions = np.linspace(0.13, 0.69, len(selected))
    for y, (_, item) in zip(y_positions, selected.iterrows(), strict=True):
        fixed_log10 = float(item["S_FF_log10_LR"])
        implemented_log10 = float(item["S_PP_log10_LR"])
        fixed = clipped_lr_from_log10(fixed_log10)
        implemented = clipped_lr_from_log10(implemented_log10)
        fixed_censor = censor_side_from_log10(fixed_log10)
        implemented_censor = censor_side_from_log10(implemented_log10)
        tier_delta = int(item["tier_delta"])
        crossing = tier_delta != 0
        alpha = 0.85 if crossing else 0.26
        if crossing:
            ax.plot([fixed, implemented], [y, y], color=ORANGE, lw=3.4, alpha=0.72, solid_capstyle="round", zorder=1)
        ax.annotate(
            "",
            xy=(implemented, y),
            xytext=(fixed, y),
            arrowprops={
                "arrowstyle": "->",
                "color": MUTED,
                "lw": 1.0,
                "linestyle": "--",
                "alpha": alpha,
                "shrinkA": 1,
                "shrinkB": 1,
            },
            zorder=2,
        )
        edge = ORANGE if crossing else "white"
        lw = 1.5 if crossing else 0.4
        ax.scatter([fixed], [y], s=34, marker="o", color=GREEN, edgecolors=edge, linewidths=lw, alpha=alpha, zorder=3)
        ax.scatter(
            [implemented], [y], s=34, marker="s", color=RED, edgecolors=edge, linewidths=lw, alpha=alpha, zorder=3
        )
        if crossing:
            ax.scatter(
                [implemented],
                [y],
                s=88,
                marker="D",
                facecolors="none",
                edgecolors=ORANGE,
                linewidths=1.35,
                alpha=0.9,
                zorder=4,
            )
        for value, censor_side, color in (
            (fixed, fixed_censor, GREEN),
            (implemented, implemented_censor, RED),
        ):
            if censor_side == "none":
                continue
            ax.scatter(
                [value],
                [y],
                s=82,
                marker="<" if censor_side == "left" else ">",
                facecolors="none",
                edgecolors=color,
                linewidths=1.5,
                alpha=0.95,
                clip_on=False,
                zorder=5,
            )


def render_figure_5(out: Path) -> Path:
    path = out / "figure5_lr_axis_clinical_endpoint_grid.png"
    rows = prepare_figure5_grid_rows()
    summaries, selected_rows, selected_by_cell = figure5_selected_records(rows)
    s9_json, s9_md = write_figure5_s9_preview(out, summaries, selected_rows)
    summary_lookup = {
        (summary["threshold_proximity_bin"], summary["target_placement_bin"]): summary for summary in summaries
    }

    fig = plt.figure(figsize=(PUBLICATION_WIDTH_IN, 7.5))
    gs = gridspec.GridSpec(3, 3, figure=fig, hspace=0.28, wspace=0.16,
                          left=0.11, right=0.98, top=0.88, bottom=0.25)
    for row_idx, (row_key, row_label) in enumerate(FIGURE5_ROWS):
        for col_idx, (col_key, col_label) in enumerate(FIGURE5_COLUMNS):
            ax = fig.add_subplot(gs[row_idx, col_idx])
            if row_idx == 0:
                ax.set_title(col_label, fontsize=9.0, color=INK, pad=24)
            render_figure5_cell(
                ax,
                selected_by_cell[(row_key, col_key)],
                summary_lookup[(row_key, col_key)],
                row_idx=row_idx,
            )
        fig.text(
            0.025,
            (gs[row_idx, 0].get_position(fig).y0 + gs[row_idx, 0].get_position(fig).y1) / 2,
            row_label,
            ha="center",
            va="center",
            fontsize=9.0,
            rotation=90,
            color=INK,
            fontweight="bold",
        )
    fig.text(
        0.5,
        0.132,
        "Green circle: fixed LR. Red square: implemented LR. Dashed arrow: LR shift.\n"
        "Orange diamond: PS4 tier change. Pale trajectory: assigned strength unchanged.",
        ha="center",
        fontsize=8.4,
        color=MUTED,
    )
    fig.text(
        0.5,
        0.075,
        "Counts: all eligible evaluations and unique source rows; shifts (+up / −down).\n"
        "Selected trajectories illustrate contrasts, not rates. Full details: Table S9.",
        ha="center",
        fontsize=8.4,
        color=MUTED,
    )
    fig.text(
        0.5,
        0.022,
        "Edge triangles: LR outside 1/800–800. Gridlines: Tavtigian LR cutpoints.\n"
        "Each panel uses the same log-scaled LR axis.",
        ha="center",
        fontsize=8.4,
        color=MUTED,
    )
    save_figure(fig, path)
    write_render_metadata(path, 5, generated_sources=[s9_json, s9_md])
    return path


def font(size: int, *, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial Bold.ttf" if bold else "/Library/Fonts/Arial.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    )
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def build_contact_sheet(paths: list[Path], out: Path) -> Path:
    images = [Image.open(path).convert("RGB") for path in paths]
    thumb_width = 900
    thumbs = []
    for image in images:
        height = round(image.height * thumb_width / image.width)
        thumbs.append(image.resize((thumb_width, height), Image.Resampling.LANCZOS))
    label_h = 52
    gap = 28
    margin = 40
    cols = 2
    rows = int(np.ceil(len(thumbs) / cols))
    cell_h = max(t.height for t in thumbs) + label_h
    width = margin * 2 + cols * thumb_width + (cols - 1) * gap
    height = margin * 2 + rows * cell_h + (rows - 1) * gap
    canvas = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(canvas)
    for idx, thumb in enumerate(thumbs):
        r, c = divmod(idx, cols)
        x = margin + c * (thumb_width + gap)
        y = margin + r * (cell_h + gap)
        draw.text((x, y), f"Figure {idx + 1}", fill=INK, font=font(34, bold=True))
        canvas.paste(thumb, (x, y + label_h))
    out_path = out / "main_figure_redesign_v2_contact_sheet.png"
    canvas.save(out_path, optimize=True, dpi=(180, 180))
    return out_path


def build_visibility_variants(contact_sheet: Path) -> dict[str, Path]:
    with Image.open(contact_sheet) as image:
        rgb = image.convert("RGB")
        width, height = rgb.size
        half = rgb.resize((width // 2, height // 2), Image.Resampling.LANCZOS)
        grayscale = rgb.convert("L").convert("RGB")
    half_path = contact_sheet.with_name("main_figure_redesign_v2_contact_sheet_50pct.png")
    grayscale_path = contact_sheet.with_name("main_figure_redesign_v2_contact_sheet_grayscale.png")
    half.save(half_path, optimize=True, dpi=(180, 180))
    grayscale.save(grayscale_path, optimize=True, dpi=(180, 180))
    return {
        "contact_sheet_50pct": half_path,
        "contact_sheet_grayscale": grayscale_path,
    }


def build_readme(out: Path) -> None:
    (out / "README.md").write_text(
        """# Main figure redesign review pack v2

This folder contains the promoted, data-driven main figure set for the
manuscript. `manuscript_manifest.yaml` packages the reviewed PNGs from this
directory into the manuscript-facing figure set.

Rendered by:

```bash
uv run python -m scripts.pipeline.render_main_figure_redesigns
```

Review entry point:

- `main_figure_redesign_v2_contact_sheet.png`
- `main_figure_redesign_v2_contact_sheet_50pct.png`
- `main_figure_redesign_v2_contact_sheet_grayscale.png`

Plot rules applied:

- no diagram-only main figures;
- no bar charts, stacked bar charts, histograms, or ranked categorical scoreboards;
- no production figure titles embedded inside images;
- figures use identity scatter, heatmap/contour, scatter, phase-plane, matrix/tile, and LR-axis trajectory plots;
- exact table values remain in the manuscript tables, not duplicated as bars.
- every figure emits a `.render.json` data-to-claim map.
- native canvases are 6.8 inches wide with an 8.4-point minimum text size;
  each render record reports the actual cropped width and effective minimum
  text size when embedded at 5.833 or 6.5 inches. Publication-scale layouts
  use a 2-by-2 Figure 2, full-width Figure 3A above B/C, stacked Figure 4A/B,
  and the unchanged 3-by-3 Figure 5. Abbreviated direct labels are explained
  by the manuscript captions; data, limits and selection rules are unchanged.

Proposed figure spine:

1. Cutoff-dependence identity and empirical cutoff-shift points.
2. Finite-sample disagreement heatmaps and top-cell geometry overlay.
3. Empirical target-gap by threshold-proximity vulnerability landscape.
4. Four-way cutoff-effect phase plane.
5. Shared LR-axis clinical worked examples.

Primary sources are listed in `review_pack_manifest.json`.
""",
    )


def build_manifest(
    paths: list[Path],
    contact_sheet: Path,
    visibility_variants: dict[str, Path],
    out: Path,
) -> None:
    records = []
    for idx, path in enumerate(paths, start=1):
        render_json = path.with_suffix(".render.json")
        records.append(
            {
                "figure": idx,
                "png": path.as_posix(),
                "svg": path.with_suffix(".svg").as_posix(),
                "render_json": render_json.as_posix(),
                "png_sha256": sha256_file(path),
                "svg_sha256": sha256_file(path.with_suffix(".svg")),
                "render_json_sha256": sha256_file(render_json),
                "bytes": path.stat().st_size,
            }
        )
    payload = {
        "schema_id": "main_figure_redesign_review_pack_v2",
        "description": "Promoted data-driven main figure set for the fixed-cutoff manuscript.",
        "plot_rules": {
            "no_diagram_only_main_figures": True,
            "forbidden_chart_types": ["bar", "horizontal_bar", "histogram", "pie"],
            "no_internal_figure_titles": True,
            "metadata_required": True,
            "allowed_forms": [
                "identity plot",
                "scatter",
                "heatmap",
                "contour",
                "phase plane",
                "matrix/tile",
                "LR-axis trajectory",
            ],
        },
        "sources": {
            "figure_style_guide": STYLE_GUIDE.as_posix(),
            "caption_file": CAPTION_FILE.as_posix(),
            "sweep_decision_table": SWEEP_DECISION_TABLE.as_posix(),
            "quantities": QUANTITIES.as_posix(),
            "target_rule_table": TARGET_RULE_TABLE.as_posix(),
            "decomposition_table": DECOMPOSITION_TABLE.as_posix(),
            "decomposition_rows": DECOMPOSITION_ROWS.as_posix(),
            "clinical_endpoint_grid": CLINICAL_ENDPOINT_GRID.as_posix(),
        },
        "figures": records,
        "contact_sheet": {
            "path": contact_sheet.as_posix(),
            "sha256": sha256_file(contact_sheet),
            "bytes": contact_sheet.stat().st_size,
        },
        "visibility_artifacts": {
            name: {
                "path": path.as_posix(),
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
            for name, path in visibility_variants.items()
        },
    }
    write_json(out / "review_pack_manifest.json", payload)


def build(out: Path) -> list[Path]:
    ensure_out(out)
    paths = [
        render_figure_1(out),
        render_figure_2(out),
        render_figure_3(out),
        render_figure_4(out),
        render_figure_5(out),
    ]
    contact_sheet = build_contact_sheet(paths, out)
    visibility_variants = build_visibility_variants(contact_sheet)
    build_readme(out)
    build_manifest(paths, contact_sheet, visibility_variants, out)
    return paths


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    paths = build(args.out)
    LOGGER.info("Rendered promoted main figure redesign pack v2:")
    for path in paths:
        LOGGER.info("- %s", path)
    LOGGER.info("- %s", args.out / "main_figure_redesign_v2_contact_sheet.png")
    LOGGER.info("- %s", args.out / "main_figure_redesign_v2_contact_sheet_50pct.png")
    LOGGER.info("- %s", args.out / "main_figure_redesign_v2_contact_sheet_grayscale.png")


if __name__ == "__main__":
    main()
