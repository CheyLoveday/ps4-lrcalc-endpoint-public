"""
Regression tests for build parity during pipeline migration.

These tests verify that a completed run matches the baseline contract.
They do NOT run the build; they inspect the output of an already-completed run.

Run after any structural change:
    uv run pytest tests/test_build_parity.py -v
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Baseline constants -- update these ONLY when a deliberate scientific change
# is made, never during a structural migration phase.
# ---------------------------------------------------------------------------
EXPECTED_QUANTITY_COUNT = 93
EXPECTED_ASSERTION_COUNT = 129
EXPECTED_VALIDATION_CHECK_COUNT = 292
EXPECTED_FIGURE_COUNT = 9
EXPECTED_SECTION_MANIFEST_COUNT = 17
EXPECTED_SECTION_KEYS = sorted([
    "clinical_overlap",
    "correct_null",
    "diagnosis",
    "directionality",
    "fixed_boundary",
    "intro",
    "leak_identity",
    "leak_residual",
    "lr_geometry",
    "net_distortion",
    "not_profile_likelihood",
    "null_side",
    "replicate_divergence",
    "self_confirming_validation",
    "tier_distortion",
    "validation_stack",
    "worst_regimes",
])
EXPECTED_QUANTITY_KEYS = sorted([
    "example_alt_gridA_n103_x2",
    "gridA_N1",
    "gridA_N2",
    "gridB_N1",
    "gridB_N2",
    "leak_residual_max_abs",
    "lr_geometry_example_gridA_n103_x2",
    "lr_geometry_example_gridB_n103_x2",
    "lr_geometry_max_median_ratio",
    "max_u_alt_moderate",
    "max_u_alt_overall",
    "max_u_alt_strong",
    "max_u_alt_supporting",
    "max_u_alt_very_strong",
    "max_u_alt_vstrong",
    "max_u_null_moderate",
    "max_u_null_overall",
    "max_u_null_strong",
    "max_u_null_supporting",
    "max_u_null_very_strong",
    "max_u_null_vstrong",
    "moderate_cutpoint",
    "n_value_count",
    "net_example_gridA_n103_x2",
    "net_most_negative",
    "net_negative_cell_count",
    "net_negative_cell_share",
    "net_zero_share",
    "replicate_alt_control",
    "replicate_alt_hot",
    "replicate_null_hot",
    "replicate_reps",
    "replicate_seed",
    "reps",
    "run_id",
    "seed",
    "stage6_clinical_probe_rows",
    "stage6_clinical_tier_shift_count",
    "stage6_clinical_tier_shift_rate",
    "stage6_clinical_unique_shift_rows",
    "stage6_full_atlas_rows",
    "stage6_historical_parity_max_tier_discordance",
    "stage6_historical_parity_nonzero_discordance_cells",
    "stage6_mc_reps",
    "stage6_mc_rows",
    "stage6_myh7_probe_row_share",
    "stage6_myh7_probe_rows",
    "stage6_myh7_shift_share",
    "stage6_myh7_tier_shift_count",
    "stage8_burden_mle_ci_upper_denominator",
    "stage8_burden_mle_ci_upper_disagree_count",
    "stage8_burden_mle_ci_upper_disagree_fraction",
    "stage8_burden_mle_denominator",
    "stage8_burden_mle_disagree_count",
    "stage8_burden_mle_disagree_fraction",
    "stage8_clinvar_anchor_status",
    "stage8_excluded_gene_count",
    "stage8_excluded_gene_list",
    "stage8_full_panel_dyad_count",
    "stage8_full_panel_gene_count",
    "stage8_publication_status",
    "stage8_variant_anchor_chained_denominator",
    "stage8_variant_anchor_chained_disagree_count",
    "stage8_variant_anchor_chained_disagree_fraction",
    "stage8_variant_mle_ci_upper_denominator",
    "stage8_variant_mle_ci_upper_disagree_count",
    "stage8_variant_mle_ci_upper_disagree_fraction",
    "stage8_variant_mle_denominator",
    "stage8_variant_mle_disagree_count",
    "stage8_variant_mle_disagree_fraction",
    "stage9_exact_atlas_provenance",
    "stage9_exact_positive_only_discordance_cells",
    "stage9_exact_signed_atlas_rows",
    "stage9_exact_signed_both_direction_cells",
    "stage9_exact_signed_cells_ge_10_percent",
    "stage9_exact_signed_cells_ge_5_percent",
    "stage9_exact_signed_downgrade_cells",
    "stage9_exact_signed_max_downgrade_probability",
    "stage9_exact_signed_max_tier_change_probability",
    "stage9_exact_signed_max_upgrade_probability",
    "stage9_exact_signed_nonzero_tier_change_cells",
    "stage9_exact_signed_upgrade_cells",
    "stage9_exact_signed_zero_tier_change_cells",
    "strong_cutpoint",
    "supporting_cutpoint",
    "top_u_alt_table_markdown",
    "top_u_null_table_markdown",
    "total_cells",
    "vstrong_cutpoint",
    "worst_alt_table_markdown",
    "worst_net_table_markdown",
    "worst_null_table_markdown",
    "x_value_count",
])  # Complete current baseline schema, including exact-atlas provenance.


def expected_figure_stems(result_registry: dict) -> list[str]:
    stems = {
        figure["stem"]
        for result in result_registry["results"].values()
        for figure in result.get("representations", {}).get("figures", []) or []
        if isinstance(figure, dict) and figure.get("stem")
    }
    return sorted(stems)


def expected_figure_stable_ids(result_registry: dict) -> dict[str, str]:
    stable_ids: dict[str, str] = {}
    for result in result_registry["results"].values():
        for figure in result.get("representations", {}).get("figures", []) or []:
            if isinstance(figure, dict) and figure.get("stem"):
                stable_ids[str(figure["stem"])] = str(figure["stable_id"])
    return stable_ids


# ---------------------------------------------------------------------------
# Signoff and validation
# ---------------------------------------------------------------------------
class TestSignoff:
    def test_signoff_passes(self, signoff: dict):
        assert signoff["status"] == "PASS"

    def test_no_hard_failures(self, signoff: dict):
        assert signoff["hard_fail_count"] == 0

    def test_document_ready(self, signoff: dict):
        assert signoff["document_ready"] is True


class TestValidation:
    def test_all_checks_pass(self, validation: dict):
        failed = [c for c in validation["checks"] if not c["passed"]]
        assert failed == [], f"Failed checks: {failed}"

    def test_check_count_stable(self, validation: dict):
        actual = len(validation["checks"])
        assert actual == EXPECTED_VALIDATION_CHECK_COUNT, (
            f"Validation check count changed: expected {EXPECTED_VALIDATION_CHECK_COUNT}, got {actual}. "
            f"If this is deliberate, update EXPECTED_VALIDATION_CHECK_COUNT."
        )


# ---------------------------------------------------------------------------
# Quantity registry
# ---------------------------------------------------------------------------
class TestQuantityRegistry:
    def test_quantity_count(self, quantities: dict):
        actual = len(quantities)
        assert actual == EXPECTED_QUANTITY_COUNT, (
            f"Quantity count changed: expected {EXPECTED_QUANTITY_COUNT}, got {actual}. "
            f"If deliberate, update EXPECTED_QUANTITY_COUNT."
        )
        assert sorted(quantities) == EXPECTED_QUANTITY_KEYS, (
            f"Quantity keys changed: missing={sorted(set(EXPECTED_QUANTITY_KEYS) - set(quantities))}; "
            f"unexpected={sorted(set(quantities) - set(EXPECTED_QUANTITY_KEYS))}"
        )

    def test_no_null_values(self, quantities: dict):
        nulls = [k for k, v in quantities.items() if v is None]
        assert nulls == [], f"Null quantity values: {nulls}"

    def test_expected_keys_present(self, quantities: dict):
        missing = [k for k in EXPECTED_QUANTITY_KEYS if k not in quantities]
        assert missing == [], f"Missing quantity keys: {missing}"

    def test_key_stability(self, quantities: dict):
        """All keys should be non-empty strings with no leading/trailing whitespace."""
        bad = [k for k in quantities if not k or k != k.strip()]
        assert bad == [], f"Malformed quantity keys: {bad}"


# ---------------------------------------------------------------------------
# Reporter assertions
# ---------------------------------------------------------------------------
class TestAssertions:
    def test_assertion_count(self, baseline_run: Path):
        path = baseline_run / "reporter" / "assertions.jsonl"
        lines = [l for l in path.read_text().splitlines() if l.strip()]
        actual = len(lines)
        assert actual == EXPECTED_ASSERTION_COUNT, (
            f"Assertion count changed: expected {EXPECTED_ASSERTION_COUNT}, got {actual}. "
            f"If deliberate, update EXPECTED_ASSERTION_COUNT."
        )

    def test_all_assertions_pass(self, baseline_run: Path):
        path = baseline_run / "reporter" / "assertions.jsonl"
        for i, line in enumerate(path.read_text().splitlines()):
            if not line.strip():
                continue
            obj = json.loads(line)
            status = obj.get("status", obj.get("result", "unknown"))
            assert status in ("pass", "PASS", True), (
                f"Assertion {i} failed: {obj}"
            )


# ---------------------------------------------------------------------------
# Figure outputs
# ---------------------------------------------------------------------------
class TestFigures:
    def test_figure_count(self, baseline_run: Path):
        pngs = sorted(p.stem for p in (baseline_run / "figures").glob("*.png"))
        assert len(pngs) == EXPECTED_FIGURE_COUNT, (
            f"Figure count: expected {EXPECTED_FIGURE_COUNT}, got {len(pngs)}: {pngs}"
        )

    def test_expected_figures_present(self, baseline_run: Path, result_registry: dict):
        pngs = sorted(p.stem for p in (baseline_run / "figures").glob("*.png"))
        assert pngs == expected_figure_stems(result_registry)

    def test_every_figure_has_render_meta(self, baseline_run: Path, result_registry: dict):
        fig_dir = baseline_run / "figures"
        for stem in expected_figure_stems(result_registry):
            meta = fig_dir / f"{stem}.render.json"
            assert meta.exists(), f"Missing render metadata: {meta.name}"
            data = json.loads(meta.read_text())
            assert "image_sha256" in data or "image_hash" in data or "sha256" in data, (
                f"Render metadata for {stem} missing hash field"
            )
            assert data.get("stable_id") == expected_figure_stable_ids(result_registry)[stem]
            assert data.get("result_ids"), f"Render metadata for {stem} missing result_ids"

    def test_figure_manifests_exist(self, baseline_run: Path):
        manifest_dir = baseline_run / "reporter" / "manifests"
        manifests = sorted(p.stem for p in manifest_dir.glob("*.json"))
        assert len(manifests) == EXPECTED_FIGURE_COUNT, (
            f"Figure manifest count: expected {EXPECTED_FIGURE_COUNT}, got {len(manifests)}"
        )

    def test_figure_manifests_have_legend_fields(self, baseline_run: Path):
        """Every figure manifest should have a legend dict with content."""
        manifest_dir = baseline_run / "reporter" / "manifests"
        for mf in manifest_dir.glob("*.json"):
            data = json.loads(mf.read_text())
            # Manifests have a nested "legend" dict and a top-level "title_text"
            assert "legend" in data or "title_text" in data, (
                f"Figure manifest {mf.name} missing legend structure"
            )
            legend = data.get("legend", {})
            if legend:
                # Legend should not be entirely empty
                assert any(v for v in legend.values() if v), (
                    f"Figure manifest {mf.name} has empty legend"
                )


# ---------------------------------------------------------------------------
# Section manifests
# ---------------------------------------------------------------------------
class TestSections:
    def test_section_manifest_count(self, baseline_run: Path):
        manifest_dir = baseline_run / "reporter" / "section_manifests"
        manifests = sorted(p.stem for p in manifest_dir.glob("*.json"))
        assert len(manifests) == EXPECTED_SECTION_MANIFEST_COUNT, (
            f"Section manifest count: expected {EXPECTED_SECTION_MANIFEST_COUNT}, got {len(manifests)}"
        )

    def test_expected_sections_present(self, baseline_run: Path):
        manifest_dir = baseline_run / "reporter" / "section_manifests"
        manifests = sorted(p.stem for p in manifest_dir.glob("*.json"))
        assert manifests == EXPECTED_SECTION_KEYS

    def test_section_manifests_have_content(self, baseline_run: Path):
        """Every section manifest should have a heading and source file reference."""
        manifest_dir = baseline_run / "reporter" / "section_manifests"
        for mf in manifest_dir.glob("*.json"):
            data = json.loads(mf.read_text())
            assert data.get("heading") or data.get("section_id"), (
                f"Section manifest {mf.name} has no heading or section_id"
            )
            assert data.get("source_file") or data.get("blocks"), (
                f"Section manifest {mf.name} has no source_file or blocks"
            )


# ---------------------------------------------------------------------------
# Document output
# ---------------------------------------------------------------------------
class TestDocument:
    def test_html_exists(self, baseline_run: Path):
        html = baseline_run / "document" / "walkthrough.html"
        assert html.exists(), "walkthrough.html not found"
        size = html.stat().st_size
        assert size > 10_000, f"walkthrough.html suspiciously small: {size} bytes"

    def test_html_contains_all_figures(self, baseline_run: Path, result_registry: dict):
        html = (baseline_run / "document" / "walkthrough.html").read_text()
        stable_ids = expected_figure_stable_ids(result_registry)
        for stem in expected_figure_stems(result_registry):
            assert stem in html, f"Figure {stem} not referenced in HTML"
            assert stable_ids[stem] in html, f"Stable figure identity {stable_ids[stem]} not referenced in HTML"

    def test_html_no_unresolved_placeholders(self, baseline_run: Path):
        html = (baseline_run / "document" / "walkthrough.html").read_text()
        # Common placeholder patterns
        import re
        placeholders = re.findall(r'\{\{[^}]+\}\}', html)
        assert placeholders == [], f"Unresolved placeholders in HTML: {placeholders}"
        # Also check for Python format-string leftovers
        format_leftovers = re.findall(r'\{[a-z_]+\}', html)
        # Filter out legitimate CSS/JS braces by checking for common quantity key patterns
        suspicious = [f for f in format_leftovers if any(
            k in f for k in ["quantity", "value", "placeholder", "TODO", "FIXME"]
        )]
        assert suspicious == [], f"Suspicious format strings in HTML: {suspicious}"


# ---------------------------------------------------------------------------
# Run directory structure
# ---------------------------------------------------------------------------
class TestRunStructure:
    EXPECTED_SUBDIRS = [
        "analysis",
        "audit",
        "document",
        "figures",
        "inputs",
        "metrics",
        "quantities",
        "reporter",
    ]

    def test_run_subdirectories_exist(self, baseline_run: Path):
        for subdir in self.EXPECTED_SUBDIRS:
            assert (baseline_run / subdir).is_dir(), (
                f"Missing run subdirectory: {subdir}"
            )

    def test_no_unexpected_empty_dirs(self, baseline_run: Path):
        for subdir in self.EXPECTED_SUBDIRS:
            d = baseline_run / subdir
            contents = list(d.rglob("*"))
            assert len(contents) > 0, f"Run subdirectory is empty: {subdir}"
