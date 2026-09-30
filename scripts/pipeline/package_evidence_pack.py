#!/usr/bin/env python3
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


EXCLUDED_DIR_NAMES = {".git", ".lake", "build", "__pycache__"}


def should_include(path: Path, root: Path) -> bool:
    if path.is_dir():
        return False
    relative = path.relative_to(root)
    return not any(part in EXCLUDED_DIR_NAMES for part in relative.parts)


def iter_files(root: Path):
    if root.is_file():
        yield root
    else:
        for path in sorted(root.rglob("*")):
            if should_include(path, root):
                yield path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--contents", required=True)
    parser.add_argument("--done", required=True)
    parser.add_argument("--include", action="append", default=[])
    args = parser.parse_args()

    archive = Path(args.archive)
    contents = Path(args.contents)
    done = Path(args.done)
    repo_root = Path.cwd()

    archive.parent.mkdir(parents=True, exist_ok=True)
    contents.parent.mkdir(parents=True, exist_ok=True)
    done.parent.mkdir(parents=True, exist_ok=True)

    included = [repo_root / item for item in args.include]
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as zf:
        for root in included:
            for path in iter_files(root):
                zf.write(path, arcname=path.relative_to(repo_root).as_posix())

    lines = [
        "# Publication Evidence Pack Contents",
        "",
        f"- archive: `{archive}`",
        f"- generated_at_utc: `{datetime.now(timezone.utc).isoformat()}`",
        "",
        "Included roots:",
    ]
    lines.extend(f"- `{item}`" for item in args.include)
    lines.extend(
        [
            "",
            "Excluded transient directories:",
            *[f"- `{name}`" for name in sorted(EXCLUDED_DIR_NAMES)],
        ]
    )
    contents.write_text("\n".join(lines) + "\n", encoding="utf-8")
    done.write_text(f"OK {archive.name}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
