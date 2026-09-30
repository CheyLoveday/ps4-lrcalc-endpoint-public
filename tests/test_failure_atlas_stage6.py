from __future__ import annotations

import csv
import json
from pathlib import Path
import subprocess
import sys

import pytest

pytest.importorskip("numpy")
pytest.importorskip("pandas")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from scripts.heavy.failure_atlas_exact import score_cell
from scripts.heavy.modal_failure_atlas_exact import enforce_large_run_guard
from scripts.pipeline.evidence_thresholds import THRESHOLD_CONVENTION_ID, TIER_CONTRACT_ID
from scripts.pipeline_common import sha256_file

STAGE5_HASH_PATHS = [
    ROOT / "runs/contract-check/audit/signoff.json",
    ROOT / "runs/contract-check/audit/validation.json",
    ROOT / "runs/contract-check/audit/stray_digits_report.json",
    ROOT / "runs/contract-check/quantities/quantities.json",
]


def run_cmd(args: list[str], *, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=False)


def test_exact_score_cell_probability_identities() -> None:
    row = {
        "cell_id": "0",
        "grid_id": "tiny",
        "N1": "50",
        "N2": "200",
        "n": "10",
        "x": "2.0",
        "truth": "alt_fixed",
    }
    scored = score_cell(row)

    assert scored["status"] == "ok"
    assert scored["tier_contract_id"] == TIER_CONTRACT_ID
    assert scored["support_size"] == 11
    assert abs(scored["probability_mass"] - 1.0) < 1e-12
    assert 0.0 <= scored["pr_tier_discordant"] <= 1.0
    assert abs(
        scored["pr_tier_discordant"]
        - scored["pr_tier_plug_gt_fixed"]
        - scored["pr_tier_plug_lt_fixed"]
    ) < 1e-12
    assert (
        abs(scored["delta_ge_2_08"] - (scored["pr_lr_plug_ge_2_08"] - scored["pr_lr_fixed_ge_2_08"]))
        < 1e-12
    )


def test_exact_score_cell_rejects_unsupported_geometry() -> None:
    row = {
        "cell_id": "1",
        "grid_id": "bad",
        "N1": "5",
        "N2": "100",
        "n": "10",
        "x": "2.0",
        "truth": "null_pi",
    }
    scored = score_cell(row)
    assert scored["status"] == "unsupported"
    assert scored["unsupported_reason"] == "n_exceeds_case_or_control_total"


def test_stage6_plan_exact_validate_and_stage5_hashes_are_stable(tmp_path: Path) -> None:
    before = {path: sha256_file(path) for path in STAGE5_HASH_PATHS if path.exists()}
    plan_dir = tmp_path / "plan"
    plan = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.heavy.plan_failure_atlas_exact",
            "--mode",
            "pilot",
            "--out-dir",
            str(plan_dir),
            "--max-cells",
            "12",
        ]
    )
    assert plan.returncode == 0, plan.stderr
    manifest = json.loads((plan_dir / "pilot_plan_manifest.json").read_text(encoding="utf-8"))
    assert manifest["method"] == "exact_finite_sum_carrier_conditional_binomial"
    assert manifest["cell_count"] == 12

    exact_csv = tmp_path / "exact.csv"
    exact_manifest = tmp_path / "exact_manifest.json"
    exact = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.heavy.failure_atlas_exact",
            "--plan-csv",
            str(plan_dir / "pilot_cells.csv"),
            "--out-csv",
            str(exact_csv),
            "--manifest-out",
            str(exact_manifest),
        ]
    )
    assert exact.returncode == 0, exact.stderr
    with exact_csv.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 12
    assert {row["status"] for row in rows} == {"ok"}

    mc_csv = tmp_path / "mc.csv"
    mc_manifest = tmp_path / "mc_manifest.json"
    mc = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.heavy.failure_atlas_mc_parity",
            "--plan-csv",
            str(plan_dir / "pilot_cells.csv"),
            "--out-csv",
            str(mc_csv),
            "--manifest-out",
            str(mc_manifest),
            "--seed",
            "20260428",
            "--reps",
            "100",
        ]
    )
    assert mc.returncode == 0, mc.stderr

    validation_json = tmp_path / "validation.json"
    validate = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.heavy.validate_failure_atlas",
            "--exact-csv",
            str(exact_csv),
            "--compare-csv",
            str(exact_csv),
            "--mc-csv",
            str(mc_csv),
            "--out-json",
            str(validation_json),
        ]
    )
    assert validate.returncode == 0, validate.stderr
    validation = json.loads(validation_json.read_text(encoding="utf-8"))
    assert validation["status"] == "PASS"
    assert validation["threshold_convention_id"] == THRESHOLD_CONVENTION_ID
    assert validation["mc_parity"]["checked_rows"] == 12

    summary_json = tmp_path / "summary.json"
    summarize = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.heavy.summarize_failure_atlas",
            "--exact-csv",
            str(exact_csv),
            "--exact-manifest",
            str(exact_manifest),
            "--validation-json",
            str(validation_json),
            "--out-json",
            str(summary_json),
        ]
    )
    assert summarize.returncode == 0, summarize.stderr
    summary = json.loads(summary_json.read_text(encoding="utf-8"))
    assert summary["status"] == "PASS"
    assert summary["threshold_convention_id"] == THRESHOLD_CONVENTION_ID
    assert summary["thresholds"] == json.loads(exact_manifest.read_text(encoding="utf-8"))["thresholds"]
    assert summary["rows"] == 12
    assert summary["axis_cardinality"]["truth"] == 2

    manifest_json = tmp_path / "artifact_manifest.json"
    signoff_placeholder = tmp_path / "failure_atlas_signoff.json"
    signoff_placeholder.write_text('{"status":"placeholder"}\n', encoding="utf-8")
    manifest = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.heavy.manifest_failure_atlas_outputs",
            "--run-root",
            str(tmp_path),
            "--out-json",
            str(manifest_json),
        ]
    )
    assert manifest.returncode == 0, manifest.stderr
    manifest_payload = json.loads(manifest_json.read_text(encoding="utf-8"))
    manifest_paths = {item["path"] for item in manifest_payload["files"]}
    assert signoff_placeholder.as_posix() not in manifest_paths
    assert manifest_json.as_posix() not in manifest_paths
    after = {path: sha256_file(path) for path in STAGE5_HASH_PATHS if path.exists()}
    assert after == before


