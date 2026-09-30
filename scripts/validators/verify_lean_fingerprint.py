#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from scripts.pipeline_common import sha256_file, write_json


def _iter_lean_files(root: Path) -> list[Path]:
    payload: list[Path] = []
    for path in sorted(root.rglob("*.lean")):
        if any(part in {".git", ".lake", "build"} for part in path.parts):
            continue
        payload.append(path)
    return payload


def _iter_olean_files(root: Path) -> list[Path]:
    return sorted(root.rglob("*.olean"))


def _load_payload(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"lean fingerprint manifest missing: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"lean fingerprint manifest malformed (not an object): {path}")
    if "lean_files" not in data:
        raise SystemExit(f"lean fingerprint manifest missing lean_files: {path}")
    return data


def _normalize_toolchain(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def _build_lean_manifest(root: Path) -> dict:
    lean_toolchain = root / "lean-toolchain"
    lakefile = root / "lakefile.lean"
    lakefile_toml = root / "lakefile.toml"
    if not lean_toolchain.exists():
        raise SystemExit(f"Invalid proof home: {root}")
    if not lakefile.exists() and not lakefile_toml.exists():
        raise SystemExit(f"Invalid proof home (missing lakefile): {root}")
    lakefile = lakefile if lakefile.exists() else lakefile_toml

    files = {}
    for path in _iter_lean_files(root):
        rel = str(path.relative_to(root))
        files[rel] = {"sha256": sha256_file(path), "bytes": path.stat().st_size}

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lean_toolchain": _normalize_toolchain(lean_toolchain),
        "lakefile_hash": sha256_file(lakefile),
        "lean_files": files,
    }


def _build_olean_manifest(root: Path) -> dict:
    olean_root = root / ".lake" / "build"
    if not olean_root.exists():
        return {}
    files = {}
    for path in _iter_olean_files(olean_root):
        rel = str(path.relative_to(olean_root))
        files[rel] = {"sha256": sha256_file(path), "bytes": path.stat().st_size}
    return files


def _load_expected(data: dict, key: str) -> dict:
    payload = data.get(key)
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise SystemExit(f"manifest field '{key}' must be an object")
    return payload


def _require_nonempty_artifact_set(expected: dict, actual: dict, *, label: str) -> None:
    if not expected:
        raise SystemExit(
            f"{label} expected manifest is empty; run `lake build` and regenerate "
            "the compiled-artifact manifest before using compiled-artifact assurance"
        )
    if not actual:
        raise SystemExit(
            f"{label} actual artifact set is empty; run `lake build` before using "
            "compiled-artifact assurance"
        )


def _compare(expected: dict[str, dict], actual: dict[str, dict], *, strict: bool = False) -> list[str]:
    problems: list[str] = []

    for rel in sorted(expected):
        if rel not in actual:
            problems.append(f"missing file: {rel}")
            continue
        e = expected[rel]
        a = actual[rel]
        if e.get("sha256") != a.get("sha256"):
            problems.append(f"sha mismatch: {rel}: expected={e.get('sha256')} actual={a.get('sha256')}")
        if e.get("bytes") is not None and e.get("bytes") != a.get("bytes"):
            problems.append(f"bytes mismatch: {rel}: expected={e.get('bytes')} actual={a.get('bytes')}")

    if strict:
        for rel in sorted(actual):
            if rel not in expected:
                problems.append(f"extra file: {rel}")

    return problems


def _run_lake_build(root: Path) -> None:
    cmd = ["lake", "build"]
    completed = subprocess.run(cmd, cwd=root, text=True, capture_output=True)
    if completed.returncode != 0:
        output = (completed.stdout or "") + (completed.stderr or "")
        raise SystemExit(f"lake build failed:\n{output}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Lean proof-home fingerprint manifest.")
    parser.add_argument("--proof-home", default="formal/lean", help="Proof home directory.")
    parser.add_argument(
        "--manifest",
        default="formal/lean_fingerprint.json",
        help="Path to the pinned lean_fingerprint manifest.",
    )
    parser.add_argument(
        "--olean-manifest",
        default="",
        help="Optional formal/lean_olean_fingerprint.json path.",
    )
    parser.add_argument("--check-olean", action="store_true", help="Also verify olean manifest.")
    parser.add_argument(
        "--generate-manifest",
        action="store_true",
        help="Generate updated formal fingerprint manifests and exit.",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Run `lake build` before fingerprint verification.",
    )
    parser.add_argument("--ok-out", default="", help="Optional flag file on success.")
    parser.add_argument("--report-out", default="", help="Optional JSON report output.")
    parser.add_argument("--strict", action="store_true", help="Fail on extra files not in manifest.")
    args = parser.parse_args()

    proof_home = Path(args.proof_home).expanduser().resolve()
    manifest_path = Path(args.manifest)
    olean_manifest_path = Path(args.olean_manifest) if args.olean_manifest else None

    if args.rebuild:
        _run_lake_build(proof_home)

    generated = _build_lean_manifest(proof_home)
    if args.generate_manifest:
        write_json(manifest_path, generated)
        if olean_manifest_path:
            olean_files = _build_olean_manifest(proof_home)
            if not olean_files:
                raise SystemExit(
                    "refusing to generate an empty olean manifest; run `lake build` "
                    "before refreshing compiled-artifact fingerprints"
                )
            olean_payload = {"generated_at": generated["generated_at"], "olean_files": olean_files}
            write_json(olean_manifest_path, olean_payload)
        if args.ok_out:
            Path(args.ok_out).write_text("OK\n", encoding="utf-8")
        return

    expected = _load_payload(manifest_path)

    if generated["lean_toolchain"] != expected.get("lean_toolchain"):
        raise SystemExit("lean-toolchain mismatch in proof manifest")
    if generated["lakefile_hash"] != expected.get("lakefile_hash"):
        raise SystemExit("lakefile hash mismatch in proof manifest")

    expected_files = expected.get("lean_files", {})
    actual_files = generated["lean_files"]
    if not isinstance(expected_files, dict):
        raise SystemExit("manifest field lean_files must be an object")
    lean_problems = _compare(expected_files, actual_files, strict=args.strict)

    olean_problems: list[str] = []
    if args.check_olean and not olean_manifest_path:
        raise SystemExit("--check-olean requires --olean-manifest")

    if args.check_olean and olean_manifest_path:
        if not olean_manifest_path.exists():
            raise SystemExit(f"olean manifest missing: {olean_manifest_path}")
        expected_olean = _load_expected(json.loads(olean_manifest_path.read_text(encoding="utf-8")), "olean_files")
        actual_olean = _build_olean_manifest(proof_home)
        _require_nonempty_artifact_set(expected_olean, actual_olean, label="olean")
        olean_problems = _compare(expected_olean, actual_olean, strict=args.strict)

    if lean_problems:
        raise SystemExit("lean fingerprint mismatch:\n" + "\n".join(f" - {item}" for item in lean_problems))
    if olean_problems:
        raise SystemExit("olean fingerprint mismatch:\n" + "\n".join(f" - {item}" for item in olean_problems))

    report = {
        "generated_at": generated["generated_at"],
        "status": "pass",
        "proof_home": str(proof_home),
        "manifest": str(manifest_path),
        "lean_file_count": len(actual_files),
        "checked_lean_files": True,
        "checked_olean_files": bool(args.check_olean),
        "olean_file_count": len(actual_olean) if args.check_olean else None,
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
