#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

from scripts.pipeline.render_figure import render_clare_check, render_leak_residual
from scripts.pipeline.stage9b_manuscript_checks import (
    build_decomposition_rows,
    build_target_rule_rows,
)
from scripts.pipeline_common import load_json, load_yaml, sha256_file, write_json

SCHEMA_ID = "manuscript_figure_package_v1"
SOURCE_FIGURE_ROOT = Path("runs/contract-check/figures")
STAGE8_PUBLICATION_STATUS = Path("runs/stage8-panel32/audit/publication_status.json")
STAGE8_ENDPOINT_DECOMPOSITION = Path("runs/stage8-panel32/audit/endpoint_decomposition.json")
PANEL_WIDTH = 1600
PANEL_GAP = 80
PANEL_MARGIN = 72
LABEL_BAND = 88


def repo_relative(path: Path, *, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def source_png(stem: str) -> Path:
    return SOURCE_FIGURE_ROOT / f"{stem}.png"


def source_records(paths: list[Path], *, root: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path in paths:
        records.append(
            {
                "path": repo_relative(path, root=root),
                "exists": path.exists(),
                "sha256": sha256_file(path) if path.exists() else None,
                "bytes": path.stat().st_size if path.exists() else None,
            }
        )
    return records


def output_record(path: Path, *, root: Path) -> dict[str, Any]:
    return {
        "path": repo_relative(path, root=root),
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
    }


def load_rgb(path: Path) -> Image.Image:
    image = Image.open(path)
    if image.mode == "RGBA":
        background = Image.new("RGB", image.size, "white")
        background.paste(image, mask=image.getchannel("A"))
        return background
    return image.convert("RGB")


def resize_to_width(image: Image.Image, width: int) -> Image.Image:
    height = round(image.height * width / image.width)
    return image.resize((width, height), Image.Resampling.LANCZOS)


def font(size: int, *, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial Bold.ttf",
        "/Library/Fonts/Arial.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    )
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def panel_canvas(image: Image.Image, label: str) -> Image.Image:
    image = resize_to_width(image, PANEL_WIDTH)
    panel = Image.new("RGB", (image.width, image.height + LABEL_BAND), "white")
    draw = ImageDraw.Draw(panel)
    draw.text((0, 8), label, fill="#111111", font=font(54, bold=True))
    panel.paste(image, (0, LABEL_BAND))
    return panel


def assemble_two_panel(output: Path, source_paths: list[Path], labels: tuple[str, str]) -> None:
    if len(source_paths) != 2:
        raise ValueError("two-panel assembly requires exactly two source images")
    panels = [panel_canvas(load_rgb(path), label) for path, label in zip(source_paths, labels, strict=True)]
    width = PANEL_MARGIN * 2 + panels[0].width + PANEL_GAP + panels[1].width
    height = PANEL_MARGIN * 2 + max(panel.height for panel in panels)
    canvas = Image.new("RGB", (width, height), "white")
    canvas.paste(panels[0], (PANEL_MARGIN, PANEL_MARGIN))
    canvas.paste(panels[1], (PANEL_MARGIN + panels[0].width + PANEL_GAP, PANEL_MARGIN))
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, optimize=True, dpi=(300, 300))


def percent(value: float | None) -> float:
    return 0.0 if value is None else 100.0 * float(value)


def short_rule(label: str) -> str:
    replacements = {
        "Upper-bound observed-row target": "Upper-bound observed",
        "Observed-row MLE target": "Observed MLE",
        "Lower-bound observed-row target": "Lower-bound observed",
        "Doubled-MLE target": "Doubled MLE",
        "Half-MLE target": "Half MLE",
        "Chained external-anchor target": "Chained external",
        "Canonical external-anchor target": "Canonical external",
        "Gene-pooled external-anchor target": "Gene-pooled external",
        "ClinVar external-anchor target": "ClinVar external",
        "External-anchor target": "External anchor",
    }
    return replacements.get(label, label)


def plot_empirical_figure(output: Path, *, publication_status: Path, decomposition: Path) -> None:
    target_rows = build_target_rule_rows(load_json(publication_status))
    decomposition_rows = build_decomposition_rows(load_json(decomposition))

    estimable_rows = [row for row in target_rows if row["estimable"]]
    labels = [f"{short_rule(row['target_rule'])}\n{row['analysis_level']}" for row in estimable_rows]
    values = [percent(row["fraction_disagree"]) for row in estimable_rows]
    colors = ["#3B6EA8" if row["source_analysis_level"] == "variant_level" else "#C5792D" for row in estimable_rows]

    decomp_labels = [f"{short_rule(row['target_rule'])}\n{row['analysis_level']}" for row in decomposition_rows]
    target_counts = [row["target_component"] for row in decomposition_rows]
    comparator_counts = [row["comparator_component"] for row in decomposition_rows]

    fig, axes = plt.subplots(
        1,
        2,
        figsize=(15.5, 8.6),
        dpi=220,
        gridspec_kw={"width_ratios": [1.1, 1.0]},
        constrained_layout=True,
    )

    ax = axes[0]
    y = list(range(len(labels)))
    ax.barh(y, values, color=colors)
    ax.set_yticks(y, labels, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("Fixed-versus-implemented evidence disagreement")
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    ax.set_title("A. Target-rule sensitivity")
    ax.grid(axis="x", color="#d8d8d8", linewidth=0.8)
    ax.set_axisbelow(True)
    for idx, value in enumerate(values):
        ax.text(value + 0.25, idx, f"{value:.2g}%", va="center", fontsize=7)
    ax.text(
        0.02,
        -0.08,
        "ClinVar external-anchor rows are non-estimable in this panel.",
        transform=ax.transAxes,
        fontsize=7,
    )

    ax = axes[1]
    y = list(range(len(decomp_labels)))
    ax.barh(y, target_counts, color="#4D8F6F", label="Target boundary")
    ax.barh(
        y,
        comparator_counts,
        left=target_counts,
        color="#7E6EAA",
        label="Comparator boundary",
    )
    ax.set_yticks(y, decomp_labels, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("Disagreement count")
    ax.set_title("B. Endpoint-component attribution")
    ax.grid(axis="x", color="#d8d8d8", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    for idx, row in enumerate(decomposition_rows):
        total = row["disagreements"]
        ax.text(total + 2, idx, str(total), va="center", fontsize=7)

    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)


def write_package_metadata(
    *,
    item: dict[str, Any],
    output: Path,
    source_paths: list[Path],
    root: Path,
    derived_from: str,
    vector_output: Path | None = None,
) -> dict[str, Any]:
    metadata_path = output.with_suffix(".package.json")
    payload = {
        "schema_id": "manuscript_figure_package_record_v1",
        "manifest_id": item["id"],
        "display_label": (
            f"Figure {item['display_number']}"
            if item.get("placement") == "main"
            else f"Supplementary Figure S{item['display_number']}"
        ),
        "placement": item.get("placement"),
        "title": item.get("title"),
        "derived_from": derived_from,
        "output": output_record(output, root=root),
        "sources": source_records(source_paths, root=root),
    }
    if vector_output is not None:
        payload["vector_output"] = output_record(vector_output, root=root)
    write_json(metadata_path, payload)
    return payload


def package_figure(item: dict[str, Any], *, root: Path) -> dict[str, Any]:
    output = Path(item["output_file"])
    copy_source = item.get("copy_source_file")
    if copy_source:
        source_path = Path(str(copy_source))
        source_paths = [source_path]
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, output)
        if source_path.with_suffix(".text.json").is_file():
            shutil.copy2(source_path.with_suffix(".text.json"), output.with_suffix(".text.json"))
        vector_output = None
        copy_source_vector = item.get("copy_source_vector_file")
        vector_output_file = item.get("vector_output_file")
        if copy_source_vector or vector_output_file:
            if not copy_source_vector or not vector_output_file:
                raise ValueError(
                    f"figure {item['id']!r} must declare both copy_source_vector_file and vector_output_file"
                )
            vector_source_path = Path(str(copy_source_vector))
            vector_output = Path(str(vector_output_file))
            vector_output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(vector_source_path, vector_output)
            source_paths.append(vector_source_path)
        return write_package_metadata(
            item=item,
            output=output,
            source_paths=source_paths,
            root=root,
            derived_from=(
                "copied from reviewed main figure redesign pack"
                if item.get("placement") == "main"
                else "copied from reviewed supplementary figure source"
            ),
            vector_output=vector_output,
        )

    source_stems = [str(stem) for stem in item.get("source_figures", [])]
    source_paths = [source_png(stem) for stem in source_stems]

    if item["id"] in {"supplementary_figure_1", "supplementary_figure_5"}:
        if len(source_stems) != 1:
            raise ValueError("analytical supplementary figure requires one source manifest")
        source_manifest = SOURCE_FIGURE_ROOT.parent / "reporter" / "manifests" / f"{source_stems[0]}.json"
        render_manifest = load_json(source_manifest)
        source_paths = [source_manifest]
        output.parent.mkdir(parents=True, exist_ok=True)
        if item["id"] == "supplementary_figure_1":
            render_clare_check(render_manifest, output, show_heading=False)
        else:
            sweep_csv = SOURCE_FIGURE_ROOT.parent / "inputs" / "sweep" / "sweep_grid.csv"
            source_paths.append(sweep_csv)
            render_leak_residual(render_manifest, pd.read_csv(sweep_csv), output, show_heading=False)
        derived_from = "rendered from analytical inputs without internal review heading"
    elif item["id"] in {"main_figure_1", "main_figure_2"}:
        assemble_two_panel(output, source_paths, ("A", "B"))
        derived_from = "two-panel composite from contract-check figures"
    elif item["id"] == "main_figure_3":
        source_paths = [STAGE8_PUBLICATION_STATUS, STAGE8_ENDPOINT_DECOMPOSITION]
        plot_empirical_figure(
            output,
            publication_status=STAGE8_PUBLICATION_STATUS,
            decomposition=STAGE8_ENDPOINT_DECOMPOSITION,
        )
        derived_from = "empirical figure rendered from locked Stage 8 audit tables"
    elif len(source_paths) == 1:
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_paths[0], output)
        if source_paths[0].with_suffix(".text.json").is_file():
            shutil.copy2(source_paths[0].with_suffix(".text.json"), output.with_suffix(".text.json"))
        derived_from = "copied from contract-check figure"
    else:
        raise ValueError(f"no packaging rule for figure manifest id {item['id']!r}")

    return write_package_metadata(
        item=item,
        output=output,
        source_paths=source_paths,
        root=root,
        derived_from=derived_from,
    )


def build(args: argparse.Namespace) -> dict[str, Any]:
    root = Path.cwd()
    manifest_path = Path(args.manifest)
    manifest = load_yaml(manifest_path)
    records = []
    for item in manifest.get("figures", []):
        if not item.get("output_file"):
            raise SystemExit(f"figure {item.get('id')} is missing output_file")
        records.append(package_figure(item, root=root))

    package_manifest = Path(args.out)
    payload = {
        "schema_id": SCHEMA_ID,
        "manifest": repo_relative(manifest_path, root=root),
        "source_figure_root": repo_relative(SOURCE_FIGURE_ROOT, root=root),
        "figure_count": len(records),
        "figures": records,
    }
    write_json(package_manifest, payload)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="manuscript/manuscript_manifest.yaml")
    parser.add_argument("--out", default="manuscript/figures/figure_package_manifest.json")
    args = parser.parse_args()
    build(args)


if __name__ == "__main__":
    main()