def test_overlay_preflight_flags_direct_schema_gap_and_join_path(tmp_path: Path) -> None:
    geometry = ROOT / "runs/contract-check/analysis/clinical/geometry_computed.csv"
    if not geometry.exists():
        pytest.skip("baseline geometry output not present")

    out = tmp_path / "overlay_input_feasibility.json"
    result = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.heavy.verify_failure_space_overlay_inputs",
            "--out-json",
            str(out),
        ]
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["status"] == "PASS_WITH_JOIN_REQUIRED"
    assert report["projection_policy"]["direct_geometry_projection_feasible"] is False
    assert set(report["projection_policy"]["direct_geometry_missing_atlas_columns"]) == {"N1", "N2", "a", "b", "n"}
    assert report["projection_policy"]["joined_row_projection_feasible"] is True
    assert report["tables"]["geometry"]["rows"] == 10836
    assert len(report["tables"]["geometry"]["distinct_genes"]) == 7
    assert report["tables"]["geometry"]["tier_shift"]["total"] == 120


def test_clinical_consequence_summary_uses_probe_row_denominators(tmp_path: Path) -> None:
    geometry = ROOT / "runs/contract-check/analysis/clinical/geometry_computed.csv"
    if not geometry.exists():
        pytest.skip("baseline geometry output not present")

    out = tmp_path / "clinical_consequences.json"
    result = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.heavy.summarize_clinical_consequences",
            "--out-json",
            str(out),
        ]
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["source_consumes_comparison_scoreable"] is True
    assert payload["tier_shift_count"] == 120
    assert payload["invariants"]["sum_x_probe_label_tier_shift_count"] == 120
    assert payload["invariants"]["stage5_probe_row_tier_shift_count_matches"] is True
    assert payload["tier_shift_by_x_probe_label"]["x_g"]["tier_shift_count"] == 29


def test_modal_large_run_guard_requires_explicit_confirmation() -> None:
    summary = {
        "rows": 1001,
        "estimated_support_total": 250001,
    }
    with pytest.raises(SystemExit, match="Refusing large Modal submission"):
        enforce_large_run_guard(
            summary=summary,
            confirm_large_run=False,
            large_run_cell_threshold=1000,
            large_run_support_threshold=250000,
        )
    enforce_large_run_guard(
        summary=summary,
        confirm_large_run=True,
        large_run_cell_threshold=1000,
        large_run_support_threshold=250000,
    )


def test_validator_softens_secondary_descriptors_but_not_primary_probabilities(tmp_path: Path) -> None:
    threshold_columns = []
    for label in ["2_08", "4_3", "18_7", "350"]:
        threshold_columns.extend([f"pr_lr_fixed_ge_{label}", f"pr_lr_plug_ge_{label}", f"delta_ge_{label}"])
    columns = [
        "cell_id",
        "status",
        "pr_tier_plug_gt_fixed",
        "pr_tier_plug_lt_fixed",
        "pr_tier_discordant",
        "probability_mass",
        "median_ratio",
        "mean_log_ratio",
    ] + threshold_columns
    left = tmp_path / "left.csv"
    right = tmp_path / "right.csv"
    with left.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        row = {
                "cell_id": "1",
                "status": "ok",
                "pr_tier_plug_gt_fixed": "0.1",
                "pr_tier_plug_lt_fixed": "0.0",
                "pr_tier_discordant": "0.1",
                "probability_mass": "1.0",
                "median_ratio": "1.0",
                "mean_log_ratio": "0.0",
            }
        row.update({column: "0.0" for column in threshold_columns})
        writer.writerow(row)
    with right.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        row = {
                "cell_id": "1",
                "status": "ok",
                "pr_tier_plug_gt_fixed": "0.1000000000005",
                "pr_tier_plug_lt_fixed": "0.0",
                "pr_tier_discordant": "0.1000000000005",
                "probability_mass": "1.0",
                "median_ratio": "9.0",
                "mean_log_ratio": "0.000001",
            }
        row.update({column: "0.0" for column in threshold_columns})
        writer.writerow(row)
    out = tmp_path / "validation.json"
    result = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.heavy.validate_failure_atlas",
            "--exact-csv",
            str(left),
            "--compare-csv",
            str(right),
            "--out-json",
            str(out),
            "--soft-descriptor-columns",
        ]
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["status"] == "PASS"
    assert payload["hard_failures"] == []
    assert {warning["column"] for warning in payload["soft_warnings"]} == {"median_ratio", "mean_log_ratio"}
