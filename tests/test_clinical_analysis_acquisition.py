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

from scripts.clinical_analysis import fetch_azphewas_gene_level as gene_fetch
from scripts.clinical_analysis import fetch_azphewas_variant_level as variant_fetch
from scripts.clinical_analysis import common as clinical_common
from scripts.clinical_analysis.S00_declare_analysis_frame import (
    main as declare_analysis_frame_main,
)
from scripts.clinical_analysis.build_azphewas_fetch_plan import (
    ENDPOINT_FAMILIES,
    build_plan,
    main as build_fetch_plan_main,
)
from scripts.clinical_analysis.common import load_official_seed_genes
from scripts.clinical_analysis.normalize_azphewas_snapshot import (
    main as normalize_azphewas_snapshot_main,
)


def test_official_seed_contains_locked_ten_gene_subset(repo_root: Path) -> None:
    seed = repo_root / "workflow/clinical_analysis/seeds/acmg_sf_v32_official_gene_list_seed.csv"

    genes = load_official_seed_genes(seed)

    assert len(clinical_common.LOCKED_ANALYSIS_SUBSET) == 10
    assert clinical_common.LOCKED_ANALYSIS_SUBSET <= set(genes)


def test_fetch_plan_is_deterministic_and_covers_both_endpoint_families(repo_root: Path) -> None:
    seed = repo_root / "workflow/clinical_analysis/seeds/acmg_sf_v32_official_gene_list_seed.csv"
    args = type(
        "Args",
        (),
        {
            "official_seed_csv": str(seed),
            "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
            "traits_type": "binary",
            "base_url": "https://azphewas.com",
            "fetch_scope": "locked_10_gene_analysis_subset",
            "downstream_analysis_label": "locked_10_gene_analysis_subset",
            "source_generation": "fresh_fetch",
            "fresh_fetch_or_inherited": "fresh_fetch",
        },
    )()

    first = build_plan(args)
    second = build_plan(args)

    pd.testing.assert_frame_equal(first, second)
    assert len(first) == 20
    assert first["official_acmg_sf_v32_gene"].nunique() == 10
    assert set(first["official_acmg_sf_v32_gene"]) == clinical_common.LOCKED_ANALYSIS_SUBSET
    assert sorted(first["endpoint_family"].unique()) == ENDPOINT_FAMILIES
    assert set(first.groupby("gene")["endpoint_family"].nunique()) == {2}
    assert set(first["status"]) == {"planned"}
    assert first["request_id"].is_unique
    assert set(first["official_acmg_sf_v32_gene"]) == set(first["gene"])
    brca1_vlr = first[(first["gene"] == "BRCA1") & (first["endpoint_family"] == "vlr")].iloc[0]
    assert (
        brca1_vlr["portal_url"]
        == "https://azphewas.com/geneView/6319c068-fd59-46d8-85ee-82d82482eb14/BRCA1/vlr/binary"
    )


def test_fetch_plan_remains_locked_to_ten_gene_scope(repo_root: Path) -> None:
    seed = repo_root / "workflow/clinical_analysis/seeds/acmg_sf_v32_official_gene_list_seed.csv"
    args = type(
        "Args",
        (),
        {
            "official_seed_csv": str(seed),
            "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
            "traits_type": "binary",
            "base_url": "https://azphewas.com",
            "fetch_scope": "subset_for_display_only",
            "downstream_analysis_label": "late_onset_ad_subset",
            "source_generation": "fresh_fetch",
            "fresh_fetch_or_inherited": "fresh_fetch",
        },
    )()

    plan = build_plan(args)

    assert len(plan) == 20
    assert plan["official_acmg_sf_v32_gene"].nunique() == 10
    assert set(plan["official_acmg_sf_v32_gene"]) == clinical_common.LOCKED_ANALYSIS_SUBSET
    assert sorted(plan["endpoint_family"].unique()) == ["glr", "vlr"]
    assert set(plan["fetch_scope"]) == {"subset_for_display_only"}
    assert set(plan["downstream_analysis_label"]) == {"late_onset_ad_subset"}


