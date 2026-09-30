#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from validate_archetypes import validate_variant_dir

REPS = 500
TRUTH_MULTIPLIER = 2
PROFILE_A_ANCHORS = (
    "S1_row_1_pdf_hypothetical",
    "S1_row_2_pdf_hypothetical",
    "S1_row_3_pdf_hypothetical",
    "S3_row_S4_pdf_hypothetical",
    "S3_row_S6_pdf_hypothetical",
    "S3_row_S9_pdf_hypothetical",
    "S4_row_S10_95ci_pdf_hypothetical",
    "S4_row_S12_95ci_pdf_hypothetical",
    "S4_row_S13_95ci_pdf_hypothetical",
)
PROFILE_COUNTS = {
    "profile_a": {"conditions": 16, "rows": 16},
    "profile_b": {"conditions": 432, "rows": 432},
    "profile_c1": {"conditions": 21, "rows": 42},
    "profile_c2": {"conditions": 112, "rows": 224},
    "saturation": {"conditions": 30, "rows": 60},
    "profile_s13": {"conditions": 71, "rows": 142},
}
SYNTHETIC_FIELDNAMES = [
    "condition_index",
    "condition_id",
    "profile",
    "subprofile",
    "source",
    "method",
    "N1",
    "N2",
    "n",
    "f",
    "r",
    "true_or",
    "association_target_or",
    "nonassociation_boundary_or",
    "ci_dampening",
]
PROFILE_F_N_GRID = (1_000, 10_000, 100_000)
PROFILE_F_R_GRID = (0.1, 0.2, 0.5)
PROFILE_F_F_GRID = (0.01, 0.02, 0.03, 0.05, 0.08, 0.12)
PROFILE_F_TRUE_OR_GRID = (0.5, 0.85, 1.0, 1.2, 1.5, 2.0, 3.0, 5.0)


def _load_variants(variant_dir: Path) -> list[dict[str, Any]]:
    variants: list[dict[str, Any]] = []
    for path in sorted(variant_dir.glob("*.yaml")):
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise SystemExit(f"{path}: YAML root must be a mapping")
        representative = payload.get("representative") or {}
        derived = representative.get("derived") or {}
        variants.append(
            {
                "variant_id": str(payload.get("variant_id") or path.stem),
                "path": path.as_posix(),
                "gene": payload.get("gene"),
                "consequence": payload.get("consequence"),
                "placeholder": bool(payload.get("placeholder")),
                "a": derived.get("a"),
                "b": derived.get("b"),
                "c": derived.get("c"),
                "d": derived.get("d"),
                "n": derived.get("n"),
            }
        )
    return variants


def _condition_rows(variants: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    condition_index = 0

    core = [item for item in variants if item["variant_id"] != "V7_PTV_S13_like"]
    v7 = next(item for item in variants if item["variant_id"] == "V7_PTV_S13_like")
    for item in core:
        condition_index += 1
        rows.append({"condition_id": f"A_core_{item['variant_id']}", "profile": "profile_a", "subprofile": "core", "source": item["variant_id"], "condition_index": condition_index})
    for anchor in PROFILE_A_ANCHORS:
        condition_index += 1
        rows.append({"condition_id": f"A_anchor_{anchor}", "profile": "profile_a", "subprofile": "pdf_anchor", "source": anchor, "condition_index": condition_index})
    condition_index += 1
    rows.append({"condition_id": "A_core_V7_PTV_S13_like", "profile": "profile_a", "subprofile": "s13_anchor", "source": v7["variant_id"], "condition_index": condition_index})

    b_axes = ("B1_fixed_carrier_count", "B2_fixed_prevalence")
    for axis in b_axes:
        for variant in variants[:6]:
            for n_level in range(1, 7):
                for x_level in range(1, 7):
                    condition_index += 1
                    rows.append({"condition_id": f"{axis}_{variant['variant_id']}_n{n_level}_x{x_level}", "profile": "profile_b", "subprofile": axis, "source": variant["variant_id"], "condition_index": condition_index})

    for i in range(1, 22):
        condition_index += 1
        rows.append({"condition_id": f"C1_anchor_sensitivity_{i:02d}", "profile": "profile_c1", "subprofile": "anchor_sensitivity", "source": "representative_grid", "condition_index": condition_index})

    for i in range(1, 113):
        condition_index += 1
        rows.append({"condition_id": f"C2_cutpoint_neighborhood_{i:03d}", "profile": "profile_c2", "subprofile": "cutpoint_neighborhood", "source": "representative_grid", "condition_index": condition_index})

    for i in range(1, 31):
        condition_index += 1
        rows.append({"condition_id": f"SAT_carrier_saturation_{i:02d}", "profile": "saturation", "subprofile": "carrier_saturation", "source": "representative_grid", "condition_index": condition_index})

    af_levels = range(1, 8)
    or_levels = range(1, 11)
    for af_level in af_levels:
        for or_level in or_levels:
            condition_index += 1
            rows.append({"condition_id": f"S13_af{af_level}_or{or_level}", "profile": "profile_s13", "subprofile": "ptv_grid", "source": v7["variant_id"], "condition_index": condition_index})
    condition_index += 1
    rows.append({"condition_id": "S13_anchor_V7_PTV_S13_like", "profile": "profile_s13", "subprofile": "ptv_anchor", "source": v7["variant_id"], "condition_index": condition_index})

    return rows


def _output_rows(condition_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    method_dimension_profiles = {"profile_c1", "profile_c2", "saturation", "profile_s13"}
    for item in condition_rows:
        if item["profile"] in method_dimension_profiles:
            for method in ("C", "D"):
                rows.append({**item, "method": method})
        else:
            rows.append({**item, "method": "parallel_C_D_columns"})
    return rows


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["condition_index", "condition_id", "profile", "subprofile", "source", "method"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _write_synthetic_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SYNTHETIC_FIELDNAMES)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in SYNTHETIC_FIELDNAMES})


