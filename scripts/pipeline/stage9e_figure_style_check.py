#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import logging
from pathlib import Path
import re
from typing import Any

from PIL import Image

from scripts.pipeline.evidence_thresholds import (
    LR_AXIS_DISPLAY_LABELS,
    PATHOGENIC_LR_CUTPOINTS,
    SIGNED_TAVTIGIAN_LR_CUTPOINTS,
)
from scripts.pipeline_common import load_json, sha256_file, write_json

SCHEMA_ID = "stage9e_figure_style_check_signoff_v1"
LOGGER = logging.getLogger(__name__)
EXPECTED_MAIN_FIGURE_COUNT = 5
MIN_WIDTH_PX = 1600
MIN_HEIGHT_PX = 900
TAVTIGIAN_LR_CUTPOINTS = PATHOGENIC_LR_CUTPOINTS
LR_AXIS_LABELS = LR_AXIS_DISPLAY_LABELS
FORBIDDEN_RENDERER_TOKENS = (".bar(", ".barh(", ".hist(", ".pie(", "fig.suptitle(")
ALLOWED_PLOT_TYPES = {
    "identity_plot",
    "scatter",
    "density_scatter",
    "hexbin",
    "contour",
    "heatmap",
    "imshow",
    "phase_plane",
    "tile_matrix",
    "shared_lr_axis_trajectory",
    "lr_axis_trajectory_grid",
}
REQUIRED_PANEL_FIELDS = (
    "claim",
    "plot_type",
    "data_source",
    "x_variable",
    "y_variable",
    "x",
    "y",
    "encoding_variable",
    "foreground_definition",
    "background_definition",
    "highlighted_subset",
    "caption_sentence",
)
REQUIRED_GUIDE_PHRASES = (
    "data-to-claim",
    "Table Duplication Ban",
    "Allowed Main Figure Geometries",
    "Forbidden Main Figure Geometries",
    "no production figure has an embedded internal title",
    "open-marker linewidth must be at least 1.3 pt",
    "grayscale",
    "3x3 clinical PS4 evidence-cutoff shift grid",
    "Supplementary Table S9 carries the selected rows and full cell summaries",
    "Main figure count is exactly five",
    "PNG plus SVG or PDF",
)
FIGURE_CAPTIONS = Path("manuscript/figure_captions.md")
PUBLIC_RELEASE_MANIFEST = Path("PUBLIC_RELEASE_MANIFEST.json")
# These empirical inputs are deliberately absent from the clean publication
# repository. A missing file is acceptable only under a validated export
# manifest and with the frozen figure assets still bound to its hashes.
RESTRICTED_FIGURE_SOURCES = {
    "runs/stage8-panel32/audit/endpoint_decomposition_rows.csv",
    "manuscript/figures/main_redesign_v2/figure5_supplementary_table_s9_preview.json",
    "manuscript/figures/main_redesign_v2/figure5_supplementary_table_s9_preview.md",
}


def repo_path(root: Path, value: str | Path) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return root / path


def add_failure(failures: list[dict[str, Any]], check: str, message: str, **extra: Any) -> None:
    failures.append({"check": check, "message": message, **extra})


