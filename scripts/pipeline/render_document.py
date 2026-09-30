#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
from html import escape
from pathlib import Path

from scripts.pipeline_common import BLOCK_DISPLAY, load_json


CSS = r"""
:root {
  --bg: #fafaf8; --fg: #1a1a1a; --accent: #2c5282; --accent-light: #ebf4ff;
  --border: #d2d6dc; --code-bg: #f0f0ee; --warn: #c53030; --ok: #276749;
  --section-bg: #fff; --method-bg: #f7fafc; --result-bg: #fffff0; --disc-bg: #faf5ff;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: 'Charter','Georgia',serif; background: var(--bg); color: var(--fg);
       line-height: 1.65; max-width: 960px; margin: 0 auto; padding: 2rem 1.5rem; }
h1 { font-size: 1.6rem; margin-bottom: 0.3rem; color: var(--accent); }
h2 { font-size: 1.35rem; margin-top: 2.5rem; margin-bottom: 0.5rem; color: var(--accent);
     border-bottom: 2px solid var(--accent); padding-bottom: 0.3rem; }
h3 { font-size: 1.1rem; margin-top: 1.2rem; margin-bottom: 0.3rem; }
h4 { font-size: 0.95rem; margin-top: 0.8rem; margin-bottom: 0.3rem; color: var(--accent); }
p { margin-bottom: 0.8rem; }
code { font-family: 'Fira Code','Consolas',monospace; font-size: 0.88rem;
       background: var(--code-bg); padding: 0.1rem 0.35rem; border-radius: 3px; }
pre { background: var(--code-bg); padding: 0.8rem 1rem; border-radius: 4px;
      overflow-x: auto; font-size: 0.88rem; line-height: 1.5; margin: 0.5rem 0 0.8rem 0;
      font-family: 'Fira Code','Consolas',monospace; }
table { border-collapse: collapse; width: 100%; margin: 0.8rem 0; font-size: 0.85rem; }
th { background: var(--accent-light); text-align: left; padding: 0.4rem 0.6rem;
     border: 1px solid var(--border); font-weight: 700; }
td { padding: 0.4rem 0.6rem; border: 1px solid var(--border); }
tr:nth-child(even) { background: #f9f9f7; }
ul, ol { margin-left: 1.2rem; margin-bottom: 0.8rem; }
li { margin-bottom: 0.35rem; }
.subtitle { font-size: 0.95rem; color: #555; margin-bottom: 2rem; }
.authors { font-size: 0.95rem; color: #444; margin-bottom: 0.3rem; }
.section-block { background: var(--section-bg); border: 1px solid var(--border);
                 border-radius: 6px; padding: 1.5rem; margin: 1.5rem 0; }
.problem-label,.method-label,.result-label,.discussion-label {
  display: inline-block; font-size: 0.72rem; font-weight: 700; text-transform: uppercase;
  letter-spacing: 0.08em; padding: 0.12rem 0.45rem; border-radius: 3px; margin-bottom: 0.4rem; }
.problem-label { background: #fed7d7; color: var(--warn); }
.method-label { background: #bee3f8; color: #2a4365; }
.result-label { background: #fefcbf; color: #744210; }
.discussion-label { background: #e9d8fd; color: #553c9a; }
.method-block { background: var(--method-bg); padding: 1rem; border-radius: 4px; margin: 0.4rem 0 0.8rem; }
.result-block { background: var(--result-bg); padding: 1rem; border-radius: 4px; margin: 0.4rem 0 0.8rem; }
.discussion-block { background: var(--disc-bg); padding: 1rem; border-radius: 4px; margin: 0.4rem 0 0.8rem; }
.figure-block { margin: 1rem 0; padding: 1rem; background: #fff; border: 1px solid var(--border);
                border-radius: 6px; text-align: center; }
.figure-block img { max-width: 100%; height: auto; border: 1px solid var(--border);
                    border-radius: 4px; margin: 0.5rem auto; display: block; }
.fig-legend { text-align: left; margin-top: 0.6rem; padding-top: 0.4rem;
              border-top: 1px solid var(--border); }
.fig-description { font-size: 0.85rem; color: #333; margin-bottom: 0.5rem; line-height: 1.55; }
.fig-stats { font-size: 0.82rem; color: #555; margin-bottom: 0.4rem; line-height: 1.5; }
.fig-worked-example { font-size: 0.83rem; color: #444; margin-bottom: 0.4rem; line-height: 1.5;
                      background: #fefce8; padding: 0.4rem 0.6rem; border-radius: 3px;
                      border-left: 3px solid #ca8a04; }
.fig-abbreviations { font-size: 0.80rem; color: #666; margin-bottom: 0.3rem; line-height: 1.5; }
.fig-field-label { font-weight: 700; font-size: 0.78rem; text-transform: uppercase;
                   letter-spacing: 0.04em; }
.toc { background: var(--section-bg); border: 1px solid var(--border);
       border-radius: 6px; padding: 1.2rem; margin: 1.5rem 0; }
.toc h3 { margin-top: 0; }
.toc ol { margin-left: 1.5rem; }
.toc li { margin-bottom: 0.2rem; font-size: 0.95rem; }
.toc a { color: var(--accent); text-decoration: none; }
.group-header { color: #4a5568; font-size: 1.1rem; margin-top: 3rem;
                border-top: 2px solid #718096; padding-top: 0.5rem; }
.thesis-lock { background: #fef3c7; border-left: 4px solid #d97706; padding: 0.6rem 1rem;
              margin: 1rem 0; font-size: 0.95rem; }
.provenance { font-size: 0.82rem; color: #888; margin-top: 1rem; }
.visual-abstract { background: #fff; border: 2px solid var(--accent); border-radius: 8px;
                   padding: 1.5rem; margin: 2rem 0; }
.visual-abstract h3 { color: var(--accent); margin-bottom: 1rem; font-size: 1.1rem;
                      border-bottom: 1px solid var(--border); padding-bottom: 0.4rem; }
.va-flow { display: flex; flex-direction: column; gap: 0.6rem; align-items: center; }
.va-row { display: flex; gap: 0.8rem; justify-content: center; flex-wrap: wrap; width: 100%; }
.va-node { border-radius: 6px; padding: 0.5rem 0.8rem; font-size: 0.82rem;
           text-align: center; max-width: 280px; flex: 1; min-width: 200px; line-height: 1.4; }
.va-node-label { font-weight: 700; display: block; margin-bottom: 0.2rem; }
.va-node-detail { font-size: 0.78rem; color: #555; display: block; }
.va-node-claim { background: #fee2e2; border: 2px solid #dc2626; }
.va-node-mechanism { background: #dbeafe; border: 2px solid #2563eb; }
.va-node-diagnostic { background: #fef3c7; border: 2px solid #d97706; }
.va-node-consequence { background: #fce7f3; border: 2px solid #db2777; }
.va-node-fix { background: #d1fae5; border: 2px solid #059669; }
.va-node-validation { background: #e0e7ff; border: 2px solid #4f46e5; }
.va-arrow { font-size: 1.2rem; color: #9ca3af; line-height: 1; }
"""

