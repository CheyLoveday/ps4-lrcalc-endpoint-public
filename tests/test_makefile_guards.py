from __future__ import annotations

import subprocess
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def _run_make(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def _combined_output(result: subprocess.CompletedProcess[str]) -> str:
    return f"{result.stdout or ''}\n{result.stderr or ''}"


def test_make_reproduce_full_requires_force() -> None:
    result = _run_make("reproduce-full")
    output = _combined_output(result)

    assert result.returncode != 0
    assert "FORCE=1" in output
    assert "reproduce-full" in output


def test_make_regenerate_sweep_promote_requires_force() -> None:
    result = _run_make("regenerate-sweep", "PROMOTE=1")
    output = _combined_output(result)

    assert result.returncode != 0
    assert "FORCE=1" in output
    assert "regenerate-sweep" in output
    assert "PROMOTE=1" in output