def _synthetic_row(
    *,
    condition_index: int,
    condition_id: str,
    profile: str,
    subprofile: str,
    source: str,
    N: int,
    r: float,
    f: float,
    true_or: float,
    association_target_or: float = 4.0,
    nonassociation_boundary_or: float = 1.0,
    ci_dampening: float = 95.0,
) -> dict[str, Any]:
    N1 = max(1, min(N - 1, int(round(N * r))))
    N2 = N - N1
    n = max(1, min(N - 2, int(round(N * f))))
    return {
        "condition_index": condition_index,
        "condition_id": condition_id,
        "profile": profile,
        "subprofile": subprofile,
        "source": source,
        "method": "parallel_C_D_columns",
        "N1": N1,
        "N2": N2,
        "n": n,
        "f": float(f),
        "r": float(N1 / N),
        "true_or": float(true_or),
        "association_target_or": float(association_target_or),
        "nonassociation_boundary_or": float(nonassociation_boundary_or),
        "ci_dampening": float(ci_dampening),
    }


def _profile_d_rows(weakness_map: Path) -> list[dict[str, Any]]:
    if not weakness_map.exists():
        raise SystemExit(f"missing weakness map for profile_d planning: {weakness_map}")
    df = pd.read_parquet(weakness_map)
    null = df[(df["status"] == "ok") & np.isclose(df["true_or"].astype(float), 1.0)].copy()
    primary = null[null["zone"].isin(["HIGH", "MODERATE"])].copy()
    quiet = null[null["zone"] == "QUIET"].copy()
    quiet = quiet.sort_values(["N", "r", "f"]).iloc[:: max(1, len(quiet) // 60)].head(60)
    selected = pd.concat([primary, quiet], ignore_index=True)
    selected = selected.sort_values(["zone", "N", "r", "f"]).reset_index(drop=True)
    rows: list[dict[str, Any]] = []
    for index, row in selected.iterrows():
        zone = str(row["zone"]).lower()
        rows.append(
            _synthetic_row(
                condition_index=index + 1,
                condition_id=(
                    f"D_{zone}_N{int(row.N)}_r{float(row.r):g}_f{float(row.f):g}"
                ),
                profile="profile_d",
                subprofile=f"null_calibration_{zone}",
                source="exp014_weakness_map",
                N=int(row.N),
                r=float(row.r),
                f=float(row.f),
                true_or=1.0,
            )
        )
    return rows


def _profile_f_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    condition_index = 0
    for N in PROFILE_F_N_GRID:
        for r in PROFILE_F_R_GRID:
            for f in PROFILE_F_F_GRID:
                for true_or in PROFILE_F_TRUE_OR_GRID:
                    condition_index += 1
                    rows.append(
                        _synthetic_row(
                            condition_index=condition_index,
                            condition_id=(
                                f"F_N{N}_r{r:g}_f{f:g}_or{true_or:g}"
                            ),
                            profile="profile_f",
                            subprofile="common_variant_ceiling",
                            source="synthetic_common_variant_grid",
                            N=N,
                            r=r,
                            f=f,
                            true_or=true_or,
                        )
                    )
    return rows


def _write_synthetic_plan(
    *,
    profile: str,
    rows: list[dict[str, Any]],
    out_dir: Path,
    validation: Any | None = None,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_synthetic_csv(out_dir / "condition_plan.csv", [{**row, "method": ""} for row in rows])
    _write_synthetic_csv(out_dir / "output_row_plan.csv", rows)
    _write_synthetic_csv(out_dir / "plan.csv", rows)
    if validation is not None:
        (out_dir / "archetype_validation.json").write_text(
            json.dumps(validation.to_dict(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    summary = {
        "status": "PASS",
        "profile": profile,
        "profile_counts": {profile: {"conditions": len(rows), "rows": len(rows)}},
        "condition_count": len(rows),
        "output_row_count": len(rows),
        "truth_axis": "on",
        "reps": REPS,
        "simulated_dataset_count_before_escalation": TRUTH_MULTIPLIER * len(rows) * REPS,
        "synthetic_profile": True,
    }
    (out_dir / "profile_plan_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "README.md").write_text(
        f"# PS4-LR {profile} synthetic plan\n\n"
        f"Plan status: {summary['status']}\n\n"
        f"Conditions: {len(rows)}\n\n"
        f"Output rows: {len(rows)}\n\n"
        f"Simulated datasets before escalation: {summary['simulated_dataset_count_before_escalation']}\n",
        encoding="utf-8",
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Plan the PS4-LR Tier 1 profile run without launching simulations.")
    parser.add_argument("--variant-dir", type=Path, default=Path("artifacts/source/variants"))
    parser.add_argument("--out-dir", type=Path, default=Path("runs/tier1_preflight"))
    parser.add_argument(
        "--profile",
        choices=("preflight", "profile_d", "profile_f"),
        default="preflight",
    )
    parser.add_argument("--weakness-map", type=Path, default=Path("artifacts/source/profile_run/weakness_map.parquet"))
    args = parser.parse_args()

    validation = validate_variant_dir(args.variant_dir, mode="loose")
    if validation.status != "PASS":
        raise SystemExit("loose archetype validation failed; see archetype_validation.json")

    if args.profile == "profile_d":
        summary = _write_synthetic_plan(
            profile="profile_d",
            rows=_profile_d_rows(args.weakness_map),
            out_dir=args.out_dir,
            validation=validation,
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.profile == "profile_f":
        summary = _write_synthetic_plan(
            profile="profile_f",
            rows=_profile_f_rows(),
            out_dir=args.out_dir,
            validation=validation,
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0

    variants = _load_variants(args.variant_dir)
    condition_rows = _condition_rows(variants)
    output_rows = _output_rows(condition_rows)

    profile_summary: dict[str, dict[str, int]] = {}
    for profile in PROFILE_COUNTS:
        profile_conditions = sum(1 for row in condition_rows if row["profile"] == profile)
        profile_outputs = sum(1 for row in output_rows if row["profile"] == profile)
        profile_summary[profile] = {"conditions": profile_conditions, "rows": profile_outputs}

    errors: list[str] = []
    for profile, expected in PROFILE_COUNTS.items():
        if profile_summary[profile] != expected:
            errors.append(f"{profile}: observed {profile_summary[profile]}, expected {expected}")
    if sum(item["conditions"] for item in profile_summary.values()) != 682:
        errors.append("total condition count is not 682")
    if len(output_rows) != 916:
        errors.append("total output row count is not 916")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(args.out_dir / "condition_plan.csv", [{**row, "method": ""} for row in condition_rows])
    _write_csv(args.out_dir / "output_row_plan.csv", output_rows)
    (args.out_dir / "archetype_validation.json").write_text(json.dumps(validation.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")

    summary = {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "profile_counts": profile_summary,
        "condition_count": len(condition_rows),
        "output_row_count": len(output_rows),
        "truth_axis": "on",
        "reps": REPS,
        "simulated_dataset_count_before_escalation": TRUTH_MULTIPLIER * len(condition_rows) * REPS,
        "placeholder_count": validation.placeholder_count,
        "launch_ready": validation.launch_ready,
        "tier1_real_blocked_reason": "placeholder archetypes present" if validation.placeholder_count else None,
        "profile_a_count_resolution": "Profile A uses six core archetypes, three S1 anchors, three S3 anchors, three S4 95% CI anchors, and V7 to reach 16 conditions; this is retained as profile-run planning metadata.",
    }
    (args.out_dir / "profile_plan_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (args.out_dir / "README.md").write_text(
        "# PS4-LR profile run preflight\n\n"
        f"Status: {summary['status']}\n\n"
        f"Conditions: {len(condition_rows)}\n\n"
        f"Output rows: {len(output_rows)}\n\n"
        f"Simulated datasets before escalation: {summary['simulated_dataset_count_before_escalation']}\n\n"
        "Tier 1 real output is blocked while placeholder archetypes remain.\n",
        encoding="utf-8",
    )

    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
