from __future__ import annotations

import json
from pathlib import Path

from scripts.validators.release_hygiene import build_report


def test_release_hygiene_flags_local_absolute_paths(tmp_path: Path) -> None:
    doc = tmp_path / "analysis_package.pandoc.md"
    doc.write_text(
        "![figure](/" + "Users/chey/project/runs/figures/a.png)\n",
        encoding="utf-8",
    )

    report = build_report(paths=[doc], repo_root=tmp_path, require_license_metadata=False)

    assert report["status"] == "FAIL"
    assert report["findings"][0]["check"] == "NO_LOCAL_ABSOLUTE_PATHS"


def test_release_hygiene_flags_nonstandard_json_constants(tmp_path: Path) -> None:
    payload = tmp_path / "summary.json"
    payload.write_text('{"value": NaN}\n', encoding="utf-8")

    report = build_report(paths=[payload], repo_root=tmp_path, require_license_metadata=False)

    assert report["status"] == "FAIL"
    assert report["findings"][0]["check"] == "STRICT_JSON"


def test_release_hygiene_passes_clean_exportable_files(tmp_path: Path) -> None:
    doc = tmp_path / "analysis_package.pandoc.md"
    summary = tmp_path / "summary.json"
    doc.write_text("![figure](../figures/a.png)\n", encoding="utf-8")
    summary.write_text(json.dumps({"value": None}) + "\n", encoding="utf-8")

    report = build_report(paths=[doc, summary], repo_root=tmp_path, require_license_metadata=False)

    assert report["status"] == "PASS"
    assert report["hard_fail_count"] == 0


def test_release_hygiene_flags_undecided_license_metadata(tmp_path: Path) -> None:
    (tmp_path / "CITATION.cff").write_text('license: "Proprietary"\n', encoding="utf-8")

    report = build_report(paths=[], repo_root=tmp_path, require_license_metadata=True)

    checks = {finding["check"] for finding in report["findings"]}
    assert report["status"] == "FAIL"
    assert "PUBLIC_LICENSE_DECLARED" in checks
    assert "ROOT_LICENSE_FILE_PRESENT" in checks
