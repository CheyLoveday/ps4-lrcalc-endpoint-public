#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from validate_archetypes import validate_variant_dir

EXPECTED_ROWS = {
    "profile_a": 16,
    "profile_b": 432,
    "profile_c1": 42,
    "profile_c2": 224,
    "saturation": 60,
    "profile_s13": 142,
}


def _add(checks: list[dict[str, Any]], errors: list[str], name: str, status: str | bool, detail: str) -> None:
    resolved = status if isinstance(status, str) else ("PASS" if status else "FAIL")
    checks.append({"name": name, "status": resolved, "detail": detail})
    if resolved == "FAIL":
        errors.append(f"{name}: {detail}")


def _read_plan_counts(plan_path: Path | None) -> tuple[int | None, dict[str, int] | None, int | None]:
    if plan_path is None or not plan_path.exists():
        return None, None, None
    with plan_path.open("r", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        return 0, {}, 0
    return (
        len(rows),
        dict(Counter(str(row["profile"]) for row in rows)),
        len({int(row["condition_index"]) for row in rows}),
    )


def acceptance_gate(run_dir: Path, variant_dir: Path, mode: str, plan_path: Path | None = None) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    errors: list[str] = []
    manifest_path = run_dir / "run_manifest.json"
    combined_path = run_dir / "combined.parquet"
    queue_path = run_dir / "escalation_queue.json"

    _add(checks, errors, "manifest exists", manifest_path.exists(), manifest_path.as_posix())
    _add(checks, errors, "combined parquet exists", combined_path.exists(), combined_path.as_posix())
    _add(checks, errors, "escalation queue exists", queue_path.exists(), queue_path.as_posix())
    if errors:
        payload = {"status": "FAIL", "mode": mode, "checks": checks, "errors": errors}
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "signoff.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return payload

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    df = pd.read_parquet(combined_path)
    queue = json.loads(queue_path.read_text(encoding="utf-8"))
    loose = validate_variant_dir(variant_dir, mode="loose")
    strict = validate_variant_dir(variant_dir, mode="strict")
    plan_row_count, plan_profile_counts, plan_condition_count = _read_plan_counts(plan_path)

    expected_row_count = int(
        plan_row_count
        if plan_row_count is not None
        else manifest.get("combined_row_count", 916)
    )
    expected_profile_counts = (
        plan_profile_counts
        if plan_profile_counts is not None
        else manifest.get("profile_row_counts", EXPECTED_ROWS)
    )

    _add(
        checks,
        errors,
        "combined row count",
        len(df) == expected_row_count,
        f"observed={len(df)} expected={expected_row_count}",
    )
    for profile, expected in expected_profile_counts.items():
        observed = int((df["profile"] == profile).sum())
        _add(checks, errors, f"{profile} row count", observed == expected, f"observed={observed} expected={expected}")
    _add(checks, errors, "truth axis on", manifest.get("truth_axis") == "on", str(manifest.get("truth_axis")))
    condition_count = int(
        plan_condition_count
        if plan_condition_count is not None
        else manifest.get("condition_count", df["condition_index"].nunique())
    )
    expected_simulated = 2 * condition_count * int(manifest.get("reps", 500))
    _add(
        checks,
        errors,
        "simulated dataset accounting",
        manifest.get("simulated_dataset_count_before_escalation") == expected_simulated,
        f"observed={manifest.get("simulated_dataset_count_before_escalation")} expected={expected_simulated}",
    )
    _add(checks, errors, "escalation queue schema", queue.get("flagged_condition_count") == len(queue.get("conditions", [])), json.dumps({"flagged": queue.get("flagged_condition_count"), "conditions": len(queue.get("conditions", []))}, sort_keys=True))
    flagged_indices = {int(item["condition_index"]) for item in queue.get("conditions", [])}
    if mode == "synthetic":
        _add(
            checks,
            errors,
            "flagged cells escalated",
            True,
            f"synthetic first-pass queue size={len(flagged_indices)}; escalation not required",
        )
    elif flagged_indices:
        escalated = set(int(x) for x in df[df["condition_index"].isin(flagged_indices) & (df["replicates"] >= 2000)]["condition_index"].unique())
        _add(checks, errors, "flagged cells escalated", escalated == flagged_indices, f"flagged={len(flagged_indices)} escalated={len(escalated)}")
    else:
        _add(checks, errors, "flagged cells escalated", True, "queue empty")

    if mode == "smoke":
        _add(checks, errors, "smoke mode true", manifest.get("smoke_mode") is True, str(manifest.get("smoke_mode")))
        _add(checks, errors, "placeholder list present", len(manifest.get("placeholder_archetypes", [])) == loose.placeholder_count == 7, str(manifest.get("placeholder_archetypes")))
        _add(checks, errors, "loose archetype validation", loose.status == "PASS", loose.status)
        _add(checks, errors, "real tier1 not written", not Path("runs/tier1/combined.parquet").exists(), "runs/tier1/combined.parquet must not exist during placeholder smoke")
    elif mode == "exploratory":
        _add(checks, errors, "exploratory mode true", manifest.get("exploratory") is True, str(manifest.get("exploratory")))
        _add(checks, errors, "forced placeholder true", manifest.get("forced_placeholder") is True, str(manifest.get("forced_placeholder")))
        _add(checks, errors, "per-row exploratory stamp", bool((df["exploratory"] == True).all()), "all rows must carry exploratory=true")
        _add(checks, errors, "smoke scaffold false", bool((df["smoke_scaffold"] == False).all()), "exploratory rows must not be smoke stubs")
        _add(checks, errors, "loose archetype validation", loose.status == "PASS", loose.status)
        _add(checks, errors, "strict archetype validation", "EXPECTED_FAIL" if strict.status == "FAIL" else "FAIL", "placeholder archetypes intentionally fail strict validation in exploratory mode")
        _add(checks, errors, "placeholder firewall", "EXPECTED_FAIL" if loose.placeholder_count else "FAIL", f"placeholder_count={loose.placeholder_count}; exploratory mode records but allows this")
        _add(checks, errors, "real tier1 not written", not Path("runs/tier1/combined.parquet").exists(), "runs/tier1/combined.parquet must not exist during exploratory placeholder run")
    elif mode == "synthetic":
        _add(checks, errors, "smoke mode false", manifest.get("smoke_mode") is False, str(manifest.get("smoke_mode")))
        _add(checks, errors, "exploratory false", manifest.get("exploratory") is False, str(manifest.get("exploratory")))
        _add(checks, errors, "synthetic profiles only", set(df["profile"].unique()) <= {"profile_d", "profile_f"}, str(sorted(df["profile"].unique())))
        _add(checks, errors, "no smoke scaffold rows", bool((df["smoke_scaffold"] == False).all()), "synthetic rows must not be smoke stubs")
    else:
        _add(checks, errors, "smoke mode false", manifest.get("smoke_mode") is False, str(manifest.get("smoke_mode")))
        _add(checks, errors, "exploratory false", manifest.get("exploratory") is False, str(manifest.get("exploratory")))
        _add(checks, errors, "strict archetype validation", strict.status == "PASS", strict.status)
        _add(checks, errors, "no placeholder archetypes", strict.placeholder_count == 0, str(strict.placeholder_count))
        _add(checks, errors, "no smoke scaffold rows", bool((df["smoke_scaffold"] == False).all()), "all rows must be real")

    payload = {
        "status": "PASS" if not errors else "FAIL",
        "mode": mode,
        "check_count": len(checks),
        "fail_count": len(errors),
        "expected_fail_count": sum(1 for check in checks if check["status"] == "EXPECTED_FAIL"),
        "checks": checks,
        "errors": errors,
    }
    (run_dir / "signoff.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Run PS4-LR profile acceptance gate.")
    parser.add_argument("--run-dir", type=Path, default=Path("runs/tier1_smoke"))
    parser.add_argument("--variant-dir", type=Path, default=Path("artifacts/source/variants"))
    parser.add_argument("--mode", choices=("smoke", "real", "exploratory", "synthetic"), default="smoke")
    parser.add_argument("--exploratory", action="store_true")
    parser.add_argument("--plan", type=Path, default=None)
    args = parser.parse_args()
    mode = "exploratory" if args.exploratory else args.mode
    payload = acceptance_gate(args.run_dir, args.variant_dir, mode, args.plan)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
