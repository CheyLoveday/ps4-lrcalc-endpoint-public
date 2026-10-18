from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from scripts.pipeline.stage9b_manuscript_checks import (
    REQUIRED_MAIN_PHRASES,
    build_clinical_endpoint_grid_payload,
    build_decomposition_rows,
    build_exact_atlas_rows,
    build_full_decomposition_rows,
    build_target_rule_rows,
    clinical_endpoint_grid_markdown,
    resolve_target_main_source,
    scan_controlled_vocabulary,
    scan_forbidden_terms,
    scan_negative_posture,
    validate_citations,
    validate_clinical_vignette_manifest,
    validate_declaration_sections,
    validate_empirical_estimand_contract,
    validate_figure_package,
    validate_generated_table_embeds,
    validate_jce_limits,
    validate_math_display_integrity,
    validate_medrxiv_metadata,
    validate_placements,
    validate_posted_readiness,
    validate_release_readiness,
    validate_supplement_callouts,
    validate_threshold_consistency,
    write_signoff_files,
)
from scripts.pipeline.sync_manuscript_tables import replace_generated_block
from scripts.pipeline_common import load_json, load_yaml


def test_public_frozen_clinical_text_is_hash_bound_and_returns_no_record_payload(tmp_path, monkeypatch):
    import hashlib
    import json
    from scripts.pipeline.stage9b_manuscript_checks import build_clinical_endpoint_grid_payload, clinical_endpoint_grid_markdown
    monkeypatch.chdir(tmp_path)
    path=Path("runs/stage9-manuscript-checks/tables/clinical_endpoint_grid.md")
    path.parent.mkdir(parents=True)
    text="**Panel A. Grid definitions.**\n"+"\n".join(f"| {p} | proximity | placement |" for p in "ABCDEFGHI")+"\n**Panel B. Complete cell counts.**\n**Panel C. Source identity and target rule.**\n"+"\n".join(f"| Figure 5 {p}.1 | analysis | target |" for p in "ABCDEFGHI")+"\n**Panel D. Source counts and target placement.**\n"
    path.write_text(text)
    manifest={"schema_id":"ps4_lrcalc_public_export_manifest_v1","visibility_at_creation":"private","selection_policy":"scripts.release.export_public_repo.include_path/v1","files":[{"path":path.as_posix(),"bytes":len(text.encode()),"sha256":hashlib.sha256(text.encode()).hexdigest()}]}
    Path("PUBLIC_RELEASE_MANIFEST.json").write_text(json.dumps(manifest))
    payload=build_clinical_endpoint_grid_payload()
    assert payload["selected_rows"] == []
    assert payload["cell_count"] == payload["selected_row_count"] == 9
    assert clinical_endpoint_grid_markdown() == text
    canonical_preview = (tmp_path / "manuscript/figures/main_redesign_v2/figure5_supplementary_table_s9_preview.json").resolve()
    assert build_clinical_endpoint_grid_payload(canonical_preview) == payload
    assert clinical_endpoint_grid_markdown(canonical_preview.with_suffix(".md")) == text
    with pytest.raises(FileNotFoundError,match="substitution refused"):
        build_clinical_endpoint_grid_payload(Path("custom-missing.json"))
    with pytest.raises(FileNotFoundError,match="substitution refused"):
        build_clinical_endpoint_grid_payload((tmp_path / "elsewhere/figure5_supplementary_table_s9_preview.json").resolve())
    with pytest.raises(FileNotFoundError,match="substitution refused"):
        clinical_endpoint_grid_markdown((tmp_path / "elsewhere/figure5_supplementary_table_s9_preview.md").resolve())
    path.write_text(text+"tampered")
    with pytest.raises(ValueError,match="differs from its hash"):
        build_clinical_endpoint_grid_payload()


def test_public_frozen_clinical_text_rejects_unlisted_publication(tmp_path,monkeypatch):
    import json
    from scripts.pipeline.stage9b_manuscript_checks import build_clinical_endpoint_grid_payload
    monkeypatch.chdir(tmp_path)
    Path("PUBLIC_RELEASE_MANIFEST.json").write_text(json.dumps({"schema_id":"ps4_lrcalc_public_export_manifest_v1","visibility_at_creation":"private","selection_policy":"scripts.release.export_public_repo.include_path/v1","files":[]}))
    with pytest.raises(ValueError,match="missing or differs"):
        build_clinical_endpoint_grid_payload()


