from __future__ import annotations

import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pytest
from scripts.pipeline.render_main_figure_redesigns import (
    _RENDER_TYPOGRAPHY,
    figure5_target_placement,
    format_target_gap_display,
    load_empirical_rows,
    prepare_figure5_grid_rows,
    render_figure_4,
    save_figure,
    summarize_figure5_cell,
)
from scripts.pipeline.stage9e_figure_style_check import (
    RESTRICTED_FIGURE_SOURCES,
    build_report,
    load_public_release_files,
    validate_released_asset,
    validate_renderer,
    validate_source_paths,
    validate_visual_abstract,
)
from scripts.release.export_public_repo import write_generated_files

STAGE8_EMPIRICAL_ROWS = Path("runs/stage8-panel32/audit/endpoint_decomposition_rows.csv")
requires_stage8_empirical_rows = pytest.mark.skipif(
    not STAGE8_EMPIRICAL_ROWS.is_file(),
    reason="restricted Stage 8 row payload is not distributed in the public release",
)


def test_stage9e_current_main_redesign_pack_passes(repo_root: Path) -> None:
    report = build_report(
        root=repo_root,
        figure_dir=Path("manuscript/figures/main_redesign_v2"),
        renderer=Path("scripts/pipeline/render_main_figure_redesigns.py"),
        style_guide=Path("manuscript/figure_style_guide.md"),
    )

    assert report["status"] == "PASS", report["failures"]


def _public_provenance_fixture(root: Path, *, include_restricted: bool = False) -> dict:
    artifact = root / "figure.render.json"
    artifact.write_bytes(b'{"figure":"Figure 1"}\n')
    entries = [
        {
            "path": artifact.name,
            "bytes": artifact.stat().st_size,
            "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
        }
    ]
    if include_restricted:
        entries.append(
            {"path": next(iter(RESTRICTED_FIGURE_SOURCES)), "bytes": 1, "sha256": hashlib.sha256(b"x").hexdigest()}
        )
    write_generated_files(root, source_commit="a" * 40, entries=entries)
    failures = []
    files = load_public_release_files(root, failures)
    assert files is not None
    assert not failures
    return files


def test_public_release_waives_only_the_declared_missing_empirical_source(tmp_path: Path) -> None:
    files = _public_provenance_fixture(tmp_path)
    failures = []
    validate_source_paths(
        [*RESTRICTED_FIGURE_SOURCES, "runs/unexpected_missing.csv"],
        root=tmp_path,
        failures=failures,
        check="source_data",
        figure="Figure 1",
        released_files=files,
    )
    assert [failure["path"] for failure in failures] == ["runs/unexpected_missing.csv"]


def test_full_workspace_still_requires_empirical_input(tmp_path: Path) -> None:
    failures = []
    assert load_public_release_files(tmp_path, failures) is None
    validate_source_paths(
        list(RESTRICTED_FIGURE_SOURCES), root=tmp_path, failures=failures, check="source_data", figure="Figure 1"
    )
    assert len(failures) == len(RESTRICTED_FIGURE_SOURCES)
    assert failures[0]["check"] == "source_data"


def test_declared_released_source_cannot_use_the_exclusion_waiver(tmp_path: Path) -> None:
    files = _public_provenance_fixture(tmp_path, include_restricted=True)
    failures = []
    validate_source_paths(
        list(RESTRICTED_FIGURE_SOURCES),
        root=tmp_path,
        failures=failures,
        check="source_data",
        figure="Figure 1",
        released_files=files,
    )
    assert len(failures) == 1
    assert failures[0]["check"] == "source_data"


@pytest.mark.parametrize("corruption", ["hash", "exclusion", "duplicate", "unsafe_path", "empty_inventory"])
def test_malformed_public_manifest_cannot_relax_input_checks(tmp_path: Path, corruption: str) -> None:
    _public_provenance_fixture(tmp_path)
    path = tmp_path / "PUBLIC_RELEASE_MANIFEST.json"
    payload = json.loads(path.read_text())
    if corruption == "hash":
        payload["files"][0]["sha256"] = "0" * 64
    elif corruption == "exclusion":
        payload["excluded_contract"]["source_rows"] = "included"
    elif corruption == "duplicate":
        payload["files"].append(payload["files"][0])
    elif corruption == "unsafe_path":
        payload["files"][0]["path"] = "../outside.json"
    else:
        payload["files"] = []
    path.write_text(json.dumps(payload))
    failures = []
    files = load_public_release_files(tmp_path, failures)
    assert files is None
    validate_source_paths(
        list(RESTRICTED_FIGURE_SOURCES),
        root=tmp_path,
        failures=failures,
        check="source_data",
        figure="Figure 1",
        released_files=files,
    )
    assert {failure["check"] for failure in failures} == {"public_release_manifest", "source_data"}


