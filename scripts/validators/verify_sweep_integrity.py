#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from scripts.pipeline_common import sha256_file, write_json


def _load_manifest(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"sweep integrity manifest missing: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise SystemExit(f"sweep integrity manifest malformed (not an object): {path}")
    files = payload.get("files")
    if not isinstance(files, dict):
        raise SystemExit(f"sweep integrity manifest missing 'files' map: {path}")
    return payload


def _check_file(root: Path, rel_path: str, expected: dict) -> dict:
    target = (root / rel_path).resolve()
    if not target.exists():
        return {
            "path": rel_path,
            "exists": False,
            "expected": expected,
            "actual": None,
            "status": "missing",
        }

    actual_bytes = target.stat().st_size
    expected_bytes = expected.get("bytes")
    try:
        expected_hash = str(expected["sha256"])
    except KeyError:
        raise SystemExit(f"manifest entry for {rel_path} missing sha256")

    actual_hash = sha256_file(target)
    match = actual_hash == expected_hash and (expected_bytes is None or expected_bytes == actual_bytes)
    return {
        "path": rel_path,
        "exists": True,
        "expected": {"sha256": expected_hash, "bytes": expected_bytes},
        "actual": {"sha256": actual_hash, "bytes": actual_bytes},
        "status": "ok" if match else "mismatch",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify sweep source files against frozen integrity manifest.")
    parser.add_argument(
        "--manifest",
        default="artifacts/source/sweep_integrity.json",
        help="Path to sweep_integrity manifest.",
    )
    parser.add_argument(
        "--root",
        default="artifacts/source/sweeps/clare_refute_sweep_v1",
        help="Directory containing swept source files.",
    )
    parser.add_argument("--ok-out", default="", help="Optional flag file on successful verification.")
    parser.add_argument("--report-out", default="", help="Optional JSON report path.")
    parser.add_argument("--strict", action="store_true", help="Fail if manifest contains extra files.")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    root = Path(args.root).resolve()
    manifest = _load_manifest(manifest_path)

    entries = manifest.get("files", {})
    report_rows = [_check_file(root, rel_path, meta) for rel_path, meta in sorted(entries.items())]
    mismatches = [item for item in report_rows if item["status"] != "ok"]

    if mismatches:
        lines = ["sweep integrity verification failed"]
        for entry in mismatches:
            if not entry["exists"]:
                lines.append(f" - missing: {entry['path']}")
            else:
                actual = entry["actual"]
                expected = entry["expected"]
                lines.append(
                    f" - mismatch: {entry['path']}. "
                    f"expected={expected.get('sha256')}/{expected.get('bytes')}; "
                    f"actual={actual['sha256']}/{actual['bytes']}"
                )
        raise SystemExit("\n".join(lines))

    if args.strict:
        for candidate in sorted(root.rglob("*")):
            if candidate.is_dir() or "__pycache__" in candidate.parts:
                continue
            if candidate.name.startswith("."):
                continue
            rel = str(candidate.relative_to(root))
            if rel not in entries:
                raise SystemExit(f"strict integrity check failed: extra file {rel} in {root}")

    report = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "manifest": str(manifest_path),
        "root": str(root),
        "files_ok": len(report_rows),
        "mismatch_count": len(mismatches),
        "passed": len(mismatches) == 0,
        "details": report_rows,
    }

    if args.report_out:
        write_json(args.report_out, report)
    if args.ok_out:
        Path(args.ok_out).write_text("OK\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(str(exc))