def test_stage9b_target_rule_table_matches_locked_stage8_values(repo_root: Path) -> None:
    status = load_json(repo_root / "runs" / "stage8-panel32" / "audit" / "publication_status.json")

    rows = build_target_rule_rows(status)
    by_key = {(row["source_analysis_level"], row["source_policy"]): row for row in rows}

    assert by_key[("variant_level", "MLE_CI_upper")]["n_disagree"] == 127
    assert by_key[("variant_level", "MLE_CI_upper")]["n_admissible"] == 745
    assert by_key[("variant_level", "MLE_CI_upper")]["predicate"] == "mask_tier_flip_MLE_CI_upper"
    assert by_key[("variant_level", "MLE")]["n_disagree"] == 102
    assert by_key[("variant_level", "MLE")]["n_common_disagree"] == 2
    assert by_key[("variant_level", "MLE")]["n_common_support"] == 317
    assert by_key[("variant_level", "anchor_chained")]["display"] == "4 / 598 = 0.67%"
    assert by_key[("class_burden", "MLE")]["display"] == "24 / 1,934 = 1.2%"
    assert by_key[("class_burden", "MLE")]["n_common_disagree"] == 4
    assert by_key[("class_burden", "MLE")]["n_common_support"] == 603
    assert by_key[("class_burden", "anchor_clinvar_only")]["display"] == "non-estimable"
    assert ("variant_level", "anchor_canonical_only") not in by_key
    assert ("variant_level", "anchor_gene_pooled") not in by_key


def test_stage9b_decomposition_table_matches_locked_stage8_values(repo_root: Path) -> None:
    decomposition = load_json(repo_root / "runs" / "stage8-panel32" / "audit" / "endpoint_decomposition.json")

    rows = build_decomposition_rows(decomposition)
    by_key = {(row["source_analysis_level"], row["source_policy"]): row for row in rows}

    assert by_key[("variant_level", "MLE")]["disagreements"] == 102
    assert by_key[("variant_level", "MLE")]["comparator_component"] == 102
    assert by_key[("variant_level", "MLE_CI_upper")]["comparator_component"] == 58
    assert by_key[("variant_level", "MLE_CI_upper")]["target_component"] == 69
    assert by_key[("variant_level", "MLE_x2")]["target_component"] == 48
    assert by_key[("variant_level", "MLE_x2")]["comparator_component"] == 1
    assert by_key[("class_burden", "anchor_chained")]["target_component"] == 32
    assert by_key[("class_burden", "anchor_chained")]["comparator_component"] == 5


def test_stage9b_exact_atlas_tables_use_exact_threshold_run(repo_root: Path) -> None:
    exact = pd.read_csv(repo_root / "runs/stage9-exact-threshold-atlas/exact/full_exact.csv")

    target_rows = build_exact_atlas_rows(exact, truth="alt_fixed", limit=1)
    neutral_rows = build_exact_atlas_rows(exact, truth="null_pi", limit=1)

    assert target_rows[0]["grid_id"] == "imbalance_1_9_10k"
    assert target_rows[0]["n"] == 800
    assert target_rows[0]["x"] == 1.075
    assert abs(target_rows[0]["pr_tier_discordant"] - 0.23626304402302667) < 1e-12
    assert neutral_rows[0]["grid_id"] == "imbalance_1_9_10k"
    assert neutral_rows[0]["n"] == 1000
    assert neutral_rows[0]["x"] == 1.2
    assert abs(neutral_rows[0]["pr_tier_discordant"] - 0.25530838919049414) < 1e-12


def test_stage9b_exact_atlas_matches_signed_tier_contract(repo_root: Path) -> None:
    exact = pd.read_csv(repo_root / "runs/stage9-exact-threshold-atlas/exact/full_exact.csv")
    summary = load_json(repo_root / "runs/stage9-exact-threshold-atlas/audit/summary.json")

    assert set(exact["tier_contract_id"]) == {"signed_tavtigian_ep_base_2p08_v1"}
    direction = summary["direction_summary"]
    assert direction["nonzero_discordance_cells"] == 820
    assert direction["cells_with_upgrade_probability"] == 496
    assert direction["cells_with_downgrade_probability"] == 592
    assert direction["cells_with_both_upgrade_and_downgrade_probability"] == 268
    assert abs(direction["max_tier_discordance"] - 0.25530838919049414) < 1e-12


