#!/usr/bin/env python3
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

try:  # pragma: no cover - runtime fallback for environments without notebook deps
    from IPython.display import Markdown, display
except ModuleNotFoundError:  # pragma: no cover
    def display(_obj: object) -> None:
        return None

    class Markdown(str):
        pass

from ._helpers import (
    TrackedQuantities,
    collect_quantity_tokens,
    emit_refs,
    load_tracked_quantities,
    render_section,
    scan_stray_digits,
    inline_figure,
)
from ._run_context import resolve_run_root


def _lookup(quantities: TrackedQuantities, path: str):
    node = quantities
    for part in path.split("."):
        node = node[part]
    return node


def _build_markdown(section_payload: dict[str, object], *, run_root: Path) -> str:
    blocks: Iterable[dict[str, object]] = section_payload.get("blocks", [])  # type: ignore[assignment]
    figure_stems: list[str] = section_payload.get("figures", [])  # type: ignore[assignment]

    pieces: list[str] = [f"# {section_payload.get('heading', 'Section')}"]
    for block in list(blocks):
        if not isinstance(block, dict):
            continue
        if block.get("present") is False:
            continue
        label = block.get("label")
        markdown = block.get("markdown")
        if markdown is None:
            markdown = block.get("html", "")
        if label:
            pieces.append(f"## {label}")
        if markdown:
            pieces.append(str(markdown).strip())

    for stem in figure_stems:
        pieces.append(inline_figure(run_root=run_root, stem=str(stem)))

    return "\n\n".join(pieces).strip() + "\n"


def _collect_tracking_tokens(
    quantities: TrackedQuantities,
    section_payload: dict[str, object],
) -> set[str]:
    raw_refs = section_payload.get("quantity_refs", [])
    tokens: set[str] = set()
    if not isinstance(raw_refs, list):
        return tokens
    for path in raw_refs:
        if not isinstance(path, str):
            continue
        try:
            value = _lookup(quantities, path)
        except (KeyError, TypeError):
            continue
        collect_quantity_tokens(value, tokens)
    return tokens


def run_section_notebook(
    section_id: str,
    notebook_name: str,
    *,
    run_root: Path | None = None,
) -> Path:
    run_root_path = run_root if run_root else resolve_run_root()
    quantities = load_tracked_quantities(run_root=run_root_path)

    section_payload = render_section(run_root=run_root_path, section_id=section_id)
    rendered_prose = _build_markdown(section_payload, run_root=run_root_path)

    display(Markdown(rendered_prose))
    print("Rendered prose preview:")
    print(rendered_prose[:1200])

    tracked_tokens = _collect_tracking_tokens(quantities, section_payload)
    stray_report = scan_stray_digits(rendered_prose, tracked=tracked_tokens, markdown=True)
    print("stray report:")
    print(json_for_display(stray_report))

    refs_path = emit_refs(
        run_root=run_root_path,
        notebook_name=notebook_name,
        section_id=section_id,
        tracked_quantities=quantities,
        stray_report=stray_report,
        result_ids=section_payload.get("result_ids", []),  # type: ignore[arg-type]
        metadata={
            "blocks": len(section_payload.get("blocks", [])),  # type: ignore[arg-type]
            "figures": len(section_payload.get("figures", [])),  # type: ignore[arg-type]
            "heading": section_payload.get("heading", ""),
        },
    )
    print(f"notebook_refs output: {refs_path}")
    return refs_path


def json_for_display(payload: object) -> str:
    import json

    return json.dumps(payload, indent=2, sort_keys=True)