def test_fetch_plan_cli_writes_manifest_without_network(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed = repo_root / "workflow/clinical_analysis/seeds/acmg_sf_v32_official_gene_list_seed.csv"
    plan_out = tmp_path / "plan.csv"
    manifest_out = tmp_path / "manifest.json"

    monkeypatch.setattr(
        "scripts.clinical_analysis.common.urlopen",
        lambda *args, **kwargs: pytest.fail("fetch-plan builder should not call the network"),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_azphewas_fetch_plan.py",
            "--official-seed-csv",
            str(seed),
            "--plan-out",
            str(plan_out),
            "--manifest-out",
            str(manifest_out),
            "--fetch-scope",
            "subset_for_smoke",
            "--downstream-analysis-label",
            "smoke_subset",
        ],
    )

    build_fetch_plan_main()

    plan = pd.read_csv(plan_out)
    manifest = json.loads(manifest_out.read_text(encoding="utf-8"))
    assert len(plan) == 20
    assert manifest["stage"] == "azphewas_fetch_plan"
    assert manifest["rows"] == 20
    assert manifest["genes"] == 10
    assert manifest["endpoint_families"] == ["glr", "vlr"]
    assert manifest["sources"][0]["status"] == "source"
    assert manifest["selection"]["fetch_scope"] == "subset_for_smoke"
    assert manifest["selection"]["downstream_analysis_label"] == "smoke_subset"


@pytest.mark.parametrize(
    "snapshot_id",
    [
        "clinical_analysis_v1_analysis_subset_probe",
        "500k",
        "ukb_500k",
        "azphewas_wgs_500k",
    ],
)
def test_resolve_azphewas_snapshot_accepts_known_500k_aliases(
    snapshot_id: str,
) -> None:
    assert clinical_common.resolve_azphewas_snapshot(snapshot_id) == clinical_common.AZPHEWAS_500K_DATASET_ID


def test_resolve_azphewas_snapshot_accepts_dataset_uuid() -> None:
    dataset_uuid = "00000000-1111-2222-3333-444444444444"

    assert clinical_common.resolve_azphewas_snapshot(dataset_uuid) == dataset_uuid


@pytest.mark.parametrize(
    "snapshot_id",
    [
        "azphewas_ukb_500k_wgs_2026-04-27",
        "azphewas_ukb_500k_wgs_20260427",
        "azphewas_ukb_500k_wgs_2026042",
        "azphewas_ukb_500k_wgs_202604270",
        "clinical_analysis_v1_pending_freeze",
        "clinical_analysis_v1_unknown_freeze",
    ],
)
def test_resolve_azphewas_snapshot_rejects_unknown_or_malformed_aliases(
    snapshot_id: str,
) -> None:
    with pytest.raises(SystemExit, match="unrecognized snapshot-id"):
        clinical_common.resolve_azphewas_snapshot(snapshot_id)


def test_current_snapshot_label_resolves_dataset_in_ten_gene_plan(
    repo_root: Path,
) -> None:
    seed = repo_root / "workflow/clinical_analysis/seeds/acmg_sf_v32_official_gene_list_seed.csv"
    snapshot_id = "clinical_analysis_v1_analysis_subset_probe"
    args = type(
        "Args",
        (),
        {
            "official_seed_csv": str(seed),
            "snapshot_id": snapshot_id,
            "traits_type": "binary",
            "base_url": "https://azphewas.com",
            "fetch_scope": "locked_10_gene_analysis_subset",
            "downstream_analysis_label": "locked_10_gene_analysis_subset",
            "source_generation": "fresh_fetch",
            "fresh_fetch_or_inherited": "fresh_fetch",
        },
    )()

    plan = build_plan(args)

    assert set(plan["snapshot_id"]) == {snapshot_id}
    assert set(plan["dataset_id"]) == {clinical_common.AZPHEWAS_500K_DATASET_ID}
    assert len(plan) == 20
    assert set(plan["official_acmg_sf_v32_gene"]) == clinical_common.LOCKED_ANALYSIS_SUBSET
    assert plan["endpoint_url"].str.contains(clinical_common.AZPHEWAS_500K_DATASET_ID).all()
    assert not plan["endpoint_url"].str.contains(snapshot_id).any()


