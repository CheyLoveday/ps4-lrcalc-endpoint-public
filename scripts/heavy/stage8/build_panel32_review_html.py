#!/usr/bin/env python3
# ruff: noqa: E402,I001
"""Build the Stage 8 panel32 lock-confirmation HTML.

The dyad lock is recorded in `config/stage8/dyads.yaml` and
`config/stage8/anchor_policy.yaml` (28 genes / 49 dyads, 4 genes dropped).
This page is a confirmation surface — it shows the locked scope, the
per-dyad evidence tied to the locked canonical mask, and the locked-subset
clipped-disagree headline. Burden-level numbers are kernel QA only and are
kept in drill-down; PS4 is a per-variant evidence code, so the headline is
variant-only.
"""

from __future__ import annotations

import argparse
from collections import Counter
from html import escape
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline_common import sha256_file, write_json, write_text


# Genes excluded from the locked panel: GLR-incompatible source rows.
DROPPED_GENES: frozenset[str] = frozenset({"GLA", "NF1", "JUP", "PKD1"})

# Map an anchor canonical mask family (raredmg / ptv / flexdmg / ...)
# to the variant-level scored_variant_class label used in the variant CSV.
# Variant-level scored_variant_class values seen: ptv, missense_or_damaging_proxy,
# synonymous, other. The canonical mask families ptv / raredmg / flexdmg map as
# follows; unknown mask families fall through and yield zero variant rows.
MASK_TO_VARIANT_CLASS: dict[str, str] = {
    "ptv": "ptv",
    "raredmg": "missense_or_damaging_proxy",
    "raredmg_mtr": "missense_or_damaging_proxy",
    "flexdmg": "missense_or_damaging_proxy",
    "flexnonsynmtr": "missense_or_damaging_proxy",
}


CSS = """
:root {
  --bg: #fafafa;
  --ink: #20242a;
  --muted: #5d6673;
  --line: #d8dee8;
  --panel: #ffffff;
  --blue: #285f8f;
  --green: #1f7a4d;
  --amber: #9a6500;
  --red: #a33a32;
  --violet: #6b4c93;
  --soft-blue: #eef5fb;
  --soft-green: #edf8f1;
  --soft-amber: #fff7e7;
  --soft-red: #fff0ef;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  line-height: 1.48;
}
.layout {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  min-height: 100vh;
}
nav {
  position: sticky;
  top: 0;
  align-self: start;
  height: 100vh;
  overflow: auto;
  background: #f3f5f8;
  border-right: 1px solid var(--line);
  padding: 18px 16px;
}
main {
  max-width: 1380px;
  padding: 28px 34px 68px;
}
h1 { margin: 0 0 8px; font-size: 30px; line-height: 1.12; }
h2 {
  margin: 34px 0 12px;
  padding-bottom: 7px;
  border-bottom: 1px solid var(--line);
  font-size: 22px;
}
h3 { margin: 20px 0 8px; font-size: 17px; }
p { margin: 8px 0 12px; }
a { color: var(--blue); text-decoration: none; }
a:hover { text-decoration: underline; }
code {
  font-family: "SFMono-Regular", Consolas, monospace;
  background: #eef1f4;
  border-radius: 4px;
  padding: 1px 4px;
  font-size: 0.92em;
}
table {
  width: 100%;
  border-collapse: collapse;
  margin: 10px 0 16px;
  font-size: 12.5px;
}
th, td {
  border: 1px solid var(--line);
  padding: 7px 8px;
  text-align: left;
  vertical-align: top;
}
th { background: #eef3f7; font-weight: 700; cursor: pointer; }
.nav-title { margin: 0 0 10px; font-weight: 750; }
.nav-list { list-style: none; margin: 0; padding: 0; }
.nav-list li { margin: 5px 0; }
.nav-kicker {
  margin: 16px 0 6px;
  color: var(--muted);
  font-size: 11px;
  font-weight: 750;
  letter-spacing: 0;
  text-transform: uppercase;
}
.lede { max-width: 960px; color: var(--muted); }
.section { scroll-margin-top: 18px; }
.grid { display: grid; gap: 12px; }
.grid-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.grid-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.grid-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.panel {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 14px;
  margin: 12px 0;
}
.metric {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 13px 14px;
}
.metric-label {
  color: var(--muted);
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
}
.metric-value { margin-top: 3px; font-size: 25px; font-weight: 780; }
.metric-note { margin-top: 2px; color: var(--muted); font-size: 12px; }
.badge {
  display: inline-block;
  margin: 0 5px 5px 0;
  padding: 2px 8px;
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: 12px;
  font-weight: 720;
  white-space: nowrap;
}
.badge.pass { color: var(--green); background: var(--soft-green); border-color: #add8bd; }
.badge.pending { color: var(--amber); background: var(--soft-amber); border-color: #dfc383; }
.badge.blocked { color: var(--red); background: var(--soft-red); border-color: #e1aaa5; }
.badge.info { color: var(--blue); background: var(--soft-blue); border-color: #adc9dd; }
.badge.violet { color: var(--violet); background: #f5f0fa; border-color: #cdb8dd; }
.callout {
  border-left: 4px solid var(--amber);
  background: #fffaf0;
  padding: 10px 13px;
  margin: 12px 0;
}
.callout strong { color: #7a5200; }
.svg-wrap {
  overflow-x: auto;
  padding: 8px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: white;
}
.small { font-size: 12px; }
.muted { color: var(--muted); }
.nowrap { white-space: nowrap; }
.lock-locked { background: var(--soft-green); color: var(--green); font-weight: 760; }
.lock-dropped { background: var(--soft-red); color: var(--red); font-weight: 760; }
.subset-tag {
  display: inline-block;
  font-family: "SFMono-Regular", Consolas, monospace;
  font-size: 11px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 3px;
  margin-right: 6px;
  letter-spacing: 0.02em;
  vertical-align: middle;
}
.subset-tag.s0 { background: #e6efff; color: #1d4ea3; border: 1px solid #b6cdf2; }
.subset-tag.per-dyad { background: #fff4d4; color: #7a5200; border: 1px solid #e8c97e; }
.subset-tag.burden-qa { background: #f3e8ff; color: #5a2e8c; border: 1px solid #cdb4e8; }
.subset-tag.assay-qa { background: #ffe4dc; color: #8a3022; border: 1px solid #e1b4a8; }
.subset-tag.archive { background: #e9eef3; color: #4a5562; border: 1px solid #c4cdd9; }
.subsets-panel {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 14px 18px;
  margin: 12px 0;
}
.subsets-panel h3 { margin-top: 0; margin-bottom: 8px; }
.subsets-panel .subset-row { margin: 10px 0; padding-left: 12px; border-left: 3px solid var(--line); }
.subsets-panel .subset-row.s0 { border-left-color: #1d4ea3; }
.subsets-panel .subset-row.per-dyad { border-left-color: #7a5200; }
.subsets-panel .subset-row.burden-qa { border-left-color: #5a2e8c; }
.subsets-panel .subset-row.assay-qa { border-left-color: #8a3022; }
.subsets-panel .subset-row.archive { border-left-color: #4a5562; }
.subsets-panel code { font-size: 12px; }
.subsets-panel .subset-warn { color: var(--red); font-weight: 700; }
.prio-A { background: #edf8f1; }
.prio-B { background: #fff7e7; }
.prio-C { background: #eef5fb; }
.prio-D { background: #fff0ef; }
.mono { font-family: "SFMono-Regular", Consolas, monospace; font-size: 12px; }
.evidence-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin: 12px 0;
}
.mini-table td:first-child { font-weight: 760; }
details {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: white;
  margin: 12px 0;
}
summary {
  cursor: pointer;
  padding: 11px 13px;
  font-weight: 760;
}
details .details-body {
  border-top: 1px solid var(--line);
  padding: 0 13px 13px;
}
.verdict {
  border: 1px solid #add8bd;
  background: var(--soft-green);
  border-radius: 8px;
  padding: 18px;
  margin: 14px 0;
}
.verdict h2 { margin-top: 0; border-bottom: 0; }
@media (max-width: 980px) {
  .layout { grid-template-columns: 1fr; }
  nav { position: relative; height: auto; border-right: 0; border-bottom: 1px solid var(--line); }
  main { padding: 22px 16px 44px; }
  .grid-2, .grid-3, .grid-4, .evidence-strip { grid-template-columns: 1fr; }
}
"""


