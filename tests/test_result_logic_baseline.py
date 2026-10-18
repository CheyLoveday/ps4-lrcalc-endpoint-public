from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from scripts.pipeline.build_stage7_review import parse_banned_terms, scan_language
from scripts.validators.controlled_vocabulary import scan_controlled_vocabulary
from scripts.validators.terminology_check import inventory as terminology_inventory

KEYS = ["grid_id", "N1", "N2", "n", "x"]
DISALLOWED_PUBLIC_PHRASES = (
    "non-association",
    "no association",
    "no-association",
    "null of no association",
    "effect size",
    "effect sizes",
    "observed effect",
    "true effect",
    "pathogenic effect",
    "benign comparator",
    "protective null",
    "null-generated",
    "alternative-generated",
    "plug-in null",
    "plug-in null-boundary",
    "plug-in boundary",
    "plug-in null boundary",
    "alt-side",
    "alternative-side",
    "null-side",
    "fully expected null",
    "external null check",
    "valid null check",
    "null expectation",
    "null-validation",
)
TEN_GENE_SCOPE = {
    "BRCA1",
    "BRCA2",
    "PALB2",
    "MLH1",
    "MSH2",
    "MSH6",
    "LDLR",
    "MYBPC3",
    "HNF1A",
    "MYH7",
}

PUBLIC_CLINICAL_GEOMETRY = Path("runs/contract-check/analysis/clinical/geometry_computed.csv")


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_sweep_grid_shape_ranges_and_leak_identity(baseline_run: Path) -> None:
    sweep = pd.read_csv(baseline_run / "inputs" / "sweep" / "sweep_grid.csv")
    manifest = _load_json(baseline_run / "inputs" / "sweep" / "sweep_manifest.json")

    assert len(sweep) == manifest["grid_shape"]["total_cells"] == 28_416
    assert sweep["grid_id"].nunique() == manifest["grid_shape"]["grid_count"] == 2
    assert set(sweep["truth"]) == {"alt_fixed", "null_pi"}
    assert sweep["n"].nunique() == manifest["grid_shape"]["n_values"] == 74
    assert sweep["x"].nunique() == manifest["grid_shape"]["x_values"] == 96
    assert not sweep.duplicated([*KEYS, "truth"]).any()

    probability_cols = [col for col in sweep.columns if col.startswith("pr_")]
    for col in probability_cols:
        assert sweep[col].between(0.0, 1.0).all(), col

    se_cols = [col for col in sweep.columns if col.startswith("se_")]
    for col in se_cols:
        assert (sweep[col] >= 0.0).all(), col

    pi = sweep["N1"] / (sweep["N1"] + sweep["N2"])
    predicted_leak = -(sweep["mean_a"] - sweep["n"] * pi) / (sweep["N1"] + sweep["N2"] - sweep["n"])
    assert float((sweep["mean_leak"] - predicted_leak).abs().max()) < 1e-12
    assert int(((sweep["corr_score_leak"] + 1.0).abs() > 1e-10).sum()) == 0

    for n_value, x_value, expected_ratio in ((50, 2.0, 1.030), (200, 2.0, 1.598)):
        row = sweep[
            (sweep["grid_id"] == "balanced")
            & (sweep["truth"] == "alt_fixed")
            & (sweep["n"] == n_value)
            & (sweep["x"] == x_value)
        ].iloc[0]
        assert abs(float(row["median_ratio"]) - expected_ratio) < 0.05


def test_decision_table_pairs_alt_and_null_rows_without_losing_arithmetic(
    baseline_run: Path,
) -> None:
    sweep = pd.read_csv(baseline_run / "inputs" / "sweep" / "sweep_grid.csv")
    decision = pd.read_csv(baseline_run / "analysis" / "decision_table.csv")
    manifest = _load_json(baseline_run / "inputs" / "sweep" / "sweep_manifest.json")

    expected_rows = manifest["grid_shape"]["total_cells"] // manifest["grid_shape"]["truth_count"]
    assert len(decision) == expected_rows == 14_208
    assert not decision.duplicated(KEYS).any()

    alt = sweep[sweep["truth"] == "alt_fixed"][[*KEYS, "pr_tier_plug_gt_fixed"]].rename(
        columns={"pr_tier_plug_gt_fixed": "u_alt_from_sweep"}
    )
    null = sweep[sweep["truth"] == "null_pi"][[*KEYS, "pr_tier_plug_gt_fixed"]].rename(
        columns={"pr_tier_plug_gt_fixed": "u_null_from_sweep"}
    )
    paired = decision.merge(alt, on=KEYS, validate="one_to_one").merge(null, on=KEYS, validate="one_to_one")

    assert len(paired) == len(decision)
    assert np.allclose(paired["u_alt"], paired["u_alt_from_sweep"])
    assert np.allclose(paired["u_null"], paired["u_null_from_sweep"])
    assert np.allclose(decision["net_lambda1"], decision["u_alt"] - decision["u_null"])
    assert np.allclose(decision["net_lambda10"], decision["u_alt"] - 10.0 * decision["u_null"])


