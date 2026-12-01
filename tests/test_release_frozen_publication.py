from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import pytest

from scripts.validators import release_candidate_check as gate


def frozen_fixture(root: Path):
    contents = {
        "manuscript/figures/main/figure.png": b"frozen image",
        "manuscript/versions/medrxiv/final/main_manuscript.pdf": b"frozen main PDF",
        "manuscript/versions/medrxiv/final/supplementary_material.pdf": b"frozen supplement PDF",
        "runs/stage9-exact-threshold-atlas/exact/full_exact.csv": b"value\n0.5\n",
        "runs/stage9-manuscript-checks/tables/table.md": b"| Value |\n| --- |\n| -1.2 |\n",
    }
    records = []
    for name, body in contents.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        records.append({"path": name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()})
    (root / "PUBLIC_RELEASE_MANIFEST.json").write_text(json.dumps({"files": records}))
    return contents


def frozen_plan(tmp_path):
    return dict(gate.command_plan("public", pdf_main=tmp_path / "main.pdf",
                                  pdf_supplement=tmp_path / "supplement.pdf", temp_root=tmp_path,
                                  frozen_publication_assets=True))


def test_frozen_public_plan_preserves_all_required_gates_and_uses_verification_replacements(tmp_path):
    plan = frozen_plan(tmp_path)
    required = {"verify_integrity", "public_rebuild", "result_crosscheck", "main_figure_render_and_style",
                "frozen_exact_atlas_validation", "frozen_exact_atlas_all_figure_provenance", "manuscript_release",
                "public_empirical_provenance", "pdf_validation", "release_hygiene"}
    assert set(plan) == required
    assert plan["public_rebuild"] == ["make", "reproduce"]
    assert "scripts.heavy.validate_failure_atlas" in plan["frozen_exact_atlas_validation"]
    assert "scripts.validators.verify_exact_atlas_provenance" in plan["frozen_exact_atlas_all_figure_provenance"]
    assert plan["frozen_exact_atlas_all_figure_provenance"].count("--figure-manifest") == 2
    assert "runs/contract-check/quantities/quantities.json" in plan["frozen_exact_atlas_all_figure_provenance"]
    assert "scripts.pipeline.stage9b_manuscript_checks" in plan["manuscript_release"]
    assert plan["manuscript_release"][plan["manuscript_release"].index("--target") + 1] == "RELEASE"
    assert plan["manuscript_release"][plan["manuscript_release"].index("--out-root") + 1] == str(tmp_path / "frozen_manuscript_checks")
    assert "scripts.pipeline.stage9e_figure_style_check" in plan["main_figure_render_and_style"]
    assert plan["main_figure_render_and_style"][plan["main_figure_render_and_style"].index("--out") + 1] == str(tmp_path / "frozen_figure_style.json")
    forbidden = {"stage9f-exact-threshold-atlas", "stage9f-supplementary-exact-figures", "stage9b-figure-package",
                 "reproduce-full", "stage8-panel32", "scripts.pipeline.export_manuscript_pdf",
                 "scripts.pipeline.render_main_figure_redesigns", "scripts.pipeline.package_manuscript_figures"}
    assert not any(token in forbidden for command in plan.values() for token in command)


def test_frozen_mode_forbidden_for_private_profile_before_any_command(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="only by the public profile"):
        gate.command_plan("private", pdf_main=tmp_path / "main.pdf", pdf_supplement=tmp_path / "supp.pdf",
                          temp_root=tmp_path, frozen_publication_assets=True)
    monkeypatch.setattr(sys, "argv", ["release-gate", "--profile", "private", "--frozen-publication-assets",
                                     "--main-pdf", "main.pdf", "--supplement-pdf", "supp.pdf", "--out", "report.json"])
    monkeypatch.setattr(gate, "run_command", lambda *args, **kwargs: pytest.fail("private frozen mode executed a command"))
    with pytest.raises(SystemExit) as error:
        gate.main()
    assert error.value.code == 2


def test_existing_default_public_and_private_plans_remain_distinct(tmp_path):
    kwargs = {"pdf_main": tmp_path / "main.pdf", "pdf_supplement": tmp_path / "supp.pdf", "temp_root": tmp_path}
    public = dict(gate.command_plan("public", **kwargs))
    private = dict(gate.command_plan("private", **kwargs))
    assert public["exact_atlas"] == ["make", "stage9f-exact-threshold-atlas"]
    assert private["full_rebuild"] == ["make", "reproduce-full", "FORCE=1"]
    assert "stage8_rebuild" not in public