def test_stage9b_full_decomposition_collapses_duplicate_anchor_outputs(
    repo_root: Path,
) -> None:
    decomposition = load_json(repo_root / "runs/stage8-panel32/audit/endpoint_decomposition.json")

    rows = build_full_decomposition_rows(decomposition)
    labels = [row["target_rule"] for row in rows]

    assert len(rows) == 14
    assert labels.count("Dataset-derived gene/dyad anchor") == 2
    assert "Dataset-derived canonical-class anchor" not in labels
    assert "Dataset-derived gene-pooled anchor" not in labels


def test_generated_block_sync_replaces_only_named_block() -> None:
    text = "Before\n<!-- BEGIN GENERATED main_table_2 -->\nold\n<!-- END GENERATED main_table_2 -->\nAfter\n"

    updated = replace_generated_block(text, "main_table_2", "| A |\n| --- |\n| 1 |\n")

    assert "old" not in updated
    assert "| 1 |" in updated
    assert updated.startswith("Before\n")
    assert updated.endswith("After\n")


def test_stage9b_empirical_estimand_contract_passes_current_outputs(repo_root: Path) -> None:
    status = load_json(repo_root / "runs/stage8-panel32/audit/publication_status.json")
    decomposition = load_json(repo_root / "runs/stage8-panel32/audit/endpoint_decomposition.json")

    assert validate_empirical_estimand_contract(status, decomposition) == []


def test_stage9b_placement_validation_rejects_unassigned() -> None:
    failures = validate_placements(
        {
            "figures": [{"id": "main_figure_1", "display_number": 1, "placement": "unassigned"}],
            "tables": [{"id": "main_table_1", "display_number": 1, "placement": "main"}],
        }
    )

    assert failures
    assert failures[0]["check"] == "placement"


def test_stage9b_figure_package_requires_output_files(tmp_path: Path) -> None:
    manifest = {
        "figures": [{"id": "main_figure_1", "display_number": 1, "placement": "main"}],
    }

    failures = validate_figure_package(
        manifest,
        tmp_path / "manuscript" / "figures" / "figure_package_manifest.json",
        root=tmp_path,
    )

    assert failures == [
        {
            "check": "figure_package",
            "id": "main_figure_1",
            "message": "figure manifest item is missing output_file",
        }
    ]


def test_stage9b_manifest_packaged_figures_exist(repo_root: Path) -> None:
    manifest = load_yaml(repo_root / "manuscript" / "manuscript_manifest.yaml")

    failures = validate_figure_package(
        manifest,
        repo_root / "manuscript" / "figures" / "figure_package_manifest.json",
        root=repo_root,
    )

    assert failures == []


def test_stage9b_clinical_endpoint_grid_support_table_matches_figure5(repo_root: Path) -> None:
    preview_json = (
        repo_root / "manuscript" / "figures" / "main_redesign_v2" / "figure5_supplementary_table_s9_preview.json"
    )
    preview_md = repo_root / "manuscript" / "figures" / "main_redesign_v2" / "figure5_supplementary_table_s9_preview.md"

    payload = build_clinical_endpoint_grid_payload(preview_json)
    rendered = clinical_endpoint_grid_markdown(preview_md)

    assert payload["schema_id"] == "stage9b_clinical_endpoint_grid_table_v1"
    assert payload["cell_count"] == 9
    assert payload["selected_row_count"] >= 9
    assert "deliberately selected, high-contrast examples" in payload["selection_note"]
    assert "#### Full cell summaries" in rendered
    assert "#### Selected displayed rows" in rendered
    assert "Target-rule evaluations" in rendered
    assert "Dataset-derived gene/dyad anchor" in rendered
    assert "chained anchor" not in rendered
    assert "not used to estimate rates" in rendered
    row_text = rendered if payload.get("public_frozen_publication_text") else str(payload["selected_rows"])
    assert "overcall" in row_text
    assert "undercall" in row_text
    assert "PS4 evidence strength unchanged" in row_text


def test_stage9b_required_phrases_include_clinical_risk_spine() -> None:
    expected = {
        "PS4 can become a load-bearing evidence element",
        "Box 1",
        "conditional on a prespecified target odds ratio",
        "empirical relevance and stress-test analysis",
        "deliberately selected, high-contrast examples",
        "deliberately selected",
        "illustrative rather than representative",
        "not used to estimate rates",
        "Supplementary Methods S9",
        "Supplementary Table S9",
    }
    assert expected.issubset(REQUIRED_MAIN_PHRASES)


