from __future__ import annotations

from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pytest

from scripts.pipeline.export_manuscript_pandoc import (
    COMBINED_LABEL,
    MAIN_WITH_LEGENDS_SOURCE,
    PAGEBREAK_FILTER,
    WORDPROCESSINGML_NS,
    figure_legends_section,
    keep_equation_leadins,
    pandoc_command,
    postprocess_docx,
    resource_path_for,
    set_publication_table_widths,
    rewrite_supplement_for_combined,
    write_main_with_figure_legends,
    verify_reference_docx,
    DEFAULT_REFERENCE_DOCX,
    DEFAULT_REFERENCE_SHA256,
)


def test_explicit_historical_reference_is_hash_bound() -> None:
    verify_reference_docx(DEFAULT_REFERENCE_DOCX, DEFAULT_REFERENCE_SHA256)


def test_reference_change_cannot_reuse_previous_document_binding(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    reference.write_bytes(DEFAULT_REFERENCE_DOCX.read_bytes())
    verify_reference_docx(reference, DEFAULT_REFERENCE_SHA256)
    reference.write_bytes(reference.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="differs"):
        verify_reference_docx(reference, DEFAULT_REFERENCE_SHA256)


def test_reference_is_used_for_docx_only() -> None:
    kwargs = dict(source=Path("main.md"), output=Path("main.docx"), references=Path("refs.bib"),
                  reference_docx=DEFAULT_REFERENCE_DOCX)
    command = pandoc_command(**kwargs, to_format="docx")
    assert command[command.index("--reference-doc") + 1] == str(DEFAULT_REFERENCE_DOCX)
    assert "--reference-doc" not in pandoc_command(**kwargs, to_format="html5")


def test_stage9c_pandoc_command_includes_citations_and_resource_path() -> None:
    source = Path("manuscript/main_manuscript.md")
    output = Path("runs/stage9-manuscript-checks/document/main_manuscript.docx")
    references = Path("manuscript/references.bib")

    command = pandoc_command(
        source=source,
        output=output,
        references=references,
        to_format="docx",
    )

    assert "--citeproc" in command
    assert command[command.index("--bibliography") + 1] == references.as_posix()
    assert command[command.index("--resource-path") + 1] == resource_path_for(source)
    assert command[command.index("--lua-filter") + 1] == PAGEBREAK_FILTER.as_posix()
    assert command[-1] == output.as_posix()


def test_stage9c_html_export_embeds_resources() -> None:
    command = pandoc_command(
        source=Path("manuscript/supplementary/supplementary_material.md"),
        output=Path("runs/stage9-manuscript-checks/document/supplementary_material.html"),
        references=Path("manuscript/references.bib"),
        to_format="html5",
        embed_html=True,
    )

    assert "--embed-resources" in command
    assert "--standalone" in command


def test_stage9c_combined_label_is_stable() -> None:
    assert COMBINED_LABEL == "combined_manuscript_with_supplement"


def test_stage9c_combined_supplement_rewrites_figure_paths() -> None:
    source = "![Supplementary Figure S1.](../figures/supplement/s1.png)\n![External](https://example.org/x.png)\n"

    rewritten = rewrite_supplement_for_combined(source)

    assert "](figures/supplement/s1.png)" in rewritten
    assert "../figures/" not in rewritten
    assert "](https://example.org/x.png)" in rewritten


def test_stage9c_figure_legends_are_appended_to_rendered_main(tmp_path: Path) -> None:
    main = tmp_path / "main.md"
    captions = tmp_path / "captions.md"
    main.write_text("# Manuscript\n\nBody.\n", encoding="utf-8")
    captions.write_text(
        "# Main Figure Captions\n\n## Figure 1. Caption title.\n\nLegend text.\n",
        encoding="utf-8",
    )

    rendered = write_main_with_figure_legends(
        main_path=main,
        figure_captions_path=captions,
        out_root=tmp_path / "out",
    )
    text = rendered.read_text(encoding="utf-8")

    assert rendered.name == MAIN_WITH_LEGENDS_SOURCE
    assert "## Figure Legends" in text
    assert "### Figure 1. Caption title." in text
    assert text.index("Body.") < text.index("## Figure Legends")


def test_stage9c_figure_legend_normalization_removes_source_heading() -> None:
    rendered = figure_legends_section("# Main Figure Captions\n\n## Figure 1. Title.\n\nText.\n")

    assert rendered.startswith("## Figure Legends")
    assert "# Main Figure Captions" not in rendered


@pytest.mark.parametrize("existing_page_properties", [False, True])
@pytest.mark.parametrize("section_break", [False, True])
def test_stage9c_docx_postprocessor_prevents_table_row_splitting(
    tmp_path: Path, existing_page_properties: bool, section_break: bool,
) -> None:
    path = tmp_path / "table.docx"
    page_properties = (
        '<w:sectPr><w:pgSz w:w="16838" w:h="11906" w:orient="landscape" />'
        '<w:pgMar w:top="720" w:right="720" w:bottom="720" w:left="720" '
        'w:header="360" w:footer="360" w:gutter="0" /></w:sectPr>'
        if existing_page_properties else ""
    )
    section_break_xml = (
        '<w:p><w:pPr><w:sectPr><w:footnotePr />'
        '<w:pgNumType w:start="2" /></w:sectPr></w:pPr></w:p>'
        if section_break else ""
    )
    document_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{WORDPROCESSINGML_NS}">
  <w:body>
    <w:p><w:r><w:t>Table 1. Test table.</w:t></w:r></w:p>
    <w:p><w:r><w:t>Panel A. Tier-change attribution counts.</w:t></w:r></w:p>
    <w:tbl>
      <w:tr><w:tc><w:p /></w:tc></w:tr>
      <w:tr><w:trPr><w:tblHeader /></w:trPr><w:tc><w:p /></w:tc></w:tr>
    </w:tbl>
    {section_break_xml}
    {page_properties}
  </w:body>
</w:document>
"""
    with ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", document_xml)
        archive.writestr(
            "docProps/core.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<cp:coreProperties "
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            "<dc:title></dc:title><dc:creator></dc:creator>"
            "</cp:coreProperties>",
        )
        archive.writestr("docProps/custom.xml", "<Properties />")
        archive.writestr(
            "word/comments.xml",
            f'<w:comments xmlns:w="{WORDPROCESSINGML_NS}" />',
        )
        archive.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId5" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties" '
            'Target="docProps/custom.xml" />'
            "</Relationships>",
        )
        archive.writestr(
            "word/_rels/document.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments" '
            'Target="comments.xml" />'
            "</Relationships>",
        )
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Override PartName="/docProps/custom.xml" ContentType="custom" />'
            '<Override PartName="/word/comments.xml" ContentType="comments" />'
            "</Types>",
        )

    report = postprocess_docx(path, title="Test title", author="Chey Loveday")

    assert report["table_rows_marked_cant_split"] == 2
    assert report["removed_empty_comments_part"] is True
    assert report["removed_custom_properties_part"] is True
    assert report["sections_given_default_page_size"] == int(not existing_page_properties) + int(section_break)
    assert report["sections_given_default_page_margins"] == int(not existing_page_properties) + int(section_break)
    with ZipFile(path, "r") as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        core = ET.fromstring(archive.read("docProps/core.xml"))
        assert "word/comments.xml" not in archive.namelist()
        assert "docProps/custom.xml" not in archive.namelist()
        for member, root_name in (
            ("_rels/.rels", b"Relationships"),
            ("word/_rels/document.xml.rels", b"Relationships"),
            ("[Content_Types].xml", b"Types"),
        ):
            # Namespace-prefixed OPC roots are rejected by the bundled Writer
            # importer even though an ordinary XML parser accepts them.
            data = archive.read(member)
            assert b"<" + root_name + b" xmlns=" in data
            assert b"<ns0:" not in data
    namespace = {"w": WORDPROCESSINGML_NS}
    rows = document.findall(".//w:tr", namespace)
    assert len(rows) == 2
    assert all(row.find("w:trPr/w:cantSplit", namespace) is not None for row in rows)
    caption = document.find(".//w:p", namespace)
    assert caption is not None
    assert caption.find("w:pPr/w:keepNext", namespace) is not None
    panel_heading = document.find("w:body/w:p[2]", namespace)
    assert panel_heading.find("w:pPr/w:keepNext", namespace) is not None
    assert core.findtext("{http://purl.org/dc/elements/1.1/}title") == "Test title"
    assert core.findtext("{http://purl.org/dc/elements/1.1/}creator") == "Chey Loveday"
    section = document.find("w:body/w:sectPr", namespace)
    size = section.find("w:pgSz", namespace)
    margins = section.find("w:pgMar", namespace)
    assert size.get(f"{{{WORDPROCESSINGML_NS}}}w") == ("16838" if existing_page_properties else "12240")
    assert size.get(f"{{{WORDPROCESSINGML_NS}}}h") == ("11906" if existing_page_properties else "15840")
    assert margins.get(f"{{{WORDPROCESSINGML_NS}}}left") == ("720" if existing_page_properties else "1440")
    if existing_page_properties:
        assert size.get(f"{{{WORDPROCESSINGML_NS}}}orient") == "landscape"
    if section_break:
        nested_section = document.find("w:body/w:p/w:pPr/w:sectPr", namespace)
        assert [child.tag for child in nested_section] == [
            f"{{{WORDPROCESSINGML_NS}}}{name}" for name in ("footnotePr", "pgSz", "pgMar", "pgNumType")
        ]
        nested_size = nested_section.find("w:pgSz", namespace)
        assert nested_size.get(f"{{{WORDPROCESSINGML_NS}}}w") == "12240"
        assert nested_size.get(f"{{{WORDPROCESSINGML_NS}}}h") == "15840"


@pytest.mark.parametrize(
    "headers,width,expected",
    [
        (["Analysis level", "Target-OR selection rule", "Tier changes", "Dominant cutoff component among tier-changing comparisons"],
         9360, [1684, 2527, 1123, 4026]),
        (["Selected row", "Fixed LR", "Implemented LR", "Threshold proximity", "Tier delta", "Role"],
         9360, [1216, 1591, 1684, 1404, 936, 2529]),
        (["Selected row", "Fixed LR", "Implemented LR", "Threshold proximity", "Tier delta", "Role"],
         10000, [1300, 1700, 1800, 1500, 1000, 2700]),
        (["Analysis level", "Target-OR selection rule", "Tier changes", "Pathogenic-enrichment cutoff", "Lower-OR comparator cutoff"],
         9360, [1684, 2808, 1123, 1872, 1873]),
    ],
)
def test_publication_table_widths_fit_page_without_changing_contents(headers, width, expected) -> None:
    ns = {"w": WORDPROCESSINGML_NS}
    q = lambda name: f"{{{WORDPROCESSINGML_NS}}}{name}"
    table = ET.Element(q("tbl"))
    for texts in (headers, ["unchanged 0.2362630440"] * len(headers)):
        row = ET.SubElement(table, q("tr"))
        for text in texts:
            cell = ET.SubElement(row, q("tc"))
            paragraph = ET.SubElement(cell, q("p"))
            run = ET.SubElement(paragraph, q("r"))
            ET.SubElement(run, q("t")).text = text
    original_text = list(table.itertext())
    assert set_publication_table_widths(table, width) is True
    assert list(table.itertext()) == original_text
    actual = [int(column.get(q("w"))) for column in table.findall("w:tblGrid/w:gridCol", ns)]
    assert actual == expected
    assert sum(actual) == width
    assert table.find("w:tblPr/w:tblLayout", ns).get(q("type")) == "fixed"
    for row in table.findall("w:tr", ns):
        assert [int(cell.find("w:tcPr/w:tcW", ns).get(q("w"))) for cell in row.findall("w:tc", ns)] == expected
    header, last_row = table.findall("w:tr", ns)
    assert all((paragraph.find("w:pPr/w:keepNext", ns) is not None) == (len(expected) == 4) for paragraph in header.findall(".//w:p", ns))
    assert all(paragraph.find("w:pPr/w:keepNext", ns) is None for paragraph in last_row.findall(".//w:p", ns))


def test_unqualified_tables_retain_original_geometry() -> None:
    table = ET.fromstring(f'<w:tbl xmlns:w="{WORDPROCESSINGML_NS}"><w:tr><w:tc><w:p><w:r><w:t>Other result</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')
    original = list(table.itertext())
    before = ET.tostring(table)
    assert set_publication_table_widths(table, 9360) is False
    assert ET.tostring(table) == before
    assert list(table.itertext()) == original


def test_equation_leadin_is_kept_without_chaining_unrelated_prose() -> None:
    body = ET.fromstring(f'''<w:body xmlns:w="{WORDPROCESSINGML_NS}" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
      <w:p><w:r><w:t>Unrelated prose.</w:t></w:r></w:p>
      <w:p><w:r><w:t>The boundary equation is</w:t></w:r></w:p>
      <w:bookmarkStart w:id="1" w:name="equation" />
      <w:p><m:oMathPara><m:oMath><m:r><m:t>x=1</m:t></m:r></m:oMath></m:oMathPara></w:p>
      <w:p><w:r><w:t>Further discussion.</w:t></w:r></w:p>
    </w:body>''')
    ns = {"w": WORDPROCESSINGML_NS}
    original_text = list(body.itertext())
    assert keep_equation_leadins(body) == 1
    paragraphs = body.findall("w:p", ns)
    assert paragraphs[1].find("w:pPr/w:keepNext", ns) is not None
    assert all(paragraph.find("w:pPr/w:keepNext", ns) is None for paragraph in (paragraphs[0], paragraphs[2], paragraphs[3]))
    assert list(body.itertext()) == original_text
