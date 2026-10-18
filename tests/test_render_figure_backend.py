from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


@pytest.mark.parametrize("requested_backend", ["svg", "pdf"])
def test_batch_renderer_pins_agg_in_a_relocated_checkout(
    repo_root: Path, tmp_path: Path, requested_backend: str,
) -> None:
    checkout = tmp_path / "release checkout date20260913"
    for relative in (
        "scripts/__init__.py",
        "scripts/pipeline/__init__.py",
        "scripts/pipeline/render_figure.py",
        "scripts/pipeline_common.py",
    ):
        destination = checkout / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo_root / relative, destination)
    result = subprocess.run(
        [
            sys.executable, "-B", "-c",
            "import json, matplotlib; "
            "initial = matplotlib.get_backend(); "
            "from scripts.pipeline import render_figure; "
            "fig, ax = render_figure.plt.subplots(); "
            "print(json.dumps({'initial': initial, "
            "'selected': matplotlib.get_backend(), "
            "'canvas': type(fig.canvas).__name__})); "
            "render_figure.plt.close(fig)",
        ],
        cwd=checkout,
        env={
            **os.environ,
            "MPLBACKEND": requested_backend,
            "MPLCONFIGDIR": str(tmp_path / "matplotlib-cache"),
            "PYTHONPATH": str(checkout),
        },
        text=True,
        capture_output=True,
        check=True,
        timeout=60,
    )
    payload = json.loads(result.stdout)
    assert payload["initial"].lower() == requested_backend
    assert payload["selected"].lower() == "agg"
    assert payload["canvas"] == "FigureCanvasAgg"