def test_collapsing_model_discovery_accepts_legacy_top_level_array(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self) -> bytes:
            return json.dumps(
                [
                    {
                        "id": variant_fetch.DEFAULT_DOMINANT_VARIANT_MODEL_ID,
                        "name": "dominant",
                        "kind": "variant_level",
                    },
                    {
                        "id": "ignored-gene-model",
                        "name": "dominant",
                        "kind": "gene_level",
                    },
                ]
            ).encode("utf-8")

    monkeypatch.setattr(clinical_common, "urlopen", lambda *_args, **_kwargs: FakeResponse())

    model_ids, model_names = clinical_common.fetch_collapsing_models(
        base_url="https://azphewas.com",
        dataset_id="6319c068-fd59-46d8-85ee-82d82482eb14",
        kind="variant_level",
    )

    assert model_ids == [variant_fetch.DEFAULT_DOMINANT_VARIANT_MODEL_ID]
    assert model_names == {variant_fetch.DEFAULT_DOMINANT_VARIANT_MODEL_ID: "dominant"}


def test_variant_request_builder_reuses_prior_dominant_model_without_discovery(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan_csv = tmp_path / "plan.csv"
    pd.DataFrame(
        [
            {
                "request_id": "",
                "gene": "BRCA1",
                "official_acmg_sf_v32_gene": "BRCA1",
                "endpoint_family": "vlr",
                "traits_type": "binary",
                "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
                "dataset_id": "6319c068-fd59-46d8-85ee-82d82482eb14",
                "endpoint_url": "",
                "downstream_analysis_label": "locked_10_gene_analysis_subset",
                "fetch_scope": "subset_for_smoke",
                "source_generation": "fresh_fetch",
                "fresh_fetch_or_inherited": "fresh_fetch",
                "request_params": "{}",
                "model_ids": "[]",
                "model_names": "[]",
            }
        ]
    ).to_csv(plan_csv, index=False)
    monkeypatch.setattr(
        variant_fetch,
        "fetch_collapsing_models",
        lambda *_args, **_kwargs: pytest.fail("explicit dominant model should avoid live model discovery"),
    )
    args = type(
        "Args",
        (),
        {
            "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
            "traits_type": "binary",
            "base_url": "https://azphewas.com",
            "official_seed_csv": "",
            "plan_csv": str(plan_csv),
            "dry_run": False,
            "discover_models": False,
            "variant_model_id": variant_fetch.DEFAULT_DOMINANT_VARIANT_MODEL_ID,
            "variant_model_name_contains": "dominant",
            "timeout_seconds": 90,
        },
    )()

    requests = variant_fetch._build_request_rows(args)

    assert len(requests) == 1
    assert requests.loc[0, "model_ids"] == json.dumps([variant_fetch.DEFAULT_DOMINANT_VARIANT_MODEL_ID])
    assert (
        "collapsing_model_ids=7dd3518d-dbbc-437c-b0d6-af0ade7ca368"
        in requests.loc[0, "endpoint_url"]
    )
    assert (
        requests.loc[0, "portal_url"]
        == "https://azphewas.com/geneView/6319c068-fd59-46d8-85ee-82d82482eb14/BRCA1/vlr/binary"
    )


@pytest.mark.parametrize(
    ("module", "family"),
    [
        (gene_fetch, "glr"),
        (variant_fetch, "vlr"),
    ],
)
def test_fetchers_reject_plans_outside_locked_ten_gene_scope(
    tmp_path: Path,
    module,
    family: str,
) -> None:
    plan_csv = tmp_path / "plan.csv"
    pd.DataFrame(
        [
            {
                "request_id": "",
                "gene": "RPE65",
                "official_acmg_sf_v32_gene": "RPE65",
                "endpoint_family": family,
                "traits_type": "binary",
                "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
                "dataset_id": "6319c068-fd59-46d8-85ee-82d82482eb14",
                "endpoint_url": "",
                "downstream_analysis_label": "locked_10_gene_analysis_subset",
                "fetch_scope": "locked_10_gene_analysis_subset",
                "source_generation": "fresh_fetch",
                "fresh_fetch_or_inherited": "fresh_fetch",
                "request_params": "{}",
                "model_ids": "[]",
                "model_names": "[]",
            }
        ]
    ).to_csv(plan_csv, index=False)
    args = type(
        "Args",
        (),
        {
            "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
            "traits_type": "binary",
            "base_url": "https://azphewas.com",
            "official_seed_csv": "",
            "plan_csv": str(plan_csv),
            "dry_run": True,
            "discover_models": False,
            "source_generation": "fresh_fetch",
            "source_label": "fresh_fetch",
            "timeout_seconds": 90,
            "variant_model_id": variant_fetch.DEFAULT_DOMINANT_VARIANT_MODEL_ID,
            "variant_model_name_contains": "dominant",
        },
    )()

    with pytest.raises(SystemExit, match="outside the locked ten-gene analysis scope"):
        module._build_request_rows(args)


@pytest.mark.parametrize(
    ("module", "family", "stage"),
    [
        (gene_fetch, "glr", "azphewas_gene_level_fetch"),
        (variant_fetch, "vlr", "azphewas_variant_level_fetch"),
    ],
)
def test_fetcher_dry_run_smoke_writes_source_no_data_manifest_without_network(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    module,
    family: str,
    stage: str,
) -> None:
    plan_csv = tmp_path / "plan.csv"
    pd.DataFrame(
        [
            {
                "request_id": "",
                "gene": "BRCA1",
                "official_acmg_sf_v32_gene": "BRCA1",
                "endpoint_family": family,
                "traits_type": "binary",
                "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
                "dataset_id": "6319c068-fd59-46d8-85ee-82d82482eb14",
                "endpoint_url": "",
                "downstream_analysis_label": "dry_run_subset",
                "fetch_scope": "subset_for_smoke",
                "source_generation": "fresh_fetch",
                "fresh_fetch_or_inherited": "fresh_fetch",
                "request_params": "{}",
                "model_ids": "[]",
                "model_names": "[]",
            }
        ]
    ).to_csv(plan_csv, index=False)

    out_csv = tmp_path / "flattened.csv"
    manifest_out = tmp_path / "manifest.json"
    manifest_csv_out = tmp_path / "manifest.csv"
    monkeypatch.setattr(
        module,
        "urlopen",
        lambda *args, **kwargs: pytest.fail("dry-run fetcher should not call the network"),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            f"{stage}.py",
            "--plan-csv",
            str(plan_csv),
            "--output-root",
            str(tmp_path / "out"),
            "--out-csv",
            str(out_csv),
            "--manifest-out",
            str(manifest_out),
            "--manifest-csv-out",
            str(manifest_csv_out),
            "--dry-run",
        ],
    )

    module.main()

    manifest = json.loads(manifest_out.read_text(encoding="utf-8"))
    assert manifest["stage"] == stage
    assert manifest["dry_run"] is True
    assert manifest["request_count"] == 1
    assert manifest["request_status_counts"] == {
        "success": 0,
        "source-no-data": 1,
        "failure": 0,
    }
    request = manifest["requests"][0]
    assert request["gene"] == "BRCA1"
    assert request["endpoint_family"] == family
    assert request["status"] == "source-no-data"
    assert request["downstream_analysis_label"] == "dry_run_subset"
    assert request["fetch_scope"] == "subset_for_smoke"
    assert out_csv.exists()


