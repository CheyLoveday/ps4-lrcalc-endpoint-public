from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

import pytest

from notebooks import _runner
from notebooks._helpers import inline_figure, scan_stray_digits


def test_notebook_image_and_numeric_scan_survive_checkout_move(tmp_path: Path, monkeypatch) -> None:
    checkout = tmp_path / "release audit 20260913"
    run_root = checkout / "runs" / "contract-check"
    stem = "plot 45678 (boundary)"
    image = run_root / "figures" / f"{stem}.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"image fixture")
    quantities_dir = run_root / "quantities"
    quantities_dir.mkdir()
    (quantities_dir / "quantities.json").write_text(json.dumps({"value": 88}))
    section_dir = run_root / "reporter" / "sections"
    section_dir.mkdir(parents=True)
    (section_dir / "portable.json").write_text(json.dumps({
        "heading": "Portable figure",
        "blocks": [{"markdown": "The tracked estimate is 88."}],
        "figures": [stem],
        "quantity_refs": ["value"],
    }))

    displayed = []
    monkeypatch.setattr(_runner, "display", displayed.append)
    refs_path = _runner.run_section_notebook("portable", "portable.py", run_root=run_root)
    refs = json.loads(refs_path.read_text())
    # The date in the checkout and encoded destination do not become results;
    # the number in the alt text must still be detected as untracked.
    assert refs["stray_digits"]["tokens"]["stray"] == ["45678"]
    assert refs["stray_digits"]["tokens"]["tracked"] == ["88"]
    markdown = displayed[0].data
    assert str(checkout) not in markdown
    destination = re.search(r"!\[.*?\]\(([^)]+)\)", markdown).group(1)
    assert not urlparse(destination).scheme
    assert not Path(destination).is_absolute()
    assert "%20" in destination and "%28" in destination

    # Persist the actual emitted Markdown at the canonical notebook location,
    # then move the entire checkout without modifying notebook content.
    notebook = run_root / "reporter" / "notebook_outputs" / "portable.out.ipynb"
    notebook.parent.mkdir()
    notebook.write_text(json.dumps({"cells": [{"outputs": [{"data": {"text/markdown": markdown}}]}]}))
    moved_checkout = tmp_path / "moved checkout 20270101"
    checkout.rename(moved_checkout)
    moved_notebook = moved_checkout / notebook.relative_to(checkout)
    persisted = json.loads(moved_notebook.read_text())["cells"][0]["outputs"][0]["data"]["text/markdown"]
    assert persisted == markdown
    assert (moved_notebook.parent / unquote(destination)).read_bytes() == b"image fixture"
    assert scan_stray_digits(persisted, tracked={"88", "45678"}, markdown=True)["passed"] is True
    assert scan_stray_digits(
        persisted + "\nUnexplained estimate 1234.", tracked={"88", "45678"}, markdown=True,
    )[
        "tokens"
    ]["stray"] == ["1234"]


def test_missing_figure_still_fails(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="figure image missing"):
        inline_figure(run_root=tmp_path, stem="missing")
