#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from sys import executable
from uuid import uuid5, NAMESPACE_URL


REPO_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_DIR = REPO_ROOT / "notebooks"
PY_CELL_RE = re.compile(r"^#\s*%%")
PY_MARKDOWN_RE = re.compile(r"^#\s*%%\s*\[\s*markdown\s*\]")


def notebook_paths() -> list[Path]:
    excluded = {
        "__init__.py",
        "__pycache__",
        "_helpers.py",
        "_constants.py",
        "_run_context.py",
        "_runner.py",
    }
    candidates = []
    for path in sorted(NOTEBOOK_DIR.glob("*.py")):
        if path.name.startswith("_"):
            continue
        if path.name in excluded:
            continue
        candidates.append(path)
    return candidates


def run_notebook(path: Path, run_id: str | None) -> subprocess.CompletedProcess[str]:
    return run_notebook_with_papermill(path, run_id=run_id)


def _notebook_output_dir(run_id: str | None) -> Path:
    if run_id is None:
        return Path(tempfile.gettempdir()) / "ps4lr_notebook_outputs"
    return REPO_ROOT / "runs" / run_id / "reporter" / "notebook_outputs"


def _write_temp_notebook(path: Path, work_dir: Path) -> Path:
    """Create a notebook JSON file from a ``# %%`` style script."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    cells: list[dict[str, object]] = []
    current_lines: list[str] = []
    current_type = "code"

    def flush_cell() -> None:
        if not current_lines:
            return
        source = "".join(current_lines)
        cell_id = uuid5(NAMESPACE_URL, f"{path.name}:{len(cells)}:{source}").hex[:12]
        cell: dict[str, object] = {
            "cell_type": current_type,
            "id": cell_id,
            "metadata": {},
            "source": source,
        }
        if current_type == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
        cells.append(cell)
        current_lines.clear()

    for line in lines:
        if PY_CELL_RE.match(line):
            flush_cell()
            current_type = "markdown" if PY_MARKDOWN_RE.match(line) else "code"
            continue
        if current_type == "markdown" and line.strip() and not line.lstrip().startswith("#"):
            flush_cell()
            current_type = "code"
        current_lines.append(line)

    if current_lines:
        flush_cell()

    if not cells:
        raise SystemExit(f"notebook has no cells: {path}")

    notebook_path = work_dir / f"{path.stem}.ipynb"
    notebook_payload = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "python3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": ""},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    notebook_path.write_text(
        json.dumps(notebook_payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return notebook_path


def run_notebook_with_papermill(path: Path, run_id: str | None) -> subprocess.CompletedProcess[str]:
    """Execute notebook via papermill and return the completion object."""
    out_dir = _notebook_output_dir(run_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{path.stem}.out.ipynb"
    try:
        with tempfile.TemporaryDirectory(dir=out_dir, prefix=f".{path.stem}.") as tmp_root:
            notebook_path = _write_temp_notebook(path, Path(tmp_root))
            env = os.environ.copy()
            previous = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = str(REPO_ROOT) + (os.pathsep + previous if previous else "")
            if run_id is not None:
                env["PS4LR_RUN_ID"] = run_id

            args = [
                executable,
                "-m",
                "papermill",
                str(notebook_path),
                str(out_path),
            ]
            result = subprocess.run(
                args,
                cwd=REPO_ROOT,
                check=False,
                text=True,
                env=env,
                capture_output=True,
            )
    except Exception as exc:
        return subprocess.CompletedProcess(
            args=["python", "-c", ""],
            returncode=1,
            stdout="",
            stderr=f"failed to build temporary notebook: {exc}",
        )
    if result.returncode == 0:
        print(f"[run-notebooks] wrote {out_path}")
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default=None, help="run id to load notebooks against")
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="Deprecated: fail-fast is now the default",
    )
    parser.add_argument(
        "--keep-going",
        action="store_true",
        help="Continue executing later notebooks after a failure",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    paths = notebook_paths()
    if not paths:
        print("no notebook files found")
        return

    failed: list[str] = []
    for path in paths:
        print(f"[run-notebooks] executing {path.name}")
        result = run_notebook(path, run_id=args.run_id)
        if result.returncode != 0:
            failed.append(f"{path.name} (code={result.returncode})")
            if result.stdout:
                print(result.stdout)
            if result.stderr:
                print(result.stderr)
            if not args.keep_going:
                raise SystemExit(f"notebook failed: {path.name}")

    if failed:
        raise SystemExit("notebook failures: " + ", ".join(failed))
    print(f"[run-notebooks] completed {len(paths)} notebooks")


if __name__ == "__main__":
    main()