@pytest.mark.parametrize("corruption", ["changed", "missing", "unlisted"])
def test_public_release_figure_provenance_remains_hash_bound(tmp_path: Path, corruption: str) -> None:
    files = _public_provenance_fixture(tmp_path)
    artifact = tmp_path / "figure.render.json"
    if corruption == "changed":
        # Same-size mutation proves the SHA check, not merely size/existence.
        artifact.write_bytes(artifact.read_bytes().replace(b"Figure 1", b"Figure 9"))
    elif corruption == "missing":
        artifact.unlink()
    else:
        artifact = tmp_path / "unlisted.render.json"
        artifact.write_bytes(b"{}")
    failures = []
    validate_released_asset(artifact, root=tmp_path, released_files=files, failures=failures)
    assert len(failures) == 1
    assert failures[0]["check"] == "public_release_hash"


def test_released_figure_source_is_checked_against_its_hash(tmp_path: Path) -> None:
    files = _public_provenance_fixture(tmp_path)
    artifact = tmp_path / "figure.render.json"
    artifact.write_bytes(artifact.read_bytes().replace(b"Figure 1", b"Figure 9"))
    failures = []
    validate_source_paths(
        [artifact.name], root=tmp_path, failures=failures, check="source_data", figure="Figure 1", released_files=files
    )
    assert len(failures) == 1
    assert failures[0]["check"] == "public_release_hash"


def test_stage9e_renderer_scan_rejects_main_bar_and_internal_title(tmp_path: Path) -> None:
    renderer = tmp_path / "bad_renderer.py"
    renderer.write_text(
        "def render(ax, fig):\n"
        "    ax.bar([1], [2])\n"
        "    ax.hist([1, 2, 3])\n"
        "    ax.pie([1, 2, 3])\n"
        "    fig.suptitle('Figure 1. Embedded title')\n",
        encoding="utf-8",
    )

    findings = validate_renderer(renderer, root=tmp_path)

    assert {finding["token"] for finding in findings} >= {".bar(", ".hist(", ".pie(", "fig.suptitle("}


def test_stage9e_visual_abstract_lr_lock_passes(repo_root: Path) -> None:
    assert validate_visual_abstract(repo_root) == []


@requires_stage8_empirical_rows
def test_main_empirical_figures_use_full_panel_tier_changes() -> None:
    rows = load_empirical_rows()

    assert set(rows["run"]) == {"full_panel_stage8"}
    assert not rows["policy"].isin({"anchor_canonical_only", "anchor_gene_pooled"}).any()
    assert (rows["tier_flip_bool"] == (rows["tier_delta"] != 0)).all()


@requires_stage8_empirical_rows
def test_figure5_target_placement_is_numeric_not_anchor_forced() -> None:
    rows = prepare_figure5_grid_rows()
    anchors = rows[rows["policy"] == "anchor_chained"]

    assert set(rows["run"]) == {"full_panel_stage8"}
    assert anchors["figure5_column"].nunique() > 1
    summary = summarize_figure5_cell(rows, "near_cutpoint", "below_at_observed")
    assert summary["policy_evaluations"] >= summary["unique_source_rows"]
    assert summary["tier_shifts"] == summary["overcalls"] + summary["undercalls"]


@pytest.mark.parametrize(
    ("gap", "expected"),
    [
        (-1.0, "below_at_observed"),
        (0.0, "below_at_observed"),
        (6.4e-16, "below_at_observed"),
        (5e-13, "below_at_observed"),
        (2e-12, "just_above_observed"),
        (0.5, "just_above_observed"),
        (1.0, "just_above_observed"),
        (1.0000000000000009, "just_above_observed"),
        (1.0 + 5e-13, "just_above_observed"),
        (1.0 + 2e-12, "far_above_observed"),
        (2.0, "far_above_observed"),
    ],
)
def test_figure5_target_bins_respect_exact_ratio_boundaries(gap: float, expected: str) -> None:
    assert figure5_target_placement(pd.Series({"target_gap_log2": gap})) == expected