def test_summary_jsons_match_source_tables_and_null_metadata(baseline_run: Path) -> None:
    sweep = pd.read_csv(baseline_run / "inputs" / "sweep" / "sweep_grid.csv")
    decision = pd.read_csv(baseline_run / "analysis" / "decision_table.csv")
    tier = _load_json(baseline_run / "metrics" / "tier_distortion_summary.json")
    null = _load_json(baseline_run / "metrics" / "null_side_summary.json")
    net = _load_json(baseline_run / "metrics" / "net_distortion_summary.json")
    quantities = _load_json(baseline_run / "quantities" / "quantities.json")

    top_alt = decision.sort_values("u_alt", ascending=False).iloc[0]
    top_null = decision.sort_values("u_null", ascending=False).iloc[0]
    assert np.isclose(tier["overall_max"]["value"], top_alt["u_alt"])
    assert np.isclose(null["overall_max"]["value"], top_null["u_null"])
    assert null["overall_max"]["truth"] == "null_pi"
    assert null["overall_max"]["truth_label"] == "null"
    assert quantities["max_u_null_overall"]["truth"] == "null_pi"
    assert quantities["max_u_null_overall"]["truth_label"] == "null"

    thresholds = {
        "supporting": "2_08",
        "moderate": "4_3",
        "strong": "18_7",
        "very_strong": "350",
    }
    for name, label in thresholds.items():
        value_col = f"pr_upgrade_ge_{label}"
        alt_max = sweep.loc[sweep["truth"] == "alt_fixed", value_col].max()
        null_max = sweep.loc[sweep["truth"] == "null_pi", value_col].max()
        assert np.isclose(tier["maxima_by_cutpoint"][name]["value"], alt_max)
        assert np.isclose(null["maxima_by_cutpoint"][name]["value"], null_max)
        assert null["maxima_by_cutpoint"][name]["truth"] == "null_pi"

    assert net["rows"] == len(decision)
    assert net["zero_cell_count"] == int((decision["net_lambda1"] == 0.0).sum())
    assert net["negative_cell_count"] == int((decision["net_lambda1"] < 0.0).sum())
    assert np.isclose(net["most_negative"], decision["net_lambda1"].min())


def test_worst_regimes_truth_labels_match_sort_key(baseline_run: Path) -> None:
    worst = _load_json(baseline_run / "metrics" / "worst_regimes_summary.json")
    expected = {
        "alt_top12": ("u_alt", "alternative", "alt_fixed"),
        "null_top12": ("u_null", "null", "null_pi"),
        "net_top12": ("net_lambda1", "paired", "paired"),
    }
    for key, (sort_col, label, truth) in expected.items():
        assert key in worst, key
        assert len(worst[key]) == 12, key
        for row in worst[key]:
            assert row["value"] == row[sort_col], (key, row)
            assert row["truth_label"] == label, (key, row)
            assert row["truth"] == truth, (key, row)
            if "median_ratio" in row:
                assert row["median_ratio_truth"] == "alt_fixed", (key, row)


def test_decision_table_has_no_misleading_truth_column(baseline_run: Path) -> None:
    decision = pd.read_csv(baseline_run / "analysis" / "decision_table.csv")
    assert "truth" not in decision.columns, (
        "decision_table.csv must not carry a per-row truth column; each row pairs an "
        "alt-truth and null-truth simulation, so the column was misleading."
    )
    assert {"u_alt", "u_null", "net_lambda1"}.issubset(decision.columns)


def test_net_distortion_metadata_is_paired(baseline_run: Path) -> None:
    net = _load_json(baseline_run / "metrics" / "net_distortion_summary.json")
    for key in ("overall_max", "example_gridA_n103_x2"):
        assert net[key]["truth"] == "paired", key
        assert net[key]["truth_label"] == "paired", key
        assert "median_ratio" not in net[key], key
    if "most_negative_cell" in net:
        assert net["most_negative_cell"]["truth"] == "paired"
        assert net["most_negative_cell"]["truth_label"] == "paired"


def test_quantity_truth_labels_match_underlying_side(baseline_run: Path) -> None:
    quantities = _load_json(baseline_run / "quantities" / "quantities.json")
    null_side_keys = [key for key in quantities if key.startswith("max_u_null") or key == "max_u_null_overall"]
    assert null_side_keys, "no null-side quantity keys found"
    for key in null_side_keys:
        truth_label = quantities[key].get("truth_label")
        truth = quantities[key].get("truth")
        assert truth == "null_pi", (key, truth)
        assert truth_label == "null", (key, truth_label)
    net_quantity = quantities["net_example_gridA_n103_x2"]
    assert net_quantity["truth"] == "paired"
    assert net_quantity["truth_label"] == "paired"
    geometry_ratio = quantities["lr_geometry_max_median_ratio"]
    assert "e+" in geometry_ratio["display"]
    assert len(geometry_ratio["display"]) <= 10


