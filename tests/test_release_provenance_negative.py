from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import yaml

from scripts.validators import empirical_provenance, release_hygiene
from scripts.validators.empirical_provenance import (
    BASE_FIELDS,
    POLICY_FIELDS,
    POLICY_IDS,
    private_report,
    replay_table,
)
from scripts.validators.verify_exact_atlas_provenance import verify


def test_public_release_plan_checks_exact_sources_and_frozen_empirical_figures(tmp_path):
    from scripts.validators.release_candidate_check import command_plan
    plan = dict(command_plan("public", pdf_main=tmp_path/"main.pdf", pdf_supplement=tmp_path/"supp.pdf", temp_root=tmp_path))
    release = plan["manuscript_release"]
    assert release[release.index("--main-source")+1] == "manuscript/versions/medrxiv/main_manuscript.md"
    assert release[release.index("--supplement-source")+1] == "manuscript/supplementary/supplementary_material.md"
    assert release[release.index("--target")+1] == "RELEASE"
    assert "scripts.pipeline.stage9e_figure_style_check" in plan["main_figure_render_and_style"]
    assert not any("reproduce-full" in cmd or "stage8-panel32" in cmd for cmd in plan.values())


def test_svg_scan_excludes_valid_pixel_encoding_but_preserves_secret_metadata():
    import base64
    import io
    from PIL import Image, PngImagePlugin
    import re
    from scripts.validators.release_hygiene import public_scan_text
    sensitive = re.compile(r"(?:AKIA|ASIA)[0-9A-Z]{16}")
    real = Path("manuscript/figures/main_redesign_v2/figure2_simulation_failure_space_geometry.svg")
    # The actual published SVG contains an ASIA-shaped substring in its PNG
    # base64, rather than an AWS session credential.
    assert not sensitive.search(public_scan_text(real, real.read_bytes()))
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("credential", "AKIA" + "A"*16)
    stream = io.BytesIO()
    Image.new("RGB", (2,2)).save(stream, format="PNG", pnginfo=metadata)
    uri = base64.b64encode(stream.getvalue()).decode()
    svg = ('<svg xmlns="http://www.w3.org/2000/svg"><image href="data:image/png;base64,'+uri+'"/></svg>').encode()
    assert sensitive.search(public_scan_text(Path("image.svg"), svg))


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")


def test_exact_atlas_provenance_rejects_changed_csv_bytes(tmp_path: Path) -> None:
    csv_path = tmp_path / "exact.csv"
    csv_path.write_text("cell_id,value\n1,0.1\n", encoding="utf-8", newline="\n")
    from scripts.pipeline_common import sha256_file

    csv_hash = sha256_file(csv_path)
    manifest = tmp_path / "manifest.json"
    _write_json(manifest, {"out_sha256": csv_hash})
    validation = tmp_path / "validation.json"
    _write_json(validation, {"exact_csv": {"sha256": csv_hash}})
    summary = tmp_path / "summary.json"
    _write_json(
        summary,
        {
            "source": {
                "exact_sha256": csv_hash,
                "exact_manifest_sha256": sha256_file(manifest),
            }
        },
    )

    assert verify(
        exact_csv=csv_path,
        exact_manifest=manifest,
        validation_json=validation,
        summary_json=summary,
        figure_manifests=[],
    )["status"] == "PASS"

    csv_path.write_text("cell_id,value\n1,0.2\n", encoding="utf-8", newline="\n")
    assert verify(
        exact_csv=csv_path,
        exact_manifest=manifest,
        validation_json=validation,
        summary_json=summary,
        figure_manifests=[],
    )["status"] == "FAIL"


def test_private_empirical_provenance_rejects_missing_private_inputs(tmp_path: Path) -> None:
    report = private_report(tmp_path / "missing-stage8")
    assert report["status"] == "FAIL"
    assert any("missing required private artifact" in item for item in report["hard_failures"])


def test_bounded_cached_refresh_repairs_only_derived_columns_and_replays(tmp_path):
    frame = pd.DataFrame([
        {"gene": "SYNTHETIC", "ancestry": "all", "phenotype_id": "P1", "dyad": "D1",
         "phenotype_name": "Union:D24", "variant_id": "synthetic-a", "a": 3, "b": 4,
         "c": 97, "d": 196, "N1": 100, "N2": 200, "delta_EP_MLE": 99.0},
        {"gene": "SYNTHETIC", "ancestry": "all", "phenotype_id": "P1", "dyad": "D1",
         "phenotype_name": "Union:D24", "variant_id": "synthetic-b", "a": 3, "b": 6,
         "c": 97, "d": 194, "N1": 100, "N2": 200, "delta_EP_MLE": 99.0},
    ])
    cfg = yaml.safe_load(Path("config/stage8/scoring_policies.yaml").read_text())
    anchors = {("SYNTHETIC", "all", "P1", "D1"): {"target_or_anchor": 2.0}}
    updated, receipt = empirical_provenance.refresh_cached_table(frame, anchors, cfg)
    protected = ["gene", "ancestry", "phenotype_id", "dyad", "variant_id", "a", "b", "c", "d", "N1", "N2"]
    pd.testing.assert_frame_equal(frame[protected], updated[protected], check_exact=True)
    assert receipt["field_change_counts"]["delta_EP_MLE"] == 2
    assert receipt["policy_cells"] == 18
    assert not updated.columns.duplicated().any()
    table = tmp_path / "synthetic.csv"
    updated.to_csv(table, index=False)
    report = replay_table(table, anchors=anchors, k_carrier=3, w_max=4.0, cap=8.0, threshold=1.0)
    assert report["missing_required_base_fields"] == []
    assert report["mismatch_total"] == 0
    _, second = empirical_provenance.refresh_cached_table(updated, anchors, cfg)
    assert second["field_change_counts"] == {}


