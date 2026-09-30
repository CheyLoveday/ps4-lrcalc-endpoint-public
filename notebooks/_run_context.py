from __future__ import annotations

import os
from pathlib import Path


REPO_MARKERS = {
    "Snakefile",
    "pyproject.toml",
}
RUN_ID_ENVVAR = "PS4LR_RUN_ID"
DEFAULT_RUN_ID = "contract-check"


def discover_repo_root(start: Path | str | None = None) -> Path:
    """Locate repository root by walking up from *start* and finding markers.

    Returns the first directory containing a recognized repository marker.
    Fails loudly if no marker is found.
    """
    base = Path(start or Path.cwd()).resolve()
    for candidate in (base, *base.parents):
        if all((candidate / marker).exists() for marker in REPO_MARKERS):
            return candidate
    raise SystemExit(f"could not locate repository root from {base}")


def resolve_run_id(env_var: str = RUN_ID_ENVVAR) -> str:
    """Resolve the active run id from environment.

    The environment variable may be absent; default to the contract-check baseline.
    """
    return os.environ.get(env_var, DEFAULT_RUN_ID) or DEFAULT_RUN_ID


def resolve_run_root(*, run_id: str | None = None, repo_root: Path | str | None = None) -> Path:
    """Resolve the run root path for a run id and validate required inputs.

    Fails loudly when the run directory does not exist.
    """
    root = Path(repo_root) if repo_root is not None else discover_repo_root()
    resolved_run_id = run_id if run_id else resolve_run_id()
    run_root = root / "runs" / resolved_run_id
    if not run_root.exists():
        raise SystemExit(f"run root does not exist: {run_root}")
    return run_root
