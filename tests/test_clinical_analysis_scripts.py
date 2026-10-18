from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("pandas")
pytest.importorskip("numpy")

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.clinical_analysis.apply_admissibility import main as apply_admissibility_main
from scripts.clinical_analysis.audit_azphewas_snapshot import main as audit_azphewas_snapshot_main
from scripts.clinical_analysis.build_anchor_table import main as build_anchor_table_main
from scripts.clinical_analysis.normalize_azphewas_snapshot import main as normalize_azphewas_snapshot_main
from scripts.clinical_analysis.normalize_row_universe import main as normalize_row_universe_main
from scripts.clinical_analysis.score_geometry import (
    OUTPUT_COLUMNS as GEOMETRY_OUTPUT_COLUMNS,
)
from scripts.clinical_analysis.score_geometry import main as score_geometry_main


def test_clinical_analysis_stage_scripts_smoke(
    tmp_path: Path, repo_root: Path, monkeypatch
) -> None:
    selection_config = repo_root / "artifacts/source/clinical_analysis_v1/selection_config.yaml"
    raw = tmp_path / "az_gene_level.csv"
    raw.write_text(
        "\n".join(
            [
                "gene,traits_type,phenotype_id,phenotype_name,category_name,category_short_name,ancestry,collapsing_model,p_value,samples,cases,controls,case_frequency,control_frequency,odds_ratio,odds_ratio_lci,odds_ratio_uci,n_cases_with_qv,n_controls_with_qv",
                "BRCA1,binary,p1,Union#C509#Breast cancer,Cancer,Cancer,European,ptv,0.001,1100,100,1000,0.12,0.005,5.0,2.0,8.0,12,5",
                "BRCA1,binary,p2,Union#I10#Hypertension,Circulatory,Circulatory,African,ptv,0.5,1100,100,1000,0.02,0.004,1.2,0.8,1.8,2,4",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    row_csv = tmp_path / "az_row_universe_frozen.csv"
    row_manifest = tmp_path / "az_row_universe_frozen.manifest.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "normalize_row_universe.py",
            "--source-csv",
            str(raw),
            "--selection-config",
            str(selection_config),
            "--out-csv",
            str(row_csv),
            "--manifest-out",
            str(row_manifest),
            "--row-source-type",
            "portal_top_hit",
            "--row-mode",
            "portal-top-hit",
        ],
    )
    normalize_row_universe_main()
    rows = pd.read_csv(row_csv)
    assert list(rows["gene"]) == ["BRCA1"]
    assert rows.loc[0, "a"] == 12
    assert rows.loc[0, "b"] == 5

    anchor_source = tmp_path / "anchors.csv"
    anchor_source.write_text(
        "\n".join(
            [
                "gene,mechanism_class,scored_variant_class,phenotype_family,x_g,x_g_CI_lo,x_g_CI_hi,provenance_source,provenance_study,admissibility_rationale",
                "BRCA1,LoF_haploinsufficiency,ptv,breast_cancer,5.0,2.0,8.0,external_cohort,Synthetic study,Independent synthetic anchor",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    anchor_csv = tmp_path / "anchor_table_frozen.csv"
    anchor_manifest = tmp_path / "anchor_table_frozen.manifest.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_anchor_table.py",
            "--source-anchor-csv",
            str(anchor_source),
            "--selection-config",
            str(selection_config),
            "--out-csv",
            str(anchor_csv),
            "--manifest-out",
            str(anchor_manifest),
        ],
    )
    build_anchor_table_main()
    anchors = pd.read_csv(anchor_csv)
    assert anchors.loc[0, "gene"] == "BRCA1"
    assert anchors.loc[0, "x_g"] == 5.0

    decisions_csv = tmp_path / "admissibility_decisions.csv"
    decisions_manifest = tmp_path / "admissibility_manifest.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "apply_admissibility.py",
            "--row-universe",
            str(row_csv),
            "--anchor-table",
            str(anchor_csv),
            "--selection-config",
            str(selection_config),
            "--out-csv",
            str(decisions_csv),
            "--manifest-out",
            str(decisions_manifest),
        ],
    )
    apply_admissibility_main()
    decisions = pd.read_csv(decisions_csv)
    assert set(decisions["x_probe_label"]) == {"0.5x_g", "x_g", "2x_g", "1"}
    assert set(decisions["G1_mechanism_admissibility"]) == {"pass"}
    assert set(decisions["G2_target_or_credibility"]) == {"pass"}

    geometry_csv = tmp_path / "geometry_computed.csv"
    geometry_manifest = tmp_path / "geometry_manifest.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "score_geometry.py",
            "--row-universe",
            str(row_csv),
            "--admissibility-decisions",
            str(decisions_csv),
            "--selection-config",
            str(selection_config),
            "--out-csv",
            str(geometry_csv),
            "--manifest-out",
            str(geometry_manifest),
        ],
    )
    score_geometry_main()
    geometry = pd.read_csv(geometry_csv)
    assert len(geometry) == 4
    assert {"EP_plug_in", "EP_fixed_margin", "delta_EP", "K_1", "K_x"} <= set(geometry.columns)

    manifest = json.loads(geometry_manifest.read_text(encoding="utf-8"))
    assert manifest["stage"] == "geometry_computed"
    assert manifest["rows"] == 4


