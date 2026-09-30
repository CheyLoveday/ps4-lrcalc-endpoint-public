"""Guard against hardcoded visual-abstract numerics silently desyncing from
quantities.json.

The visual abstract is authored across two files:

- `manuscript/walkthrough_config.yaml` holds each node's id/type/label (static
  structural fields).
- `config/reporting_contract.yaml` holds each node's `detail_template` and,
  when the label carries a scientific numeric, its `label_template`. Both
  templates resolve placeholders from `quantities.json` at build time.

These tests assert that structural authoring and contract templates stay in
step, so a numeric cannot be reintroduced into the walkthrough config without
being caught.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import sys
import textwrap

import pytest

from scripts.pipeline.evidence_thresholds import (
    PATHOGENIC_LR_CUTPOINTS,
)
from scripts.pipeline.render_visual_abstract import render_visual_abstract

_NUMERIC_TOKEN_RE = re.compile(r"(?<![A-Za-z_])\d[\d.,eE+-]*")
_LABEL_ALLOWLIST = {"Lean 4"}


def _labels_with_numbers(label: str) -> list[str]:
    tokens: list[str] = []
    for match in _NUMERIC_TOKEN_RE.finditer(label):
        token = match.group(0)
        context_start = max(0, match.start() - 5)
        context = label[context_start : match.end() + 5]
        if any(allowed in context for allowed in _LABEL_ALLOWLIST):
            continue
        tokens.append(token)
    return tokens


def test_walkthrough_visual_abstract_has_no_inline_detail(walkthrough_config: dict) -> None:
    nodes = walkthrough_config.get("visual_abstract", {}).get("nodes", [])
    assert nodes, "walkthrough_config.yaml must define visual_abstract.nodes"
    offenders = [node["id"] for node in nodes if "detail" in node]
    assert offenders == [], (
        "Visual-abstract node details must live in config/reporting_contract.yaml as "
        "`detail_template` so numerics resolve from quantities.json. "
        f"Offending nodes: {offenders}"
    )


def test_visual_abstract_includes_load_bearing_ps4_risk_node(
    walkthrough_config: dict, reporting_contract: dict
) -> None:
    nodes = {node["id"]: node for node in walkthrough_config["visual_abstract"]["nodes"]}
    contract_nodes = reporting_contract["visual_abstract"]["nodes"]

    assert nodes["load_bearing"]["label"] == "Load-bearing PS4 risk"
    assert "Risk concentrates where PS4 is load-bearing" in contract_nodes["load_bearing"][
        "detail_template"
    ]
    assert contract_nodes["load_bearing"]["result_ids"] == ["stage6_stage8_clinical_overlay"]


def test_visual_abstract_markdown_locks_lr_axis(repo_root: Path) -> None:
    text = (repo_root / "manuscript" / "visual_abstract.md").read_text(encoding="utf-8")

    required = (
        "Use one continuous LR axis centered at `LR = 1`",
        "Pathogenic-side cutpoints must be `2.08`, `4.3`, `18.7`, and `350`",
        "Comparator-side reciprocal markers may be shown as `1/2.08`, `1/4.3`, `1/18.7`, and `1/350`",
        "Do not use generic evidence bins",
        "Do not label `LR = 1` as benign",
    )

    assert all(snippet in text for snippet in required)


def test_visual_abstract_renderer_locks_lr_axis_manifest(tmp_path: Path) -> None:
    manifest = render_visual_abstract(tmp_path)

    png = tmp_path / "visual_abstract.png"
    pdf = tmp_path / "visual_abstract.pdf"
    assert png.exists()
    assert png.stat().st_size > 100_000
    assert pdf.exists()
    assert pdf.stat().st_size > 10_000
    assert manifest["lr_axis"]["pathogenic_side_cutpoints"] == list(
        PATHOGENIC_LR_CUTPOINTS
    )
    assert manifest["lr_axis"]["comparator_side_reciprocal_markers"] == list(
        1.0 / value for value in PATHOGENIC_LR_CUTPOINTS
    )
    assert manifest["lr_axis"]["center"] == "LR=1 neutral evidence, not benign"
    assert "generic evidence bins" in manifest["lr_axis"]["forbidden_axis_labels"]
    assert "LR=1 benign" in manifest["lr_axis"]["forbidden_axis_labels"]


def test_walkthrough_visual_abstract_labels_are_non_numeric_or_templated(
    walkthrough_config: dict, reporting_contract: dict
) -> None:
    nodes = walkthrough_config.get("visual_abstract", {}).get("nodes", [])
    contract_nodes = reporting_contract.get("visual_abstract", {}).get("nodes", {})
    offenders: list[str] = []
    for node in nodes:
        numeric_tokens = _labels_with_numbers(node["label"])
        if not numeric_tokens:
            continue
        label_template = contract_nodes.get(node["id"], {}).get("label_template", "")
        if not label_template:
            offenders.append(
                f"{node['id']}: label={node['label']!r} carries numeric tokens "
                f"{numeric_tokens} but has no reporting_contract label_template"
            )
    assert offenders == [], (
        "Numeric-bearing visual-abstract labels must be sourced via "
        "reporting_contract.yaml `label_template` so they resolve from "
        "quantities.json. Offenders:\n - " + "\n - ".join(offenders)
    )


def test_visual_abstract_output_matches_quantities(
    baseline_run: Path, quantities: dict, reporting_contract: dict
) -> None:
    """Re-resolve every visual_abstract detail template from the current
    quantities.json, and compare against the emitted visual_abstract.json.
    Desyncs (e.g., a template change not propagated through the emitter) trip
    here before a reviewer sees a wrong number in the document."""
    repo_root = baseline_run.parent.parent
    spec = importlib.util.spec_from_file_location(
        "pipeline_common", repo_root / "scripts" / "pipeline_common.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    quantities_context = module.quantities_context
    resolve_placeholders = module.resolve_placeholders

    emitted_path = baseline_run / "reporter" / "visual_abstract.json"
    emitted = json.loads(emitted_path.read_text())
    emitted_by_id = {node["id"]: node for node in emitted.get("nodes", [])}

    contract_nodes = reporting_contract.get("visual_abstract", {}).get("nodes", {})
    context = quantities_context(quantities)

    for node_id, contract_node in contract_nodes.items():
        detail_template = contract_node.get("detail_template", "")
        label_template = contract_node.get("label_template", "")
        emitted_node = emitted_by_id.get(node_id)
        assert emitted_node is not None, (
            f"reporter/visual_abstract.json is missing node {node_id}"
        )
        expected_detail = resolve_placeholders(detail_template, context)
        assert emitted_node.get("detail") == expected_detail, (
            f"visual_abstract node {node_id} detail drift: "
            f"expected {expected_detail!r}, got {emitted_node.get('detail')!r}"
        )
        if label_template:
            expected_label = resolve_placeholders(label_template, context)
            assert emitted_node.get("label") == expected_label, (
                f"visual_abstract node {node_id} label drift: "
                f"expected {expected_label!r}, got {emitted_node.get('label')!r}"
            )


def test_visual_abstract_html_prose_contains_resolved_tokens(
    baseline_run: Path, quantities: dict
) -> None:
    """The rendered HTML must carry the visual-abstract numeric tokens
    that came from quantities.json. Dropping a template silently would let
    the HTML lose the number without failing signoff; catch it here."""
    html_path = baseline_run / "document" / "walkthrough.html"
    html_text = html_path.read_text()
    atlas_max = quantities.get("stage9_exact_signed_max_tier_change_probability", {}).get(
        "percent_1dp"
    )
    atlas_rows = quantities.get("stage9_exact_signed_atlas_rows", {}).get("display")
    total_cells = quantities.get("total_cells", {}).get("display")
    assert atlas_max is None or atlas_max in html_text, (
        "walkthrough.html does not contain "
        f"stage9_exact_signed_max_tier_change_probability.percent_1dp={atlas_max!r}"
    )
    assert atlas_rows is None or atlas_rows in html_text, (
        f"walkthrough.html does not contain stage9_exact_signed_atlas_rows.display={atlas_rows!r}"
    )
    assert total_cells is None or total_cells in html_text, (
        f"walkthrough.html does not contain total_cells.display={total_cells!r}"
    )