def test_gene_fetch_manifest_counts_status_cases_and_request_csv_has_provenance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan_csv = tmp_path / "plan.csv"
    pd.DataFrame(
        [
            {
                "request_id": "",
                "gene": "BRCA1",
                "official_acmg_sf_v32_gene": "BRCA1",
                "endpoint_family": "glr",
                "traits_type": "binary",
                "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
                "dataset_id": "6319c068-fd59-46d8-85ee-82d82482eb14",
                "endpoint_url": "",
                "downstream_analysis_label": "locked_10_gene_analysis_subset",
                "fetch_scope": "locked_10_gene_analysis_subset",
                "source_generation": "fresh_fetch",
                "fresh_fetch_or_inherited": "fresh_fetch",
                "request_params": "{}",
                "model_ids": "[]",
                "model_names": "[]",
            },
            {
                "request_id": "",
                "gene": "BRCA2",
                "official_acmg_sf_v32_gene": "BRCA2",
                "endpoint_family": "glr",
                "traits_type": "binary",
                "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
                "dataset_id": "6319c068-fd59-46d8-85ee-82d82482eb14",
                "endpoint_url": "",
                "downstream_analysis_label": "locked_10_gene_analysis_subset",
                "fetch_scope": "locked_10_gene_analysis_subset",
                "source_generation": "fresh_fetch",
                "fresh_fetch_or_inherited": "fresh_fetch",
                "request_params": "{}",
                "model_ids": "[]",
                "model_names": "[]",
            },
            {
                "request_id": "",
                "gene": "MYH7",
                "official_acmg_sf_v32_gene": "MYH7",
                "endpoint_family": "glr",
                "traits_type": "binary",
                "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
                "dataset_id": "6319c068-fd59-46d8-85ee-82d82482eb14",
                "endpoint_url": "",
                "downstream_analysis_label": "locked_10_gene_analysis_subset",
                "fetch_scope": "locked_10_gene_analysis_subset",
                "source_generation": "fresh_fetch",
                "fresh_fetch_or_inherited": "fresh_fetch",
                "request_params": "{}",
                "model_ids": "[]",
                "model_names": "[]",
            },
        ]
    ).to_csv(plan_csv, index=False)

    statuses = iter(
        [
            (
                "success",
                1,
                {"payload": {}},
                pd.DataFrame(
                    [
                        {
                            "official_acmg_sf_v32_gene": "BRCA1",
                            "phenotype_id": "p1",
                            "odds_ratio": 2.5,
                        }
                    ]
                ),
                "{}",
            ),
            ("source-no-data", 0, {"payload": {}}, pd.DataFrame(), "{}"),
            ("failure", 0, {"error": "synthetic endpoint failure"}, pd.DataFrame(), "{}"),
        ]
    )

    def fake_fetch_and_flatten(*args, **kwargs):
        return next(statuses)

    monkeypatch.setattr(gene_fetch, "_fetch_and_flatten", fake_fetch_and_flatten)
    monkeypatch.setattr(
        gene_fetch, "fetch_collapsing_models", lambda *_args, **_kwargs: (["synthetic-model"], {"synthetic-model": "synthetic"})
    )
    monkeypatch.setattr(
        clinical_common, "urlopen", lambda *_args, **_kwargs: pytest.fail("synthetic manifest test must not call the network")
    )
    monkeypatch.setattr(gene_fetch.time, "sleep", lambda *_args, **_kwargs: None)

    out_csv = tmp_path / "flattened.csv"
    manifest_out = tmp_path / "manifest.json"
    manifest_csv_out = tmp_path / "manifest.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "fetch_azphewas_gene_level.py",
            "--plan-csv",
            str(plan_csv),
            "--output-root",
            str(tmp_path / "out"),
            "--out-csv",
            str(out_csv),
            "--manifest-out",
            str(manifest_out),
            "--manifest-csv-out",
            str(manifest_csv_out),
            "--no-dry-run",
            "--no-respect-rate-limits",
        ],
    )

    gene_fetch.main()

    manifest = json.loads(manifest_out.read_text(encoding="utf-8"))
    assert manifest["request_status_counts"] == {
        "success": 1,
        "source-no-data": 1,
        "failure": 1,
    }
    assert [request["status"] for request in manifest["requests"]] == [
        "success",
        "source-no-data",
        "failure",
    ]

    success_request_csv = Path(manifest["requests"][0]["request_csv_path"])
    success_frame = pd.read_csv(success_request_csv)
    provenance_columns = {
        "request_id",
        "gene",
        "official_acmg_sf_v32_gene",
        "endpoint_family",
        "traits_type",
        "snapshot_id",
        "dataset_id",
        "endpoint_url",
        "downstream_analysis_label",
        "fetch_scope",
        "source_generation",
        "fresh_fetch_or_inherited",
        "source_file",
        "raw_response_sha256",
        "request_status",
        "row_index",
    }
    assert provenance_columns <= set(success_frame.columns)
    assert success_frame.loc[0, "request_status"] == "success"

    failure_request_csv = Path(manifest["requests"][2]["request_csv_path"])
    failure_frame = pd.read_csv(failure_request_csv)
    assert failure_frame.loc[0, "request_status"] == "failure"
    assert "synthetic endpoint failure" in failure_frame.loc[0, "error"]