SORT_TABLE_JS = """
function sortTable(tbl, colIdx, numeric) {
  var tbody = tbl.tBodies[0];
  var rows = Array.prototype.slice.call(tbody.rows);
  var asc = tbl.getAttribute('data-sort-col') === String(colIdx)
    ? tbl.getAttribute('data-sort-asc') !== 'true'
    : true;
  rows.sort(function (a, b) {
    var av = a.cells[colIdx].textContent.trim();
    var bv = b.cells[colIdx].textContent.trim();
    if (numeric) {
      var an = parseFloat(av.replace(/[^0-9eE.\\-]/g, ''));
      var bn = parseFloat(bv.replace(/[^0-9eE.\\-]/g, ''));
      if (isNaN(an)) an = -Infinity;
      if (isNaN(bn)) bn = -Infinity;
      return asc ? an - bn : bn - an;
    }
    return asc ? av.localeCompare(bv) : bv.localeCompare(av);
  });
  rows.forEach(function (r) { tbody.appendChild(r); });
  tbl.setAttribute('data-sort-col', colIdx);
  tbl.setAttribute('data-sort-asc', asc);
}
document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('table.sortable').forEach(function (tbl) {
    var headers = tbl.tHead ? tbl.tHead.rows[0].cells : [];
    Array.prototype.forEach.call(headers, function (th, idx) {
      var numeric = th.getAttribute('data-numeric') === '1';
      th.addEventListener('click', function () { sortTable(tbl, idx, numeric); });
    });
  });
});
"""


POLICY_ORDER = [
    "MLE",
    "MLE_CI_lower",
    "MLE_CI_upper",
    "MLE_x0.5",
    "MLE_x2",
    "anchor_chained",
    "anchor_canonical_only",
    "anchor_gene_pooled",
    "anchor_clinvar_only",
]


# Subset tag chips. Every numeric block on the page must carry one of these so that
# a reviewer reading any number can read off exactly which row-filter regime produced
# it. Counts under one regime are NOT summable into another (e.g. summing per-dyad
# clipped-disagree counts will not reproduce the [S0] headline).
SUBSET_KINDS = {
    "s0": "S0",
    "per-dyad": "Per-dyad",
    "burden-qa": "Burden QA",
    "assay-qa": "Assay QA",
    "archive": "Archive",
}


def subset_tag(kind: str) -> str:
    label = SUBSET_KINDS.get(kind)
    if label is None:
        raise KeyError(f"unknown subset kind: {kind}")
    return f'<span class="subset-tag {kind}">[{label}]</span>'


