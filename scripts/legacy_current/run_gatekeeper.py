#!/usr/bin/env python3
"""Walk per-step audit records and produce a pipeline health report.

Reads every ``<step>/audit.json`` under the steps root and emits:

- ``pipeline_health.json`` — aggregate machine summary.
- ``pipeline_health.md`` — human-readable DAG / filter catalogue /
  sentinel summary / N-guard summary / hard-fail list.

Exits non-zero if any step has status ``FAIL`` or a hard failure.

Usage:
    uv run python scripts/run_gatekeeper.py \
      [--steps-root manuscript/supplementary/steps] \
      [--out-root manuscript/supplementary/steps]
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--steps-root", type=Path,
        default=REPO_ROOT / "manuscript/supplementary/steps",
    )
    p.add_argument(
        "--out-root", type=Path,
        default=REPO_ROOT / "manuscript/supplementary/steps",
    )
    return p.parse_args()


def _load_step_records(steps_root: Path) -> list[dict]:
    records = []
    for sub in sorted(steps_root.iterdir()):
        if not sub.is_dir():
            continue
        audit_path = sub / "audit.json"
        if not audit_path.exists():
            records.append({
                "step_name": sub.name,
                "status": "MISSING",
                "hard_failures": ["audit.json absent; step has not emitted an audit record"],
                "soft_warnings": [],
                "inputs": [], "filters": [], "joins": [], "derivations": [],
                "sentinels": [], "n_guards": [], "outputs": [],
                "script_path": None, "script_sha256": None,
                "step_rationale": "",
            })
            continue
        try:
            records.append(json.loads(audit_path.read_text()))
        except json.JSONDecodeError as exc:
            records.append({
                "step_name": sub.name,
                "status": "CORRUPT",
                "hard_failures": [f"audit.json is not valid JSON: {exc}"],
                "soft_warnings": [],
                "inputs": [], "filters": [], "joins": [], "derivations": [],
                "sentinels": [], "n_guards": [], "outputs": [],
                "script_path": None, "script_sha256": None,
                "step_rationale": "",
            })
    return records


def _render_health_md(records: list[dict], overall_status: str) -> str:
    lines = [
        "# Pipeline health report",
        "",
        f"Generated: {datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"Overall status: **{overall_status}**",
        f"Steps found: {len(records)}",
        "",
        "## Step-by-step DAG retention",
        "",
        "| step | status | inputs | filters | joins | derivations | outputs | hard fails | soft warns |",
        "|---|:---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in records:
        lines.append(
            f"| {r.get('step_name', '?')} | **{r.get('status', '?')}** | "
            f"{len(r.get('inputs', []))} | {len(r.get('filters', []))} | "
            f"{len(r.get('joins', []))} | {len(r.get('derivations', []))} | "
            f"{len(r.get('outputs', []))} | {len(r.get('hard_failures', []))} | "
            f"{len(r.get('soft_warnings', []))} |"
        )

    # Filter catalogue
    lines += ["", "## Filter catalogue (all filters, all steps)", "",
              "| step | filter | predicate | rationale | n_before | n_after | drop_rate |",
              "|---|---|---|---|---:|---:|---:|"]
    for r in records:
        for f in r.get("filters", []):
            lines.append(
                f"| {r.get('step_name')} | {f['name']} | `{f['predicate']}` | "
                f"{f['rationale']} | {f['n_before']:,} | {f['n_after']:,} | "
                f"{f['drop_rate']*100:.3f}% |"
            )

    # Sentinel summary
    sentinels = [(r.get("step_name"), s) for r in records for s in r.get("sentinels", [])]
    if sentinels:
        lines += ["", "## Sentinels", "",
                  "| step | sentinel | tier | severity | check | passed |",
                  "|---|---|:---:|:---:|---|:---:|"]
        for step_name, s in sentinels:
            lines.append(
                f"| {step_name} | {s['name']} | {s['tier']} | {s['severity']} | "
                f"{s['check']} | {'✓' if s['passed'] else '✗'} |"
            )

    # N-guards
    n_guards = [(r.get("step_name"), g) for r in records for g in r.get("n_guards", [])]
    if n_guards:
        lines += ["", "## N-guards", "",
                  "| step | grouper | min_n | groups total | below min | singleton groups |",
                  "|---|---|---:|---:|---:|---|"]
        for step_name, g in n_guards:
            names = ", ".join(g.get("singleton_group_names", [])[:10])
            if len(g.get("singleton_group_names", [])) > 10:
                names += f" (+{len(g['singleton_group_names']) - 10} more)"
            lines.append(
                f"| {step_name} | {g['grouper']} | {g['min_n']} | "
                f"{g['groups_total']} | {g['groups_below_min']} | {names} |"
            )

    # Hard-fail block
    hard_fails = [(r.get("step_name"), f) for r in records for f in r.get("hard_failures", [])]
    if hard_fails:
        lines += ["", "## Hard failures (blocking)", ""]
        for step_name, f in hard_fails:
            lines.append(f"- **{step_name}**: {f}")
    else:
        lines += ["", "## Hard failures", "", "_none_"]

    soft_warns = [(r.get("step_name"), w) for r in records for w in r.get("soft_warnings", [])]
    if soft_warns:
        lines += ["", "## Soft warnings", ""]
        for step_name, w in soft_warns:
            lines.append(f"- {step_name}: {w}")

    return "\n".join(lines) + "\n"


def main() -> int:
    args = parse_args()
    if not args.steps_root.exists():
        print(f"[gatekeeper] steps root missing: {args.steps_root}")
        return 2

    records = _load_step_records(args.steps_root)

    any_hard = any(r.get("hard_failures") for r in records)
    any_missing = any(r.get("status") == "MISSING" for r in records)
    any_corrupt = any(r.get("status") == "CORRUPT" for r in records)
    any_fail = any(r.get("status") == "FAIL" for r in records)

    if any_hard or any_missing or any_corrupt or any_fail:
        overall = "FAIL"
    elif any(r.get("status") == "WARN" for r in records):
        overall = "WARN"
    elif records:
        overall = "PASS"
    else:
        overall = "EMPTY"

    args.out_root.mkdir(parents=True, exist_ok=True)
    health_json_path = args.out_root / "pipeline_health.json"
    health_md_path = args.out_root / "pipeline_health.md"
    health_json_path.write_text(json.dumps({
        "generated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "overall_status": overall,
        "n_steps": len(records),
        "records": records,
    }, indent=2, sort_keys=True) + "\n")
    health_md_path.write_text(_render_health_md(records, overall))

    print(f"[gatekeeper] overall status: {overall}")
    print(f"[gatekeeper] steps: {len(records)}")
    print(f"[gatekeeper] health JSON: {health_json_path.relative_to(REPO_ROOT)}")
    print(f"[gatekeeper] health MD:   {health_md_path.relative_to(REPO_ROOT)}")

    return 0 if overall in ("PASS", "EMPTY", "WARN") else 1


if __name__ == "__main__":
    raise SystemExit(main())