def load_public_release_files(
    root: Path,
    failures: list[dict[str, Any]],
) -> dict[str, dict[str, Any]] | None:
    manifest_path = root / PUBLIC_RELEASE_MANIFEST
    if not manifest_path.exists():
        return None
    try:
        manifest = load_json(manifest_path)
        if (
            not isinstance(manifest, dict)
            or manifest.get("schema_id") != "ps4_lrcalc_public_export_manifest_v1"
            or manifest.get("excluded_contract", {}).get("source_rows") != "not redistributed"
        ):
            raise ValueError("invalid export schema, selection policy, or source-row exclusion contract")
        if manifest.get("selection_policy") != "scripts.release.export_public_repo.include_path/v1":
            from scripts.release.publication_contract import verify_frozen_export
            verify_frozen_export(root, manifest)
        entries = manifest["files"]
        if not isinstance(entries, list) or not entries:
            raise ValueError("export file inventory is empty or malformed")
        files: dict[str, dict[str, Any]] = {}
        digest = hashlib.sha256()
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError("export file record is malformed")
            path = entry["path"]
            if (
                not isinstance(path, str)
                or Path(path).is_absolute()
                or ".." in Path(path).parts
                or path in files
                or Path(path).as_posix() != path
            ):
                raise ValueError("export file paths must be unique, canonical, and repository-relative")
            if not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
                raise ValueError("export file hash is malformed")
            if not isinstance(entry["bytes"], int) or entry["bytes"] < 0:
                raise ValueError("export file byte count is malformed")
            files[path] = entry
            digest.update(f"{path}\0{entry['sha256']}\0{entry['bytes']}\n".encode())
        if (
            manifest.get("source_file_count") != len(files)
            or manifest.get("source_bytes") != sum(entry["bytes"] for entry in files.values())
            or manifest.get("source_tree_digest") != digest.hexdigest()
        ):
            raise ValueError("export inventory totals or tree digest do not match")
        return files
    except (OSError, ValueError, KeyError, TypeError) as exc:
        add_failure(failures, "public_release_manifest", str(exc), path=PUBLIC_RELEASE_MANIFEST.as_posix())
        return None


def validate_released_asset(
    path: Path,
    *,
    root: Path,
    released_files: dict[str, dict[str, Any]] | None,
    failures: list[dict[str, Any]],
    required: bool = True,
) -> None:
    if released_files is None:
        return
    try:
        relative = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        add_failure(failures, "public_release_hash", "released asset resolves outside the repository", path=str(path))
        return
    record = released_files.get(relative)
    if record is None:
        if required:
            add_failure(
                failures, "public_release_hash", "released asset is absent from the export inventory", path=relative
            )
        return
    if not path.is_file() or path.stat().st_size != record["bytes"] or sha256_file(path) != record["sha256"]:
        add_failure(
            failures, "public_release_hash", "released asset does not match its export hash/size", path=relative
        )


def is_declared_restricted_source(source: str, released_files: dict[str, dict[str, Any]] | None) -> bool:
    return released_files is not None and source in RESTRICTED_FIGURE_SOURCES and source not in released_files


def validate_style_guide(path: Path, *, root: Path) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    guide = repo_path(root, path)
    if not guide.exists():
        add_failure(failures, "style_guide", "figure style guide is missing", path=path.as_posix())
        return failures
    text = guide.read_text(encoding="utf-8")
    text_lower = text.lower()
    for phrase in REQUIRED_GUIDE_PHRASES:
        if phrase.lower() not in text_lower:
            add_failure(
                failures,
                "style_guide",
                "figure style guide is missing required phrase",
                phrase=phrase,
                path=path.as_posix(),
            )
    return failures


def validate_renderer(path: Path, *, root: Path) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    renderer = repo_path(root, path)
    if not renderer.exists():
        add_failure(failures, "renderer", "main figure renderer is missing", path=path.as_posix())
        return failures
    text = renderer.read_text(encoding="utf-8")
    for token in FORBIDDEN_RENDERER_TOKENS:
        if token in text:
            add_failure(
                failures,
                "forbidden_encoding",
                "main figure renderer contains a forbidden token",
                token=token,
                path=path.as_posix(),
            )
    return failures


def validate_caption_file(path: Path, *, root: Path) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    caption_path = repo_path(root, path)
    if not caption_path.exists():
        add_failure(failures, "figure_captions", "figure caption source file is missing", path=path.as_posix())
        return failures
    text = caption_path.read_text(encoding="utf-8")
    for figure in range(1, EXPECTED_MAIN_FIGURE_COUNT + 1):
        if f"Figure {figure}" not in text:
            add_failure(
                failures,
                "figure_captions",
                "figure caption source lacks a main figure caption",
                figure=f"Figure {figure}",
                path=path.as_posix(),
            )
    for phrase in (
        "fixed-cutoff",
        "implemented",
        "Changes involving positive tiers concern PS4 evidence assignment",
        "final ACMG/AMP classification requires all evidence criteria and clinical context",
    ):
        if phrase not in text:
            add_failure(
                failures,
                "figure_captions",
                "figure caption source lacks required interpretive phrase",
                phrase=phrase,
                path=path.as_posix(),
            )
    return failures