def test_fetchers_audit_missing_endpoint_family(tmp_path: Path) -> None:
    plan_csv = tmp_path / "variant_only_plan.csv"
    pd.DataFrame(
        [
            {
                "official_acmg_sf_v32_gene": "BRCA1",
                "endpoint_family": "vlr",
                "traits_type": "binary",
                "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
                "dataset_id": "6319c068-fd59-46d8-85ee-82d82482eb14",
                "endpoint_url": "https://azphewas.com/api/vlr/v1/dataset/gene/BRCA1/associations/binary",
            }
        ]
    ).to_csv(plan_csv, index=False)
    args = type(
        "Args",
        (),
        {
            "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
            "traits_type": "binary",
            "base_url": "https://azphewas.com",
            "official_seed_csv": "",
            "plan_csv": str(plan_csv),
        },
    )()

    with pytest.raises(SystemExit, match="no glr rows"):
        gene_fetch._build_request_rows(args)


def test_snapshot_normalization_emits_provenance_columns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw_hash = "a" * 64
    gene_csv = tmp_path / "gene_level.csv"
    pd.DataFrame(
        [
            {
                "request_id": "req1",
                "endpoint_family": "glr",
                "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
                "dataset_id": "6319c068-fd59-46d8-85ee-82d82482eb14",
                "traits_type": "binary",
                "official_acmg_sf_v32_gene": "BRCA1",
                "phenotype_id": "p1",
                "phenotype_name": "Breast cancer",
                "category_id": "cancer",
                "category_name": "Cancer",
                "category_short_name": "Cancer",
                "ancestry": "European",
                "collapsing_model": "ptv",
                "cases": 100,
                "controls": 1000,
                "n_cases_with_qv": 12,
                "n_controls_with_qv": 5,
                "odds_ratio": 5.0,
                "odds_ratio_lci": 2.0,
                "odds_ratio_uci": 8.0,
                "p_value": 0.001,
                "source_generation": "fresh_fetch",
                "fresh_fetch_or_inherited": "fresh_fetch",
                "raw_response_sha256": raw_hash,
                "downstream_analysis_label": "late_onset_ad_subset",
            }
        ]
    ).to_csv(gene_csv, index=False)

    out_csv = tmp_path / "snapshot.csv"
    manifest_out = tmp_path / "manifest.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "normalize_azphewas_snapshot.py",
            "--gene-level-csv",
            str(gene_csv),
            "--out-csv",
            str(out_csv),
            "--manifest-out",
            str(manifest_out),
            "--source-reconciliation-out",
            str(tmp_path / "source_reconciliation.csv"),
            "--schema-reconciliation-out",
            str(tmp_path / "schema_reconciliation.csv"),
        ],
    )

    normalize_azphewas_snapshot_main()

    normalized = pd.read_csv(out_csv)
    provenance = {
        "provenance_source",
        "provenance_snapshot_id",
        "provenance_dataset_id",
        "provenance_endpoint_family",
        "provenance_traits_type",
        "provenance_source_file",
        "provenance_source_sha256",
        "provenance_source_row",
        "provenance_normalizer_version",
        "source_generation",
        "fresh_fetch_or_inherited",
        "downstream_analysis_label",
    }
    assert provenance <= set(normalized.columns)
    assert normalized.loc[0, "provenance_source"] == "azphewas_api"
    assert normalized.loc[0, "provenance_endpoint_family"] == "glr"
    assert normalized.loc[0, "provenance_source_sha256"] == raw_hash
    assert normalized.loc[0, "downstream_analysis_label"] == "late_onset_ad_subset"


