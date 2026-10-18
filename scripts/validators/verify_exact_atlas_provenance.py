#!/usr/bin/env python3
"""Verify that all exact-atlas derivative records name the same CSV bytes."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from scripts.pipeline_common import sha256_file, write_json


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"required provenance file is missing: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"provenance payload is not an object: {path}")
    return payload


def check_equal(
    failures: list[dict[str, Any]], *, source: str, field: str, actual: Any, expected: str
) -> None:
    if actual != expected:
        failures.append(
            {
                "check": "exact_csv_sha256_binding",
                "source": source,
                "field": field,
                "actual": actual,
                "expected": expected,
            }
        )


def verify(
    *,
    exact_csv: Path,
    exact_manifest: Path,
    validation_json: Path,
    summary_json: Path,
    figure_manifests: list[Path],
    quantities_json: Path | None = None,
) -> dict[str, Any]:
    failures: list[dict[str, Any]] = []
    if not exact_csv.is_file():
        failures.append({"check": "exact_csv_exists", "path": exact_csv.as_posix()})
        return {"status": "FAIL", "hard_failures": failures}

    exact_sha = sha256_file(exact_csv)
    manifest = load_json(exact_manifest)
    validation = load_json(validation_json)
    summary = load_json(summary_json)

    check_equal(
        failures,
        source=exact_manifest.as_posix(),
        field="out_sha256",
        actual=manifest.get("out_sha256"),
        expected=exact_sha,
    )
    check_equal(
        failures,
        source=validation_json.as_posix(),
        field="exact_csv.sha256",
        actual=(validation.get("exact_csv") or {}).get("sha256"),
        expected=exact_sha,
    )
    check_equal(
        failures,
        source=summary_json.as_posix(),
        field="source.exact_sha256",
        actual=(summary.get("source") or {}).get("exact_sha256"),
        expected=exact_sha,
    )
    manifest_sha = sha256_file(exact_manifest)
    check_equal(
        failures,
        source=summary_json.as_posix(),
        field="source.exact_manifest_sha256",
        actual=(summary.get("source") or {}).get("exact_manifest_sha256"),
        expected=manifest_sha,
    )

    figure_results: list[dict[str, Any]] = []
    for figure_manifest in figure_manifests:
        figure = load_json(figure_manifest)
        source_hashes = figure.get("data_source_hashes") or {}
        if figure.get("source") == exact_csv.as_posix():
            actual_source_hash = figure.get("source_sha256")
        else:
            actual_source_hash = source_hashes.get(exact_csv.as_posix())
        check_equal(
            failures,
            source=figure_manifest.as_posix(),
            field="exact-atlas source hash",
            actual=actual_source_hash,
            expected=exact_sha,
        )
        outputs = figure.get("outputs")
        if isinstance(outputs, list):
            output_groups = [entry.get("outputs") or {} for entry in outputs]
        elif isinstance(outputs, dict):
            output_groups = [outputs]
        else:
            failures.append(
                {"check": "figure_outputs_shape", "path": figure_manifest.as_posix()}
            )
            output_groups = []
        missing_outputs = 0
        mismatched_outputs = 0
        for group in output_groups:
            for artifact in group.values():
                path = Path(str(artifact.get("path", "")))
                if not path.is_file():
                    missing_outputs += 1
                elif artifact.get("sha256") != sha256_file(path):
                    mismatched_outputs += 1
        if missing_outputs or mismatched_outputs:
            failures.append(
                {
                    "check": "figure_output_hashes",
                    "path": figure_manifest.as_posix(),
                    "missing": missing_outputs,
                    "mismatched": mismatched_outputs,
                }
            )
        figure_results.append(
            {"path": figure_manifest.as_posix(), "sha256": sha256_file(figure_manifest)}
        )

    quantities_result: dict[str, Any] | None = None
    if quantities_json is not None:
        quantities = load_json(quantities_json)
        atlas_provenance = quantities.get("stage9_exact_atlas_provenance")
        if not isinstance(atlas_provenance, dict):
            failures.append(
                {
                    "check": "manuscript_quantities_exact_atlas_provenance",
                    "path": quantities_json.as_posix(),
                    "detail": "missing stage9_exact_atlas_provenance",
                }
            )
        else:
            check_equal(
                failures,
                source=quantities_json.as_posix(),
                field="stage9_exact_atlas_provenance.exact_csv",
                actual=atlas_provenance.get("exact_csv"),
                expected=exact_csv.as_posix(),
            )
            check_equal(
                failures,
                source=quantities_json.as_posix(),
                field="stage9_exact_atlas_provenance.exact_csv_sha256",
                actual=atlas_provenance.get("exact_csv_sha256"),
                expected=exact_sha,
            )
            check_equal(
                failures,
                source=quantities_json.as_posix(),
                field="stage9_exact_atlas_provenance.exact_manifest_sha256",
                actual=atlas_provenance.get("exact_manifest_sha256"),
                expected=manifest_sha,
            )
        staged_quantity_names = sorted(
            name for name in quantities if name.startswith("stage9_exact_") and name != "stage9_exact_atlas_provenance"
        )
        missing_quantity_bindings = []
        for name in staged_quantity_names:
            payload = quantities[name]
            if not isinstance(payload, dict):
                missing_quantity_bindings.append(name)
                continue
            if (
                payload.get("exact_csv_sha256") != exact_sha
                or payload.get("exact_manifest_sha256") != manifest_sha
            ):
                missing_quantity_bindings.append(name)
        if missing_quantity_bindings:
            failures.append(
                {
                    "check": "manuscript_quantities_exact_atlas_hash_binding",
                    "path": quantities_json.as_posix(),
                    "quantities": missing_quantity_bindings,
                }
            )
        quantities_result = {
            "path": quantities_json.as_posix(),
            "sha256": sha256_file(quantities_json),
            "stage9_exact_quantity_count": len(staged_quantity_names),
        }

    return {
        "schema_id": "exact_atlas_provenance_v1",
        "status": "PASS" if not failures else "FAIL",
        "exact_csv": {"path": exact_csv.as_posix(), "sha256": exact_sha},
        "exact_manifest": {"path": exact_manifest.as_posix(), "sha256": manifest_sha},
        "validation_json": {"path": validation_json.as_posix(), "sha256": sha256_file(validation_json)},
        "summary_json": {"path": summary_json.as_posix(), "sha256": sha256_file(summary_json)},
        "figure_manifests": figure_results,
        "manuscript_quantities": quantities_result,
        "hard_failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exact-csv", required=True, type=Path)
    parser.add_argument("--exact-manifest", required=True, type=Path)
    parser.add_argument("--validation-json", required=True, type=Path)
    parser.add_argument("--summary-json", required=True, type=Path)
    parser.add_argument("--figure-manifest", action="append", default=[], type=Path)
    parser.add_argument("--quantities-json", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    report = verify(
        exact_csv=args.exact_csv,
        exact_manifest=args.exact_manifest,
        validation_json=args.validation_json,
        summary_json=args.summary_json,
        figure_manifests=args.figure_manifest,
        quantities_json=args.quantities_json,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, report)
    print(json.dumps({"status": report["status"], "hard_failures": report["hard_failures"]}, indent=2))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