@pytest.mark.parametrize(
    ("gap", "display"),
    [(-6.4e-16, "0.00"), (-0.0049, "0.00"), (0.0, "0.00"),
     (6.4e-16, "0.00"), (-0.006, "-0.01"), (0.006, "0.01")],
)
def test_s9_target_gap_display_preserves_numeric_source(
    tmp_path: Path, gap: float, display: str,
) -> None:
    row = {
        "anonymized_row_id": "A.1", "analysis_level": "variant level",
        "target_rule": "observed MLE", "case_carriers": 10,
        "control_carriers": 5, "observed_or": 2.0, "target_or": 2.0,
        "target_gap_log2": gap, "fixed_lr": "1.2", "implemented_lr": "1.3",
        "threshold_proximity": 0.2, "tier_delta": 0,
        "trajectory_role": "PS4 evidence strength unchanged",
    }
    preview = tmp_path / "preview.json"
    preview.write_text(json.dumps({"full_cell_summaries": [], "selected_rows": [row]}))
    original_bytes = preview.read_bytes()
    markdown = clinical_endpoint_grid_markdown(preview.with_suffix(".md"))
    assert f"| A.1 | 10 | 5 | 2 | 2 | {display} |" in markdown
    assert build_clinical_endpoint_grid_payload(preview)["selected_rows"][0]["target_gap_log2"] == gap
    assert preview.read_bytes() == original_bytes


def test_stage9b_forbidden_term_scan_catches_internal_labels(tmp_path: Path) -> None:
    manuscript = tmp_path / "main.md"
    manuscript.write_text(
        "The policy matrix reports analysis granularity and canonical_headline values.\n",
        encoding="utf-8",
    )

    findings = scan_forbidden_terms([manuscript])

    assert {finding["term"] for finding in findings} >= {
        "policy matrix",
        "granularity",
        "canonical_headline",
    }


def test_stage9b_negative_posture_scan_catches_defensive_sentence_openers(
    tmp_path: Path,
) -> None:
    manuscript = tmp_path / "main.md"
    manuscript.write_text(
        "This paper is not a critique of PS4. The next sentence is constructive.\n"
        "It does not compare every possible model.\n",
        encoding="utf-8",
    )

    findings = scan_negative_posture([manuscript])

    assert {finding["pattern"] for finding in findings} >= {
        "paper_is_not",
        "defensive_it_does_not",
    }


def test_stage9b_vocabulary_policy_rejects_old_title_and_visible_figure_terms(
    tmp_path: Path,
) -> None:
    policy = Path("manuscript/controlled_vocabulary_policy.yaml")
    manuscript = tmp_path / "main.md"
    metadata = tmp_path / "figure.render.json"
    manuscript.write_text(
        "# A fixed-region formulation restores construct validity to continuous PS4 likelihood-ratio scoring\n",
        encoding="utf-8",
    )
    metadata.write_text(
        json.dumps(
            {
                "claim": "Clinical endpoint movement changes evidence.",
                "data_source": "runs/stage8-panel32/audit/endpoint_decomposition_rows.csv",
            }
        ),
        encoding="utf-8",
    )

    report = scan_controlled_vocabulary(
        [manuscript],
        policy_path=policy,
        render_metadata_paths=[metadata],
    )

    rules = {finding["rule"] for finding in report["hard_failures"]}
    assert {"old_manuscript_title", "clinical_endpoint", "endpoint_movement"} <= rules


def test_stage9b_vocabulary_policy_rejects_regressive_comparator_and_target_rule_terms(
    tmp_path: Path,
) -> None:
    manuscript = tmp_path / "main.md"
    manuscript.write_text(
        "The benign/neutral cutoff was compared across policy evaluations using a chained anchor. "
        "The score compares models for pathogenicity and benignity.\n",
        encoding="utf-8",
    )

    report = scan_controlled_vocabulary([manuscript])

    assert {finding["rule"] for finding in report["hard_failures"]} >= {
        "benign_neutral_cutoff",
        "pathogenicity_benignity_models",
        "policy_evaluations",
        "chained_anchor",
    }