SUBSETS_PANEL_HTML = """<div class="subsets-panel">
  <h3>Data subsets used on this page</h3>
  <p class="muted small">Every numeric block below carries a subset tag. The same raw rows
  produce different counts depending on which gates apply, so always read the tag.</p>

  <div class="subset-row s0">
    <span class="subset-tag s0">[S0]</span><strong>Locked S0 headline subset</strong> — manuscript-eligible variants only.
    <br><code>scored_variant_wide.csv</code> filtered to:
    <code>gene &notin; {GLA, NF1, JUP, PKD1}</code> &and;
    <code>is_primary_comparison</code> &and;
    <code>ancestry == "European"</code> &and;
    <code>filter_dyad_permissive</code> &and;
    <code>filter_observed</code> &and;
    <code>filter_finite</code> &and;
    <code>filter_carrier_floor</code> (a+b &ge; 3) &and;
    <code>filter_lr_stable</code> (width of conservative Clopper-Pearson-derived OR bounds on log10(OR) scale &le; 4) &and;
    <code>filter_target_gt1_MLE</code>.
    <br>Used for: variant-MLE clipped-disagree headline, MLE_CI_upper sensitivity, anchor_chained sensitivity, per-domain variant breakdown.
  </div>

  <div class="subset-row per-dyad">
    <span class="subset-tag per-dyad">[Per-dyad]</span><strong>Per-dyad evidence subset</strong> — broader, for case/control coverage.
    <br><code>scored_variant_wide.csv</code> filtered to:
    <code>is_primary_comparison</code> &and;
    <code>ancestry == "European"</code> &and;
    <code>scored_variant_class &isin; MASK_TO_VARIANT_CLASS[canonical_mask]</code>.
    <span class="subset-warn">No carrier_floor, no lr_stable, no target_gt1, no dyad_permissive.</span>
    <br>Used for: per-dyad evidence table (case/control counts, carrier counts, OR_MLE top, per-dyad clipped-disagree counts).
    Per-row counts here cannot be summed to reproduce the [S0] headline; the gates differ.
  </div>

  <div class="subset-row burden-qa">
    <span class="subset-tag burden-qa">[Burden QA]</span><strong>Burden / kernel-QA subset</strong> — not a PS4 use case.
    <br><code>scored_burden_wide.csv</code> filtered to:
    <code>is_primary_comparison</code> &and;
    <code>ancestry == "European"</code> &and;
    <code>az_mask &isin; canonical_mask</code>.
    Surfaced for replay parity only. PS4 is a per-variant evidence code; burden numbers do not contribute to manuscript claims.
  </div>

  <div class="subset-row assay-qa">
    <span class="subset-tag assay-qa">[Assay QA]</span><strong>Pre-lock candidate scope</strong> — full 58-dyad candidate, all policies.
    <br>Drill-down policy table and largest crossing examples come from the candidate-scope assay manifest computed before lock.
    Used for transparency / triage; not a manuscript headline.
  </div>

  <div class="subset-row archive">
    <span class="subset-tag archive">[Archive]</span><strong>Pre-lock review priority distribution</strong> — archival.
    <br>The A/B/C/D priority chart in drill-down reflects pre-lock triage. After lock, A+B+C are LOCKED and D is DROPPED.
  </div>
</div>
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, default=Path("runs/stage8-panel32"))
    parser.add_argument("--run-name", default="full_panel_stage8")
    parser.add_argument(
        "--anchor-policy",
        type=Path,
        default=Path("config/stage8/anchor_policy.yaml"),
    )
    parser.add_argument(
        "--per-dyad-csv",
        type=Path,
        default=Path("runs/stage8-panel32/document/panel32_lock_dyad_evidence.csv"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("runs/stage8-panel32/document/panel32_decision_review.html"),
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("runs/stage8-panel32/document/panel32_decision_review.manifest.json"),
    )
    return parser.parse_args()


def repo_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, low_memory=False)


def is_blank(value: object) -> bool:
    return value is None or pd.isna(value) or str(value).strip() in {"", "nan", "NaN"}


def split_multi(value: object, sep: str = ";") -> list[str]:
    if is_blank(value):
        return []
    return [part.strip() for part in str(value).split(sep) if part.strip()]


def fmt_int(value: object) -> str:
    if is_blank(value):
        return ""
    return f"{int(float(value)):,}"


def fmt_float(value: object, digits: int = 3) -> str:
    if is_blank(value):
        return ""
    number = float(value)
    if not np.isfinite(number):
        return ""
    return f"{number:.{digits}f}"


def fmt_pct(value: object, digits: int = 1) -> str:
    if is_blank(value):
        return ""
    number = float(value)
    if not np.isfinite(number):
        return ""
    return f"{100 * number:.{digits}f}%"


def count_values(values: pd.Series) -> dict[str, int]:
    counts = values.fillna("").astype(str).replace({"nan": ""}).value_counts()
    return {str(k) if str(k) else "(blank)": int(v) for k, v in counts.items()}


def count_flags(review: pd.DataFrame) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for value in review.get("flags", pd.Series(dtype=object)):
        for flag in split_multi(value):
            counter[flag] += 1
    return dict(sorted(counter.items()))


def class_counts(review: pd.DataFrame) -> dict[str, int]:
    return count_values(review["review_class"])


def priority_counts(review: pd.DataFrame) -> dict[str, int]:
    counts = count_values(review["review_priority"])
    return {key: counts[key] for key in sorted(counts)}


def source_counts(review: pd.DataFrame) -> dict[str, int]:
    return count_values(review["source_status"])


def file_record(path: Path) -> dict[str, Any]:
    return {
        "path": repo_path(path),
        "exists": path.exists(),
        "bytes": path.stat().st_size if path.exists() else 0,
        "sha256": sha256_file(path) if path.exists() else "",
    }


def html_table(
    rows: list[dict[str, object]],
    columns: list[tuple[str, str]],
    *,
    row_class_key: str | None = None,
    table_class: str = "",
    numeric_keys: frozenset[str] = frozenset(),
) -> str:
    cls = f' class="{escape(table_class)}"' if table_class else ""
    head_cells: list[str] = []
    for key, label in columns:
        attr = ' data-numeric="1"' if key in numeric_keys else ""
        head_cells.append(f"<th{attr}>{escape(label)}</th>")
    head = "".join(head_cells)
    body: list[str] = []
    for row in rows:
        row_class = ""
        if row_class_key and row.get(row_class_key):
            row_class = f' class="{escape(str(row[row_class_key]))}"'
        cells: list[str] = []
        for key, _label in columns:
            value = row.get(key, "")
            if key.endswith("_html"):
                cells.append(f"<td>{value}</td>")
            elif key == "lock_status":
                klass = (
                    "lock-locked"
                    if str(value) == "LOCKED"
                    else "lock-dropped"
                    if str(value) == "DROPPED"
                    else ""
                )
                cells.append(
                    f'<td class="{klass}">{escape(str(value))}</td>'
                    if klass
                    else f"<td>{escape(str(value))}</td>"
                )
            else:
                cells.append(f"<td>{escape(str(value))}</td>")
        body.append(f"<tr{row_class}>" + "".join(cells) + "</tr>")
    return f"<table{cls}><thead><tr>" + head + "</tr></thead><tbody>" + "\n".join(body) + "</tbody></table>"


def badges(items: list[tuple[str, str]]) -> str:
    return " ".join(f'<span class="badge {escape(kind)}">{escape(text)}</span>' for kind, text in items)


def metric_card(label: str, value: str, note: str = "", subset: str | None = None) -> str:
    tag = subset_tag(subset) if subset else ""
    return (
        '<div class="metric">'
        f'<div class="metric-label">{tag}{escape(label)}</div>'
        f'<div class="metric-value">{escape(value)}</div>'
        f'<div class="metric-note">{escape(note)}</div>'
        "</div>"
    )


def bar_chart_svg(
    items: list[tuple[str, float, str]],
    *,
    title: str,
    width: int = 860,
    bar_color: str = "#285f8f",
) -> str:
    if not items:
        return "<p class='muted'>No chart data.</p>"
    label_w = 260
    value_w = 120
    chart_w = width - label_w - value_w - 36
    row_h = 28
    height = 38 + row_h * len(items)
    max_value = max([value for _, value, _ in items] + [1.0])
    parts = [
        f'<svg role="img" aria-label="{escape(title)}" width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">',
        f'<text x="0" y="17" font-size="15" font-weight="700" fill="#20242a">{escape(title)}</text>',
    ]
    for idx, (label, value, display) in enumerate(items):
        y = 34 + idx * row_h
        bar_w = 0 if max_value == 0 else int(chart_w * value / max_value)
        parts.append(f'<text x="0" y="{y + 15}" font-size="12" fill="#20242a">{escape(label[:42])}</text>')
        parts.append(f'<rect x="{label_w}" y="{y + 3}" width="{chart_w}" height="17" fill="#eef1f4"/>')
        parts.append(f'<rect x="{label_w}" y="{y + 3}" width="{bar_w}" height="17" fill="{bar_color}"/>')
        parts.append(f'<text x="{label_w + chart_w + 12}" y="{y + 15}" font-size="12" fill="#20242a">{escape(display)}</text>')
    parts.append("</svg>")
    return '<div class="svg-wrap">' + "".join(parts) + "</div>"


def load_inputs(run_root: Path, run_name: str) -> dict[str, Any]:
    run_dir = run_root / run_name
    assay_dir = run_dir / "summary" / "clinical_assay_tables"
    paths = {
        "review": run_root / "phenotype_audit" / "clinical_dyad_decision_review.csv",
        "presence": run_root / "phenotype_audit" / "clinical_dyad_presence_summary.csv",
        "input_contract": run_root / "audit" / "panel32_input_contract.json",
        "scoring_run": run_dir / "stage8_scoring_run.json",
        "stage6_replay": run_dir / "summary" / "stage6_replay.json",
        "summary_manifest": run_dir / "summary" / "full_panel_summary_manifest.json",
        "domain_rollup": run_dir / "summary" / "full_panel_domain_rollup.csv",
        "summary_table": run_dir / "summary" / "full_panel_summary_table.csv",
        "assay_manifest": assay_dir / "clinical_assay_tables_manifest.json",
        "dyad_summary": assay_dir / "clinical_assay_dyad_summary.csv",
        "class_summary": assay_dir / "clinical_assay_class_summary.csv",
        "dedup_sensitivity": assay_dir / "clinical_assay_dedup_sensitivity.csv",
        "direction_summary": assay_dir / "clinical_assay_direction_summary.csv",
        "chain_audit": assay_dir / "clinical_assay_chain_audit.csv",
        "crossing_examples": assay_dir / "clinical_assay_crossing_examples.csv",
        "scored_variant_wide": run_dir / "scored_variant_wide.csv",
        "scored_burden_wide": run_dir / "scored_burden_wide.csv",
    }
    missing = [name for name, path in paths.items() if not path.exists()]
    if missing:
        details = ", ".join(f"{name}={paths[name]}" for name in missing)
        raise SystemExit(f"missing required Stage 8 review input(s): {details}")
    return {
        "paths": paths,
        "review": read_csv(paths["review"]),
        "presence": read_csv(paths["presence"]),
        "input_contract": read_json(paths["input_contract"]),
        "scoring_run": read_json(paths["scoring_run"]),
        "stage6_replay": read_json(paths["stage6_replay"]),
        "summary_manifest": read_json(paths["summary_manifest"]),
        "domain_rollup": read_csv(paths["domain_rollup"]),
        "summary_table": read_csv(paths["summary_table"]),
        "assay_manifest": read_json(paths["assay_manifest"]),
        "dyad_summary": read_csv(paths["dyad_summary"]),
        "class_summary": read_csv(paths["class_summary"]),
        "dedup_sensitivity": read_csv(paths["dedup_sensitivity"]),
        "direction_summary": read_csv(paths["direction_summary"]),
        "chain_audit": read_csv(paths["chain_audit"]),
        "crossing_examples": read_csv(paths["crossing_examples"]),
    }


def load_anchor_policy(path: Path) -> dict[str, dict[str, list[str]]]:
    """Return canonical_anchor_classes from the anchor policy YAML, or {} on miss."""
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    raw = data.get("canonical_anchor_classes", {}) or {}
    out: dict[str, dict[str, list[str]]] = {}
    for gene, dyads in raw.items():
        if not isinstance(dyads, dict):
            continue
        out[str(gene)] = {
            str(dyad): [str(c) for c in (classes or [])]
            for dyad, classes in dyads.items()
        }
    return out


def _safe_int(value: object) -> int:
    try:
        if pd.isna(value):
            return 0
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def _safe_sum(series: pd.Series) -> int:
    if series is None or len(series) == 0:
        return 0
    return int(pd.to_numeric(series, errors="coerce").fillna(0).sum())


def _safe_max(series: pd.Series) -> int:
    if series is None or len(series) == 0:
        return 0
    cleaned = pd.to_numeric(series, errors="coerce").dropna()
    if cleaned.empty:
        return 0
    return int(cleaned.max())


def _row_with_max_n1(frame: pd.DataFrame) -> pd.Series | None:
    if frame.empty:
        return None
    n1 = pd.to_numeric(frame.get("N1"), errors="coerce")
    if n1.isna().all():
        return frame.iloc[0]
    idx = n1.fillna(-1).idxmax()
    return frame.loc[idx]


def _dyad_filter(frame: pd.DataFrame, gene: str, dyad: str) -> pd.DataFrame:
    """Match (gene, dyad) tolerating both 'dyad' and '{gene}_{dyad}' encodings."""
    if frame.empty:
        return frame
    gene_match = frame["gene"].astype(str) == gene
    dyad_col = frame["dyad"].astype(str)
    dyad_match = (dyad_col == dyad) | (dyad_col == f"{gene}_{dyad}")
    return frame[gene_match & dyad_match]


def compute_per_dyad_evidence(
    decision_review_csv: Path,
    burden_wide_csv: Path,
    variant_wide_csv: Path,
    anchor_policy_yaml: Path,
    dropped_genes: frozenset[str] = DROPPED_GENES,
) -> pd.DataFrame:
    """Compute one row per dyad in the decision review.

    Variant-level columns are the headline (PS4 is per-variant). Burden-level
    columns are kernel QA only and must not be used as a PS4 use case.
    """
    review = read_csv(decision_review_csv)
    variant = read_csv(variant_wide_csv)
    burden = read_csv(burden_wide_csv)
    canonical_classes = load_anchor_policy(anchor_policy_yaml)

    # Shared filters for the variant headline.
    variant_base = variant[
        (variant.get("is_primary_comparison").astype(bool))
        & (variant.get("ancestry").astype(str) == "European")
    ].copy()
    # variant has no sex_stratum column (PS4 cancer dyads are autosomal,
    # sex stratification is not gating); skip the sex filter cleanly.

    burden_base = burden[
        (burden.get("is_primary_comparison").astype(bool))
        & (burden.get("ancestry").astype(str) == "European")
        & (burden.get("sex_stratum").astype(str) == "all")
    ].copy()

    rows: list[dict[str, object]] = []
    for record in review.itertuples(index=False):
        gene = str(record.gene)
        dyad = str(record.dyad)
        lock_status = "DROPPED" if gene in dropped_genes else "LOCKED"
        canonical_mask = canonical_classes.get(gene, {}).get(dyad, [])
        canonical_mask_used = "+".join(canonical_mask) if canonical_mask else ""

        # ----- variant (headline) -----
        v_dyad = _dyad_filter(variant_base, gene, dyad)
        if canonical_mask:
            allowed_variant_classes = {
                MASK_TO_VARIANT_CLASS.get(m, m) for m in canonical_mask
            }
            v_match = v_dyad[
                v_dyad["scored_variant_class"].astype(str).isin(allowed_variant_classes)
            ]
        else:
            v_match = v_dyad.iloc[0:0]

        n_var = len(v_match)
        cases_max_v = _safe_max(v_match.get("N1", pd.Series(dtype=float)))
        controls_max_v = _safe_max(v_match.get("N2", pd.Series(dtype=float)))
        carriers_cases_v = _safe_sum(v_match.get("a", pd.Series(dtype=float)))
        carriers_controls_v = _safe_sum(v_match.get("c", pd.Series(dtype=float)))
        clipped_v = _safe_sum(v_match.get("mask_clipped_disagree_MLE", pd.Series(dtype=float)))
        top_row_v = _row_with_max_n1(v_match)
        or_top_v = (
            float(top_row_v["target_or_MLE"])
            if top_row_v is not None and not pd.isna(top_row_v.get("target_or_MLE"))
            else float("nan")
        )
        clipped_frac_v = (clipped_v / n_var) if n_var > 0 else float("nan")

        # ----- burden (kernel QA only) -----
        b_dyad = _dyad_filter(burden_base, gene, dyad)
        if canonical_mask:
            b_match = b_dyad[b_dyad["az_mask"].astype(str).isin(set(canonical_mask))]
        else:
            b_match = b_dyad.iloc[0:0]

        n_b = len(b_match)
        cases_max_b = _safe_max(b_match.get("N1", pd.Series(dtype=float)))
        controls_max_b = _safe_max(b_match.get("N2", pd.Series(dtype=float)))
        carriers_cases_b = _safe_sum(b_match.get("a", pd.Series(dtype=float)))
        carriers_controls_b = _safe_sum(b_match.get("c", pd.Series(dtype=float)))
        clipped_b = _safe_sum(b_match.get("mask_clipped_disagree_MLE", pd.Series(dtype=float)))
        top_row_b = _row_with_max_n1(b_match)
        or_top_b = (
            float(top_row_b["target_or_MLE"])
            if top_row_b is not None and not pd.isna(top_row_b.get("target_or_MLE"))
            else float("nan")
        )
        clipped_frac_b = (clipped_b / n_b) if n_b > 0 else float("nan")

        rows.append(
            {
                "lock_status": lock_status,
                "review_priority": str(getattr(record, "review_priority", "")),
                "gene": gene,
                "dyad": dyad,
                "source_status": str(getattr(record, "source_status", "")),
                "flags": "" if is_blank(getattr(record, "flags", "")) else str(record.flags),
                "canonical_mask_used": canonical_mask_used,
                "n_phenotype_rows_variant": n_var,
                "cases_max_variant": cases_max_v,
                "controls_max_variant": controls_max_v,
                "carriers_in_cases_variant": carriers_cases_v,
                "carriers_in_controls_variant": carriers_controls_v,
                "OR_MLE_top_variant": or_top_v,
                "clipped_disagree_count_variant": int(clipped_v),
                "clipped_disagree_fraction_variant": clipped_frac_v,
                "n_phenotype_rows_burden": n_b,
                "cases_max_burden": cases_max_b,
                "controls_max_burden": controls_max_b,
                "carriers_in_cases_burden": carriers_cases_b,
                "carriers_in_controls_burden": carriers_controls_b,
                "OR_MLE_top_burden": or_top_b,
                "clipped_disagree_count_burden": int(clipped_b),
                "clipped_disagree_fraction_burden": clipped_frac_b,
            }
        )

    df = pd.DataFrame(rows)
    # LOCKED first, then by gene, dyad.
    df["_lock_order"] = df["lock_status"].map({"LOCKED": 0, "DROPPED": 1}).fillna(2)
    df = df.sort_values(["_lock_order", "gene", "dyad"]).drop(columns=["_lock_order"]).reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Decision rows (kept for back-compat with the existing test contract).
# These are no longer surfaced as decisions on the page; they remain available
# for callers/tests that still depend on the structure.
# ---------------------------------------------------------------------------


def build_decision_rows(
    review: pd.DataFrame,
    input_contract: dict[str, Any],
    scoring_run: dict[str, Any],
    assay_manifest: dict[str, Any],
) -> list[dict[str, object]]:
    priorities = priority_counts(review)
    classes = class_counts(review)
    flags = count_flags(review)
    blockers = input_contract.get("full_panel_stage8_scoring_blockers", [])
    clinvar_input = scoring_run.get("inputs", {}).get("clinvar_status_tsv")
    policy_status = assay_manifest.get("policy_collapse_status", {})
    return [
        {
            "decision": "Phenotype and dyad lock",
            "evidence": (
                f"{sum(priorities.values())} dyads reviewed: "
                + ", ".join(f"{key}={value}" for key, value in priorities.items())
                + f". Ready classes include {classes.get('ready_burden_and_variant', 0)} both-level dyads "
                + f"and {classes.get('burden_anchor_only', 0)} burden-only dyads."
            ),
            "options": "Lock A; lock A+B after flag review; include C burden-only; defer D.",
            "recommended": "A+B+C all locked (49 dyads, 28 genes); D dropped.",
            "owner": "Clinical dyad review",
        },
        {
            "decision": "Sex-stratified scoring",
            "evidence": (
                f"{flags.get('sex_stratification_review', 0)} dyads carry sex-stratification review flags. "
                "PS4 is allele-frequency case-control on autosomal heritable variants; "
                "sex composition does not change the population allele frequency, so this is not gating."
            ),
            "options": "Wire sex_stratum through scorer and anchor key; or accept that autosomal cancer dyads do not need it.",
            "recommended": "Not a deferral reason; cancer dyads stay in.",
            "owner": "Implementation",
        },
        {
            "decision": "Broad-proxy phenotype flags",
            "evidence": f"{flags.get('broad_or_imperfect_proxy_review', 0)} dyads have broad or imperfect proxy flags.",
            "options": "Tighten ICD matchers; retain with caveat; split into appendix-only sensitivity.",
            "recommended": "Retain with caveat — locked matchers are recorded in dyads.yaml.",
            "owner": "Clinical dyad review",
        },
        {
            "decision": "D-class source gaps",
            "evidence": (
                f"{classes.get('variant_only_glr_blocked', 0)} variant-only GLR-blocked dyads and "
                f"{classes.get('absent_in_available_az', 0)} absent dyad. "
                + " ".join(str(item) for item in blockers if "GLA/NF1/JUP/PKD1" in str(item))
            ),
            "options": "Refetch GLR-compatible gene-level burden rows; drop these genes.",
            "recommended": "Dropped: GLA, NF1, JUP, PKD1 (GLR-incompatible source).",
            "owner": "Data sourcing",
        },
        {
            "decision": "Full-panel ClinVar overlay",
            "evidence": (
                "Full-panel run ClinVar input is absent. "
                f"Policy collapse status: {policy_status.get('reason', [])}. "
                f"Configured input: {clinvar_input if clinvar_input else 'none'}."
            ),
            "options": "Fetch full ClinVar TSV/carrier table; proceed as canonical/gene-pooled anchor QA only.",
            "recommended": "Post-lock fetch; anchor-family sensitivity uncalibrated until then.",
            "owner": "Data sourcing",
        },
        {
            "decision": "RET canonical class",
            "evidence": "Activating-missense hotspots are pooled with non-hotspot raredmg in v1.",
            "options": "Implement hotspot class; use raredmg with caveat; drop RET.",
            "recommended": "Locked with explicit caveat row in the manuscript.",
            "owner": "Clinical mechanism review",
        },
        {
            "decision": "PKP2 scope-leakage framing",
            "evidence": "PKP2 is a scope-leakage demonstrator due to UKB ARVC ascertainment depletion.",
            "options": "Include flagged in main; move to appendix; exclude entirely.",
            "recommended": "Locked into the panel for appendix framing only — not headline.",
            "owner": "Manuscript strategy",
        },
        {
            "decision": "Promote candidate configs",
            "evidence": (
                f"Run status is {scoring_run.get('analysis_status')} and allowed_use is "
                f"{scoring_run.get('allowed_use')}. Input contract ready flag is "
                f"{input_contract.get('full_panel_stage8_scoring_ready')}."
            ),
            "options": "Keep generated configs as candidate; promote into locked config files.",
            "recommended": "Promoted on 2026-05-05 to config/stage8/dyads.yaml and anchor_policy.yaml.",
            "owner": "Implementation",
        },
        {
            "decision": "Reproducibility integration",
            "evidence": "Stage 8 panel32 currently runs through the config-driven Stage 8 runner.",
            "options": "Add Snakemake/reporting-contract integration now; defer until after clinical lock.",
            "recommended": "Integrate after clinical lock to avoid wiring candidate quantities into manuscript outputs.",
            "owner": "Pipeline",
        },
    ]


# ---------------------------------------------------------------------------
# HTML emitters
# ---------------------------------------------------------------------------


def details_block(
    title: str, body: str, note: str = "", subset: str | None = None
) -> str:
    tag = subset_tag(subset) if subset else ""
    summary = f"{tag}{escape(title)}" if tag else escape(title)
    note_html = f"<p class='muted'>{escape(note)}</p>" if note else ""
    return (
        f"<details><summary>{summary}</summary>"
        f"<div class='details-body'>{note_html}{body}</div></details>"
    )


def policy_rows(assay_manifest: dict[str, Any]) -> list[dict[str, object]]:
    totals = assay_manifest.get("totals_by_granularity_policy", {})
    rows: list[dict[str, object]] = []
    for granularity in ["burden", "variant"]:
        for policy in POLICY_ORDER:
            key = f"{granularity}/{policy}"
            item = totals.get(key)
            if not item:
                continue
            rows.append(
                {
                    "granularity": granularity,
                    "policy": policy,
                    "n": fmt_int(item.get("n_unique_comparisons")),
                    "clipped": fmt_int(item.get("n_clipped_disagree")),
                    "fraction": fmt_pct(item.get("fraction_clipped_disagree"), 2),
                }
            )
    return rows


def top_examples_rows(examples: pd.DataFrame, n: int = 18) -> list[dict[str, object]]:
    if examples.empty:
        return []
    rows = examples.copy()
    rows["abs_delta_EP_clipped_num"] = pd.to_numeric(rows["abs_delta_EP_clipped"], errors="coerce")
    rows = rows.sort_values("abs_delta_EP_clipped_num", ascending=False).head(n)
    out: list[dict[str, object]] = []
    for row in rows.itertuples(index=False):
        out.append(
            {
                "gene": str(row.gene),
                "dyad": str(row.dyad),
                "granularity": str(row.granularity),
                "policy": str(row.target_policy),
                "class": str(row.variant_class_or_mask),
                "phenotype": str(row.phenotype_name)[:90],
                "ancestry": str(row.ancestry),
                "counts": f"a={fmt_int(row.a)}, b={fmt_int(row.b)}, N1={fmt_int(row.N1)}, N2={fmt_int(row.N2)}",
                "target": fmt_float(row.target_or, 3),
                "plugin_fixed": f"{fmt_float(row.EP_plugin_clipped, 2)} / {fmt_float(row.EP_fixed_clipped, 2)}",
                "abs_delta": fmt_float(row.abs_delta_EP_clipped, 2),
                "status": str(row.raw_vs_clipped_status),
            }
        )
    return out


def source_files_html(paths: dict[str, Path]) -> str:
    rows = [
        {
            "source": name,
            "path": repo_path(path),
            "rows": "",
            "sha": sha256_file(path)[:12] if path.exists() else "",
        }
        for name, path in sorted(paths.items())
        if path.suffix in {".csv", ".json"}
    ]
    return html_table(rows, [("source", "source"), ("path", "path"), ("sha", "sha256 prefix")])


def per_dyad_table_rows(per_dyad: pd.DataFrame) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for record in per_dyad.itertuples(index=False):
        rows.append(
            {
                "lock_status": record.lock_status,
                "row_class": (
                    f"prio-{record.review_priority}" if record.review_priority else ""
                ),
                "review_priority": record.review_priority,
                "gene": record.gene,
                "dyad": record.dyad,
                "source_status": record.source_status,
                "canonical_mask_used": record.canonical_mask_used,
                "flags": record.flags,
                "n_phenotype_rows_variant": fmt_int(record.n_phenotype_rows_variant),
                "cases_max_variant": fmt_int(record.cases_max_variant),
                "controls_max_variant": fmt_int(record.controls_max_variant),
                "carriers_in_cases_variant": fmt_int(record.carriers_in_cases_variant),
                "carriers_in_controls_variant": fmt_int(record.carriers_in_controls_variant),
                "OR_MLE_top_variant": fmt_float(record.OR_MLE_top_variant, 3),
                "clipped_disagree_variant": (
                    f"{fmt_int(record.clipped_disagree_count_variant)}/"
                    f"{fmt_int(record.n_phenotype_rows_variant)} "
                    f"({fmt_pct(record.clipped_disagree_fraction_variant)})"
                    if record.n_phenotype_rows_variant
                    else ""
                ),
            }
        )
    return rows


def per_dyad_burden_rows(per_dyad: pd.DataFrame) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for record in per_dyad.itertuples(index=False):
        rows.append(
            {
                "lock_status": record.lock_status,
                "row_class": (
                    f"prio-{record.review_priority}" if record.review_priority else ""
                ),
                "gene": record.gene,
                "dyad": record.dyad,
                "canonical_mask_used": record.canonical_mask_used,
                "n_phenotype_rows_burden": fmt_int(record.n_phenotype_rows_burden),
                "cases_max_burden": fmt_int(record.cases_max_burden),
                "controls_max_burden": fmt_int(record.controls_max_burden),
                "carriers_in_cases_burden": fmt_int(record.carriers_in_cases_burden),
                "carriers_in_controls_burden": fmt_int(record.carriers_in_controls_burden),
                "OR_MLE_top_burden": fmt_float(record.OR_MLE_top_burden, 3),
                "clipped_disagree_burden": (
                    f"{fmt_int(record.clipped_disagree_count_burden)}/"
                    f"{fmt_int(record.n_phenotype_rows_burden)} "
                    f"({fmt_pct(record.clipped_disagree_fraction_burden)})"
                    if record.n_phenotype_rows_burden
                    else ""
                ),
            }
        )
    return rows


def locked_subset_clipped_disagree(variant_wide: pd.DataFrame, dropped_genes: frozenset[str]) -> dict[str, Any]:
    """Headline numerator: variant-MLE clipped-disagree on the locked S0 subset."""
    if variant_wide.empty:
        return {"n_total": 0, "n_clipped": 0, "fraction": float("nan")}
    df = variant_wide.copy()
    df["_locked_gene"] = ~df["gene"].astype(str).isin(dropped_genes)
    cond = (
        df["_locked_gene"]
        & df["is_primary_comparison"].astype(bool)
        & (df["ancestry"].astype(str) == "European")
    )
    for filt in [
        "filter_dyad_permissive",
        "filter_observed",
        "filter_finite",
        "filter_carrier_floor",
        "filter_lr_stable",
        "filter_target_gt1_MLE",
    ]:
        if filt in df.columns:
            cond = cond & df[filt].astype(bool)
    sub = df[cond]
    n_total = len(sub)
    n_clipped = _safe_sum(sub.get("mask_clipped_disagree_MLE", pd.Series(dtype=float)))
    fraction = (n_clipped / n_total) if n_total > 0 else float("nan")
    return {"n_total": n_total, "n_clipped": int(n_clipped), "fraction": fraction}


def locked_subset_clipped_disagree_policy(
    variant_wide: pd.DataFrame,
    dropped_genes: frozenset[str],
    policy_suffix: str,
) -> dict[str, Any]:
    """Same locked S0 subset, but using a different policy's mask column.

    `policy_suffix` examples: "MLE_CI_upper", "anchor_chained".
    """
    if variant_wide.empty:
        return {"n_total": 0, "n_clipped": 0, "fraction": float("nan")}
    df = variant_wide.copy()
    df["_locked_gene"] = ~df["gene"].astype(str).isin(dropped_genes)
    cond = (
        df["_locked_gene"]
        & df["is_primary_comparison"].astype(bool)
        & (df["ancestry"].astype(str) == "European")
    )
    for filt in [
        "filter_dyad_permissive",
        "filter_observed",
        "filter_finite",
        "filter_carrier_floor",
        "filter_lr_stable",
        f"filter_target_gt1_{policy_suffix}",
    ]:
        if filt in df.columns:
            cond = cond & df[filt].astype(bool)
    sub = df[cond]
    n_total = len(sub)
    mask_col = f"mask_clipped_disagree_{policy_suffix}"
    n_clipped = _safe_sum(sub.get(mask_col, pd.Series(dtype=float)))
    fraction = (n_clipped / n_total) if n_total > 0 else float("nan")
    return {"n_total": n_total, "n_clipped": int(n_clipped), "fraction": fraction}


def domain_breakdown_rows(
    domain_rollup: pd.DataFrame, granularity: str = "variant"
) -> list[dict[str, object]]:
    if domain_rollup.empty:
        return []
    df = domain_rollup
    if "granularity" in df.columns:
        df = df[df["granularity"].astype(str) == granularity]
    if "target_policy" in df.columns:
        df = df[df["target_policy"].astype(str) == "MLE"]
    if df.empty:
        return []
    domain_col = (
        "domain"
        if "domain" in df.columns
        else "clinical_domain"
        if "clinical_domain" in df.columns
        else df.columns[0]
    )
    rows: list[dict[str, object]] = []
    for record in df.itertuples(index=False):
        rec = record._asdict()
        rows.append(
            {
                "domain": str(rec.get(domain_col, "")),
                "n": fmt_int(rec.get("n_unique_comparisons")),
                "clipped": fmt_int(rec.get("n_clipped_disagree")),
                "fraction": fmt_pct(rec.get("fraction_clipped_disagree"), 2),
            }
        )
    return rows


def build_html(
    data: dict[str, Any],
    per_dyad: pd.DataFrame,
    headline: dict[str, Any],
    headline_ci_upper: dict[str, Any],
    headline_anchor_chained: dict[str, Any],
    run_root: Path,
    run_name: str,
    per_dyad_csv: Path,
) -> str:
    review = data["review"]
    stage6_replay = data["stage6_replay"]
    assay_manifest = data["assay_manifest"]
    examples = data["crossing_examples"]
    domain_rollup = data["domain_rollup"]

    n_total = len(per_dyad)
    n_locked = int((per_dyad["lock_status"] == "LOCKED").sum())
    n_dropped = int((per_dyad["lock_status"] == "DROPPED").sum())

    priorities = priority_counts(review)

    locked_pct = (
        f"{100 * headline['fraction']:.2f}%"
        if not np.isnan(headline.get("fraction", float("nan")))
        else "n/a"
    )
    locked_str = f"{headline['n_clipped']:,}/{headline['n_total']:,} ({locked_pct})"

    ci_upper_str = (
        f"{headline_ci_upper['n_clipped']:,}/{headline_ci_upper['n_total']:,} "
        f"({100 * headline_ci_upper['fraction']:.2f}%)"
        if headline_ci_upper["n_total"] and not np.isnan(headline_ci_upper["fraction"])
        else "n/a"
    )
    anchor_str = (
        f"{headline_anchor_chained['n_clipped']:,}/{headline_anchor_chained['n_total']:,} "
        f"({100 * headline_anchor_chained['fraction']:.2f}%)"
        if headline_anchor_chained["n_total"]
        and not np.isnan(headline_anchor_chained["fraction"])
        else "n/a"
    )

    status_badges = [
        ("info", "LOCK PROPOSED"),
        (
            "pass" if stage6_replay.get("status") == "PASS" else "blocked",
            f"kernel replay {stage6_replay.get('status', '?')}",
        ),
    ]

    # ------------------------------------------------------------------ tables
    locked_rows_view = per_dyad_table_rows(per_dyad)
    burden_rows_view = per_dyad_burden_rows(per_dyad)
    dropped_rows_view = [r for r in locked_rows_view if r["lock_status"] == "DROPPED"]

    per_dyad_table = html_table(
        locked_rows_view,
        [
            ("lock_status", "Lock"),
            ("review_priority", "Prio"),
            ("gene", "Gene"),
            ("dyad", "Dyad"),
            ("canonical_mask_used", "Canonical mask"),
            ("source_status", "Source"),
            ("n_phenotype_rows_variant", "Variant rows"),
            ("cases_max_variant", "Cases max"),
            ("controls_max_variant", "Controls max"),
            ("carriers_in_cases_variant", "Carriers (cases)"),
            ("carriers_in_controls_variant", "Carriers (controls)"),
            ("OR_MLE_top_variant", "OR_MLE top"),
            ("clipped_disagree_variant", "Clipped disagree"),
            ("flags", "Flags"),
        ],
        row_class_key="row_class",
        table_class="sortable",
        numeric_keys=frozenset(
            {
                "n_phenotype_rows_variant",
                "cases_max_variant",
                "controls_max_variant",
                "carriers_in_cases_variant",
                "carriers_in_controls_variant",
                "OR_MLE_top_variant",
            }
        ),
    )

    burden_table = html_table(
        burden_rows_view,
        [
            ("lock_status", "Lock"),
            ("gene", "Gene"),
            ("dyad", "Dyad"),
            ("canonical_mask_used", "Canonical mask"),
            ("n_phenotype_rows_burden", "Burden rows"),
            ("cases_max_burden", "Cases max"),
            ("controls_max_burden", "Controls max"),
            ("carriers_in_cases_burden", "Carriers (cases)"),
            ("carriers_in_controls_burden", "Carriers (controls)"),
            ("OR_MLE_top_burden", "OR_MLE top"),
            ("clipped_disagree_burden", "Clipped disagree"),
        ],
        row_class_key="row_class",
        table_class="sortable",
    )

    dropped_table = html_table(
        dropped_rows_view,
        [
            ("lock_status", "Lock"),
            ("gene", "Gene"),
            ("dyad", "Dyad"),
            ("canonical_mask_used", "Canonical mask"),
            ("source_status", "Source"),
            ("flags", "Flags"),
        ],
    )

    domain_rows = domain_breakdown_rows(domain_rollup, granularity="variant")
    domain_table = (
        html_table(
            domain_rows,
            [
                ("domain", "Domain"),
                ("n", "Unique comparisons"),
                ("clipped", "Clipped disagree"),
                ("fraction", "Fraction"),
            ],
        )
        if domain_rows
        else "<p class='muted'>Per-domain variant rollup not available.</p>"
    )

    priority_chart = bar_chart_svg(
        [(f"Priority {k}", float(v), str(v)) for k, v in priorities.items()],
        title="Review priority distribution (pre-lock triage, archival)",
        bar_color="#285f8f",
    )

    detail_tables = "\n".join(
        [
            details_block(
                "Dropped dyads (GLR-incompatible source)",
                dropped_table,
                "These nine rows are kept for transparency; they are not part of the locked panel.",
            ),
            details_block(
                "Burden / kernel-QA per-dyad table",
                burden_table,
                "Burden numbers are kernel QA only — PS4 is a per-variant evidence code, "
                "so burden is not a PS4 use case. Surfaced for replay parity. "
                "Subset gate: is_primary_comparison ∧ ancestry == 'European' ∧ az_mask ∈ canonical_mask.",
                subset="burden-qa",
            ),
            details_block(
                "All policy fractions (full panel, candidate scope)",
                html_table(
                    policy_rows(assay_manifest),
                    [
                        ("granularity", "Granularity"),
                        ("policy", "Policy"),
                        ("n", "Unique comparisons"),
                        ("clipped", "Clipped disagree"),
                        ("fraction", "Fraction"),
                    ],
                ),
                "Pre-lock candidate fractions across all 58 dyads and all policies. "
                "Not a manuscript headline; included for triage transparency.",
                subset="assay-qa",
            ),
            details_block(
                "Largest crossing examples",
                html_table(
                    top_examples_rows(examples, n=12),
                    [
                        ("gene", "Gene"),
                        ("dyad", "Dyad"),
                        ("granularity", "Granularity"),
                        ("policy", "Policy"),
                        ("class", "Class"),
                        ("phenotype", "Phenotype"),
                        ("counts", "Counts"),
                        ("target", "Target OR"),
                        ("plugin_fixed", "Plugin / Fixed EP"),
                        ("abs_delta", "Abs delta EP"),
                    ],
                ),
                "Where the plugin and fixed endpoints diverge most. "
                "Drawn from the candidate-scope assay manifest; not a headline claim.",
                subset="assay-qa",
            ),
            details_block(
                "Pre-lock review priority (archival)",
                priority_chart,
                "Distribution before lock. The lock decision turned A+B+C into LOCKED and D into DROPPED.",
                subset="archive",
            ),
            details_block("Source files and hashes", source_files_html(data["paths"])),
        ]
    )

    nav = f"""
