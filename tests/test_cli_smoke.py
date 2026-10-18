from __future__ import annotations

import io
import json
import sys
import textwrap
from pathlib import Path
from contextlib import redirect_stderr

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline.build_manifests import main as build_manifests_main
from scripts.pipeline.emit_sections import main as emit_sections_main


def test_build_manifests_help(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["build_manifests.py", "--help"])
    with pytest.raises(SystemExit) as exc:
        build_manifests_main()
    assert exc.value.code == 0


def test_build_manifests_raises_on_inline_detail(
    tmp_path: Path, repo_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Refactored from test_visual_abstract_quantities.py to use direct main() call."""
    structure = repo_root / "manuscript" / "walkthrough_config.yaml"
    contract = repo_root / "config" / "reporting_contract.yaml"
    quantities_path = repo_root / "runs" / "contract-check" / "quantities" / "quantities.json"

    # We use a synthetic quantities file if the baseline is missing to ensure the test runs.
    if not quantities_path.exists():
        quantities_path = tmp_path / "quantities.json"
        quantities_path.write_text(json.dumps({"run_id": {"value": "contract-check"}}), encoding="utf-8")

    bad_structure = tmp_path / "walkthrough_config.yaml"
    bad_structure.write_text(
        textwrap.dedent(
            """\
            title: "test"
            sections: []
            visual_abstract:
              enabled: true
              nodes:
                - id: primary
                  label: "Claim"
                  type: claim
                  detail: "hardcoded 28,416-cell sweep"
            """
        )
    )
    reporter_root = tmp_path / "reporter"
    reporter_root.mkdir()

    monkeypatch.setattr(sys, "argv", [
        "build_manifests.py",
        "--structure-config", str(bad_structure),
        "--reporting-contract", str(contract),
        "--quantities", str(quantities_path),
        "--reporter-root", str(reporter_root),
    ])

    with pytest.raises(SystemExit) as exc:
        build_manifests_main()

    assert exc.value.code != 0
    assert "inline `detail:`" in str(exc.value)


def test_build_manifests_raises_on_missing_placeholder_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Refactored from test_visual_abstract_quantities.py to use direct main() call."""
    bad_structure = tmp_path / "walkthrough_config.yaml"
    bad_structure.write_text(
        textwrap.dedent(
            """\
            title: "test"
            sections: []
            visual_abstract:
              enabled: true
              nodes:
                - id: primary
                  label: "Claim"
                  type: claim
            """
        ),
        encoding="utf-8",
    )
    bad_contract = tmp_path / "reporting_contract.yaml"
    bad_contract.write_text(
        textwrap.dedent(
            """\
            visual_abstract:
              nodes:
                primary:
                  detail_template: "unresolved { missing.display }"
            figures: {}
            sections: {}
            """
        ),
        encoding="utf-8",
    )
    quantities_path = tmp_path / "quantities.json"
    quantities_path.write_text(json.dumps({"run_id": {"value": "contract-check"}}), encoding="utf-8")

    reporter_root = tmp_path / "reporter"
    reporter_root.mkdir()

    monkeypatch.setattr(sys, "argv", [
        "build_manifests.py",
        "--structure-config", str(bad_structure),
        "--reporting-contract", str(bad_contract),
        "--quantities", str(quantities_path),
        "--reporter-root", str(reporter_root),
    ])

    with pytest.raises(SystemExit) as exc:
        build_manifests_main()

    assert exc.value.code != 0
    assert "visual_abstract.primary.detail_template:missing.display" in str(exc.value)


def test_emit_sections_help(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["emit_sections.py", "--help"])
    with pytest.raises(SystemExit) as exc:
        emit_sections_main()
    assert exc.value.code == 0


def test_emit_sections_smoke(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    section_manifest = tmp_path / "section_manifest.json"
    source_file = tmp_path / "source.md"
    source_file.write_text(
        textwrap.dedent(
            """\
            label: problem
            ---
            The problem is { val.value }.
            """
        ),
        encoding="utf-8",
    )
    section_manifest.write_text(
        json.dumps(
            {
                "section_id": "test",
                "heading": "Test",
                "placement": "main",
                "source_file": str(source_file),
                "problem_template": "The problem is { val.value }.",
            }
        ),
        encoding="utf-8",
    )
    quantities = tmp_path / "quantities.json"
    quantities.write_text(json.dumps({"val": {"value": 123}}), encoding="utf-8")
    out = tmp_path / "out.json"

    monkeypatch.setattr(sys, "argv", [
        "emit_sections.py",
        "--section-manifest", str(section_manifest),
        "--quantities", str(quantities),
        "--out", str(out),
    ])

    emit_sections_main()

    assert out.exists()
    data = json.loads(out.read_text())
    assert data["section_id"] == "test"
    # Find the 'problem' block
    problem_block = next(b for b in data["blocks"] if b["label"] == "problem")
    assert "The problem is 123." in problem_block["markdown"]
