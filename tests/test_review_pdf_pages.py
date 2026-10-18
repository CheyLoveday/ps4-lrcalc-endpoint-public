from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
import struct
import subprocess
import zlib

import pytest

from scripts.pipeline.review_pdf_pages import RESERVE_BYTES, render_page_batch


def _png(width: int = 10, height: int = 10) -> bytes:
    def chunk(label, payload):
        return struct.pack(">I", len(payload)) + label + payload + struct.pack(">I", zlib.crc32(label + payload))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress((b"\0" + b"\xff\xff\xff" * width) * height)) + chunk(b"IEND", b""))


def _fixture(tmp_path, monkeypatch, *, interrupted_page=None, version="25.06.0", free=2 * RESERVE_BYTES):
    pdf = tmp_path / "source.pdf"
    pdf.write_bytes(b"%PDF-1.7\nsynthetic")
    commands = []
    def fake_run(command, **kwargs):
        commands.append(command)
        assert command[0] in {"pdftoppm", "pdfinfo"}
        if "-v" in command:
            return subprocess.CompletedProcess(command, 0, stdout="", stderr=f"{command[0]} version {version}\n")
        if command[0] == "pdfinfo":
            return subprocess.CompletedProcess(command, 0, stdout="Pages: 5\n" + "".join(f"Page {n} size: 612 x 792 pts\n" for n in range(1, 6)), stderr="")
        page = int(command[command.index("-f") + 1])
        if interrupted_page == page:
            raise subprocess.TimeoutExpired(command, 120)
        Path(command[-1]).with_suffix(".png").write_bytes(_png())
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr("scripts.pipeline.review_pdf_pages.shutil.disk_usage", lambda path: SimpleNamespace(free=free))
    return pdf, commands


def _render(pdf, tmp_path, first=1, last=4):
    return render_page_batch(pdf=pdf, out_root=tmp_path / "review", first_page=first, last_page=last,
                             expected_poppler_version="25.06.0")


def test_batch_persists_exact_pages_and_resumes_without_reconversion(tmp_path, monkeypatch):
    pdf, commands = _fixture(tmp_path, monkeypatch)
    result = _render(pdf, tmp_path)
    assert result["batch"]["rendered_pages"] == [1, 2, 3, 4]
    assert result["allocation"]["reserve_bytes"] == RESERVE_BYTES
    assert result["allocation"]["required_peak_bytes"] < RESERVE_BYTES
    assert len(result["page_inventory_sha256"]) == 64
    assert [item["page"] for item in result["inventory"]["pages"]] == [1, 2, 3, 4]
    commands.clear()
    resumed = _render(pdf, tmp_path, 3, 5)
    assert resumed["batch"] == {"first_page": 3, "last_page": 5, "rendered_pages": [5], "reused_pages": [3, 4]}
    assert sum(command[0] == "pdftoppm" and "-png" in command for command in commands) == 1
    assert all(command[0] in {"pdftoppm", "pdfinfo"} for command in commands)


def test_interrupted_batch_preserves_completed_pages_and_resumes_only_missing(tmp_path, monkeypatch):
    pdf, _ = _fixture(tmp_path, monkeypatch, interrupted_page=3)
    with pytest.raises(subprocess.TimeoutExpired):
        _render(pdf, tmp_path)
    inventory = next((tmp_path / "review").glob("**/page_inventory.json"))
    assert [item["page"] for item in json.loads(inventory.read_text())["pages"]] == [1, 2]
    _, commands = _fixture(tmp_path, monkeypatch)
    result = _render(pdf, tmp_path)
    assert result["batch"]["rendered_pages"] == [3, 4]
    assert result["batch"]["reused_pages"] == [1, 2]
    assert sum(command[0] == "pdftoppm" and "-png" in command for command in commands) == 2


def test_modified_pdf_gets_distinct_review_inventory(tmp_path, monkeypatch):
    pdf, _ = _fixture(tmp_path, monkeypatch)
    first = _render(pdf, tmp_path, 1, 1)
    pdf.write_bytes(pdf.read_bytes() + b"\ncorrected")
    second = _render(pdf, tmp_path, 1, 1)
    assert first["inventory"]["pdf_sha256"] != second["inventory"]["pdf_sha256"]
    assert len(list((tmp_path / "review").glob("**/page_inventory.json"))) == 2


def test_page_modified_after_render_cannot_be_reused(tmp_path, monkeypatch):
    pdf, _ = _fixture(tmp_path, monkeypatch)
    _render(pdf, tmp_path, 1, 1)
    page = next((tmp_path / "review").glob("**/page-0001.png"))
    page.write_bytes(_png(20, 20))
    with pytest.raises(ValueError, match="recorded hash"):
        _render(pdf, tmp_path, 1, 1)


@pytest.mark.parametrize("free", [RESERVE_BYTES, RESERVE_BYTES + 1024])
def test_measured_peak_plus_one_gib_reserve_required(tmp_path, monkeypatch, free):
    pdf, commands = _fixture(tmp_path, monkeypatch, free=free)
    with pytest.raises(ValueError, match="measured page-render peak"):
        _render(pdf, tmp_path)
    assert not any("-png" in command for command in commands)


def test_renderer_pin_mismatch_stops_before_rendering(tmp_path, monkeypatch):
    pdf, commands = _fixture(tmp_path, monkeypatch, version="24.0.0")
    with pytest.raises(ValueError, match="expected version"):
        _render(pdf, tmp_path)
    assert not any("-png" in command for command in commands)


@pytest.mark.parametrize("first,last", [(0, 1), (2, 1), (1, 9), (1, 6)])
def test_invalid_or_oversized_batch_rejected(tmp_path, monkeypatch, first, last):
    pdf, _ = _fixture(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        _render(pdf, tmp_path, first, last)
