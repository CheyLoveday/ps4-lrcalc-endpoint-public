from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from scripts.heavy.stage8.score_stage8 import policy_columns_for_row, score_cell
from scripts.validators.stage8_endpoint_decomposition import (
    audit_stage8_endpoint_decomposition,
    decompose_row,
)


def _stage8_row(*, delta_offset: float = 0.0) -> dict:
    a = 6
    b = 8
    n1 = 120
    n2 = 900
    target_or = 2.4
    score = score_cell(a, b, n1, n2, target_or)
    cols = policy_columns_for_row(
        a_plus_b=a + b,
        target_or=target_or,
        score=score,
        cap=8.0,
        threshold=1.0,
    )
    row = {
        "gene": "GENE1",
        "dyad": "GENE1_disease",
        "variant_id": "variant-1",
        "variant_class": "missense_or_damaging_proxy",
        "phenotype_id": "phenotype-1",
        "phenotype_name": "Union#X1#Disease",
        "ancestry": "European",
        "a": a,
        "b": b,
        "c": n1 - a,
        "d": n2 - b,
        "N1": n1,
        "N2": n2,
        "filter_dyad_permissive": True,
        "filter_observed": True,
        "mask_meaningful_lr": True,
    }
    for key, value in cols.items():
        row[f"{key}_MLE"] = value
    row["delta_EP_MLE"] = float(row["delta_EP_MLE"]) + delta_offset
    return row


def _write_fixture(stage8_root: Path, row: dict) -> None:
    run_root = stage8_root / "locked_dyad_stage8"
    run_root.mkdir(parents=True)
    pd.DataFrame([row]).to_csv(run_root / "scored_variant_wide.csv", index=False)


def test_decompose_row_satisfies_four_way_endpoint_identity() -> None:
    row = pd.Series(_stage8_row(), name=0)

    record = decompose_row(row, "MLE", atol=1e-9)

    assert record["S_PP_EP"] == pytest.approx(row["EP_p_MLE"])
    assert record["S_FF_EP"] == pytest.approx(row["EP_f_MLE"])
    assert record["total_delta_EP"] == pytest.approx(
        record["target_component_EP"] + record["neutral_component_EP"]
    )
    assert record["target_component_EP"] == pytest.approx(
        record["alternate_target_component_EP"]
    )
    assert record["neutral_component_EP"] == pytest.approx(
        record["alternate_neutral_component_EP"]
    )
    assert abs(record["decomposition_residual_EP"]) < 1e-9
    assert record["stored_tier_flip_matches_computed"] is True
    assert record["stored_tier_flip"] is (record["tier_delta"] != 0)


def test_endpoint_decomposition_audit_passes_for_stage8_shaped_table(tmp_path: Path) -> None:
    stage8_root = tmp_path / "stage8"
    _write_fixture(stage8_root, _stage8_row())

    report, rows = audit_stage8_endpoint_decomposition(
        stage8_root=stage8_root,
        runs=("locked_dyad_stage8",),
        atol=1e-9,
    )

    assert report["status"] == "PASS"
    assert report["summary"]["decomposed_rows"] == 1
    assert report["decomposition_convention"]["primary_outcome"] == "stored_tier_flip"
    assert (
        report["decomposition_convention"]["threshold_convention_id"]
        == "tavtigian_ep_base_2p08_exact_powers_v1"
    )
    assert len(rows) == 1
    assert rows[0]["policy"] == "MLE"


def test_endpoint_decomposition_audit_fails_on_stored_delta_mismatch(tmp_path: Path) -> None:
    stage8_root = tmp_path / "stage8"
    _write_fixture(stage8_root, _stage8_row(delta_offset=0.25))

    report, _rows = audit_stage8_endpoint_decomposition(
        stage8_root=stage8_root,
        runs=("locked_dyad_stage8",),
        atol=1e-9,
    )

    assert report["status"] == "FAIL"
    assert any("stored value mismatches" in item for item in report["hard_failures"])