def test_frozen_inventory_rejects_changed_published_asset(tmp_path):
    frozen_fixture(tmp_path)
    inventory = gate.frozen_publication_inventory(tmp_path)
    assert len(inventory) == 5
    (tmp_path / "manuscript/figures/main/figure.png").write_bytes(b"changed image")
    with pytest.raises(ValueError, match="differs from exact inventory"):
        gate.frozen_publication_inventory(tmp_path)


def test_every_frozen_markdown_table_requires_exact_scratch_equivalence(tmp_path):
    contents = frozen_fixture(tmp_path)
    inventory = gate.frozen_publication_inventory(tmp_path)
    scratch = tmp_path / "scratch"
    (scratch / "tables").mkdir(parents=True)
    generated = scratch / "tables/table.md"
    generated.write_bytes(contents["runs/stage9-manuscript-checks/tables/table.md"])
    assert gate.frozen_table_failures(tmp_path, scratch, inventory) == []
    generated.write_text("| Value |\n| --- |\n| +1.2 |\n")
    assert "differs from committed Markdown" in gate.frozen_table_failures(tmp_path, scratch, inventory)[0]
    generated.unlink()
    assert "coverage differs" in gate.frozen_table_failures(tmp_path, scratch, inventory)[0]


@pytest.mark.parametrize("failure", [None, "table", "asset_during_regressions", "unexpected_skip"])
def test_frozen_gate_runs_regressions_and_checks_artifacts_after_all_commands(tmp_path, monkeypatch, failure):
    contents = frozen_fixture(tmp_path)
    policy = tmp_path / "config/release_expected_skips.yaml"
    policy.parent.mkdir()
    policy.write_text("schema_id: ps4lr_release_expected_skips_v1\nprivate: []\npublic: []\n")
    output = tmp_path / "gate-report.json"
    calls = []
    parent_make_options = {
        "MAKEFLAGS": " -- FORCE=1 PROMOTE=1",
        "MAKEOVERRIDES": "FORCE=1 PROMOTE=1",
        "MAKELEVEL": "1",
        "FORCE": "1",
        "PROMOTE": "1",
        "PROOFS": "1",
    }
    for name, value in parent_make_options.items():
        monkeypatch.setenv(name, value)

    def run(command, *, repo_root, environment, label):
        assert environment["UV_FROZEN"] == "1"
        assert parent_make_options.keys().isdisjoint(environment)
        calls.append(label)
        if label == "manuscript_release":
            check_root = Path(command[command.index("--out-root") + 1])
            (check_root / "tables").mkdir(parents=True)
            body = contents["runs/stage9-manuscript-checks/tables/table.md"]
            (check_root / "tables/table.md").write_bytes(body.replace(b"-1.2", b"1.2") if failure == "table" else body)
        elif label == "regression_tests":
            if failure == "asset_during_regressions":
                (tmp_path / "manuscript/figures/main/figure.png").write_bytes(b"overwritten in regression")
            report = Path(command[command.index("--release-skip-report") + 1])
            skipped = [{"nodeid": "tests/test_unknown.py::skipped", "reason": "not an admitted restricted input"}] if failure == "unexpected_skip" else []
            report.write_text(json.dumps({"schema_id": "ps4lr_pytest_skips_v1", "skipped": skipped}))
        return {"label": label, "command": command, "returncode": 0, "stdout_tail": "", "stderr_tail": ""}
    monkeypatch.setattr(gate, "run_command", run)
    monkeypatch.setattr(gate, "tool_versions", lambda *args: {})
    monkeypatch.setattr(sys, "argv", ["release-gate", "--profile", "public", "--frozen-publication-assets",
                                     "--repo-root", str(tmp_path), "--main-pdf", str(tmp_path / "manuscript/versions/medrxiv/final/main_manuscript.pdf"),
                                     "--supplement-pdf", str(tmp_path / "manuscript/versions/medrxiv/final/supplementary_material.pdf"), "--out", str(output)])
    if failure is None:
        gate.main()
    else:
        with pytest.raises(SystemExit) as error:
            gate.main()
        assert error.value.code == 1
    report = json.loads(output.read_text())
    assert report["status"] == ("PASS" if failure is None else "FAIL")
    assert report["frozen_publication_assets"] is True
    assert report["restricted_data_computation_rerun"] is False
    assert calls[-1] == "regression_tests"
    assert "public_rebuild" in calls and "public_empirical_provenance" in calls and "release_hygiene" in calls
    if failure == "table":
        assert any("differs from committed Markdown" in reason for reason in report["hard_failures"])
    elif failure == "asset_during_regressions":
        assert any("identity changed" in reason for reason in report["hard_failures"])
    elif failure == "unexpected_skip":
        assert any("unexpected pytest skip" in reason for reason in report["hard_failures"])