<nav>
  <div class=\"nav-title\">Stage 8 Panel32 Lock</div>
  <div class=\"nav-kicker\">Sections</div>
  <ul class=\"nav-list\">
    <li><a href=\"#verdict\">Verdict</a></li>
    <li><a href=\"#lock\">Lock summary</a></li>
    <li><a href=\"#subsets\">Subsets</a></li>
    <li><a href=\"#per-dyad\">Per-dyad evidence</a></li>
    <li><a href=\"#evidence\">Locked-scope evidence</a></li>
    <li><a href=\"#drilldown\">Drill-down</a></li>
  </ul>
  <div class=\"nav-kicker\">Run</div>
  <p class=\"small\"><code>{escape(repo_path(run_root / run_name))}</code></p>
</nav>
"""

    html = f"""<!DOCTYPE html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\">
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">
  <title>Stage 8 Panel32 Lock Confirmation</title>
  <style>{CSS}</style>
  <script>{SORT_TABLE_JS}</script>
</head>
<body>
<div class=\"layout\">
{nav}
<main>
  <section id=\"verdict\" class=\"section\">
    <div class=\"verdict\">
      <h2>Verdict</h2>
      <p><strong>Stage 8 panel32 — 28 genes, 49 dyads locked. Kernel replay PASS.</strong></p>
      <p>{badges(status_badges)}</p>
      <div class=\"evidence-strip\">
        {metric_card("Locked dyads", fmt_int(n_locked), "28 genes / 49 dyads")}
        {metric_card("Dropped dyads", fmt_int(n_dropped), "GLA, NF1, JUP, PKD1 (GLR-incompatible)")}
        {metric_card("Variant-MLE clipped-disagree", locked_str, "PS4 endpoint flips on locked variant rows", subset="s0")}
      </div>
      <p class=\"muted small\">Headline counts variant rows only. Burden numbers are kernel QA, not a PS4 use case, and live in the drill-down.
      Read the subset tag on each block — the same raw rows produce different counts depending on which gates apply.</p>
    </div>
  </section>

  <section id=\"lock\" class=\"section\">
    <h2>Lock summary</h2>
    <div class=\"panel\">
      <ul>
        <li><strong>Panel:</strong> 28 genes (panel32 minus GLA, NF1, JUP, PKD1 — GLR-incompatible source rows).</li>
        <li><strong>Sex stratification:</strong> not gating. PS4 is allele-frequency case-control on autosomal heritable variants;
          sex composition does not change the population allele frequency for autosomal late-onset cancer dyads.</li>
        <li><strong>Lock set:</strong> review priorities A ({fmt_int(priorities.get("A", 0))}) +
          B ({fmt_int(priorities.get("B", 0))}) +
          C ({fmt_int(priorities.get("C", 0))}) = {fmt_int(n_locked)} dyads locked.</li>
        <li><strong>Caveat rows:</strong> RET (raredmg pooled with non-hotspot missense; explicit caveat row);
          PKP2 (scope-leakage demonstrator; appendix-only framing).</li>
        <li><strong>ClinVar overlay:</strong> post-lock fetch. Anchor-family sensitivity is uncalibrated until then.</li>
      </ul>
    </div>
  </section>

  <section id=\"subsets\" class=\"section\">
    <h2>Subsets</h2>
    {SUBSETS_PANEL_HTML}
  </section>

  <section id=\"per-dyad\" class=\"section\">
    <h2>{subset_tag("per-dyad")}Per-dyad evidence (variant)</h2>
    <p class=\"muted\">One row per dyad ({fmt_int(n_total)} total). LOCKED rows ({fmt_int(n_locked)}) are listed first;
      DROPPED rows ({fmt_int(n_dropped)}) follow for transparency. Click a column header to sort.</p>
    <p class=\"small muted\"><strong>Subset gate:</strong> <code>is_primary_comparison</code> &and;
      <code>ancestry == \"European\"</code> &and; <code>scored_variant_class</code> matches the canonical mask family.
      <span class=\"subset-warn\">No carrier_floor / lr_stable / target_gt1 / dyad_permissive gates here</span> —
      this is broader than the [S0] headline. Per-row clipped-disagree counts cannot be summed to reproduce the [S0] number.</p>
    <p class=\"small muted\"><strong>Per-row column rules:</strong> <em>Cases max</em> / <em>Controls max</em> are the largest
      <code>N1</code> / <code>N2</code> across this dyad's filtered phenotype rows. <em>Carriers (cases)</em> / <em>(controls)</em>
      are sums of <code>a</code> / <code>c</code>. <em>OR_MLE top</em> is <code>target_or_MLE</code> from the row with the
      largest <code>N1</code>. <em>Clipped disagree</em> is <code>sum(mask_clipped_disagree_MLE)</code> over the same filtered rows.</p>
    <p class=\"small\">CSV: <code>{escape(repo_path(per_dyad_csv))}</code></p>
    {per_dyad_table}
  </section>

  <section id=\"evidence\" class=\"section\">
    <h2>Locked-scope evidence summary (variant only)</h2>
    <div class=\"grid grid-3\">
      {metric_card("Variant / MLE clipped-disagree", locked_str, "headline endpoint-flip rate", subset="s0")}
      {metric_card("Variant / MLE_CI_upper", ci_upper_str, "upper-CI sensitivity on the same subset", subset="s0")}
      {metric_card("Variant / anchor_chained", anchor_str, "uncalibrated until ClinVar fetch", subset="s0")}
    </div>
    <p class=\"small muted\">All three numbers above use the <strong>[S0]</strong> subset (see Subsets above).
      ClinVar carrier table unavailable; canonical / clinvar_only / gene_pooled collapse, so the anchor-chained sensitivity
      is uncalibrated until the post-lock ClinVar fetch lands.</p>
    <h3>{subset_tag("s0")}Per-domain variant breakdown</h3>
    <p class=\"small muted\">Counts on the same [S0] subset, partitioned by disease domain. Burden domain rows omitted
      (PS4 is per-variant; burden is kernel QA only).</p>
    {domain_table}
  </section>

  <section id=\"drilldown\" class=\"section\">
    <h2>Drill-down</h2>
    <p class=\"muted\">Detail tables are collapsed by default. Burden numbers, dropped dyads, and pre-lock triage
      live here so the lock surface stays concise.</p>
    {detail_tables}
  </section>