def test_stage9b_vocabulary_policy_allows_literal_integral_endpoint_and_code_identifiers(
    tmp_path: Path,
) -> None:
    manuscript = tmp_path / "main.md"
    manuscript.write_text(
        "In the integral, these probability cutoffs are the mathematical endpoints "
        "of the likelihood ranges.\n\n"
        "`runs/stage8-panel32/audit/endpoint_decomposition_rows.csv` and "
        "`canonical_headline` are repository identifiers.\n",
        encoding="utf-8",
    )

    report = scan_controlled_vocabulary([manuscript])

    assert report["hard_fail_count"] == 0
    assert report["warning_count"] == 0


def test_stage9b_target_source_routing_uses_configured_publication_source() -> None:
    main, failures = resolve_target_main_source(
        target="JCE",
        explicit_source=None,
        manifest_source="manuscript/main_manuscript.md",
        versions_manifest_path=Path("manuscript/manuscript_versions.yaml"),
    )

    assert main == Path("manuscript/versions/jce/main_manuscript.md")
    assert failures == []


def test_stage9b_target_source_routing_rejects_mismatch() -> None:
    main, failures = resolve_target_main_source(
        target="JCE",
        explicit_source="manuscript/main_manuscript.md",
        manifest_source="manuscript/main_manuscript.md",
        versions_manifest_path=Path("manuscript/manuscript_versions.yaml"),
    )

    assert main == Path("manuscript/main_manuscript.md")
    assert failures[0]["check"] == "target_source_routing"


def test_stage9b_math_display_integrity_catches_corrupted_delimiters(tmp_path: Path) -> None:
    manuscript = tmp_path / "main.md"
    manuscript.write_text(
        "Intro\n[\nx=1\n]\n\n\\[\ny=2\n## broken\n",
        encoding="utf-8",
    )

    findings = validate_math_display_integrity([manuscript])

    assert any("bare display-math delimiter" in finding["message"] for finding in findings)
    assert any("Markdown heading/rule artifact" in finding["message"] for finding in findings)
    assert any("has no closer" in finding["message"] for finding in findings)


def test_stage9b_threshold_consistency_rejects_mixed_rounding(tmp_path: Path) -> None:
    main = tmp_path / "main.md"
    supplement = tmp_path / "supplement.md"
    main.write_text("Thresholds: 2.08, 4.33, 18.7, 350.\n", encoding="utf-8")
    supplement.write_text("", encoding="utf-8")

    findings = validate_threshold_consistency(main, [main, supplement])

    assert any(finding.get("threshold") == "4.3" for finding in findings)
    assert any(finding.get("threshold") == "4.33" for finding in findings)


def test_stage9b_generated_table_embed_check_requires_exact_table(tmp_path: Path) -> None:
    main = tmp_path / "main.md"
    target_table = tmp_path / "target.md"
    decomp_table = tmp_path / "decomp.md"
    target_table.write_text("| A |\n| --- |\n| 1 |\n", encoding="utf-8")
    decomp_table.write_text("| B |\n| --- |\n| 2 |\n", encoding="utf-8")
    main.write_text("### Table 2\n\n| A |\n| --- |\n| 99 |\n\n### Table 3\n\n| B |\n| --- |\n| 2 |\n", encoding="utf-8")

    findings = validate_generated_table_embeds(
        main,
        {
            "target_rule_sensitivity_markdown": target_table.as_posix(),
            "endpoint_component_decomposition_markdown": decomp_table.as_posix(),
        },
    )

    assert findings == [
        {
            "check": "embedded_generated_table",
            "table_id": "main_table_2",
            "path": target_table.as_posix(),
            "message": "embedded manuscript table does not match generated Stage 9B table",
        }
    ]


def test_stage9b_clinical_vignette_manifest_requires_generated_outputs() -> None:
    outputs = {
        "clinical_endpoint_grid_markdown": "runs/stage9-manuscript-checks/tables/clinical_endpoint_grid.md",
        "clinical_endpoint_grid_json": "runs/stage9-manuscript-checks/tables/clinical_endpoint_grid.json",
    }
    manifest = {
        "tables": [
            {
                "id": "supplementary_table_9",
                "display_number": 9,
                "placement": "supplement",
                "generated_from": "clinical_endpoint_grid",
                "output_markdown": outputs["clinical_endpoint_grid_markdown"],
                "output_json": "stale.json",
            }
        ]
    }

    findings = validate_clinical_vignette_manifest(manifest, outputs)

    assert findings == [
        {
            "check": "clinical_vignette_manifest",
            "id": "supplementary_table_9",
            "field": "output_json",
            "expected": outputs["clinical_endpoint_grid_json"],
            "observed": "stale.json",
            "message": "clinical endpoint-grid manifest field is stale",
        }
    ]


