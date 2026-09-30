"""Build the analytical DOCX reference from Pandoc's complete style package."""
from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZipFile


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
ET.register_namespace("w", W)


def child(parent: ET.Element, name: str, **attributes: str) -> ET.Element:
    tag = f"{{{W}}}{name}"
    result = parent.find(tag)
    if result is None:
        result = ET.SubElement(parent, tag)
    for key, value in attributes.items():
        result.set(f"{{{W}}}{key}", value)
    return result


def build_reference(output: Path) -> None:
    version = subprocess.run(
        ["pandoc", "--version"], check=True, capture_output=True, text=True,
    ).stdout.splitlines()[0]
    data = subprocess.run(
        ["pandoc", "--print-default-data-file", "reference.docx"],
        check=True, capture_output=True,
    ).stdout
    with ZipFile(BytesIO(data)) as source:
        payloads = {item.filename: source.read(item.filename) for item in source.infolist()}
        styles = ET.fromstring(payloads["word/styles.xml"])
        by_id = {style.get(f"{{{W}}}styleId"): style for style in styles.findall(f"{{{W}}}style")}
        normal = child(by_id["Normal"], "rPr")
        child(normal, "rFonts", ascii="Calibri", hAnsi="Calibri", eastAsia="Calibri", cs="Calibri")
        child(normal, "sz", val="22")
        for style_id, style in by_id.items():
            if style_id and (style_id.startswith("Heading") or style_id in {"Title", "Subtitle"}):
                color = child(child(style, "rPr"), "color", val="000000")
                for attribute in ("themeColor", "themeTint", "themeShade"):
                    color.attrib.pop(f"{{{W}}}{attribute}", None)
        table = child(by_id["Table"], "tblPr")
        borders = child(table, "tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            child(borders, edge, val="single", sz="4", color="D9D9D9")
        margins = child(table, "tblCellMar")
        for edge in ("top", "left", "bottom", "right"):
            child(margins, edge, w="80", type="dxa")
        payloads["word/styles.xml"] = ET.tostring(styles, encoding="utf-8", xml_declaration=True)

        document = ET.fromstring(payloads["word/document.xml"])
        section = document.find(f".//{{{W}}}sectPr")
        if section is None:
            raise ValueError("Pandoc reference has no section properties")
        child(section, "pgSz", w="12240", h="15840")
        child(section, "pgMar", top="1440", right="1440", bottom="1440", left="1440", header="720", footer="720", gutter="0")
        payloads["word/document.xml"] = ET.tostring(document, encoding="utf-8", xml_declaration=True)

        # Replace the upstream sample-document metadata, including its old
        # author/title placeholders and Word editing statistics.
        payloads["docProps/core.xml"] = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            '<dc:title>Analytical package reference styles</dc:title>'
            '<dc:creator>Chey Loveday</dc:creator><cp:lastModifiedBy>Chey Loveday</cp:lastModifiedBy>'
            '<dcterms:created xsi:type="dcterms:W3CDTF">1980-01-01T00:00:00Z</dcterms:created>'
            '<dcterms:modified xsi:type="dcterms:W3CDTF">1980-01-01T00:00:00Z</dcterms:modified>'
            '</cp:coreProperties>'
        ).encode("utf-8")
        payloads["docProps/app.xml"] = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
            f'<Application>{escape(version)}</Application><Template>Analytical package reference styles</Template>'
            '<DocSecurity>0</DocSecurity></Properties>'
        ).encode("utf-8")

        output.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(output, "w") as target:
            for item in source.infolist():
                # Pandoc stamps printed default archives at invocation time.
                # Fix archive times while preserving all OPC namespace forms.
                item.date_time = (1980, 1, 1, 0, 0, 0)
                target.writestr(item, payloads[item.filename])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-docx", type=Path, required=True)
    build_reference(parser.parse_args().out_docx)


if __name__ == "__main__":
    main()
