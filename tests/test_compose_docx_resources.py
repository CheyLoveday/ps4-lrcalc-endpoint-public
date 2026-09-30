from __future__ import annotations

import base64
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pytest

from scripts.pipeline import compose_docx
from scripts.pipeline.build_docx_reference import build_reference


PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jCu8AAAAASUVORK5CYII="
)


@pytest.fixture
def pandoc_available() -> None:
    if shutil.which("pandoc") is None:
        pytest.skip("actual Pandoc is required for DOCX resource integration checks")


def test_pandoc_embeds_figure_from_relocated_spaced_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pandoc_available: None,
) -> None:
    checkout = tmp_path / "checkout date20260913 with spaces"
    run = checkout / "runs" / "contract-check"
    markdown = run / "document" / "analysis_package.pandoc.md"
    figure = run / "figures" / "figure with spaces.png"
    figure.parent.mkdir(parents=True)
    markdown.parent.mkdir(parents=True)
    figure.write_bytes(PNG_BYTES)
    block = compose_docx._figure_block(
        "example",
        figure_manifests={"example": {"figure_id": "example", "title_text": "Example figure"}},
        figure_metas={"example": {"image_path": str(figure)}},
        legends={"example": {}},
        run_root=run,
        markdown_dir=markdown.parent,
    )
    assert "../figures/figure%20with%20spaces.png" in block
    markdown.write_text("# Resource embedding regression\n\n" + block, encoding="utf-8")
    relocated = tmp_path / "moved release date20260914 with spaces"
    checkout.rename(relocated)
    monkeypatch.chdir(tmp_path)
    moved_markdown = relocated / markdown.relative_to(checkout)
    output = moved_markdown.with_suffix(".docx")
    compose_docx._invoke_pandoc(markdown_path=moved_markdown, docx_path=output, reference_docx=None)
    with ZipFile(output) as archive:
        media = [name for name in archive.namelist() if name.startswith("word/media/")]
        assert len(media) == 1
        assert archive.read(media[0]) == PNG_BYTES
        document = ET.fromstring(archive.read("word/document.xml"))
        embed = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
        assert any(embed in node.attrib for node in document.iter())


@pytest.mark.parametrize("existing_output", [False, True])
def test_missing_image_fails_without_delivering_incomplete_docx(
    tmp_path: Path, pandoc_available: None, existing_output: bool,
) -> None:
    markdown = tmp_path / "source.md"
    markdown.write_text("# Missing image\n\n![Figure](missing.png)\n", encoding="utf-8")
    output = tmp_path / "output.docx"
    if existing_output:
        output.write_bytes(b"previous reviewed output")
    with pytest.raises(SystemExit, match="pandoc failed or reported a warning"):
        compose_docx._invoke_pandoc(markdown_path=markdown, docx_path=output, reference_docx=None)
    if existing_output:
        assert output.read_bytes() == b"previous reviewed output"
    else:
        assert not output.exists()
    assert not list(tmp_path.glob("pandoc-docx-*"))


def test_zero_return_code_warning_still_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    markdown = tmp_path / "source.md"
    markdown.write_text("# Example\n", encoding="utf-8")
    output = tmp_path / "output.docx"
    monkeypatch.setattr(compose_docx.shutil, "which", lambda _: "pandoc")
    monkeypatch.setattr(
        compose_docx.subprocess, "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args[0], 0, "", "[WARNING] Could not fetch resource missing.png",
        ),
    )
    with pytest.raises(SystemExit, match="pandoc failed or reported a warning"):
        compose_docx._invoke_pandoc(markdown_path=markdown, docx_path=output, reference_docx=None)
    assert not output.exists()


def test_complete_reference_and_pipe_table_structure(
    repo_root: Path, tmp_path: Path, pandoc_available: None,
) -> None:
    reference = repo_root / "assets/pandoc/reference.docx"
    namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    w = "{" + namespace["w"] + "}"
    with ZipFile(reference) as archive:
        styles = ET.fromstring(archive.read("word/styles.xml"))
        ids = {style.get(w + "styleId") for style in styles.findall("w:style", namespace)}
        assert {"Normal", "Compact", "Heading1", "Table", "Caption"} <= ids
        document = ET.fromstring(archive.read("word/document.xml"))
        section = document.find(".//w:sectPr", namespace)
        assert section is not None
        assert section.find("w:pgSz", namespace).get(w + "w") == "12240"
        assert section.find("w:pgMar", namespace).get(w + "left") == "1440"

    markdown = tmp_path / "table.md"
    markdown.write_text(
        "# Analytical table\n\nProse before the table stays outside its cells.\n\n"
        "| Grid | n | Value |\n| --- | --- | --- |\n"
        "| A | 13 | 0.381 |\n| B | 9 | 0.260 |\n\n"
        "Prose after the table also stays outside.\n", encoding="utf-8",
    )
    output = tmp_path / "table.docx"
    compose_docx._invoke_pandoc(markdown_path=markdown, docx_path=output, reference_docx=str(reference))
    with ZipFile(output) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        tables = document.findall(".//w:tbl", namespace)
        assert len(tables) == 1
        rows = tables[0].findall("w:tr", namespace)
        assert len(rows) == 3
        assert all(len(row.findall("w:tc", namespace)) == 3 for row in rows)
        assert all(row.find("w:trPr/w:cantSplit", namespace) is not None for row in rows)
        assert all(
            paragraph.find("w:pPr/w:keepNext", namespace) is not None
            for row in rows[:-1] for paragraph in row.findall(".//w:p", namespace)
        )
        assert "Prose" not in "".join(tables[0].itertext())
        all_text = "".join(document.itertext())
        assert "Prose before the table stays outside its cells." in all_text
        assert "Prose after the table also stays outside." in all_text
        assert {element.get(w + "val") for element in document.findall(".//w:pStyle", namespace)} <= ids


def test_reference_generator_has_deterministic_public_metadata(tmp_path: Path, pandoc_available: None) -> None:
    first, second = tmp_path / "first.docx", tmp_path / "second.docx"
    build_reference(first)
    build_reference(second)
    assert first.read_bytes() == second.read_bytes()
    with ZipFile(first) as archive:
        assert {item.date_time for item in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}
        core = ET.fromstring(archive.read("docProps/core.xml"))
        values = {node.tag.rsplit("}", 1)[-1]: node.text for node in core}
        assert values["creator"] == values["lastModifiedBy"] == "Chey Loveday"
        assert values["created"] == values["modified"] == "1980-01-01T00:00:00Z"
        application = archive.read("docProps/app.xml")
        assert b"<Application>pandoc " in application
        assert b"Microsoft Word 12" not in application
        assert b"TotalTime" not in application
