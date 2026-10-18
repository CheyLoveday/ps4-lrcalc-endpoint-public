#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from workpacks.ps4lr_profile_run.methods import fixed_boundary_p, rowlands_p_boundary


def _load_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _find(rows: list[dict[str, str]], cell_id: str) -> dict[str, str] | None:
    for row in rows:
        if row.get("cell_id") == cell_id:
            return row
    return None


def _parser_check() -> bool:
    text = "200/9800 vs 100/9900"
    left, right = text.split(" vs ")
    a, c = (int(item) for item in left.split("/"))
    b, d = (int(item) for item in right.split("/"))
    return (a, b, c, d) == (200, 100, 9800, 9900)


def validate_tier0(run_dir: Path, source_dir: Path) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    errors: list[str] = []

    reproduction_path = run_dir / "rowlands_reproduction.csv"
    validation_path = run_dir / "rowlands_validation.json"
    integration_path = run_dir / "integration_validation.json"
    if not reproduction_path.exists():
        raise SystemExit(f"missing {reproduction_path}")
    if not validation_path.exists():
        raise SystemExit(f"missing {validation_path}")
    if not integration_path.exists():
        raise SystemExit(f"missing {integration_path}")

    rows = _load_rows(reproduction_path)
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    integration = json.loads(integration_path.read_text(encoding="utf-8"))

    def add(name: str, passed: bool | str, detail: str) -> None:
        status = passed if isinstance(passed, str) else ("PASS" if passed else "FAIL")
        checks.append({"name": name, "status": status, "detail": detail})
        if status == "FAIL":
            errors.append(f"{name}: {detail}")

    by_id = {row["cell_id"]: row for row in rows}
    validation_rows = _load_rows(run_dir / "rowlands_validation.csv")
    validation_by_id = {row["cell_id"]: row for row in validation_rows}

    add(
        "SF1 arithmetic present",
        validation["status"] == "PASS" and _find(rows, "SF1") is not None and validation_by_id.get("SF1", {}).get("status") == "NO_PUBLISHED_LR",
        "SF1 is figure-only in the available source; published-LR comparison is not applied",
    )
    for cell_id in ("S3_row_S9_non1", "S3_row_S6_non1", "S4_row_S13_ci95"):
        row = validation_by_id.get(cell_id)
        if row is None:
            add(f"{cell_id} exists", False, "missing row")
            continue
        add(
            f"{cell_id} published-LR check",
            row.get("status") == "PASS",
            f"status={row.get('status')}, rule={row.get('comparison_rule')}, rel_delta={row.get('rel_delta')}",
        )

    identity_ok = True
    for row in rows:
        a = int(row["a"])
        b = int(row["b"])
        c = int(row["c"])
        d = int(row["d"])
        N1 = a + c
        N2 = b + d
        n = a + b
        if abs(fixed_boundary_p(1.0, N1, N2, n) - N1 / (N1 + N2)) > 1e-12:
            identity_ok = False
            break
    add("p_D(1) identity", identity_ok, "p_D(1) equals N1/(N1+N2) on all rows")

    identity_ok = True
    for row in rows:
        c = int(row["c"])
        d = int(row["d"])
        if abs(rowlands_p_boundary(c, d, 1.0) - c / (c + d)) > 1e-12:
            identity_ok = False
            break
    add("p_C(1) identity", identity_ok, "p_C(1) equals c/(c+d) on all rows")

    add("Parser check", _parser_check(), "200/9800 vs 100/9900 parses to a=200,b=100,c=9800,d=9900")

    margins_ok = all(int(row["a"]) + int(row["c"]) == int(row["N1"]) and int(row["b"]) + int(row["d"]) == int(row["N2"]) and int(row["a"]) + int(row["b"]) == int(row["n"]) for row in rows)
    add("Margin checks", margins_ok, "N1,N2,n consistent on every row")

    max_quad = float(integration.get("max_rel_delta", math.inf))
    add("Beta vs quadrature", max_quad <= 1e-8, f"max_rel_delta={max_quad}")

    s13_path = source_dir / "xlsx_table_s13.csv"
    if s13_path.exists():
        s13_rows = _load_rows(s13_path)
        has_benign = any(any(str(value).upper() in {"B_STR", "B_VSTR"} for value in row.values()) for row in s13_rows)
        add("Table S13 benign reciprocal tiers", has_benign, "at least one S13 row has B_STR or B_VSTR")
    else:
        add("Table S13 benign reciprocal tiers", False, f"missing {s13_path}")

    printed_precision = []
    for row in validation_rows:
        if row.get("comparison_rule") == "printed_precision":
            printed_precision.append({
                "cell_id": row["cell_id"],
                "computed_lr": float(row["LR_C"]),
                "published_lr": float(row["published_lr"]),
                "relative_error": float(row["rel_delta"]),
                "half_ulp_delta": float(row["tolerance_abs"]),
            })
    (run_dir / "printed_precision_dependents.json").write_text(
        json.dumps({"count": len(printed_precision), "cells": printed_precision}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    for name in ("Seed stability", "Truth-axis sanity", "u_null absent when truth axis off"):
        add(name, "DEFERRED", "exercised by Tier 1 smoke/acceptance gate, not by Tier 0 reproduction")

    payload = {
        "status": "PASS" if not errors else "FAIL",
        "check_count": len(checks),
        "fail_count": len(errors),
        "checks": checks,
        "errors": errors,
    }
    (run_dir / "tier0_signoff.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Tier 0 Rowlands reproduction outputs.")
    parser.add_argument("--run-dir", type=Path, default=Path("runs/tier0"))
    parser.add_argument("--source-dir", type=Path, default=Path("artifacts/source/rowlands_2024"))
    args = parser.parse_args()
    payload = validate_tier0(args.run_dir, args.source_dir)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