@requires_stage8_empirical_rows
def test_figure5_exact_mle_targets_remain_in_their_declared_bins() -> None:
    rows = prepare_figure5_grid_rows()
    assert set(rows.loc[rows["policy"] == "MLE", "figure5_column"]) == {"below_at_observed"}
    assert set(rows.loc[rows["policy"] == "MLE_x2", "figure5_column"]) == {"just_above_observed"}


@pytest.mark.parametrize("gap", [-6.4e-16, -0.0049, 0.0, 6.4e-16])
def test_target_gap_display_suppresses_negative_zero_without_changing_value(gap: float) -> None:
    assert format_target_gap_display(gap) == "0.00"


def test_publication_typography_floor_includes_generated_log_ticks(tmp_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.8, 3))
    ax.set_xscale("log")
    ax.set_xlim(0.01, 1000)
    ax.tick_params(labelsize=6)
    ax.set_xlabel("Target odds ratio", fontsize=6)
    output = tmp_path / "font_floor.png"
    save_figure(fig, output)
    assert _RENDER_TYPOGRAPHY[output.as_posix()]["minimum_native_font_pt"] >= 8.4


def test_vector_exports_have_repeatable_bytes_without_clock_or_random_ids(tmp_path):
    from scripts.pipeline.render_supplementary_exact_figures import save_png_and_pdf
    svgs, pdfs = [], []
    for index in range(2):
        fig,ax=plt.subplots(figsize=(2,2));ax.plot([0,1],[0,1]);ax.set_xlabel("Example")
        path=tmp_path/f"main{index}.png";save_figure(fig,path)
        svgs.append(path.with_suffix(".svg").read_bytes())
        fig,ax=plt.subplots(figsize=(2,2));ax.plot([0,1],[0,1]);ax.set_xlabel("Example")
        path=tmp_path/f"supp{index}.png";save_png_and_pdf(fig,path)
        pdfs.append(path.with_suffix(".pdf").read_bytes())
    assert svgs[0] == svgs[1]
    assert pdfs[0] == pdfs[1]


def test_promoted_pack_is_readable_at_manuscript_column_width(repo_root: Path) -> None:
    records = sorted((repo_root / "manuscript/figures/main_redesign_v2").glob("*.render.json"))
    assert len(records) == 5
    for record in records:
        typography = json.loads(record.read_text())["visibility_standards"]["publication_typography"]
        assert typography["minimum_native_font_pt"] >= 8.4, record
        assert typography["minimum_font_at_5_833_inches_pt"] >= 7.0, record


@requires_stage8_empirical_rows
def test_figure4_labels_match_evidence_point_differences(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    captured = []

    def capture(fig, path):
        captured.extend((ax.get_xlabel(), ax.get_ylabel()) for ax in fig.axes)
        plt.close(fig)

    monkeypatch.setattr("scripts.pipeline.render_main_figure_redesigns.save_figure", capture)
    monkeypatch.setattr("scripts.pipeline.render_main_figure_redesigns.write_render_metadata", lambda *a, **kw: None)
    render_figure_4(tmp_path)
    assert "EP_{PP}-EP_{PF}" in captured[0][0]
    assert "EP_{PF}-EP_{FF}" in captured[0][1]


def test_supplement_geometry_clips_underflow_without_changing_scientific_results():
    import math
    import numpy as np
    from scripts.heavy.failure_atlas_exact import score_cell
    from scripts.pipeline.render_supplementary_exact_figures import clipped_log10_ratio
    # A synthetic declared geometry reproduces the remote log10(0) failure.
    cell = score_cell({'N1': 1000, 'N2': 9000, 'n': 1000, 'x': 350., 'truth': 'null_pi'})
    assert cell['median_ratio'] == 0.0
    assert clipped_log10_ratio(cell['median_ratio'], 2.0) == -2.0
    assert cell['median_ratio'] == 0.0
    for ratio in np.logspace(-300, 300, 61):
        assert clipped_log10_ratio(float(ratio), 2.0) == pytest.approx(float(np.clip(math.log10(ratio), -2., 2.)))
    assert clipped_log10_ratio(math.inf, 2.) == 2.
    for invalid in (math.nan, -1.):
        with pytest.raises(ValueError):
            clipped_log10_ratio(invalid, 2.)