NODE_TYPE_CSS = {
    "claim": "va-node-claim",
    "mechanism": "va-node-mechanism",
    "diagnostic": "va-node-diagnostic",
    "consequence": "va-node-consequence",
    "fix": "va-node-fix",
    "validation": "va-node-validation",
}


def render_visual_abstract(va: dict[str, object]) -> str:
    if not va.get("enabled", False):
        return ""
    parts = [
        '<div class="visual-abstract">',
        f"<h3>{escape(str(va.get('title', 'Argument structure')))}</h3>",
        '<div class="va-flow">',
    ]
    grouped = []
    for node_type in ("claim", "mechanism", "diagnostic", "consequence", "fix", "validation"):
        nodes = [node for node in va.get("nodes", []) if node["type"] == node_type]
        if nodes:
            grouped.append(nodes)
    for idx, layer in enumerate(grouped):
        if idx > 0:
            parts.append('<div class="va-arrow">▼</div>')
        parts.append('<div class="va-row">')
        for node in layer:
            parts.append(
                f'<div class="va-node {NODE_TYPE_CSS.get(node["type"], "")}" data-node-id="{escape(str(node["id"]))}">'
                f'<span class="va-node-label">{escape(str(node["label"]))}</span>'
                f'<span class="va-node-detail">{escape(str(node["detail"]))}</span>'
                '</div>'
            )
        parts.append("</div>")
    parts.append("</div></div>")
    return "\n".join(parts)


