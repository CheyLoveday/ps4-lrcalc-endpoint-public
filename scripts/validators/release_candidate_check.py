#!/usr/bin/env python3
"""Run and record the authoritative private or public release gate.

The private profile deliberately exercises restricted empirical inputs.  The
public profile deliberately does not: it reruns public analyses and verifies a
private empirical attestation against the released aggregates, while recording
that boundary in its report.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile
from typing import Any

import yaml

from scripts.pipeline_common import sha256_file, write_json


ARTIFACTS = (
    "uv.lock",
    "pyproject.toml",
    "formal/migration435/source-fingerprint.json",
    "formal/lean_olean_fingerprint.json",
    "runs/contract-check/audit/signoff.json",
    "runs/contract-check/quantities/quantities.json",
    "runs/stage9-exact-threshold-atlas/exact/full_exact.csv",
    "runs/stage9-exact-threshold-atlas/exact/full_exact_manifest.json",
    "runs/stage9-exact-threshold-atlas/audit/validation.json",
    "runs/stage9-exact-threshold-atlas/audit/summary.json",
    "runs/stage9-exact-threshold-atlas/audit/provenance.json",
    "runs/stage9-exact-threshold-atlas/audit/numerical_hardening_before_after.json",
    "runs/stage8-panel32/audit/empirical_provenance_private.json",
    "runs/stage9-manuscript-checks/tables/target_rule_sensitivity.json",
    "runs/stage9-manuscript-checks/tables/endpoint_component_decomposition.json",
    "manuscript/figures/figure_package_manifest.json",
)


def record_file(repo_root: Path, path: str | Path) -> dict[str, Any]:
    requested = Path(path)
    absolute = requested if requested.is_absolute() else repo_root / requested
    try:
        display = absolute.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        display = absolute.as_posix()
    return {
        "path": display,
        "exists": absolute.is_file(),
        "bytes": absolute.stat().st_size if absolute.is_file() else None,
        "sha256": sha256_file(absolute) if absolute.is_file() else None,
    }


def run_command(
    command: list[str], *, repo_root: Path, environment: dict[str, str], label: str
) -> dict[str, Any]:
    completed = subprocess.run(
        command,
        cwd=repo_root,
        env=environment,
        capture_output=True,
        text=True,
    )
    return {
        "label": label,
        "command": command,
        "returncode": completed.returncode,
        "stdout_tail": completed.stdout[-12000:],
        "stderr_tail": completed.stderr[-12000:],
    }


def record_transient_file(path: Path) -> dict[str, Any]:
    """Record a generated temporary check without leaking its local path."""
    return {
        "exists": path.is_file(),
        "bytes": path.stat().st_size if path.is_file() else None,
        "sha256": sha256_file(path) if path.is_file() else None,
    }


def tool_versions(repo_root: Path, environment: dict[str, str]) -> dict[str, Any]:
    commands = {
        "python": [sys.executable, "--version"],
        "uv": ["uv", "--version"],
        "make": ["make", "--version"],
        "git": ["git", "--version"],
        "soffice": ["soffice", "--version"],
    }
    result: dict[str, Any] = {}
    for name, command in commands.items():
        if shutil.which(command[0]) is None:
            result[name] = {"available": False}
            continue
        completed = subprocess.run(command, cwd=repo_root, env=environment, capture_output=True, text=True)
        result[name] = {
            "available": True,
            "returncode": completed.returncode,
            "output": (completed.stdout or completed.stderr).strip(),
        }
    return result


def expected_skip_failures(
    *, report_path: Path, expected_path: Path, profile: str
) -> tuple[list[dict[str, Any]], list[str]]:
    if not report_path.is_file():
        return [], ["pytest did not write an exact skipped-node report"]
    report = json.loads(report_path.read_text(encoding="utf-8"))
    observed = list(report.get("skipped", []))
    config = yaml.safe_load(expected_path.read_text(encoding="utf-8"))
    expected = config.get(profile, []) if isinstance(config, dict) else []
    failures: list[str] = []
    annotated: list[dict[str, Any]] = []
    for item in observed:
        nodeid = str(item.get("nodeid", ""))
        reason = str(item.get("reason", ""))
        match = next(
            (
                allowed
                for allowed in expected
                if str(allowed.get("nodeid", "")) == nodeid
                and str(allowed.get("reason_contains", "")) in reason
            ),
            None,
        )
        annotated.append({**item, "expected": match is not None})
        if match is None:
            failures.append(f"unexpected pytest skip: {nodeid}: {reason}")
    return annotated, failures


FROZEN_PUBLICATION_PREFIXES = (
    "manuscript/figures/", "manuscript/versions/medrxiv/final/",
    "runs/stage9-exact-threshold-atlas/", "runs/stage9-manuscript-checks/tables/",
)


def frozen_publication_inventory(repo_root: Path) -> dict[str, dict[str, Any]]:
    """Verify retained publication bytes against the exact export inventory."""
    manifest = json.loads((repo_root / "PUBLIC_RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    selected: dict[str, dict[str, Any]] = {}
    for item in manifest.get("files", []):
        name = item.get("path")
        if not isinstance(name, str) or not name.startswith(FROZEN_PUBLICATION_PREFIXES):
            continue
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or str(relative) != name or name in selected:
            raise ValueError("frozen publication inventory has an invalid or duplicate path")
        observed = record_file(repo_root, name)
        if not observed["exists"] or observed["bytes"] != item.get("bytes") or observed["sha256"] != item.get("sha256"):
            raise ValueError(f"frozen publication artifact differs from exact inventory: {name}")
        selected[name] = observed
    if any(not any(name.startswith(prefix) for name in selected) for prefix in FROZEN_PUBLICATION_PREFIXES):
        raise ValueError("frozen publication inventory lacks figures, documents, atlas, or tables")
    return selected


def frozen_table_failures(repo_root: Path, check_root: Path, inventory: dict[str, dict[str, Any]]) -> list[str]:
    """Compare scratch-regenerated public tables to every committed Markdown table."""
    prefix = "runs/stage9-manuscript-checks/tables/"
    retained = {Path(name).name: name for name in inventory if name.startswith(prefix) and name.endswith(".md")}
    generated = {path.name: path for path in (check_root / "tables").glob("*.md")}
    if not retained or set(generated) != set(retained):
        return ["frozen publication table coverage differs from scratch validation"]
    return [f"scratch-generated publication table differs from committed Markdown: {name}"
            for name in sorted(retained) if generated[name].read_bytes() != (repo_root / retained[name]).read_bytes()]


def command_plan(profile: str, *, pdf_main: Path, pdf_supplement: Path, temp_root: Path,
                 frozen_publication_assets: bool = False) -> list[tuple[str, list[str]]]:
    if frozen_publication_assets and profile != "public":
        raise ValueError("frozen publication assets are supported only by the public profile")
    python = sys.executable
    post_rebuild = [
        ("exact_atlas_figures", ["make", "stage9f-supplementary-exact-figures"]),
        ("main_figure_render_and_style", [
            python, "-m", "scripts.pipeline.stage9e_figure_style_check",
            "--figure-dir", "manuscript/figures/main_redesign_v2",
            "--renderer", "scripts/pipeline/render_main_figure_redesigns.py",
            "--style-guide", "manuscript/figure_style_guide.md",
            "--out", "runs/stage9-figure-style-check/audit/signoff.json",
        ] if profile == "public" else ["make", "stage9e-figure-style-check"]),
        (
            "exact_atlas_all_figure_provenance",
            [
                "make",
                "exact-atlas-provenance-check",
                "EXACT_ATLAS_FIGURE_MANIFESTS=manuscript/figures/supplement_exact_v1/supplementary_exact_figures.render.json manuscript/figures/main_redesign_v2/figure2_simulation_failure_space_geometry.render.json",
                "EXACT_ATLAS_QUANTITIES_JSON=runs/contract-check/quantities/quantities.json",
            ],
        ),
        ("figure_package", ["make", "stage9b-figure-package"]),
        ("manuscript_release", [
            python, "-m", "scripts.pipeline.stage9b_manuscript_checks",
            "--manifest", "manuscript/manuscript_manifest.yaml",
            "--versions-manifest", "manuscript/manuscript_versions.yaml",
            "--out-root", "runs/stage9-manuscript-checks",
            "--main-source", "manuscript/versions/medrxiv/main_manuscript.md",
            "--supplement-source", "manuscript/supplementary/supplementary_material.md",
            "--target", "RELEASE",
        ]),
    ]
    if profile == "private":
        return [
            ("verify_integrity", ["make", "verify-integrity"]),
            ("exact_atlas", ["make", "stage9f-exact-threshold-atlas"]),
            ("full_rebuild", ["make", "reproduce-full", "FORCE=1"]),
            ("stage8_rebuild", ["make", "stage8-panel32"]),
            ("stage8_target_policy_invariant", ["make", "stage8-target-policy-invariant"]),
            ("stage8_endpoint_decomposition", ["make", "stage8-endpoint-decomposition"]),
            ("stage8_beta_tail_oracle", ["make", "stage8-beta-tail-oracle"]),
            ("baseline_rebuild_after_stage8", ["make", "reproduce"]),
            *post_rebuild,
            ("private_empirical_provenance", ["make", "empirical-provenance-check", "RELEASE_PROFILE=private"]),
            (
                "pdf_validation",
                [
                    python,
                    "-m",
                    "scripts.validators.validate_medrxiv_pdf",
                    "--main-pdf",
                    str(pdf_main),
                    "--supplement-pdf",
                    str(pdf_supplement),
                    "--out",
                    str(temp_root / "medrxiv_pdf_validation.json"),
                ],
            ),
            ("release_hygiene", ["make", "release-hygiene"]),
        ]
    public = [
        ("verify_integrity", ["make", "verify-integrity"]),
        ("exact_atlas", ["make", "stage9f-exact-threshold-atlas"]),
        ("public_rebuild", ["make", "reproduce"]),
        ("result_crosscheck", ["make", "stage9a-result-crosscheck"]),
        *post_rebuild,
        (
            "public_empirical_provenance",
            [
                python,
                "-m",
                "scripts.validators.empirical_provenance",
                "--profile",
                "public",
                "--stage8-root",
                "runs/stage8-panel32",
                "--attestation",
                "runs/stage8-panel32/audit/empirical_provenance_private.json",
                "--out",
                str(temp_root / "empirical_provenance_public.json"),
            ],
        ),
        (
            "pdf_validation",
            [
                python,
                "-m",
                "scripts.validators.validate_medrxiv_pdf",
                "--main-pdf",
                str(pdf_main),
                "--supplement-pdf",
                str(pdf_supplement),
                "--out",
                str(temp_root / "medrxiv_pdf_validation.json"),
            ],
        ),
        ("release_hygiene", ["make", "release-hygiene"]),
    ]
    if not frozen_publication_assets:
        return public
    frozen: list[tuple[str, list[str]]] = []
    for label, command in public:
        if label in {"exact_atlas_figures", "figure_package"}:
            continue
        if label == "exact_atlas":
            label, command = "frozen_exact_atlas_validation", [
                python, "-m", "scripts.heavy.validate_failure_atlas",
                "--exact-csv", "runs/stage9-exact-threshold-atlas/exact/full_exact.csv",
                "--out-json", str(temp_root / "frozen_exact_atlas_validation.json"),
            ]
        elif label == "exact_atlas_all_figure_provenance":
            label, command = "frozen_exact_atlas_all_figure_provenance", [
                python, "-m", "scripts.validators.verify_exact_atlas_provenance",
                "--exact-csv", "runs/stage9-exact-threshold-atlas/exact/full_exact.csv",
                "--exact-manifest", "runs/stage9-exact-threshold-atlas/exact/full_exact_manifest.json",
                "--validation-json", "runs/stage9-exact-threshold-atlas/audit/validation.json",
                "--summary-json", "runs/stage9-exact-threshold-atlas/audit/summary.json",
                "--figure-manifest", "manuscript/figures/supplement_exact_v1/supplementary_exact_figures.render.json",
                "--figure-manifest", "manuscript/figures/main_redesign_v2/figure2_simulation_failure_space_geometry.render.json",
                "--quantities-json", "runs/contract-check/quantities/quantities.json",
                "--out", str(temp_root / "frozen_exact_atlas_provenance.json"),
            ]
        elif label == "main_figure_render_and_style":
            command = list(command)
            command[command.index("--out") + 1] = str(temp_root / "frozen_figure_style.json")
        elif label == "manuscript_release":
            # This validator checks retained figure-package hashes and current
            # content, while generating its corroborating tables in scratch.
            command = list(command)
            command[command.index("--out-root") + 1] = str(temp_root / "frozen_manuscript_checks")
        frozen.append((label, command))
    return frozen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("private", "public"), required=True)
    parser.add_argument("--main-pdf", required=True, type=Path)
    parser.add_argument("--supplement-pdf", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--repo-root", default=".", type=Path)
    parser.add_argument("--frozen-publication-assets", action="store_true",
                        help="Public profile: validate retained publication assets without replacing them")
    parser.add_argument(
        "--expected-skips",
        default="config/release_expected_skips.yaml",
        type=Path,
    )
    args = parser.parse_args()
    if args.frozen_publication_assets and args.profile != "public":
        parser.error("--frozen-publication-assets requires --profile public")
    repo_root = args.repo_root.resolve()
    main_pdf = args.main_pdf.resolve()
    supplement_pdf = args.supplement_pdf.resolve()
    expected_skips = (repo_root / args.expected_skips).resolve()
    failures: list[str] = []
    frozen_inventory: dict[str, dict[str, Any]] | None = None
    if args.frozen_publication_assets:
        try:
            frozen_inventory = frozen_publication_inventory(repo_root)
        except (OSError, ValueError, KeyError) as error:
            failures.append(f"frozen publication inventory failed: {error}")
    if not main_pdf.is_file() or not supplement_pdf.is_file():
        failures.append("both explicit final PDF paths must exist before the release gate runs")
    if not expected_skips.is_file():
        failures.append(f"expected-skip policy is missing: {expected_skips}")

    with tempfile.TemporaryDirectory(prefix=f"ps4lr-release-{args.profile}-") as temp_dir:
        temp_root = Path(temp_dir)
        environment = os.environ.copy()
        # The gate's FORCE=1 acknowledges this invocation. GNU Make exports it
        # in both the environment and override flags. Each guarded child target
        # must receive its own explicit opt-in from the command plan.
        for name in ("MAKEFLAGS", "MFLAGS", "GNUMAKEFLAGS", "MAKEOVERRIDES", "MAKELEVEL",
                     "FORCE", "PROMOTE", "PROOFS"):
            environment.pop(name, None)
        environment.update(
            {
                "MPLCONFIGDIR": str(temp_root / "matplotlib"),
                "XDG_CACHE_HOME": str(temp_root / "xdg-cache"),
                "UV_FROZEN": "1",
            }
        )
        commands: list[dict[str, Any]] = []
        if not failures:
            for label, command in command_plan(
                args.profile,
                pdf_main=main_pdf,
                pdf_supplement=supplement_pdf,
                temp_root=temp_root,
                frozen_publication_assets=args.frozen_publication_assets,
            ):
                record = run_command(command, repo_root=repo_root, environment=environment, label=label)
                commands.append(record)
                if record["returncode"] != 0:
                    failures.append(f"required command failed: {label} (exit {record['returncode']})")
                    break

        skip_report = temp_root / "pytest_skips.json"
        pytest_record = run_command(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests/",
                "-q",
                "-ra",
                "-p",
                "scripts.validators.pytest_release_plugin",
                "--release-skip-report",
                str(skip_report),
            ],
            repo_root=repo_root,
            environment=environment,
            label="regression_tests",
        )
        commands.append(pytest_record)
        if pytest_record["returncode"] != 0:
            failures.append(f"required command failed: regression_tests (exit {pytest_record['returncode']})")
        skipped, skip_failures = (
            expected_skip_failures(
                report_path=skip_report, expected_path=expected_skips, profile=args.profile
            )
            if expected_skips.is_file()
            else ([], [])
        )
        failures.extend(skip_failures)
        regression_outcomes = json.loads(skip_report.read_text()) if skip_report.is_file() else {}
        if frozen_inventory is not None:
            failures.extend(frozen_table_failures(repo_root, temp_root / "frozen_manuscript_checks", frozen_inventory))
            try:
                if frozen_publication_inventory(repo_root) != frozen_inventory:
                    failures.append("frozen publication identity changed during required verification")
            except (OSError, ValueError, KeyError) as error:
                failures.append(f"frozen publication identity changed during required verification: {error}")

        artifacts = {path: record_file(repo_root, path) for path in ARTIFACTS}
        artifacts["main_pdf"] = record_file(repo_root, main_pdf)
        artifacts["supplement_pdf"] = record_file(repo_root, supplement_pdf)
        transient_artifacts = {
            "pdf_validation": record_transient_file(temp_root / "medrxiv_pdf_validation.json"),
            "pytest_skip_report": record_transient_file(skip_report),
        }
        if args.profile == "public":
            transient_artifacts["public_empirical_provenance"] = record_transient_file(
                temp_root / "empirical_provenance_public.json"
            )
        report = {
            "schema_id": "ps4lr_release_candidate_check_v1",
            "profile": args.profile,
            "status": "PASS" if not failures else "FAIL",
            "generated_at_utc": datetime.now(UTC).isoformat(),
            "restricted_data_computation_rerun": args.profile == "private",
            "frozen_publication_assets": args.frozen_publication_assets,
            "frozen_publication_inventory": frozen_inventory,
            "tool_versions": tool_versions(repo_root, environment),
            "commands": commands,
            "pytest_skips": skipped,
            "regression_counts": regression_outcomes.get("counts"),
            "regression_failed_nodes": regression_outcomes.get("failed_nodes", []),
            "expected_skip_policy": record_file(repo_root, expected_skips),
            "artifacts": artifacts,
            "transient_artifacts": transient_artifacts,
            "hard_failures": failures,
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        write_json(args.out, report)
    print(json.dumps({"status": report["status"], "hard_failures": failures}, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
