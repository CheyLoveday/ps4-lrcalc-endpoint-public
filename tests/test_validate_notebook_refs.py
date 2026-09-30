from __future__ import annotations

import json
import subprocess
from pathlib import Path


def _run_validator(run_root: Path, out_path: Path, strict: bool = False) -> subprocess.CompletedProcess[str]:
    cmd = [
        "uv",
        "run",
        "python",
        "-m",
        "scripts.validators.validate_notebook_refs",
        "--run-root",
        str(run_root),
        "--out",
        str(out_path),
    ]
    if strict:
        cmd.insert(-2, "--strict")
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def test_validate_notebook_refs_produces_summary(tmp_path: Path) -> None:
    run_root = tmp_path / "runs" / "contract-check"
    run_root.mkdir(parents=True)
    (run_root / "reporter" / "section_manifests").mkdir(parents=True)
    (run_root / "reporter" / "notebook_refs").mkdir(parents=True)
    (run_root / "document").mkdir()
    (run_root / "quantities").mkdir()
    (run_root / "document" / "walkthrough.html").write_text(
        "<html><body><p>value 1.23 and 88</p></body></html>",
        encoding="utf-8",
    )
    (run_root / "quantities" / "quantities.json").write_text(
        json.dumps({"tracked": {"number": 1.23, "integer": 88}}),
        encoding="utf-8",
    )
    (run_root / "reporter" / "section_manifests" / "intro.json").write_text(
        json.dumps({"id": "intro"}),
        encoding="utf-8",
    )

    (run_root / "reporter" / "notebook_refs" / "intro.json").write_text(
        json.dumps(
            {
                "notebook_name": "intro",
                "section_id": "intro",
                "quantities": ["gridA_N1"],
                "stray_digits": {"tokens": {"tracked": [], "allowlisted": [], "stray": []}, "findings": []},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    out = tmp_path / "stray_digits_report.json"
    result = _run_validator(run_root, out)
    assert result.returncode == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["notebook_count"] == 1
    assert payload["notebooks"][0]["notebook"] == "intro"
    assert payload["status"] == "PASS"


def test_validate_notebook_refs_works_with_missing_refs_directory(tmp_path: Path) -> None:
    run_root = tmp_path / "runs" / "contract-check"
    run_root.mkdir(parents=True)
    (run_root / "document").mkdir()
    (run_root / "quantities").mkdir()
    (run_root / "document" / "walkthrough.html").write_text(
        "<html></html>",
        encoding="utf-8",
    )
    (run_root / "quantities" / "quantities.json").write_text("{}", encoding="utf-8")

    out = tmp_path / "stray_digits_report.json"
    result = _run_validator(run_root, out)
    assert result.returncode == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["notebook_count"] == 0
    assert payload["stray_count"] == 0


def test_validate_notebook_refs_strict_mode_fails_on_stray_digit(tmp_path: Path) -> None:
    run_root = tmp_path / "runs" / "contract-check"
    run_root.mkdir(parents=True)
    (run_root / "reporter" / "section_manifests").mkdir(parents=True)
    (run_root / "reporter" / "notebook_refs").mkdir(parents=True)
    (run_root / "document").mkdir()
    (run_root / "quantities").mkdir()
    (run_root / "reporter" / "section_manifests" / "intro.json").write_text(
        json.dumps({"id": "intro"}, indent=2),
        encoding="utf-8",
    )
    (run_root / "document" / "walkthrough.html").write_text("<html><body>value 88</body></html>", encoding="utf-8")
    (run_root / "quantities" / "quantities.json").write_text(
        json.dumps({"run_id": {"value": "contract-check"}}),
        encoding="utf-8",
    )
    (run_root / "reporter" / "notebook_refs" / "intro.json").write_text(
        json.dumps(
            {
                "notebook_name": "intro",
                "section_id": "intro",
                "quantities": ["run_id"],
                "stray_digits": {"tokens": {"tracked": [], "allowlisted": [], "stray": ["88"]}, "findings": [{"value": "88"}]},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    out = tmp_path / "stray_digits_report.json"
    result = _run_validator(run_root, out, strict=True)
    assert result.returncode != 0


def test_validate_notebook_refs_strips_html_attrs_before_strict_scan(tmp_path: Path) -> None:
    run_root = tmp_path / "runs" / "contract-check"
    run_root.mkdir(parents=True)
    (run_root / "reporter" / "section_manifests").mkdir(parents=True)
    (run_root / "reporter" / "notebook_refs").mkdir(parents=True)
    (run_root / "reporter" / "sections").mkdir(parents=True)
    (run_root / "document").mkdir()
    (run_root / "quantities").mkdir()
    (run_root / "reporter" / "section_manifests" / "intro.json").write_text(
        json.dumps({"id": "intro"}, indent=2),
        encoding="utf-8",
    )
    (run_root / "reporter" / "sections" / "intro.json").write_text(
        json.dumps({"section_id": "intro", "quantity_refs": ["tracked.integer"]}, indent=2),
        encoding="utf-8",
    )
    (run_root / "document" / "walkthrough.html").write_text(
        '<html><body><main><p style="color:#059669">tracked value 88</p></main></body></html>',
        encoding="utf-8",
    )
    (run_root / "quantities" / "quantities.json").write_text(
        json.dumps({"tracked": {"integer": 88}}),
        encoding="utf-8",
    )
    (run_root / "reporter" / "notebook_refs" / "intro.json").write_text(
        json.dumps(
            {
                "notebook_name": "intro",
                "section_id": "intro",
                "quantities": ["tracked.integer"],
                "stray_digits": {"tokens": {"tracked": ["88"], "allowlisted": [], "stray": []}, "findings": []},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    out = tmp_path / "stray_digits_report.json"
    result = _run_validator(run_root, out, strict=True)
    assert result.returncode == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["html_scan"]["status"] == "pass"
