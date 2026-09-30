from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys


def test_stage9a_result_crosscheck_passes_for_baseline(
    baseline_run: Path,
    repo_root: Path,
    tmp_path: Path,
) -> None:
    out_root = tmp_path / "stage9-result-crosscheck"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.pipeline.stage9a_result_crosscheck",
            "--run-root",
            str(baseline_run),
            "--result-registry",
            str(repo_root / "config" / "result_registry.yaml"),
            "--out-root",
            str(out_root),
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr

    signoff = json.loads((out_root / "audit" / "signoff.json").read_text(encoding="utf-8"))
    assert signoff["schema_id"] == "stage9a_result_crosscheck_signoff_v1"
    assert signoff["status"] == "PASS"
    assert signoff["hard_fail_count"] == 0

    representation = json.loads(
        (out_root / "audit" / "representation_result_links.json").read_text(encoding="utf-8")
    )
    assert representation["hard_fail_count"] == 0
    assert all(row["result_ids_match_registry"] for row in representation["sections"])
    assert all(row["stable_id_matches_registry"] for row in representation["sections"])
    assert all(row["stable_id_is_order_independent"] for row in representation["sections"])
    assert all(row["registry_join_key"] == "stable_id" for row in representation["figures"])
    assert all(row["stable_id_in_registry"] for row in representation["figures"])
    assert all(row["legacy_stem_matches_registry_alias"] for row in representation["figures"])
    assert all(row["legacy_stem_is_compatibility_alias"] for row in representation["figures"])
    assert all(row["stable_id_is_order_independent"] for row in representation["figures"])

    order_check = json.loads(
        (out_root / "audit" / "order_dependent_identity_check.json").read_text(encoding="utf-8")
    )
    assert order_check["hard_fail_count"] == 0
    assert "notebooks/_constants.py" in order_check["checked_source_paths"]
    assert "manuscript/main_manuscript.md" not in order_check["checked_source_paths"]
    assert "RESULTS.md" in order_check["compatibility_scan_paths"]
    assert order_check["compatibility_findings"]
    assert order_check["unclassified_compatibility_findings"] == []
    assert all(
        finding["finding_type"] != "order_dependent_constant_mapping"
        for finding in order_check["source_findings"]
    )