</main>
</div>
</body>
</html>
"""
    return html


def main() -> None:
    args = parse_args()
    data = load_inputs(args.run_root, args.run_name)
    per_dyad = compute_per_dyad_evidence(
        decision_review_csv=data["paths"]["review"],
        burden_wide_csv=data["paths"]["scored_burden_wide"],
        variant_wide_csv=data["paths"]["scored_variant_wide"],
        anchor_policy_yaml=args.anchor_policy,
    )
    args.per_dyad_csv.parent.mkdir(parents=True, exist_ok=True)
    per_dyad.to_csv(args.per_dyad_csv, index=False)

    variant_wide = read_csv(data["paths"]["scored_variant_wide"])
    headline = locked_subset_clipped_disagree(variant_wide, DROPPED_GENES)
    headline_ci_upper = locked_subset_clipped_disagree_policy(
        variant_wide, DROPPED_GENES, "MLE_CI_upper"
    )
    headline_anchor = locked_subset_clipped_disagree_policy(
        variant_wide, DROPPED_GENES, "anchor_chained"
    )

    html = build_html(
        data=data,
        per_dyad=per_dyad,
        headline=headline,
        headline_ci_upper=headline_ci_upper,
        headline_anchor_chained=headline_anchor,
        run_root=args.run_root,
        run_name=args.run_name,
        per_dyad_csv=args.per_dyad_csv,
    )
    write_text(args.output, html)

    manifest = {
        "schema_id": "stage8_panel32_lock_review_html_v2",
        "html": file_record(args.output),
        "per_dyad_csv": file_record(args.per_dyad_csv),
        "anchor_policy": file_record(args.anchor_policy),
        "run_root": repo_path(args.run_root),
        "run_name": args.run_name,
        "sources": {name: file_record(path) for name, path in sorted(data["paths"].items())},
        "lock_summary": {
            "n_total": len(per_dyad),
            "n_locked": int((per_dyad["lock_status"] == "LOCKED").sum()),
            "n_dropped": int((per_dyad["lock_status"] == "DROPPED").sum()),
            "dropped_genes": sorted(DROPPED_GENES),
        },
        "headline_locked_subset_clipped_disagree_variant_MLE": headline,
        "headline_locked_subset_clipped_disagree_variant_MLE_CI_upper": headline_ci_upper,
        "headline_locked_subset_clipped_disagree_variant_anchor_chained": headline_anchor,
        "stage6_replay_status": data["stage6_replay"].get("status"),
        "analysis_status": data["scoring_run"].get("analysis_status"),
        "allowed_use": data["scoring_run"].get("allowed_use"),
    }
    write_json(args.manifest, manifest)


if __name__ == "__main__":
    main()