def test_snapshot_normalization_audits_missing_endpoint_requests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw_hash = "b" * 64
    gene_csv = tmp_path / "gene_level.csv"
    pd.DataFrame(
        [
            {
                "endpoint_family": "glr",
                "snapshot_id": "clinical_analysis_v1_analysis_subset_probe",
                "dataset_id": "6319c068-fd59-46d8-85ee-82d82482eb14",
                "traits_type": "binary",
                "official_acmg_sf_v32_gene": "BRCA1",
                "phenotype_id": "p1",
                "phenotype_name": "Breast cancer",
                "ancestry": "European",
                "collapsing_model": "ptv",
                "cases": 100,
                "controls": 1000,
                "n_cases_with_qv": 12,
                "n_controls_with_qv": 5,
                "odds_ratio": 5.0,
                "p_value": 0.001,
                "raw_response_sha256": raw_hash,
            }
        ]
    ).to_csv(gene_csv, index=False)
    plan_csv = tmp_path / "plan.csv"
    pd.DataFrame(
        [
            {"official_acmg_sf_v32_gene": "BRCA1", "endpoint_family": "glr"},
            {"official_acmg_sf_v32_gene": "BRCA1", "endpoint_family": "vlr"},
        ]
    ).to_csv(plan_csv, index=False)
    gene_manifest = tmp_path / "gene_manifest.json"
    gene_manifest.write_text(
        json.dumps(
            {
                "requests": [
                    {
                        "official_acmg_sf_v32_gene": "BRCA1",
                        "endpoint_family": "glr",
                        "status": "success",
                    }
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
            str(gene_manifest),
            "--out-csv",
            str(tmp_path / "snapshot.csv"),
            "--manifest-out",
            str(tmp_path / "manifest.json"),
            "--source-reconciliation-out",
            str(tmp_path / "source_reconciliation.csv"),
            "--schema-reconciliation-out",
            str(tmp_path / "schema_reconciliation.csv"),
            "--failure-table",
            str(failure_table),
        ],
    )

    with pytest.raises(SystemExit, match="coverage failed"):
        normalize_azphewas_snapshot_main()

    failures = pd.read_csv(failure_table)
    assert len(failures) == 1
    assert failures.loc[0, "official_acmg_sf_v32_gene"] == "BRCA1"
    assert failures.loc[0, "endpoint_family"] == "vlr"
    assert failures.loc[0, "status"] == "missing_request_record"


def test_s00_audits_missing_official_genes_before_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    official = tmp_path / "official.csv"
    official.write_text("gene\nBRCA1\nBRCA2\n", encoding="utf-8")
    review = tmp_path / "review.csv"
    review.write_text(
        "official_gene,analysis_decision,primary_set_eligible\n"
        "BRCA1,PRIMARY_LATE_ONSET_AD,true\n",
        encoding="utf-8",
    )
    criteria = tmp_path / "criteria.yaml"
    criteria.write_text(
        "criteria_id: test\n"
        "headline_decision_class: PRIMARY_LATE_ONSET_AD\n"
        "decision_classes:\n"
        "  PRIMARY_LATE_ONSET_AD: {}\n",
        encoding="utf-8",
    )
    audit_out = tmp_path / "audit.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "S00_declare_analysis_frame.py",
            "--run-id",
            "test-run",
            "--official-reference",
            str(official),
            "--eligibility-review",
            str(review),
            "--selection-criteria",
            str(criteria),
            "--analysis-registry-out",
            str(tmp_path / "analysis_registry.yaml"),
            "--panel-table-out",
            str(tmp_path / "panel.csv"),
            "--exclusion-table-out",
            str(tmp_path / "exclusions.csv"),
            "--audit-out",
            str(audit_out),
        ],
    )

    with pytest.raises(SystemExit, match="missing official genes"):
        declare_analysis_frame_main()

    assert not audit_out.exists()


