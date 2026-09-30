#!/usr/bin/env python3
"""Run a local validation check against the configured Lean proof home."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=repo,
        check=False,
        text=True,
        capture_output=True,
    )


def proof_home_git_status(repo: Path) -> subprocess.CompletedProcess[str]:
    return run(repo, "git", "status", "--short", "--", ".")


def publication_path(path: Path, cwd: Path | None = None) -> str:
    base = (cwd or Path.cwd()).resolve()
    resolved = path.resolve()
    try:
        return resolved.relative_to(base).as_posix()
    except ValueError:
        return str(resolved)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--proof-home",
        "--repo",
        dest="proof_home",
        required=True,
        help="Path to the Lean proof home",
    )
    parser.add_argument("--env-var", default="PS4LR_PROOF_REPO")
    parser.add_argument("--proof-fingerprint", default="")
    parser.add_argument("--skip-build", action="store_true", help="Skip lake build in default mode.")
    parser.add_argument("--json-out")
    parser.add_argument("--md-out")
    parser.add_argument("--ok-out")
    parser.add_argument("--lake-ok-out")
    parsed = parser.parse_args()

    if not parsed.proof_home:
        print(
            f"proof home not configured; set --proof-home, --config proof_repo=..., or {parsed.env_var}",
            file=sys.stderr,
        )
        return 1

    repo = Path(parsed.proof_home).expanduser().resolve()
    if not repo.exists():
        print(f"proof home missing: {repo}", file=sys.stderr)
        return 1
    if not (repo / "lean-toolchain").exists():
        print(f"lean-toolchain not found in proof home: {repo}", file=sys.stderr)
        return 1

    commit = run(repo, "git", "rev-parse", "--short", "HEAD")
    if commit.returncode != 0:
        print(commit.stderr.strip(), file=sys.stderr)
        return commit.returncode

    status = proof_home_git_status(repo)
    if status.returncode != 0:
        print(status.stderr.strip(), file=sys.stderr)
        return status.returncode

    build_status = "SKIPPED" if parsed.skip_build else "OK"
    if not parsed.skip_build:
        build = run(repo, "lake", "build")
        if build.returncode != 0:
            if build.stdout:
                print(build.stdout, file=sys.stderr, end="")
            if build.stderr:
                print(build.stderr, file=sys.stderr, end="")
            return build.returncode

    dirty = "clean" if not status.stdout.strip() else "dirty"
    published_repo = publication_path(repo)
    summary = {
        "proof_home": published_repo,
        "proof_home_commit": commit.stdout.strip(),
        "proof_home_status": dirty,
        "proof_home_build": build_status,
        "proof_home_dirty": dirty == "dirty",
        "proof_home_env_var": parsed.env_var,
        "proof_home_fingerprint": parsed.proof_fingerprint or None,
        "proof_reference_repo": published_repo,
        "proof_reference_commit": commit.stdout.strip(),
        "proof_reference_status": dirty,
        "proof_reference_build": build_status,
        "proof_reference_dirty": dirty == "dirty",
        "proof_reference_env_var": parsed.env_var,
        "proof_reference_fingerprint": parsed.proof_fingerprint or None,
    }

    if parsed.json_out:
        out = Path(parsed.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    if parsed.md_out:
        out = Path(parsed.md_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            "# Proof Reference Summary",
            "",
            f"- proof home: `{summary['proof_home']}`",
            f"- commit: `{summary['proof_home_commit']}`",
            f"- status: `{summary['proof_home_status']}`",
            f"- lake build: `{summary['proof_home_build']}`",
            f"- fingerprint: `{summary['proof_home_fingerprint']}`",
            "",
            "Lean is vendored here as a formal validation layer, not as a source of derivation.",
        ]
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if parsed.ok_out:
        out = Path(parsed.ok_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(f"{build_status}\n", encoding="utf-8")

    if parsed.lake_ok_out:
        out = Path(parsed.lake_ok_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("OK\n", encoding="utf-8")

    print(f"proof_home: {published_repo}")
    print(f"proof_home_commit: {commit.stdout.strip()}")
    print(f"proof_home_status: {dirty}")
    print(f"proof_home_build: {build_status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
