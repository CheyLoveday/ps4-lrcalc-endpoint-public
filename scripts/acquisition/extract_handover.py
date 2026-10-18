#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import zipfile


def safe_members(zf: zipfile.ZipFile, extract_dir: Path) -> list[zipfile.ZipInfo]:
    safe: list[zipfile.ZipInfo] = []
    root = extract_dir.resolve()
    for member in zf.infolist():
        target = (extract_dir / member.filename).resolve()
        if root not in target.parents and target != root:
            raise SystemExit(f"unsafe zip member path outside extract dir: {member.filename}")
        safe.append(member)
    return safe


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", required=True)
    parser.add_argument("--extract-dir", required=True)
    parser.add_argument("--listing-out", required=True)
    parser.add_argument("--manifest-out", required=True)
    args = parser.parse_args()

    zip_path = Path(args.zip)
    extract_dir = Path(args.extract_dir)
    listing_out = Path(args.listing_out)
    manifest_out = Path(args.manifest_out)

    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    extract_dir.mkdir(parents=True, exist_ok=True)
    listing_out.parent.mkdir(parents=True, exist_ok=True)
    manifest_out.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as zf:
        members = zf.namelist()
        zf.extractall(extract_dir, members=safe_members(zf, extract_dir))
        manifest_member = next(
            (
                name
                for name in members
                if name.endswith("sweep/output/sweep_manifest.json")
            ),
            None,
        )
        if manifest_member is None:
            raise SystemExit("sweep_manifest.json not found in handover zip")
        manifest_out.write_bytes(zf.read(manifest_member))

    listing_out.write_text("\n".join(members) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