def validate_source_paths(
    paths: list[str],
    *,
    root: Path,
    failures: list[dict[str, Any]],
    check: str,
    figure: str,
    released_files: dict[str, dict[str, Any]] | None = None,
    panel: str | None = None,
) -> None:
    for source in paths:
        source_path = repo_path(root, source)
        if not source_path.is_file() and not is_declared_restricted_source(source, released_files):
            add_failure(
                failures,
                check,
                "figure source-data path is missing",
                figure=figure,
                path=source,
                **({"panel": panel} if panel is not None else {}),
            )
        if source_path.is_file():
            # Rebuilt public baseline outputs need not be in the export, but
            # any source that was released must still match its pinned bytes.
            validate_released_asset(
                source_path, root=root, released_files=released_files, failures=failures, required=False
            )


def validate_metadata_header(
    metadata: dict[str, Any],
    *,
    root: Path,
    figure_label: str,
    failures: list[dict[str, Any]],
) -> None:
    if metadata.get("schema_id") != "main_figure_render_metadata_v1":
        add_failure(failures, "render_metadata", "unexpected render metadata schema", figure=figure_label)
    if not metadata.get("message"):
        add_failure(failures, "caption", "figure message/caption title is missing", figure=figure_label)
    if not metadata.get("caption_title"):
        add_failure(failures, "caption", "figure caption title is missing", figure=figure_label)
    caption_file = metadata.get("caption_file")
    if not caption_file or not repo_path(root, caption_file).exists():
        add_failure(failures, "caption", "figure caption file is missing", figure=figure_label, path=caption_file)
    if metadata.get("internal_title") is not False:
        add_failure(failures, "internal_title", "production figure declares an internal title", figure=figure_label)
    if metadata.get("forbidden_encodings_used") is not False:
        add_failure(failures, "forbidden_encoding", "render metadata declares forbidden encodings", figure=figure_label)
    if metadata.get("axis_labels_checked") is not True:
        add_failure(failures, "axis_labels", "axis-label check is not recorded", figure=figure_label)
    if metadata.get("table_duplication_ban_checked") is not True:
        add_failure(failures, "table_duplication", "table-duplication ban check is not recorded", figure=figure_label)


def validate_plot_types(
    metadata: dict[str, Any],
    *,
    figure_label: str,
    failures: list[dict[str, Any]],
) -> None:
    plot_types = metadata.get("plot_types", [])
    if not plot_types:
        add_failure(failures, "plot_types", "figure plot_types list is empty", figure=figure_label)
    unknown_plot_types = sorted(set(plot_types) - ALLOWED_PLOT_TYPES)
    if unknown_plot_types:
        add_failure(
            failures,
            "plot_types",
            "figure metadata contains plot types outside the allowlist",
            figure=figure_label,
            plot_types=unknown_plot_types,
        )


def validate_panel_map(
    metadata: dict[str, Any],
    *,
    root: Path,
    figure_label: str,
    failures: list[dict[str, Any]],
    released_files: dict[str, dict[str, Any]] | None = None,
) -> None:
    panels = metadata.get("panels", [])
    if not panels:
        add_failure(failures, "data_to_claim", "figure has no panel data-to-claim map", figure=figure_label)
    for panel in panels:
        panel_id = panel.get("panel", "unknown")
        for field in REQUIRED_PANEL_FIELDS:
            if not panel.get(field):
                add_failure(
                    failures,
                    "data_to_claim",
                    "panel data-to-claim field is missing",
                    figure=figure_label,
                    panel=panel_id,
                    field=field,
                )
        data_source = panel.get("data_source")
        if data_source:
            validate_source_paths(
                [data_source],
                root=root,
                failures=failures,
                check="source_data",
                figure=figure_label,
                panel=panel_id,
                released_files=released_files,
            )
        plot_type = panel.get("plot_type")
        if plot_type and plot_type not in ALLOWED_PLOT_TYPES:
            add_failure(
                failures,
                "plot_types",
                "panel plot_type is outside the allowlist",
                figure=figure_label,
                panel=panel_id,
                plot_type=plot_type,
            )


