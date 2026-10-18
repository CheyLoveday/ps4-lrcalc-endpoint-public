#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from typing import Any

from scripts.pipeline_common import write_json
from scripts.release.export_public_repo import (
    FORBIDDEN_FILES,
    FORBIDDEN_PREFIXES,
    is_public_support,
)

TEXT_SUFFIXES = {
    ".cff",
    ".bib",
    ".csv",
    ".css",
    ".html",
    ".json",
    ".lean",
    ".lua",
    ".md",
    ".py",
    ".sh",
    ".svg",
    ".toml",
    ".txt",
    ".yaml",
    ".yml",
}
LOCAL_PATH_RE = re.compile(
    r"(?:file" r"://)?/" r"(?:Users/[^\s)\"'<>]+|private/(?:tmp|var)/[^\s)\"'<>]+)"
)
LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/v1\n"
MAX_PUBLIC_FILE_BYTES = 95 * 1024 * 1024
PUBLIC_FORBIDDEN_PREFIXES = (
    *FORBIDDEN_PREFIXES,
    "artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv",
)
SECRET_PATTERNS = (
    ("PRIVATE_KEY", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("GITHUB_TOKEN", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("AWS_ACCESS_KEY", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
)


def _iter_scan_files(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if not path.exists():
            files.append(path)
            continue
        if path.is_file():
            files.append(path)
            continue
        for child in sorted(path.rglob("*")):
            if child.is_file() and child.suffix.lower() in TEXT_SUFFIXES:
                files.append(child)
    return files


def _repo_display(path: Path, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root).as_posix()
    except ValueError:
        return path.as_posix()


def _read_text(path: Path) -> str | None:
    try:
        return public_scan_text(path, path.read_bytes())
    except UnicodeDecodeError:
        return None


def public_scan_text(path: Path, content: bytes) -> str:
    """Scan SVG markup and PNG text metadata, never compressed pixel encoding.

    A base64 bitmap can coincidentally contain an access-key-shaped substring.
    Only structurally valid embedded PNGs get this treatment; all visible SVG
    text, links, other attributes and PNG metadata remain in the scan surface.
    """
    text = content.decode("utf-8")
    if path.suffix.lower() != ".svg":
        return text
    from PIL import Image
    root = ET.fromstring(content)
    metadata = []
    for element in root.iter():
        for key, value in list(element.attrib.items()):
            if not key.endswith("href") or not value.startswith("data:image/png;base64,"):
                continue
            encoded = re.sub(r"\s+", "", value.split(",", 1)[1])
            if len(encoded) > 95 * 1024 * 1024:
                raise ValueError("embedded PNG exceeds publication size limit")
            data = base64.b64decode(encoded, validate=True)
            with Image.open(io.BytesIO(data)) as image:
                if image.format != "PNG":
                    raise ValueError("embedded image is not a PNG")
                metadata.extend(str(v) for v in image.info.values() if isinstance(v, str))
                image.verify()
            element.set(key, "embedded_png_sha256:" + hashlib.sha256(data).hexdigest())
    return ET.tostring(root, encoding="unicode") + "\n" + "\n".join(metadata)


def _json_constant_error(value: str) -> None:
    raise ValueError(f"non-standard JSON constant {value}")


def scan_files(paths: list[Path], *, repo_root: Path) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for path in _iter_scan_files(paths):
        display = _repo_display(path, repo_root)
        if not path.exists():
            findings.append(
                {
                    "severity": "hard",
                    "check": "PATH_EXISTS",
                    "path": display,
                    "detail": "scan path does not exist",
                }
            )
            continue

        text = _read_text(path)
        if text is None:
            continue

        for match in LOCAL_PATH_RE.finditer(text):
            findings.append(
                {
                    "severity": "hard",
                    "check": "NO_LOCAL_ABSOLUTE_PATHS",
                    "path": display,
                    "detail": match.group(0),
                }
            )

        for label, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                findings.append(
                    {
                        "severity": "hard",
                        "check": "NO_HIGH_CONFIDENCE_SECRETS",
                        "path": display,
                        "detail": label,
                    }
                )

        if path.suffix.lower() == ".json":
            try:
                json.loads(text, parse_constant=_json_constant_error)
            except ValueError as exc:
                findings.append(
                    {
                        "severity": "hard",
                        "check": "STRICT_JSON",
                        "path": display,
                        "detail": str(exc),
                    }
                )
    return findings


def scan_license_metadata(*, repo_root: Path) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    citation = repo_root / "CITATION.cff"
    license_files = [
        path
        for pattern in ("LICENSE", "LICENSE.*", "COPYING", "COPYING.*")
        for path in repo_root.glob(pattern)
        if path.is_file()
    ]
    if not citation.exists():
        findings.append(
            {
                "severity": "hard",
                "check": "LICENSE_METADATA_PRESENT",
                "path": "CITATION.cff",
                "detail": "missing CITATION.cff",
            }
        )
        return findings

    text = citation.read_text(encoding="utf-8")
    match = re.search(r"(?im)^license:\s*[\"']?([^\"'\n#]+)", text)
    if not match:
        findings.append(
            {
                "severity": "hard",
                "check": "LICENSE_METADATA_PRESENT",
                "path": "CITATION.cff",
                "detail": "missing license field",
            }
        )
    else:
        license_value = match.group(1).strip()
        if license_value.lower() in {"proprietary", "tbd", "todo", "unknown"}:
            findings.append(
                {
                    "severity": "hard",
                    "check": "PUBLIC_LICENSE_DECLARED",
                    "path": "CITATION.cff",
                    "detail": f"non-public or undecided license: {license_value}",
                }
            )

    if not license_files:
        findings.append(
            {
                "severity": "hard",
                "check": "ROOT_LICENSE_FILE_PRESENT",
                "path": ".",
                "detail": "missing root LICENSE or COPYING file",
            }
        )
    return findings


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _tracked_paths(repo_root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=repo_root,
        check=True,
        capture_output=True,
    )
    return sorted(path.decode("utf-8") for path in result.stdout.split(b"\0") if path)


def scan_public_manifest(*, repo_root: Path) -> list[dict[str, Any]]:
    """Verify exact tracked-tree closure when this is the isolated public repo."""
    manifest_path = repo_root / "PUBLIC_RELEASE_MANIFEST.json"
    if not manifest_path.exists():
        return []

    findings: list[dict[str, Any]] = []
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_records = {
        str(record["path"]): record for record in [*payload.get("files", []), *payload.get("generated_files", [])]
    }
    expected = sorted([*expected_records, "PUBLIC_RELEASE_MANIFEST.json"])
    tracked = _tracked_paths(repo_root)
    if tracked != expected:
        findings.append(
            {
                "severity": "hard",
                "check": "PUBLIC_TRACKED_TREE_CLOSURE",
                "path": ".",
                "detail": {
                    "unexpected": sorted(set(tracked) - set(expected)),
                    "missing": sorted(set(expected) - set(tracked)),
                },
            }
        )

    for relative in tracked:
        path = repo_root / relative
        if relative in FORBIDDEN_FILES or (
            relative.startswith(PUBLIC_FORBIDDEN_PREFIXES)
            and not is_public_support(relative)
        ):
            findings.append(
                {
                    "severity": "hard",
                    "check": "NO_FORBIDDEN_PUBLIC_PATHS",
                    "path": relative,
                    "detail": "path is outside the public allowlist contract",
                }
            )
        if path.is_symlink():
            findings.append(
                {
                    "severity": "hard",
                    "check": "NO_PUBLIC_SYMLINKS",
                    "path": relative,
                    "detail": "tracked symlink is not permitted",
                }
            )
            continue
        if not path.exists():
            continue
        size = path.stat().st_size
        if size > MAX_PUBLIC_FILE_BYTES:
            findings.append(
                {
                    "severity": "hard",
                    "check": "PUBLIC_FILE_SIZE",
                    "path": relative,
                    "detail": f"bytes={size}",
                }
            )
        with path.open("rb") as handle:
            if handle.read(len(LFS_POINTER_PREFIX)) == LFS_POINTER_PREFIX:
                findings.append(
                    {
                        "severity": "hard",
                        "check": "NO_GIT_LFS_POINTERS",
                        "path": relative,
                        "detail": "Git LFS pointer detected",
                    }
                )
        record = expected_records.get(relative)
        if record and _sha256(path) != str(record["sha256"]):
            findings.append(
                {
                    "severity": "hard",
                    "check": "PUBLIC_MANIFEST_HASH",
                    "path": relative,
                    "detail": "tracked file differs from the export manifest",
                }
            )

    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if status:
        findings.append(
            {
                "severity": "hard",
                "check": "PUBLIC_WORKTREE_CLEAN",
                "path": ".",
                "detail": status,
            }
        )
    return findings


def build_report(
    *,
    paths: list[Path],
    repo_root: Path,
    require_license_metadata: bool,
) -> dict[str, Any]:
    scan_paths = list(paths)
    if (repo_root / "PUBLIC_RELEASE_MANIFEST.json").exists():
        scan_paths.extend(repo_root / path for path in _tracked_paths(repo_root))
        scan_paths = list(dict.fromkeys(scan_paths))
    findings = scan_files(scan_paths, repo_root=repo_root)
    findings.extend(scan_public_manifest(repo_root=repo_root))
    if require_license_metadata:
        findings.extend(scan_license_metadata(repo_root=repo_root))
    hard_findings = [finding for finding in findings if finding["severity"] == "hard"]
    return {
        "schema_id": "release_hygiene_report_v2",
        "status": "PASS" if not hard_findings else "FAIL",
        "hard_fail_count": len(hard_findings),
        "finding_count": len(findings),
        "findings": findings,
        "scanned_paths": [_repo_display(path, repo_root) for path in scan_paths],
        "require_license_metadata": require_license_metadata,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate public-release hygiene for exportable artifacts.")
    parser.add_argument("--path", action="append", default=[], help="File or directory to scan. Repeatable.")
    parser.add_argument("--repo-root", default=".", help="Repository root for relative display paths.")
    parser.add_argument("--out", default="", help="Optional JSON report path.")
    parser.add_argument("--require-license-metadata", action="store_true")
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    paths = [Path(path) for path in args.path]
    if not paths:
        paths = [
            Path("runs/contract-check/document/analysis_package.pandoc.md"),
            Path("runs/stage8-panel32"),
        ]

    report = build_report(
        paths=paths,
        repo_root=repo_root,
        require_license_metadata=args.require_license_metadata,
    )
    if args.out:
        write_json(args.out, report)
    else:
        print(json.dumps(report, indent=2, sort_keys=True))  # noqa: T201
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
