#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from scripts.pipeline.export_manuscript_pandoc import build as export_manuscript
from scripts.pipeline.stage9b_manuscript_checks import (
    build as check_manuscript,
)
from scripts.pipeline.stage9b_manuscript_checks import (
    main_body_text,
    section_body,
    word_count_markdown,
)
from scripts.pipeline_common import load_yaml, sha256_file, write_json

SCHEMA_ID = "stage9g_manuscript_versions_v1"


def repo_relative(path: Path, *, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def version_metrics(source: Path) -> dict[str, int]:
    text = source.read_text(encoding="utf-8")
    abstract = section_body(text, "Abstract") or ""
    return {
        "abstract_words": word_count_markdown(abstract),
        "body_words": word_count_markdown(main_body_text(text)),
        "total_words": word_count_markdown(text),
    }


def build(args: argparse.Namespace) -> dict[str, Any]:
    root = Path.cwd()
    versions_manifest_path = Path(args.versions_manifest)
    versions_manifest = load_yaml(versions_manifest_path)
    shared_manifest = Path(versions_manifest["shared_manifest"])
    shared_supplement = Path(versions_manifest["shared_supplement"])
    out_root = Path(args.out_root)
    records: list[dict[str, Any]] = []
    failures: list[str] = []

    for item in versions_manifest["versions"]:
        version_id = str(item["id"])
        source = Path(item["main_source"])
        admin_sources = [Path(path) for path in item.get("admin_sources", [])]
        version_root = out_root / version_id
        missing_admin_sources = [path.as_posix() for path in admin_sources if not path.is_file()]
        signoff = check_manuscript(
            argparse.Namespace(
                manifest=shared_manifest.as_posix(),
                versions_manifest=versions_manifest_path.as_posix(),
                out_root=version_root.as_posix(),
                target=str(item["stage9_target"]),
                main_source=source.as_posix(),
                supplement_source=shared_supplement.as_posix(),
                version_bundle=True,
            )
        )
        record: dict[str, Any] = {
            "id": version_id,
            "label": str(item["label"]),
            "editorial_contract": str(item["editorial_contract"]),
            "main_source": repo_relative(source, root=root),
            "main_source_sha256": sha256_file(source),
            "stage9_target": str(item["stage9_target"]),
            "stage9_status": str(signoff["status"]),
            "stage9_hard_fail_count": int(signoff["hard_fail_count"]),
            "metrics": version_metrics(source),
            "admin_sources": [
                {
                    "path": repo_relative(path, root=root),
                    "sha256": sha256_file(path) if path.is_file() else None,
                }
                for path in admin_sources
            ],
        }
        if missing_admin_sources:
            record["missing_admin_sources"] = missing_admin_sources
            failures.append(
                f"{version_id}: missing administration sources {missing_admin_sources}"
            )
        if signoff["status"] != "PASS":
            failures.append(
                f"{version_id}: {signoff['hard_fail_count']} Stage 9B hard failures"
            )
        elif not missing_admin_sources and not args.check_only:
            export_payload = export_manuscript(
                argparse.Namespace(
                    manifest=shared_manifest.as_posix(),
                    out_root=(version_root / "document").as_posix(),
                    main_source=source.as_posix(),
                    supplement_source=shared_supplement.as_posix(),
                    figure_captions_source=None,
                    admin_sources=[path.as_posix() for path in admin_sources],
                )
            )
            record["export_manifest"] = repo_relative(
                version_root / "document" / "pandoc_export_manifest.json",
                root=root,
            )
            record["document_count"] = len(export_payload["documents"])
        records.append(record)

    payload = {
        "schema_id": SCHEMA_ID,
        "status": "PASS" if not failures else "FAIL",
        "versions_manifest": repo_relative(versions_manifest_path, root=root),
        "shared_manifest": repo_relative(shared_manifest, root=root),
        "shared_supplement": repo_relative(shared_supplement, root=root),
        "versions": records,
        "failures": failures,
    }
    out_root.mkdir(parents=True, exist_ok=True)
    write_json(out_root / "versions_manifest.json", payload)
    if failures:
        raise SystemExit("manuscript version build failed: " + "; ".join(failures))
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--versions-manifest",
        default="manuscript/manuscript_versions.yaml",
    )
    parser.add_argument(
        "--out-root",
        default="runs/stage9-manuscript-checks/versions",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="run Stage 9B checks without Pandoc exports",
    )
    args = parser.parse_args()
    build(args)


if __name__ == "__main__":
    main()