def test_stage9b_clinical_vignette_manifest_allows_version_output_root() -> None:
    outputs = {
        "clinical_endpoint_grid_markdown": (
            "runs/stage9-manuscript-checks/versions/jce/tables/clinical_endpoint_grid.md"
        ),
        "clinical_endpoint_grid_json": (
            "runs/stage9-manuscript-checks/versions/jce/tables/clinical_endpoint_grid.json"
        ),
    }
    manifest = {
        "tables": [
            {
                "id": "supplementary_table_9",
                "display_number": 9,
                "placement": "supplement",
                "generated_from": "clinical_endpoint_grid",
                "output_markdown": ("runs/stage9-manuscript-checks/tables/clinical_endpoint_grid.md"),
                "output_json": ("runs/stage9-manuscript-checks/tables/clinical_endpoint_grid.json"),
            }
        ]
    }

    findings = validate_clinical_vignette_manifest(
        manifest,
        outputs,
        allow_generated_output_root_override=True,
    )

    assert findings == []


def test_stage9b_supplement_callouts_require_every_manifest_object(tmp_path: Path) -> None:
    main = tmp_path / "main.md"
    main.write_text(
        "Supplementary Methods S1 and Supplementary Figure S1 are cited.\n",
        encoding="utf-8",
    )
    manifest = {
        "supplement_methods": [{"id": "sm1", "display_number": 1}],
        "figures": [{"id": "sf1", "display_number": 1, "placement": "supplement"}],
        "tables": [{"id": "st1", "display_number": 1, "placement": "supplement"}],
        "supplement_sections": [{"id": "scope", "title": "Supplementary Validation Scope"}],
    }

    findings = validate_supplement_callouts(main, manifest)

    assert {finding["label"] for finding in findings} == {
        "Supplementary Table S1",
        "Supplementary Validation Scope",
    }


def test_stage9b_declaration_sections_require_data_and_ai_fields(tmp_path: Path) -> None:
    main = tmp_path / "main.md"
    main.write_text(
        "## Data and code availability\n\nRepository commit: pending. Archive DOI: pending.\n\n"
        "## Declaration of generative AI and AI-assisted technologies in the manuscript "
        "preparation process\n\nOpenAI assisted.\n",
        encoding="utf-8",
    )

    findings = validate_declaration_sections(main)

    assert any(finding["check"] == "data_code_availability" for finding in findings)
    assert any(finding["check"] == "ai_declaration" for finding in findings)


def test_stage9b_jce_limits_count_abstract_and_main_objects(tmp_path: Path) -> None:
    main = tmp_path / "main.md"
    bib = tmp_path / "refs.bib"
    main.write_text(
        "## Abstract\n\n" + "word " * 351 + "\n\n## Body\n\n" + "word " * 3001,
        encoding="utf-8",
    )
    bib.write_text("@article{A,\n}\n", encoding="utf-8")
    manifest = {
        "figures": [{"id": f"f{i}", "display_number": i, "placement": "main"} for i in range(1, 7)],
        "tables": [{"id": f"t{i}", "display_number": i, "placement": "main"} for i in range(1, 7)],
    }

    findings = validate_jce_limits(main, manifest, bib)

    assert {finding["check"] for finding in findings} >= {
        "jce_abstract_word_count",
        "jce_main_word_count",
        "jce_main_figure_count",
        "jce_main_table_count",
    }


@pytest.mark.parametrize("body_words, over_limit", [(3000, False), (3001, True)])
def test_jce_body_limit_excludes_title_metadata_and_remains_exact(
    tmp_path: Path, body_words: int, over_limit: bool,
) -> None:
    main = tmp_path / "main.md"
    bib = tmp_path / "refs.bib"
    title_page = "# Title\n\n**Author:** " + "metadata " * 500 + "\n\n"
    main.write_text(title_page + "## Abstract\n\nShort abstract.\n\n## Introduction\n\n" + "word " * body_words)
    bib.write_text("")
    findings = validate_jce_limits(main, {"figures": [], "tables": []}, bib)
    word_findings = [finding for finding in findings if finding["check"] == "jce_main_word_count"]
    assert bool(word_findings) == over_limit
    if over_limit:
        assert word_findings[0]["word_count"] == 3001


