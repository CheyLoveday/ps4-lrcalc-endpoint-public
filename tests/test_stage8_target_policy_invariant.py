from __future__ import annotations

from pathlib import Path

import pandas as pd

from scripts.heavy.stage8.score_stage8 import policy_columns_for_row, score_cell
from scripts.validators.stage8_target_policy_invariant import (
    audit_stage8_target_policy_invariant,
)


def _stage8_row(*, ep_f_offset: float = 0.0, method_target_column: bool = False) -> dict:
    a = 5
    b = 7
    n1 = 100
    n2 = 1000
    target_or = 2.0
    score = score_cell(a, b, n1, n2, target_or)
    cols = policy_columns_for_row(
        a_plus_b=a + b,
        target_or=target_or,
        score=score,
        cap=8.0,
        threshold=1.0,
    )
    row = {
        "a": a,
        "b": b,
        "c": n1 - a,
        "d": n2 - b,
        "N1": n1,
        "N2": n2,
    }
    for key, value in cols.items():
        row[f"{key}_MLE"] = value
    row["EP_f_MLE"] = float(row["EP_f_MLE"]) + ep_f_offset
    if method_target_column:
        row["target_or_MLE_fixed"] = target_or * 1.1
    return row


def _write_stage8_fixture(root: Path, row: dict) -> None:
    run_root = root / "locked_dyad_stage8"
    run_root.mkdir(parents=True)
    pd.DataFrame([row]).to_csv(run_root / "scored_variant_wide.csv", index=False)


def test_target_policy_invariant_passes_when_outputs_replay_from_one_target(
    tmp_path: Path,
) -> None:
    stage8_root = tmp_path / "stage8"
    _write_stage8_fixture(stage8_root, _stage8_row())

    report = audit_stage8_target_policy_invariant(
        stage8_root=stage8_root,
        runs=("locked_dyad_stage8",),
        atol=1e-9,
    )

    assert report["status"] == "PASS"
    assert report["summary"]["replayed_policy_cells"] == 1
    assert report["by_run"]["locked_dyad_stage8"]["variant_level"]["by_policy"]["MLE"][
        "mismatch_total"
    ] == 0


def test_target_policy_invariant_fails_on_replay_mismatch(tmp_path: Path) -> None:
    stage8_root = tmp_path / "stage8"
    _write_stage8_fixture(stage8_root, _stage8_row(ep_f_offset=0.25))

    report = audit_stage8_target_policy_invariant(
        stage8_root=stage8_root,
        runs=("locked_dyad_stage8",),
        atol=1e-9,
    )

    assert report["status"] == "FAIL"
    assert report["summary"]["mismatch_total"] == 1
    assert "same-target replay mismatches" in report["hard_failures"][0]


def test_target_policy_invariant_fails_on_method_specific_target_column(
    tmp_path: Path,
) -> None:
    stage8_root = tmp_path / "stage8"
    _write_stage8_fixture(stage8_root, _stage8_row(method_target_column=True))

    report = audit_stage8_target_policy_invariant(
        stage8_root=stage8_root,
        runs=("locked_dyad_stage8",),
        atol=1e-9,
    )

    assert report["status"] == "FAIL"
    assert report["summary"]["method_specific_target_column_count"] == 1
    assert "method-specific target columns" in report["hard_failures"][0]