@pytest.mark.skipif(
    not PUBLIC_CLINICAL_GEOMETRY.is_file(),
    reason="restricted Stage 8 row-derived geometry is not distributed in the public release",
)
def test_clinical_geometry_is_locked_scope_overlay(baseline_run: Path, repo_root: Path) -> None:
    geometry = pd.read_csv(baseline_run / "analysis" / "clinical" / "geometry_computed.csv")
    manifest = _load_json(baseline_run / "analysis" / "clinical" / "geometry_manifest.json")

    assert len(geometry) == manifest["rows"] == 10_836
    assert bool(geometry["comparison_scoreable"].all())
    assert set(geometry["gene"].dropna().unique()) <= TEN_GENE_SCOPE
    assert int((geometry["tier_shift_signed"] != 0).sum()) == 120
    assert int(geometry["M_tier_shift"].sum()) == 120
    assert int(geometry["M_EP_mag"].sum()) == 622
    assert int(geometry["M_interior"].sum()) == 40
    assert int(geometry["M_boundary"].sum()) == 21

    reporting_contract = yaml.safe_load((repo_root / "config" / "reporting_contract.yaml").read_text())
    clinical = reporting_contract["sections"]["clinical_overlap"]
    rendered_text = "\n".join(str(value) for key, value in clinical.items() if key.endswith("_template"))
    assert "cardiac variant curation" not in rendered_text
    assert "cardiomyopathy cohort" not in (repo_root / "manuscript" / "walkthrough_config.yaml").read_text()


def test_current_policy_preserves_findings_in_historical_baseline_controls(
    baseline_run: Path, repo_root: Path
) -> None:
    source_paths = [
        repo_root / "README.md",
        repo_root / "RESULTS.md",
        repo_root / "REPRODUCE.md",
        repo_root / "PIPELINE.md",
        repo_root / "config" / "reporting_contract.yaml",
        repo_root / "manuscript" / "walkthrough_config.yaml",
        repo_root / "manuscript" / "visual_abstract.md",
        *sorted((repo_root / "manuscript" / "sections").glob("*.md")),
        repo_root / "formal" / "lean_module_map.md",
        repo_root / "formal" / "analysis_execution_playbook.md",
        *sorted((repo_root / "formal" / "theorem_cards").glob("*.md")),
        baseline_run / "document" / "analysis_package.pandoc.md",
        baseline_run / "document" / "walkthrough.html",
    ]
    stage7_html = repo_root / "runs" / "stage7-analysis-review" / "document" / "walkthrough.html"
    if stage7_html.exists():
        source_paths.append(stage7_html)
    report = scan_language(
        source_paths,
        parse_banned_terms(repo_root / "manuscript/controlled_vocabulary.md"),
        policy_path=repo_root / "manuscript/controlled_vocabulary_policy.yaml",
    )
    assert report["checked_file_count"] == len(source_paths)
    assert report["vocabulary_mode"] == "contextual_policy"
    assert report["status"] == "FAIL"
    assert report["violation_count"] > 0
    assert "retired_leak" in {finding["rule"] for finding in report["violations"]}
    assert any(finding["path"].endswith("analysis_package.pandoc.md") for finding in report["violations"])


def test_current_publication_sources_and_figure_metadata_follow_normative_policy(repo_root: Path) -> None:
    # The exact publication inventory differs from retained historical controls;
    # generated baseline walkthroughs are not the frozen reviewed paper pair.
    text, metadata, missing, _ = terminology_inventory(repo_root)
    assert missing == []
    tracked = set(subprocess.check_output(["git", "ls-files"], cwd=repo_root, text=True).splitlines())
    text = [path for path in text if path.relative_to(repo_root).as_posix() in tracked]
    metadata = [path for path in metadata if path.relative_to(repo_root).as_posix() in tracked]
    assert repo_root / "manuscript/versions/medrxiv/main_manuscript.md" in text
    assert repo_root / "manuscript/supplementary/supplementary_material.md" in text
    assert metadata
    report = scan_controlled_vocabulary(
        text, render_metadata_paths=metadata,
        policy_path=repo_root / "manuscript/controlled_vocabulary_policy.yaml",
    )
    assert len(report["scanned_files"]) == len(text) + len(metadata)
    assert report["hard_fail_count"] == 0, report["hard_failures"]


def test_glossary_banned_terms_cover_public_scan_terms(repo_root: Path) -> None:
    glossary_terms = set(parse_banned_terms(repo_root / "manuscript" / "controlled_vocabulary.md"))
    missing = sorted(set(DISALLOWED_PUBLIC_PHRASES) - glossary_terms)
    assert missing == []