def test_score_replay_rejects_a_stale_policy_output(
    tmp_path: Path, monkeypatch
) -> None:
    anchor_fields = {
        "x_g_clinvar": 2.0,
        "x_g_canonical": 2.0,
        "x_g_gene_pooled": 2.0,
        "anchor_priority_used": "canonical",
        "clinvar_anchor_status": "not_available",
        "clinvar_carrier_union_method": "none",
        "anchor_mask_union_method": "union",
        "canonical_mask_union_method": "union",
        "gene_pooled_mask_union_method": "union",
        "target_or_anchor": 2.0,
    }
    row: dict[str, object] = {
        "gene": "GENE",
        "ancestry": "all",
        "phenotype_id": "P1",
        "dyad": "GENE:P1",
        "a": 3,
        "b": 4,
        "N1": 100,
        "N2": 200,
        "anchor_row_found": True,
        **anchor_fields,
    }
    for field in BASE_FIELDS:
        row[field] = 1 if field.startswith(("filter_", "mask_")) else 2.0
    for policy in POLICY_IDS:
        for field in POLICY_FIELDS:
            row[f"{field}_{policy}"] = 2.0 if field == "target_or" else 1.0
    table = tmp_path / "scored.csv"
    pd.DataFrame([row]).to_csv(table, index=False)

    monkeypatch.setattr(
        empirical_provenance,
        "attach_filters_and_estimators",
        lambda frame, *_args: frame.copy(),
    )
    monkeypatch.setattr(
        empirical_provenance,
        "compute_targets_per_policy",
        lambda **_kwargs: {policy: 2.0 for policy in POLICY_IDS},
    )
    monkeypatch.setattr(empirical_provenance, "score_cell", lambda *_args: object())
    monkeypatch.setattr(
        empirical_provenance,
        "policy_columns_for_row",
        lambda *_args, **_kwargs: {
            field: (2.0 if field == "target_or" else 1.0) for field in POLICY_FIELDS
        },
    )
    anchors = {("GENE", "all", "P1", "GENE:P1"): anchor_fields}
    good = replay_table(table, anchors=anchors, k_carrier=3, w_max=4.0, cap=12.0, threshold=0.0)
    assert good["mismatch_total"] == 0

    stale = pd.read_csv(table)
    stale.loc[0, "delta_EP_MLE"] = 99.0
    stale.to_csv(table, index=False)
    bad = replay_table(table, anchors=anchors, k_carrier=3, w_max=4.0, cap=12.0, threshold=0.0)
    assert bad["mismatch_total"] == 1
    assert bad["mismatches_by_field"]["policy:delta_EP_MLE"] == 1

    no_anchor = row.copy()
    no_anchor.update(
        anchor_row_found=False,
        anchor_priority_used="none",
        x_g_clinvar=float("nan"),
        x_g_canonical=float("nan"),
        x_g_gene_pooled=float("nan"),
        clinvar_anchor_status="no_anchor_row_for_phenotype_id",
        clinvar_carrier_union_method="no_anchor_row_for_phenotype_id",
        anchor_mask_union_method="unknown",
        canonical_mask_union_method="unknown",
        gene_pooled_mask_union_method="unknown",
    )
    pd.DataFrame([no_anchor]).to_csv(table, index=False)
    expected_missing = replay_table(
        table, anchors={}, k_carrier=3, w_max=4.0, cap=12.0, threshold=0.0
    )
    assert expected_missing["rows_without_anchor"] == 1
    assert expected_missing["policy_cells_replayed"] == len(POLICY_IDS)
    assert expected_missing["mismatch_total"] == 0

    no_anchor["delta_EP_MLE"] = 99.0
    pd.DataFrame([no_anchor]).to_csv(table, index=False)
    stale_missing = replay_table(
        table, anchors={}, k_carrier=3, w_max=4.0, cap=12.0, threshold=0.0
    )
    assert stale_missing["mismatches_by_field"]["policy:delta_EP_MLE"] == 1


def test_public_manifest_hash_mismatch_is_a_hard_failure(
    tmp_path: Path, monkeypatch
) -> None:
    root = tmp_path / "public"
    root.mkdir()
    readme = root / "README.md"
    readme.write_text("tampered\n", encoding="utf-8")
    manifest = {
        "files": [{"path": "README.md", "sha256": "0" * 64, "bytes": 9}],
        "generated_files": [],
    }
    _write_json(root / "PUBLIC_RELEASE_MANIFEST.json", manifest)
    monkeypatch.setattr(
        release_hygiene,
        "_tracked_paths",
        lambda _root: ["PUBLIC_RELEASE_MANIFEST.json", "README.md"],
    )
    monkeypatch.setattr(
        release_hygiene.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(stdout=""),
    )
    findings = release_hygiene.scan_public_manifest(repo_root=root)
    assert any(item["check"] == "PUBLIC_MANIFEST_HASH" for item in findings)
