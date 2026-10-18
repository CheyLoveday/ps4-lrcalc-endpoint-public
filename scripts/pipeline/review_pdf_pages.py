#!/usr/bin/env python3
"""Render resumable review pages from an existing PDF with pinned Poppler.

This consumer reads only its PDF. It neither converts DOCX nor invokes any
scientific pipeline. Each page is persisted and hash-recorded as it completes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
from typing import Any

RESERVE_BYTES = 1024 ** 3
SCHEMA_ID = "ps4_pdf_rendered_pages_v1"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run(command: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, capture_output=True, text=True, check=True, timeout=timeout)


def _poppler_version(executable: str, timeout: float) -> str:
    result = _run([executable, "-v"], timeout)
    match = re.search(r"(?:pdftoppm|pdfinfo) version ([^\s]+)", result.stdout + result.stderr)
    if not match:
        raise ValueError("Poppler did not report an exact version")
    return match.group(1)


def _png_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        header = handle.read(24)
        handle.seek(-12, 2)
        ending = handle.read(12)
    if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR" or ending != b"\x00\x00\x00\x00IEND\xaeB`\x82":
        raise ValueError("Poppler output is not a PNG")
    width, height = struct.unpack(">II", header[16:24])
    if not width or not height:
        raise ValueError("Poppler output has invalid dimensions")
    return width, height


def _write_inventory(path: Path, value: dict[str, Any]) -> None:
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def render_page_batch(
    *, pdf: Path, out_root: Path, first_page: int, last_page: int,
    expected_poppler_version: str, dpi: int = 110, reserve_bytes: int = RESERVE_BYTES,
    pdftoppm: str = "pdftoppm", pdfinfo: str = "pdfinfo", timeout: float = 120,
) -> dict[str, Any]:
    """Render at most eight pages, resuming exact-hash verified completed pages.

    Required allocation is measured page dimensions at the selected DPI: an
    uncompressed RGBA bound for every missing output plus one temporary page,
    PDF-copy allowance and one MiB inventory allowance. The separate 1 GiB
    reserve remains free. There is no absolute free-space floor.
    """
    if (not pdf.is_file() or pdf.suffix.lower() != ".pdf"
            or not isinstance(first_page, int) or not isinstance(last_page, int)
            or isinstance(first_page, bool) or isinstance(last_page, bool)
            or first_page < 1 or last_page < first_page or last_page - first_page + 1 > 8
            or not isinstance(dpi, int) or isinstance(dpi, bool) or dpi < 36 or dpi > 300
            or reserve_bytes < RESERVE_BYTES):
        raise ValueError("Expected an existing PDF, one to eight pages, supported DPI and 1 GiB reserve")
    if not expected_poppler_version or not re.fullmatch(r"[A-Za-z0-9.+_-]+", expected_poppler_version):
        raise ValueError("An exact Poppler version pin is required")
    for executable in (pdftoppm, pdfinfo):
        if _poppler_version(executable, timeout) != expected_poppler_version:
            raise ValueError("Installed Poppler differs from the expected version")
    info = _run([pdfinfo, "-f", str(first_page), "-l", str(last_page), "-box", str(pdf)], timeout).stdout
    count_match = re.search(r"^Pages:\s+(\d+)\s*$", info, re.M)
    if not count_match or last_page > int(count_match.group(1)):
        raise ValueError("Review page range exceeds the actual PDF")
    page_count = int(count_match.group(1))
    dimensions = {int(number): (float(width), float(height))
                  for number, width, height in re.findall(
                      r"^Page\s+(\d+) size:\s+([0-9.]+) x ([0-9.]+) pts", info, re.M)}
    if not dimensions:
        uniform = re.search(r"^Page size:\s+([0-9.]+) x ([0-9.]+) pts", info, re.M)
        if uniform:
            dimensions = {number: (float(uniform.group(1)), float(uniform.group(2)))
                          for number in range(first_page, last_page + 1)}
    if any(number not in dimensions for number in range(first_page, last_page + 1)):
        raise ValueError("Poppler did not identify the requested page dimensions")
    if any(not math.isfinite(value) or value <= 0 for size in dimensions.values() for value in size):
        raise ValueError("Invalid PDF page dimensions")
    digest = _sha256(pdf)
    output = out_root / digest / f"poppler-{expected_poppler_version}-dpi-{dpi}"
    output.mkdir(parents=True, exist_ok=True)
    inventory_path = output / "page_inventory.json"
    renderer = {"name": "Poppler", "version": expected_poppler_version, "dpi": dpi, "format": "png"}
    inventory: dict[str, Any] = {"schema_id": SCHEMA_ID, "pdf_sha256": digest,
                               "pdf_bytes": pdf.stat().st_size, "page_count": page_count,
                               "renderer": renderer, "pages": []}
    if inventory_path.is_file():
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
        if (inventory.get("schema_id") != SCHEMA_ID or inventory.get("pdf_sha256") != digest
                or inventory.get("pdf_bytes") != pdf.stat().st_size
                or inventory.get("renderer") != renderer or inventory.get("page_count") != page_count):
            raise ValueError("Saved page inventory is incompatible with this PDF or renderer")
    records = {}
    for item in inventory.get("pages", []):
        number = item.get("page")
        if not isinstance(number, int) or isinstance(number, bool) or not (1 <= number <= page_count) or number in records:
            raise ValueError("Saved page inventory has invalid or repeated page numbers")
        expected_name = f"page-{number:04d}.png"
        page_path = output / expected_name
        if (item.get("filename") != expected_name or not page_path.is_file()
                or _sha256(page_path) != item.get("sha256")
                or page_path.stat().st_size != item.get("bytes")):
            raise ValueError("Saved page image differs from its recorded hash")
        records[number] = item
    missing = [number for number in range(first_page, last_page + 1) if number not in records]
    bounds = {number: math.ceil(dimensions[number][0] * dpi / 72)
              * math.ceil(dimensions[number][1] * dpi / 72) * 4 + 65536 for number in missing}
    required_peak = sum(bounds.values()) + max(bounds.values(), default=0) + pdf.stat().st_size + 1024 ** 2
    free = shutil.disk_usage(output).free
    if free < required_peak + reserve_bytes:
        raise ValueError("Insufficient free space for measured page-render peak plus 1 GiB reserve")
    allocation = {"required_peak_bytes": required_peak, "reserve_bytes": reserve_bytes,
                  "free_bytes_before": free, "missing_pages": missing}
    for number in missing:
        if shutil.disk_usage(output).free < bounds[number] * 2 + reserve_bytes:
            raise ValueError("Remaining free space is below the page-render peak plus reserve")
        with tempfile.TemporaryDirectory(prefix=f".page-{number:04d}-", dir=output) as temporary:
            prefix = Path(temporary) / "page"
            _run([pdftoppm, "-f", str(number), "-l", str(number), "-singlefile", "-r", str(dpi),
                  "-png", str(pdf), str(prefix)], timeout)
            image = prefix.with_suffix(".png")
            width, height = _png_size(image)
            if image.stat().st_size > bounds[number] or width * height * 4 + 65536 > bounds[number]:
                raise ValueError("Actual page render exceeds its measured allocation")
            destination = output / f"page-{number:04d}.png"
            image.replace(destination)
        records[number] = {"page": number, "filename": destination.name,
                           "sha256": _sha256(destination), "bytes": destination.stat().st_size,
                           "width": width, "height": height}
        inventory["pages"] = [records[index] for index in sorted(records)]
        _write_inventory(inventory_path, inventory)
    if not inventory_path.is_file():
        _write_inventory(inventory_path, inventory)
    return {"inventory": inventory, "page_inventory_sha256": _sha256(inventory_path),
            "batch": {"first_page": first_page, "last_page": last_page,
                      "rendered_pages": missing, "reused_pages": [number for number in range(first_page, last_page + 1)
                                                                  if number not in missing]},
            "allocation": allocation}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--out-root", required=True, type=Path)
    parser.add_argument("--first-page", type=int, required=True)
    parser.add_argument("--last-page", type=int, required=True)
    parser.add_argument("--poppler-version", required=True)
    parser.add_argument("--dpi", type=int, default=110)
    args = parser.parse_args()
    print(json.dumps(render_page_batch(pdf=args.pdf, out_root=args.out_root, first_page=args.first_page,
                                     last_page=args.last_page, expected_poppler_version=args.poppler_version,
                                     dpi=args.dpi), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