def validate_axis_locks(
    metadata: dict[str, Any],
    *,
    figure_label: str,
    failures: list[dict[str, Any]],
) -> None:
    if figure_label == "Figure 3":
        expected = {
            "x_label": "Target OR relative to observed OR",
            "x_formula": "D_obs = log2(target OR / observed-row OR)",
            "y_label": "Distance to nearest Tavtigian cutpoint",
            "y_formula": "min |log10(LR_fixed) - log10(c)|",
        }
        panel_locks = [
            panel.get("axis_label_lock", {}) for panel in metadata.get("panels", []) if panel.get("panel") in {"A", "B"}
        ]
        if len(panel_locks) < 2 or any(lock != expected for lock in panel_locks):
            add_failure(
                failures,
                "axis_labels",
                "Figure 3 axis-label lock is missing or stale",
                figure=figure_label,
                expected=expected,
                observed=panel_locks,
            )
        observed_cutpoints = tuple(float(value) for value in metadata.get("threshold_cutpoints", []))
        if observed_cutpoints != SIGNED_TAVTIGIAN_LR_CUTPOINTS:
            add_failure(
                failures,
                "axis_labels",
                "Figure 3 threshold proximity is not locked to the signed Tavtigian cutpoints",
                figure=figure_label,
                expected=list(SIGNED_TAVTIGIAN_LR_CUTPOINTS),
                observed=list(observed_cutpoints),
            )
    if figure_label == "Figure 5":
        observed = tuple(str(value) for value in metadata.get("lr_axis_labels", []))
        if observed != LR_AXIS_LABELS:
            add_failure(
                failures,
                "figure5_lr_lock",
                "Figure 5 LR-axis labels are missing or stale",
                figure=figure_label,
                expected=list(LR_AXIS_LABELS),
                observed=list(observed),
            )
        display = metadata.get("display_constraints", {})
        if (
            float(display.get("lr_min", 0.0)) != 1 / 800
            or float(display.get("lr_max", 0.0)) != 800
            or "triangle" not in str(display.get("censor_indicator", "")).lower()
            or "diamond" not in str(display.get("threshold_crossing_marker", "")).lower()
        ):
            add_failure(
                failures,
                "figure5_display_contract",
                "Figure 5 display limits or non-color censor/crossing markers are missing",
                figure=figure_label,
                observed=display,
            )