def test_stage9b_medrxiv_metadata_requires_versioning_fields(tmp_path: Path) -> None:
    main = tmp_path / "main.md"
    main.write_text(
        "## Preprint versioning and journal submission disclosure\n\n"
        "Preprint status: preprint, not peer reviewed. Preprint DOI: pending.\n",
        encoding="utf-8",
    )

    findings = validate_medrxiv_metadata(main)

    assert {finding.get("phrase") for finding in findings} >= {
        "Preprint version/date:",
        "Supplement version:",
        "Journal submission disclosure:",
    }


def test_stage9b_citations_are_checked_in_both_directions(tmp_path: Path) -> None:
    manuscript = tmp_path / "main.md"
    references = tmp_path / "references.bib"
    manuscript.write_text("Claim [@Used].\n", encoding="utf-8")
    references.write_text(
        "@article{Used,\n  title={Used}\n}\n\n@article{Unused,\n  title={Unused}\n}\n",
        encoding="utf-8",
    )

    report = validate_citations([manuscript], references)

    assert report["unknown"] == []
    assert report["unused"] == ["Unused"]


def test_stage9b_release_readiness_rejects_pending_metadata_and_missing_license(
    tmp_path: Path,
) -> None:
    main = tmp_path / "main.md"
    supplement = tmp_path / "supplement.md"
    main.write_text(
        "## Data and code availability\n\nRepository commit: pending release tag. "
        "Archive DOI: pending. License: pending. Restricted-data caveat: present.\n\n"
        "## Preprint versioning and journal submission disclosure\n\n"
        "Preprint status: preprint, not peer reviewed. Preprint version/date: v1, date pending. "
        "Supplement version: v1. Preprint DOI: pending. Preprint license: pending. "
        "Published article link: not available at initial preprint posting. "
        "Journal submission disclosure: present.\n",
        encoding="utf-8",
    )
    supplement.write_text(
        "gene/phenotype label release pending final redistribution review\n",
        encoding="utf-8",
    )

    findings = validate_release_readiness(main, supplement, root=tmp_path)

    checks = {finding["check"] for finding in findings}
    assert "release_metadata" in checks
    assert "release_license" in checks
    assert any(finding.get("pattern") == "redistribution_pending" for finding in findings)


def test_stage9b_release_readiness_rejects_author_and_repository_placeholders(
    tmp_path: Path,
) -> None:
    main = tmp_path / "main.md"
    supplement = tmp_path / "supplement.md"
    metadata = tmp_path / "submission_metadata.md"
    (tmp_path / "LICENSE").write_text("MIT\n", encoding="utf-8")
    main.write_text(
        "**Corresponding author:** Dr Chey Loveday; "
        "[PUBLIC CORRESPONDENCE EMAIL REQUIRED BEFORE DEPOSIT]\n\n"
        "## Data and code availability\n\nRepository commit: v1.0.0. "
        "Archive DOI: assigned after deposit. License: MIT. "
        "Restricted-data caveat: present. The repository is private during final review.\n\n"
        "## Preprint versioning and journal submission disclosure\n\n"
        "Final author release approval: pending.\n",
        encoding="utf-8",
    )
    supplement.write_text("Final supplement.\n", encoding="utf-8")
    metadata.write_text(
        "Funding: [AUTHOR CONFIRMATION REQUIRED]\n",
        encoding="utf-8",
    )

    findings = validate_release_readiness(
        main,
        supplement,
        root=tmp_path,
        submission_metadata_path=metadata,
    )

    patterns = {finding.get("pattern") for finding in findings if finding["check"] == "release_unresolved_marker"}
    assert {
        "bracketed_confirmation",
        "release_approval_pending",
    } <= patterns
    assert "private_repository" not in patterns

    posted_patterns = {finding.get("pattern") for finding in validate_posted_readiness(main)}
    assert {"private_repository"} <= posted_patterns


def test_stage9b_writes_target_specific_signoff(tmp_path: Path) -> None:
    out_root = tmp_path / "stage9"
    audit_root = out_root / "audit"
    audit_root.mkdir(parents=True)
    (audit_root / "signoff.json").write_text('{"target":"DEFAULT"}\n', encoding="utf-8")
    signoff = {"status": "PASS", "target": "JCE"}

    write_signoff_files(out_root, audit_root, "JCE", signoff)

    generic = json.loads((out_root / "audit" / "signoff.json").read_text(encoding="utf-8"))
    assert generic["target"] == "DEFAULT"
    assert (out_root / "jce" / "audit" / "signoff.json").exists()