def test_anchor_json_builds_unique_anchor_keys(
    tmp_path: Path, repo_root: Path, monkeypatch
) -> None:
    selection_config = repo_root / "artifacts/source/clinical_analysis_v1/selection_config.yaml"
    anchor_json = tmp_path / "anchors.json"
    anchor_json.write_text(
        json.dumps(
            {
                "entries": [
                    {
                        "gene": "BRCA1",
                        "moi": "AD",
                        "vcep_family": "ENIGMA",
                        "clingen_disease": "BRCA1-related cancer predisposition",
                        "anchor": {
                            "anchor_OR": 8.0,
                            "anchor_OR_LCI": 6.0,
                            "anchor_OR_UCI": 10.0,
                            "anchor_p": 0.001,
                            "collapsing_model": "ptv",
                            "phenotype": "Breast cancer",
                        },
                    },
                    {
                        "gene": "BRCA2",
                        "moi": "AD",
                        "vcep_family": "ENIGMA",
                        "clingen_disease": "BRCA2-related cancer predisposition",
                        "anchor": {
                            "anchor_OR": 6.0,
                            "anchor_OR_LCI": 4.0,
                            "anchor_OR_UCI": 8.0,
                            "anchor_p": 0.002,
                            "collapsing_model": "ptv",
                            "phenotype": "Breast cancer",
                        },
                    },
                ]
            }
        )
        + "\n",
        encoding="utf-8",
    )
    anchor_csv = tmp_path / "anchor_table_frozen.csv"
    anchor_manifest = tmp_path / "anchor_table_frozen.manifest.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_anchor_table.py",
            "--source-anchor-json",
            str(anchor_json),
            "--selection-config",
            str(selection_config),
            "--out-csv",
            str(anchor_csv),
            "--manifest-out",
            str(anchor_manifest),
        ],
    )

    build_anchor_table_main()

    anchors = pd.read_csv(anchor_csv)
    assert len(anchors) == 2
    assert anchors["anchor_key"].is_unique
    assert anchors["checksum"].is_unique