@pytest.mark.parametrize("module", [gene_fetch, variant_fetch])
def test_http_status_from_metadata_prefers_structured_code_over_error_string(module) -> None:
    # Structured status survives even when the error string would not parse.
    assert module._http_status_from_metadata({"http_status": 429, "error": "rate limited"}) == 429
    # Falls back to the legacy parser when only the error string is populated.
    assert module._http_status_from_metadata({"error": "HTTP 503: Service Unavailable"}) == 503
    # Returns None for unknown error shapes rather than guessing.
    assert module._http_status_from_metadata({"error": "ConnectionResetError"}) is None
    assert module._http_status_from_metadata({}) is None


def test_deterministic_analysis_scripts_do_not_contain_live_api_calls(repo_root: Path) -> None:
    deterministic_scripts = [
        "S00_declare_analysis_frame.py",
        "apply_admissibility.py",
        "audit_azphewas_snapshot.py",
        "build_anchor_table.py",
        "normalize_azphewas_snapshot.py",
        "normalize_row_universe.py",
        "score_geometry.py",
    ]
    forbidden = (
        "from urllib.request import",
        "import requests",
        "import httpx",
        "urlopen(",
        "Request(",
    )

    for script in deterministic_scripts:
        text = (repo_root / "scripts" / "clinical_analysis" / script).read_text(encoding="utf-8")
        assert not any(token in text for token in forbidden), script
