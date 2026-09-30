#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from scripts.pipeline_common import sha256_file


def iter_files(run_root: Path) -> list[Path]:
    return sorted(path for path in run_root.rglob("*") if path.is_file() and "__pycache__" not in path.parts)


def main() -> None:
    parser = argparse.ArgumentParser(description="Hash-lock Stage 6 failure-atlas run outputs.")
    parser.add_argument("--run-root", default="runs/stage6-failure-atlas")
    parser.add_argument("--out-json", required=True)
    args = parser.parse_args()

    run_root = Path(args.run_root)
    out_path = Path(args.out_json)
    files = []
    for path in iter_files(run_root):
        if path.resolve() == out_path.resolve():
            continue
        if path.name == "failure_atlas_signoff.json":
            continue
        files.append(
            {
                "path": path.as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )
    report: dict[str, Any] = {
        "schema_id": "failure_atlas_artifact_manifest_v1",
        "status": "PASS",
        "run_root": run_root.as_posix(),
        "file_count": len(files),
        "total_bytes": sum(item["bytes"] for item in files),
        "files": files,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "file_count": report["file_count"], "total_bytes": report["total_bytes"]}, indent=2))


if __name__ == "__main__":
    main()