def test_geometry_ignores_nonadmissible_nan_probes(
    tmp_path: Path, repo_root: Path, monkeypatch
) -> None:
    selection_config = repo_root / "artifacts/source/clinical_analysis_v1/selection_config.yaml"
    row_csv = tmp_path / "rows.csv"
    row_csv.write_text(
        "\n".join(
            [
                "row_id,gene,mechanism_class,scored_variant_class,a,b,N1,N2,OR_hat",
                "row1,BRCA1,LoF_haploinsufficiency,ptv,12,5,100,1000,5.0",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    decisions_csv = tmp_path / "decisions.csv"
    decisions_csv.write_text(
        "\n".join(
            [
                "row_id,anchor_key,x_probe_label,x_probe,G1_mechanism_admissibility,G2_target_or_credibility,G3_geometry_coverage",
                "row1,,0.5x_g,,fail,fail,not_applicable",
                "row1,anchor1,x_g,5.0,pass,pass,pass",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    geometry_csv = tmp_path / "geometry.csv"
    geometry_manifest = tmp_path / "geometry.manifest.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "score_geometry.py",
            "--row-universe",
            str(row_csv),
            "--admissibility-decisions",
            str(decisions_csv),
            "--selection-config",
            str(selection_config),
            "--out-csv",
            str(geometry_csv),
            "--manifest-out",
            str(geometry_manifest),
        ],
    )

    score_geometry_main()

    geometry = pd.read_csv(geometry_csv)
    assert len(geometry) == 1
    assert geometry.loc[0, "x_probe"] == 5.0


def test_geometry_output_schema_and_count_identities(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    selection_config = repo_root / "artifacts/source/clinical_analysis_v1/selection_config.yaml"
    row_csv = tmp_path / "rows.csv"
    rows = pd.DataFrame(
        [
            {
                "row_id": "row1",
                "gene": "BRCA1",
                "mechanism_class": "LoF_haploinsufficiency",
                "scored_variant_class": "ptv",
                "a": 12,
                "b": 5,
                "c": 88,
                "d": 995,
                "N1": 100,
                "N2": 1000,
                "OR_hat": (12 * 995) / (5 * 88),
                "carrier_count_total": 17,
            },
            {
                "row_id": "row2",
                "gene": "MYH7",
                "mechanism_class": "DN_missense",
                "scored_variant_class": "raredmg",
                "a": 20,
                "b": 10,
                "c": 180,
                "d": 1990,
                "N1": 200,
                "N2": 2000,
                "OR_hat": (20 * 1990) / (10 * 180),
                "carrier_count_total": 30,
            },
        ]
    )
    rows.to_csv(row_csv, index=False)
    decisions_csv = tmp_path / "decisions.csv"
    pd.DataFrame(
        [
            {
                "row_id": "row1",
                "anchor_key": "anchor_brca1",
                "x_probe_label": label,
                "x_probe": value,
                "G1_mechanism_admissibility": "pass",
                "G2_target_or_credibility": "pass",
                "G3_geometry_coverage": "pass",
            }
            for label, value in (
                ("0.5x_g", 2.5),
                ("x_g", 5.0),
                ("2x_g", 10.0),
                ("1", 1.0),
            )
        ]
        + [
            {
                "row_id": "row2",
                "anchor_key": "anchor_myh7",
                "x_probe_label": "x_g",
                "x_probe": 61.0,
                "G1_mechanism_admissibility": "pass",
                "G2_target_or_credibility": "pass",
                "G3_geometry_coverage": "pass",
            },
            {
                "row_id": "row2",
                "anchor_key": "anchor_myh7",
                "x_probe_label": "2x_g",
                "x_probe": 122.0,
                "G1_mechanism_admissibility": "pass",
                "G2_target_or_credibility": "fail",
                "G3_geometry_coverage": "not_applicable",
            },
        ]
    ).to_csv(decisions_csv, index=False)
    geometry_csv = tmp_path / "geometry.csv"
    geometry_manifest = tmp_path / "geometry.manifest.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "score_geometry.py",
            "--row-universe",
            str(row_csv),
            "--admissibility-decisions",
            str(decisions_csv),
            "--selection-config",
            str(selection_config),
            "--out-csv",
            str(geometry_csv),
            "--manifest-out",
            str(geometry_manifest),
        ],
    )

    score_geometry_main()

    geometry = pd.read_csv(geometry_csv)
    assert list(geometry.columns) == GEOMETRY_OUTPUT_COLUMNS
    assert len(geometry) == 5

    rows_by_id = rows.set_index("row_id")
    for scored in geometry.itertuples(index=False):
        source = rows_by_id.loc[scored.row_id]
        assert source["a"] + source["c"] == source["N1"]
        assert source["b"] + source["d"] == source["N2"]
        assert source["a"] + source["b"] == source["carrier_count_total"]
        assert scored.K_1 == pytest.approx(
            source["a"] * source["d"] - source["b"] * source["c"]
        )
        assert scored.K_x == pytest.approx(
            source["a"] * source["d"] - scored.x_probe * source["b"] * source["c"]
        )

    manifest = json.loads(geometry_manifest.read_text(encoding="utf-8"))
    assert manifest["schema_id"] == "geometry_computed_v1"
    assert manifest["rows"] == 5


def test_azphewas_snapshot_normalization_and_audit(tmp_path: Path, monkeypatch) -> None:
    gene_csv = tmp_path / "gene.csv"
    gene_csv.write_text(
        "\n".join(
            [
                "gene,traits_type,phenotype_id,phenotype_name,category_id,category_name,category_short_name,ancestry,collapsing_model,p_value,cases,controls,odds_ratio,odds_ratio_lci,odds_ratio_uci,n_cases_with_qv,n_controls_with_qv",
                "BRCA1,binary,p1,Breast cancer,c1,Cancer,Cancer,European,ptv,0.001,100,1000,5.0,2.0,8.0,12,5",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    variant_csv = tmp_path / "variant.csv"
    variant_csv.write_text(
        "\n".join(
            [
                "gene,traits_type,variant_id,variant_name,phenotype_id,phenotype_name,category_id,category_name,category_short_name,ancestry,consequence_type,pvalue,no_cases,no_controls,case_carriers,control_carriers,case_noncarriers,control_noncarriers,odds_ratio,odds_ratio_lci,odds_ratio_uci,request_id,endpoint_url",
                "MYH7,binary,v1,1-2-A-G,p2,Cardiomyopathy,c2,Circulatory,Circ,European,missense_variant,0.02,200,2000,20,10,180,1990,2.5,1.2,4.0,req1,https://azphewas.com/api/vlr/test",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    out_csv = tmp_path / "azphewas_snapshot_normalized.csv"
    manifest = tmp_path / "azphewas_snapshot_normalized.manifest.json"
    source_recon = tmp_path / "source_reconciliation.csv"
    schema_recon = tmp_path / "schema_reconciliation.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "normalize_azphewas_snapshot.py",
            "--gene-level-csv",
            str(gene_csv),
            "--variant-level-csv",
            str(variant_csv),
            "--out-csv",
            str(out_csv),
            "--manifest-out",
            str(manifest),
            "--source-reconciliation-out",
            str(source_recon),
            "--schema-reconciliation-out",
            str(schema_recon),
        ],
    )
    normalize_azphewas_snapshot_main()

    normalized = pd.read_csv(out_csv)
    assert set(normalized["endpoint_family"]) == {"glr", "vlr"}
    assert normalized["snapshot_row_id"].is_unique
    brca1 = normalized[normalized["gene"].eq("BRCA1")].iloc[0]
    assert brca1["a"] == 12
    assert brca1["b"] == 5
    assert brca1["c"] == 88
    assert brca1["d"] == 995
    assert brca1["N1"] == brca1["a"] + brca1["c"]
    assert brca1["N2"] == brca1["b"] + brca1["d"]
    assert brca1["carrier_count_total"] == brca1["a"] + brca1["b"]
    assert {
        "provenance_source_file",
        "provenance_source_sha256",
        "provenance_source_row",
        "provenance_endpoint_family",
        "provenance_normalizer_version",
    } <= set(normalized.columns)
    assert normalized["provenance_source_sha256"].str.len().eq(64).all()
    assert pd.read_csv(source_recon)["status"].eq("pass").all()
    assert pd.read_csv(schema_recon)["status"].eq("pass").all()

    audit_json = tmp_path / "audit.json"
    audit_recon = tmp_path / "audit_reconciliation.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "audit_azphewas_snapshot.py",
            "--snapshot-csv",
            str(out_csv),
            "--manifest",
            str(manifest),
            "--source-reconciliation",
            str(source_recon),
            "--schema-reconciliation",
            str(schema_recon),
            "--audit-out",
            str(audit_json),
            "--reconciliation-out",
            str(audit_recon),
        ],
    )
    audit_azphewas_snapshot_main()
    audit = json.loads(audit_json.read_text(encoding="utf-8"))
    assert audit["status"] == "PASS"
    assert audit["hard_fail_count"] == 0


def test_azphewas_snapshot_normalization_rejects_negative_derived_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gene_csv = tmp_path / "gene.csv"
    gene_csv.write_text(
        "\n".join(
            [
                "gene,traits_type,phenotype_id,phenotype_name,category_id,category_name,category_short_name,ancestry,collapsing_model,p_value,cases,controls,odds_ratio,odds_ratio_lci,odds_ratio_uci,n_cases_with_qv,n_controls_with_qv",
                "BRCA1,binary,p1,Breast cancer,c1,Cancer,Cancer,European,ptv,0.001,10,1000,5.0,2.0,8.0,12,5",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "normalize_azphewas_snapshot.py",
            "--gene-level-csv",
            str(gene_csv),
            "--out-csv",
            str(tmp_path / "snapshot.csv"),
            "--manifest-out",
            str(tmp_path / "snapshot.manifest.json"),
            "--source-reconciliation-out",
            str(tmp_path / "source_reconciliation.csv"),
            "--schema-reconciliation-out",
            str(tmp_path / "schema_reconciliation.csv"),
        ],
    )

    with pytest.raises(SystemExit, match="negative count values"):
        normalize_azphewas_snapshot_main()


def test_row_universe_normalization_rejects_negative_derived_counts(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    selection_config = repo_root / "artifacts/source/clinical_analysis_v1/selection_config.yaml"
    raw = tmp_path / "az_gene_level.csv"
    raw.write_text(
        "\n".join(
            [
                "gene,traits_type,phenotype_id,phenotype_name,category_name,category_short_name,ancestry,collapsing_model,p_value,samples,cases,controls,case_frequency,control_frequency,odds_ratio,odds_ratio_lci,odds_ratio_uci,n_cases_with_qv,n_controls_with_qv",
                "BRCA1,binary,p1,Union#C509#Breast cancer,Cancer,Cancer,European,ptv,0.001,1010,10,1000,1.2,0.005,5.0,2.0,8.0,12,5",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "normalize_row_universe.py",
            "--source-csv",
            str(raw),
            "--selection-config",
            str(selection_config),
            "--out-csv",
            str(tmp_path / "az_row_universe_frozen.csv"),
            "--manifest-out",
            str(tmp_path / "az_row_universe_frozen.manifest.json"),
        ],
    )

    with pytest.raises(SystemExit, match="negative count values"):
        normalize_row_universe_main()


def test_azphewas_snapshot_audit_fails_on_count_identity(tmp_path: Path, monkeypatch) -> None:
    snapshot = tmp_path / "bad_snapshot.csv"
    snapshot.write_text(
        "\n".join(
            [
                "snapshot_row_id,endpoint_family,snapshot_id,dataset_id,traits_type,official_acmg_sf_v32_gene,gene,phenotype_id,phenotype_name,ancestry,az_mask,mechanism_class,a,b,c,d,N1,N2,OR_hat,CI_lo,CI_hi,p,carrier_count_total,source_file,source_generation,fresh_fetch_or_inherited,raw_response_sha256,downstream_analysis_label,provenance_source,provenance_snapshot_id,provenance_dataset_id,provenance_endpoint_family,provenance_traits_type,provenance_source_file,provenance_source_sha256,provenance_source_row,provenance_normalizer_version",
                "azsnap_bad,glr,clinical_analysis_v1_analysis_subset_probe,6319c068-fd59-46d8-85ee-82d82482eb14,binary,BRCA1,BRCA1,p1,Breast cancer,European,ptv,LoF_haploinsufficiency,12,5,99,995,100,1000,5.0,2.0,8.0,0.001,17,source.csv,fresh_fetch,fresh_fetch,aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa,locked_10_gene_analysis_subset,azphewas_api,clinical_analysis_v1_analysis_subset_probe,6319c068-fd59-46d8-85ee-82d82482eb14,glr,binary,source.csv,aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa,1,azphewas_snapshot_normalized_v1",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    audit_json = tmp_path / "audit.json"
    audit_recon = tmp_path / "audit_reconciliation.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "audit_azphewas_snapshot.py",
            "--snapshot-csv",
            str(snapshot),
            "--audit-out",
            str(audit_json),
            "--reconciliation-out",
            str(audit_recon),
        ],
    )
    try:
        audit_azphewas_snapshot_main()
    except SystemExit as exc:
        assert exc.code != 0
    audit = json.loads(audit_json.read_text(encoding="utf-8"))
    assert audit["status"] == "FAIL"
    failed_checks = {row["check"] for row in audit["checks"] if not row["passed"]}
    assert "case_count_identity" in failed_checks


def test_azphewas_snapshot_normalization_fails_missing_planned_pair(
    tmp_path: Path, monkeypatch
) -> None:
    gene_csv = tmp_path / "gene.csv"
    gene_csv.write_text(
        "\n".join(
            [
                "official_acmg_sf_v32_gene,traits_type,phenotype_id,phenotype_name,ancestry,collapsing_model,p_value,cases,controls,odds_ratio,odds_ratio_lci,odds_ratio_uci,n_cases_with_qv,n_controls_with_qv,source_generation,fresh_fetch_or_inherited,downstream_analysis_label",
                "BRCA1,binary,p1,Breast cancer,European,ptv,0.001,100,1000,5.0,2.0,8.0,12,5,fresh_fetch,fresh_fetch,locked_10_gene_analysis_subset",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    plan_csv = tmp_path / "plan.csv"
    plan_csv.write_text(
        "\n".join(
            [
                "official_acmg_sf_v32_gene,endpoint_family,fresh_fetch_or_inherited,source_generation",
                "BRCA1,glr,fresh_fetch,fresh_fetch",
                "MYH7,vlr,fresh_fetch,fresh_fetch",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    request_manifest = tmp_path / "manifest.json"
    request_manifest.write_text(
        json.dumps(
            {
                "requests": [
                    {"official_acmg_sf_v32_gene": "BRCA1", "endpoint_family": "glr", "status": "success"},
                    {"official_acmg_sf_v32_gene": "MYH7", "endpoint_family": "vlr", "status": "success"},
                ]
            }
        ),
        encoding="utf-8",
    )
    failure_table = tmp_path / "failures.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "normalize_azphewas_snapshot.py",
            "--gene-level-csv",
            str(gene_csv),
            "--plan-csv",
            str(plan_csv),
            "--gene-level-manifest",
            str(request_manifest),
            "--out-csv",
            str(tmp_path / "snapshot.csv"),
            "--manifest-out",
            str(tmp_path / "snapshot.manifest.json"),
            "--source-reconciliation-out",
            str(tmp_path / "source_reconciliation.csv"),
            "--schema-reconciliation-out",
            str(tmp_path / "schema_reconciliation.csv"),
            "--failure-table",
            str(failure_table),
        ],
    )
    try:
        normalize_azphewas_snapshot_main()
    except SystemExit as exc:
        assert exc.code != 0
    failures = pd.read_csv(failure_table)
    assert list(failures["official_acmg_sf_v32_gene"]) == ["MYH7"]
    assert list(failures["status"]) == ["success_no_normalized_rows"]


def test_azphewas_snapshot_normalization_allows_inherited_missing_pair(
    tmp_path: Path, monkeypatch
) -> None:
    gene_csv = tmp_path / "gene.csv"
    gene_csv.write_text(
        "\n".join(
            [
                "official_acmg_sf_v32_gene,traits_type,phenotype_id,phenotype_name,ancestry,collapsing_model,p_value,cases,controls,odds_ratio,odds_ratio_lci,odds_ratio_uci,n_cases_with_qv,n_controls_with_qv",
                "BRCA1,binary,p1,Breast cancer,European,ptv,0.001,100,1000,5.0,2.0,8.0,12,5",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    plan_csv = tmp_path / "plan.csv"
    plan_csv.write_text(
        "\n".join(
            [
                "official_acmg_sf_v32_gene,endpoint_family,fresh_fetch_or_inherited,source_generation",
                "BRCA1,glr,fresh_fetch,fresh_fetch",
                "MYH7,vlr,inherited,inherited_source",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    request_manifest = tmp_path / "manifest.json"
    request_manifest.write_text(
        json.dumps(
            {
                "requests": [
                    {"official_acmg_sf_v32_gene": "BRCA1", "endpoint_family": "glr", "status": "success"},
                    {
                        "official_acmg_sf_v32_gene": "MYH7",
                        "endpoint_family": "vlr",
                        "status": "source-no-data",
                        "fresh_fetch_or_inherited": "inherited",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    failure_table = tmp_path / "failures.csv"
    coverage_table = tmp_path / "coverage.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "normalize_azphewas_snapshot.py",
            "--gene-level-csv",
            str(gene_csv),
            "--plan-csv",
            str(plan_csv),
            "--gene-level-manifest",
            str(request_manifest),
            "--out-csv",
            str(tmp_path / "snapshot.csv"),
            "--manifest-out",
            str(tmp_path / "snapshot.manifest.json"),
            "--source-reconciliation-out",
            str(tmp_path / "source_reconciliation.csv"),
            "--schema-reconciliation-out",
            str(tmp_path / "schema_reconciliation.csv"),
            "--coverage-table",
            str(coverage_table),
            "--failure-table",
            str(failure_table),
        ],
    )
    normalize_azphewas_snapshot_main()
    assert pd.read_csv(failure_table).empty
    coverage = pd.read_csv(coverage_table)
    inherited = coverage[coverage["official_acmg_sf_v32_gene"].eq("MYH7")].iloc[0]
    assert inherited["status"] == "inherited_allowed_missing"