def validate_metadata(
    metadata_path: Path,
    *,
    root: Path,
    figure: int,
    released_files: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    figure_label = f"Figure {figure}"
    if not metadata_path.exists():
        add_failure(
            failures,
            "render_metadata",
            "main figure render metadata is missing",
            figure=figure_label,
            path=metadata_path.as_posix(),
        )
        return failures
    metadata = load_json(metadata_path)
    if metadata.get("figure") != figure_label:
        add_failure(failures, "render_metadata", "render metadata figure label mismatch", figure=figure_label)
    validate_metadata_header(metadata, root=root, figure_label=figure_label, failures=failures)
    validate_plot_types(metadata, figure_label=figure_label, failures=failures)
    validate_source_paths(
        list(metadata.get("data_sources", [])),
        root=root,
        failures=failures,
        check="source_data",
        figure=figure_label,
        released_files=released_files,
    )
    validate_panel_map(metadata, root=root, figure_label=figure_label, failures=failures, released_files=released_files)
    validate_axis_locks(metadata, figure_label=figure_label, failures=failures)
    return failures


def validate_figure_assets(  # noqa: C901
    figure_dir: Path,
    *,
    root: Path,
    released_files: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    directory = repo_path(root, figure_dir)
    manifest_path = directory / "review_pack_manifest.json"
    if not manifest_path.exists():
        add_failure(failures, "manifest", "main figure redesign manifest is missing", path=manifest_path.as_posix())
        return failures
    manifest = load_json(manifest_path)
    validate_released_asset(manifest_path, root=root, released_files=released_files, failures=failures)
    if manifest.get("schema_id") != "main_figure_redesign_review_pack_v2":
        add_failure(failures, "manifest", "unexpected main figure redesign manifest schema")
    records = list(manifest.get("figures", []))
    if len(records) != EXPECTED_MAIN_FIGURE_COUNT:
        add_failure(
            failures,
            "figure_count",
            "main figure review pack has wrong figure count",
            expected=EXPECTED_MAIN_FIGURE_COUNT,
            observed=len(records),
        )

    observed_numbers = sorted(record.get("figure") for record in records)
    if observed_numbers != list(range(1, EXPECTED_MAIN_FIGURE_COUNT + 1)):
        add_failure(failures, "manifest", "main figure manifest does not list figures 1-5", observed=observed_numbers)

    for record in records:
        figure = int(record.get("figure", 0))
        png = repo_path(root, record.get("png", ""))
        svg = repo_path(root, record.get("svg", ""))
        render_json = repo_path(root, record.get("render_json", png.with_suffix(".render.json").as_posix()))
        for artifact in (png, svg, render_json):
            validate_released_asset(artifact, root=root, released_files=released_files, failures=failures)
        for output in (png, svg):
            if not output.exists():
                add_failure(
                    failures,
                    "figure_output",
                    "main figure output is missing",
                    figure=f"Figure {figure}",
                    path=output.as_posix(),
                )
                continue
            if output.stat().st_size == 0:
                add_failure(
                    failures,
                    "figure_output",
                    "main figure output is empty",
                    figure=f"Figure {figure}",
                    path=output.as_posix(),
                )
        if png.exists():
            with Image.open(png) as image:
                width_px, height_px = image.size
            if width_px < MIN_WIDTH_PX or height_px < MIN_HEIGHT_PX:
                add_failure(
                    failures,
                    "figure_dimensions",
                    "main figure PNG is below minimum pixel dimensions",
                    figure=f"Figure {figure}",
                    path=png.as_posix(),
                    width_px=width_px,
                    height_px=height_px,
                    min_width_px=MIN_WIDTH_PX,
                    min_height_px=MIN_HEIGHT_PX,
                )
        failures.extend(validate_metadata(render_json, root=root, figure=figure, released_files=released_files))

    contact = manifest.get("contact_sheet", {})
    contact_path = repo_path(root, contact.get("path", ""))
    validate_released_asset(contact_path, root=root, released_files=released_files, failures=failures)
    if not contact_path.exists() or contact_path.stat().st_size == 0:
        add_failure(failures, "contact_sheet", "main figure contact sheet is missing or empty")
    visibility = manifest.get("visibility_artifacts", {})
    for key in ("contact_sheet_50pct", "contact_sheet_grayscale"):
        artifact = visibility.get(key, {})
        artifact_path = repo_path(root, artifact.get("path", ""))
        validate_released_asset(artifact_path, root=root, released_files=released_files, failures=failures)
        if not artifact_path.exists() or artifact_path.stat().st_size == 0:
            add_failure(
                failures,
                "visibility_artifact",
                "main figure visibility artifact is missing or empty",
                artifact=key,
                path=artifact.get("path"),
            )
    return failures


def validate_visual_abstract(
    root: Path,
    *,
    released_files: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    metadata_path = root / "manuscript" / "figures" / "visual_abstract" / "visual_abstract.render.json"
    if not metadata_path.exists():
        add_failure(failures, "visual_abstract", "visual abstract render metadata is missing")
        return failures
    metadata = load_json(metadata_path)
    validate_released_asset(metadata_path, root=root, released_files=released_files, failures=failures)
    lr_axis = metadata.get("lr_axis", {})
    observed_labels = tuple(str(value) for value in lr_axis.get("display_labels", []))
    if observed_labels != LR_AXIS_LABELS:
        add_failure(
            failures,
            "visual_abstract_lr_lock",
            "visual abstract LR display labels are not locked",
            expected=list(LR_AXIS_LABELS),
            observed=list(observed_labels),
        )
    observed = tuple(float(value) for value in lr_axis.get("pathogenic_side_cutpoints", []))
    if observed != TAVTIGIAN_LR_CUTPOINTS:
        add_failure(
            failures,
            "visual_abstract_lr_lock",
            "visual abstract Tavtigian LR cutpoints are not locked",
            expected=list(TAVTIGIAN_LR_CUTPOINTS),
            observed=list(observed),
        )
    if "LR=1" not in str(lr_axis.get("center", "")):
        add_failure(failures, "visual_abstract_lr_lock", "visual abstract LR=1 center is not recorded")
    center_label = str(lr_axis.get("center", "")).lower()
    if "lr=1 benign" in center_label or ("benign" in center_label and "not benign" not in center_label):
        add_failure(failures, "visual_abstract_lr_lock", "visual abstract LR=1 center is labelled benign")
    reciprocals = tuple(float(value) for value in lr_axis.get("comparator_side_reciprocal_markers", []))
    expected_reciprocals = tuple(1.0 / value for value in TAVTIGIAN_LR_CUTPOINTS)
    if any(abs(a - b) > 1e-12 for a, b in zip(reciprocals, expected_reciprocals, strict=False)) or len(
        reciprocals
    ) != len(expected_reciprocals):
        add_failure(
            failures,
            "visual_abstract_lr_lock",
            "visual abstract reciprocal LR cutpoints are not locked",
            expected=list(expected_reciprocals),
            observed=list(reciprocals),
        )
    for kind in ("png", "pdf"):
        output = metadata.get("outputs", {}).get(kind, {})
        path = repo_path(root, output.get("path", ""))
        validate_released_asset(path, root=root, released_files=released_files, failures=failures)
        if not path.exists() or path.stat().st_size == 0:
            add_failure(
                failures,
                "visual_abstract_output",
                "visual abstract output is missing or empty",
                output=kind,
                path=output.get("path"),
            )
    return failures


def build_report(
    *,
    root: Path,
    figure_dir: Path,
    renderer: Path,
    style_guide: Path,
) -> dict[str, Any]:
    failures: list[dict[str, Any]] = []
    released_files = load_public_release_files(root, failures)
    failures.extend(validate_style_guide(style_guide, root=root))
    failures.extend(validate_renderer(renderer, root=root))
    failures.extend(validate_caption_file(FIGURE_CAPTIONS, root=root))
    for artifact in (style_guide, FIGURE_CAPTIONS):
        validate_released_asset(repo_path(root, artifact), root=root, released_files=released_files, failures=failures)
    failures.extend(validate_figure_assets(figure_dir, root=root, released_files=released_files))
    failures.extend(validate_visual_abstract(root, released_files=released_files))
    return {
        "schema_id": SCHEMA_ID,
        "status": "PASS" if not failures else "FAIL",
        "hard_fail_count": len(failures),
        "figure_dir": figure_dir.as_posix(),
        "renderer": renderer.as_posix(),
        "style_guide": style_guide.as_posix(),
        "expected_main_figure_count": EXPECTED_MAIN_FIGURE_COUNT,
        "min_width_px": MIN_WIDTH_PX,
        "min_height_px": MIN_HEIGHT_PX,
        "source_data_scope": {
            "mode": "public_release_frozen_figures" if released_files is not None else "full_workspace",
            "restricted_sources_not_redistributed": sorted(
                source
                for source in RESTRICTED_FIGURE_SOURCES
                if is_declared_restricted_source(source, released_files) and not repo_path(root, source).exists()
            ),
            "claim": (
                "released figure provenance and hashes checked; restricted empirical rerender not performed"
                if released_files is not None
                else "all referenced figure inputs must be present"
            ),
        },
        "failures": failures,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--figure-dir", type=Path, default=Path("manuscript/figures/main_redesign_v2"))
    parser.add_argument("--renderer", type=Path, default=Path("scripts/pipeline/render_main_figure_redesigns.py"))
    parser.add_argument("--style-guide", type=Path, default=Path("manuscript/figure_style_guide.md"))
    parser.add_argument("--out", type=Path, default=Path("runs/stage9-figure-style-check/audit/signoff.json"))
    args = parser.parse_args()

    root = args.root.resolve()
    report = build_report(
        root=root,
        figure_dir=args.figure_dir,
        renderer=args.renderer,
        style_guide=args.style_guide,
    )
    out = repo_path(root, args.out)
    write_json(out, report)
    LOGGER.info("Stage 9E figure style check: %s (%s hard failures)", report["status"], report["hard_fail_count"])
    LOGGER.info("%s", out)
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