def render_crosswalk(crosswalk: list[dict[str, object]]) -> str:
    rows = [
        "<table>",
        "<tr><th>Claim</th><th>Lean theorem(s)</th><th>File</th><th>Status</th></tr>",
    ]
    for entry in crosswalk:
        claim = escape(str(entry.get("claim") or entry.get("title", "")))
        theorems = escape(", ".join(entry.get("theorem_names", [])))
        file_path = escape(str(entry.get("file_path", "")))
        status = str(entry.get("verification", entry.get("status", "")))
        rows.append(
            f"<tr><td>{claim}</td><td><code>{theorems}</code></td><td><code>{file_path}</code></td><td>{escape(status)}</td></tr>"
        )
    rows.append("</table>")
    return "\n".join(rows)


def render_figure_block(
    manifest: dict[str, object],
    legend: dict[str, object],
    image_path: str,
    image_sha256: str,
) -> str:
    parts = [
        (
            f'<div class="figure-block" data-figure-id="{escape(str(manifest["figure_id"]))}" '
            f'data-display-number="{escape(str(manifest["display_number"]))}" '
            f'data-stable-id="{escape(str(manifest.get("stable_id", "")))}" '
            f'data-result-ids="{escape(",".join(str(item) for item in manifest.get("result_ids", [])))}" '
            f'data-image-sha256="{escape(image_sha256)}">'
        ),
        f"<h4>{escape(str(manifest['heading']))}</h4>",
        f'<img src="{escape(image_path)}" alt="{escape(str(manifest["heading"]))}">',
        '<div class="fig-legend">',
        f'<p class="fig-description">{escape(str(legend["description"]))}</p>',
        f'<p class="fig-stats"><span class="fig-field-label">Statistics and simulation parameters:</span> {escape(str(legend["stats"]))}</p>',
        f'<p class="fig-worked-example"><span class="fig-field-label">Worked example:</span> {escape(str(legend["worked_example"]))}</p>',
        f'<p class="fig-abbreviations"><span class="fig-field-label">Abbreviations:</span> {escape(str(legend["abbreviations"]))}</p>',
        '</div></div>',
    ]
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--document-manifest", required=True)
    parser.add_argument("--visual-abstract", required=True)
    parser.add_argument("--proof-summary", required=True)
    parser.add_argument("--crosswalk", required=True)
    parser.add_argument("--section-jsons", nargs="+", required=True)
    parser.add_argument("--figure-manifests", nargs="+", required=True)
    parser.add_argument("--figure-metas", nargs="+", required=True)
    parser.add_argument("--legends", nargs="+", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    document_manifest = load_json(args.document_manifest)
    visual_abstract = load_json(args.visual_abstract)
    proof_summary = load_json(args.proof_summary)
    crosswalk = load_json(args.crosswalk)
    sections = {payload["section_id"]: payload for payload in (load_json(path) for path in args.section_jsons)}
    figure_manifests = {payload["stem"]: payload for payload in (load_json(path) for path in args.figure_manifests)}
    figure_metas = {payload["figure_id"]: payload for payload in (load_json(path) for path in args.figure_metas)}
    legends = {payload["figure_id"]: payload for payload in (load_json(path) for path in args.legends)}

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    sections_in_order = list(document_manifest["sections"])
    groups: list[tuple[str, str, list[dict[str, object]]]] = []
    for section in sections_in_order:
        key = str(section.get("review_group", "core_sequence"))
        label = str(section.get("review_group_label", key.replace("_", " ").title()))
        if not groups or groups[-1][0] != key:
            groups.append((key, label, []))
        groups[-1][2].append(section)

    parts = [
        "<!DOCTYPE html>",
        "<html lang='en'>",
        "<head>",
        "<meta charset='UTF-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1.0'>",
        f"<title>{escape(str(document_manifest['title']))}</title>",
        f"<style>{CSS}</style>",
        "</head>",
        "<body>",
        f"<h1>{escape(str(document_manifest['title']))}</h1>",
        f"<p class='authors'>{escape(', '.join(document_manifest.get('authors', [])))}</p>",
        f"<p class='subtitle'>{escape(str(document_manifest.get('subtitle', '')))}</p>",
        "<div class='toc'><h3>Analytical Review Units</h3>",
    ]
    for _key, label, group_sections in groups:
        parts.append(f"<h4>{escape(label)}</h4><ol>")
        for section in group_sections:
            display_id = section.get("display_id", section["id"])
            parts.append(
                f'<li><a href="#{escape(section["id"])}">{escape(str(display_id))}. '
                f'{escape(section["title"])}</a></li>'
            )
        parts.append("</ol>")
    parts.append("</div>")

    visual_html = render_visual_abstract(visual_abstract)
    if visual_html:
        parts.append(visual_html)

    def append_section(section: dict[str, object]) -> None:
        section_payload = sections[section["id"]]
        display_id = section.get("display_id", section["id"])
        stable_id = str(section_payload.get("stable_id", section.get("stable_id", section["id"])))
        parts.append(f'<h2 id="{escape(section["id"])}">{escape(str(display_id))}. {escape(section["title"])}</h2>')
        result_ids = ",".join(str(item) for item in section_payload.get("result_ids", section.get("result_ids", [])))
        parts.append(
            f'<div class="section-block" data-section-id="{escape(section["id"])}" '
            f'data-stable-id="{escape(stable_id)}" '
            f'data-result-ids="{escape(result_ids)}">'
        )
        for block in section_payload["blocks"]:
            if not block["present"]:
                continue
            if block["label"] in BLOCK_DISPLAY:
                display_name, css_label, css_block = BLOCK_DISPLAY[block["label"]]
                parts.append(f'<span class="{css_label}">{display_name}</span>')
                if css_block:
                    parts.append(f'<div class="{css_block}">')
                parts.append(block["html"])
                if css_block:
                    parts.append("</div>")
            else:
                parts.append(block["html"])
        if section["id"] in {"intro", "diagnosis"} and document_manifest.get("thesis"):
            parts.append(f'<p class="thesis-lock"><strong>{escape(str(document_manifest["thesis"]))}</strong></p>')
        for stem in section_payload.get("figures", []):
            manifest = figure_manifests[stem]
            meta = figure_metas[manifest["figure_id"]]
            image_rel = os.path.relpath(Path(meta["image_path"]).resolve(), out_path.parent.resolve())
            parts.append(
                render_figure_block(
                    manifest,
                    legends[manifest["figure_id"]],
                    image_rel,
                    str(meta["image_sha256"]),
                )
            )
        if section["id"] == "validation_stack":
            parts.append("<h4>Theorem crosswalk</h4>")
            parts.append(render_crosswalk(crosswalk))
        parts.append("</div>")

    for _key, label, group_sections in groups:
        parts.append(f'<h2 class="group-header">{escape(label)}</h2>')
        for section in group_sections:
            append_section(section)

    parts.append("<hr>")
    commit = proof_summary.get("proof_home_commit", proof_summary.get("proof_reference_commit", "unknown"))
    status = proof_summary.get("proof_home_status", proof_summary.get("proof_reference_status", "unknown"))
    parts.append(
        f'<p class="provenance">Proof home commit: {escape(str(commit))} '
        f'({escape(str(status))}).</p>'
    )
    parts.append("</body></html>")
    out_path.write_text("\n".join(parts), encoding="utf-8")


if __name__ == "__main__":
    main()
