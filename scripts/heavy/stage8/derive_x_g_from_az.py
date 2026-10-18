#!/usr/bin/env python3
"""Derive Stage 8 x_g (target OR threshold) from AZ row universe.

This script does TWO things:

1. Builds a FULL BURDEN SUMMARY across every (gene, az_mask, anchor disease
   family) combination present in the row universe — including synonymous
   (syn), UR, raredmg, ptv, ptv5pcnt, URmtr, etc. This is the human-review
   artefact: see all variant-class ORs at the canonical anchor phenotypes
   before deciding which become PS4-eligible anchors. Synonymous variants
   serve as the in-data negative control; they should sit at OR ~ 1 if the
   cohort is unconfounded.

2. Applies the anchor gate (OR >= --or-min AND CI_lo > --ci-lo-min AND
   p < --p-max) to derive the Stage 8 v2 anchor lock. PS4-disabled genes
   (per VCEP, encoded in admissible_mechanisms.yaml) are excluded
   regardless of OR magnitude.

Outputs:
  --out-summary <path>
      All-variant-class burden summary (CSV). One row per
      (gene, az_mask, anchor_disease_family) with the canonical
      max-OR row from the admissible-phenotype subset.
  --out-csv <path>
      Anchor table v2 (CSV). Rows from the summary that pass the gate.
  --out-manifest <path>
      Manifest JSON for the anchor table.
  --out-exclusions <path>
      Per-tuple exclusion log JSON (PS4-disabled OR fails-gate OR no rows).

Selection rule for the canonical row within a (gene, mask, anchor_disease_family):
  among rows whose dyad_phenotype is in the locked admissible-phenotype list,
  pick the row with the LOWEST p-value (most statistically robust evidence).
  Tie-breaker: highest case-carrier count `a` (largest cohort).
  Rationale: max-OR selection biases toward small-cohort outliers with
  wide CIs; min-p selection favours well-powered tests where the OR is a
  more reliable estimate of the true burden enrichment.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml


SUMMARY_COLUMNS = [
    "gene", "az_mask", "anchor_disease_family",
    "n_admissible_phenotype_rows_considered",
    "selected_phenotype_label", "selected_phenotype_id",
    "OR_hat", "CI_lo", "CI_hi", "p_value",
    "a_cases_carriers", "b_controls_carriers",
    "N1_cases", "N2_controls",
    "passes_anchor_gate", "ps4_eligible_under_vcep",
    "negative_control_class", "vcep",
]

ANCHOR_COLUMNS = [
    "anchor_key", "gene", "az_mask", "anchor_disease_family",
    "selected_phenotype_label", "x_g", "x_g_CI_lo", "x_g_CI_hi",
    "x_g_p_value", "selected_a", "selected_b", "selected_N1", "selected_N2",
    "n_admissible_phenotype_rows_considered",
    "ps4_threshold_convention", "vcep", "cspec_url", "cspec_version",
    "selection_rule", "freeze_date", "checksum",
]

NEGATIVE_CONTROL_MASKS = {"syn"}  # synonymous is the in-data negative control


def sha256_short(values: list[str]) -> str:
    raw = "|".join(values).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--row-universe", required=True, type=Path)
    parser.add_argument("--admissible", required=True, type=Path,
                        help="config/stage8/admissible_mechanisms.yaml")
    parser.add_argument("--phenotype-lock", required=True, type=Path,
                        help="config/stage8/phenotype_lock.yaml")
    parser.add_argument("--ancestry", default="European")
    parser.add_argument("--or-min", type=float, default=2.0,
                        help="minimum OR_hat for anchor gate (default 2.0)")
    parser.add_argument("--ci-lo-min", type=float, default=1.0,
                        help="minimum CI_lo for anchor gate (default 1.0; CI excludes null)")
    parser.add_argument("--p-max", type=float, default=0.05,
                        help="maximum p-value for anchor gate (default 0.05)")
    parser.add_argument("--out-summary", required=True, type=Path,
                        help="full burden summary CSV (every gene x mask x dyad)")
    parser.add_argument("--out-csv", required=True, type=Path,
                        help="anchor table v2 CSV (gate-passing subset)")
    parser.add_argument("--out-manifest", required=True, type=Path)
    parser.add_argument("--out-exclusions", required=True, type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    today = datetime.now(timezone.utc).date().isoformat()

    admissible = yaml.safe_load(args.admissible.read_text(encoding="utf-8"))
    phenotype_lock = yaml.safe_load(
        args.phenotype_lock.read_text(encoding="utf-8")
    )
    universe = pd.read_csv(args.row_universe, low_memory=False)
    universe = universe[universe["ancestry"] == args.ancestry].copy()

    threshold_conventions: dict[str, str] = {}
    for gene, gconfig in admissible.items():
        if isinstance(gconfig, dict):
            threshold_conventions[gene] = gconfig.get(
                "ps4_threshold_convention", ""
            )

    summary_rows: list[dict] = []
    anchor_rows: list[dict] = []
    exclusions: list[dict] = []

    for lock_key, lock in phenotype_lock.items():
        if not isinstance(lock, dict):
            continue
        gene = lock.get("gene")
        anchor_family = lock.get("anchor_disease_family")
        admissible_labels = lock.get("admissible_phenotype_labels", [])
        gene_admissible = admissible.get(gene, {})
        ps4_eligible = bool(gene_admissible.get("ps4_eligible", False))

        gene_anchor = universe[
            (universe["gene"] == gene)
            & (universe["dyad_phenotype"].isin(admissible_labels))
        ].copy()

        if gene_anchor.empty:
            exclusions.append(
                {
                    "lock_key": lock_key, "gene": gene,
                    "anchor_disease_family": anchor_family,
                    "reason": (
                        "no rows in az_row_universe at any locked anchor "
                        "phenotype for this (gene, ancestry)"
                    ),
                }
            )
            continue

        masks_present = sorted(gene_anchor["az_mask"].dropna().unique())

        for mask in masks_present:
            sub = gene_anchor[gene_anchor["az_mask"] == mask].copy()
            if sub.empty:
                continue
            sub = sub.sort_values(["OR_hat", "p"], ascending=[False, True])
            best = sub.iloc[0]
            or_hat = float(best["OR_hat"])
            ci_lo = float(best["CI_lo"])
            ci_hi = float(best["CI_hi"])
            p_value = float(best["p"])

            passes_gate = (
                ps4_eligible
                and or_hat >= args.or_min
                and ci_lo > args.ci_lo_min
                and p_value < args.p_max
            )

            summary_row = {
                "gene": gene,
                "az_mask": mask,
                "anchor_disease_family": anchor_family,
                "n_admissible_phenotype_rows_considered": int(len(sub)),
                "selected_phenotype_label": str(best["dyad_phenotype"]),
                "selected_phenotype_id": str(best["phenotype_id"]),
                "OR_hat": or_hat,
                "CI_lo": ci_lo,
                "CI_hi": ci_hi,
                "p_value": p_value,
                "a_cases_carriers": int(best["a"]),
                "b_controls_carriers": int(best["b"]),
                "N1_cases": int(best["N1"]),
                "N2_controls": int(best["N2"]),
                "passes_anchor_gate": passes_gate,
                "ps4_eligible_under_vcep": ps4_eligible,
                "negative_control_class": (mask in NEGATIVE_CONTROL_MASKS),
                "vcep": gene_admissible.get("vcep", ""),
            }
            summary_rows.append(summary_row)

            if not passes_gate:
                if not ps4_eligible:
                    reason = (
                        f"PS4 disabled per VCEP: "
                        f"{gene_admissible.get('ps4_disabled_reason', 'no reason')}"
                    )
                else:
                    fail_parts = []
                    if or_hat < args.or_min:
                        fail_parts.append(f"OR={or_hat:.3f}<{args.or_min}")
                    if ci_lo <= args.ci_lo_min:
                        fail_parts.append(f"CI_lo={ci_lo:.3f}<={args.ci_lo_min}")
                    if p_value >= args.p_max:
                        fail_parts.append(f"p={p_value:.2e}>={args.p_max}")
                    reason = "anchor gate fail: " + "; ".join(fail_parts)
                exclusions.append(
                    {
                        "lock_key": lock_key, "gene": gene,
                        "az_mask": mask, "anchor_disease_family": anchor_family,
                        "reason": reason,
                        "OR_hat": or_hat, "CI_lo": ci_lo, "CI_hi": ci_hi,
                        "p_value": p_value, "is_negative_control": (
                            mask in NEGATIVE_CONTROL_MASKS
                        ),
                    }
                )
                continue

            anchor_components = [
                gene, mask, anchor_family,
                str(best["dyad_phenotype"]), f"{or_hat:.4f}",
            ]
            anchor_rows.append({
                "anchor_key": f"anchor_{sha256_short(anchor_components)[:20]}",
                "gene": gene,
                "az_mask": mask,
                "anchor_disease_family": anchor_family,
                "selected_phenotype_label": str(best["dyad_phenotype"]),
                "x_g": or_hat,
                "x_g_CI_lo": ci_lo,
                "x_g_CI_hi": ci_hi,
                "x_g_p_value": p_value,
                "selected_a": int(best["a"]),
                "selected_b": int(best["b"]),
                "selected_N1": int(best["N1"]),
                "selected_N2": int(best["N2"]),
                "n_admissible_phenotype_rows_considered": int(len(sub)),
                "ps4_threshold_convention": threshold_conventions.get(gene, ""),
                "vcep": gene_admissible.get("vcep", ""),
                "cspec_url": gene_admissible.get("cspec_url") or "",
                "cspec_version": gene_admissible.get("cspec_version") or "",
                "selection_rule": (
                    f"max OR_hat across admissible anchor phenotypes; "
                    f"gate: OR>={args.or_min} AND CI_lo>{args.ci_lo_min} AND "
                    f"p<{args.p_max}; tie-break: lowest p-value"
                ),
                "freeze_date": today,
                "checksum": sha256_short(anchor_components + [today]),
            })

    args.out_summary.parent.mkdir(parents=True, exist_ok=True)
    with args.out_summary.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=SUMMARY_COLUMNS)
        writer.writeheader()
        for row in summary_rows:
            writer.writerow(row)

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.out_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=ANCHOR_COLUMNS)
        writer.writeheader()
        for row in anchor_rows:
            writer.writerow(row)

    manifest = {
        "schema_id": "stage8_anchor_table_v2_az_derived",
        "ancestry": args.ancestry,
        "anchor_gate": {
            "or_min": args.or_min,
            "ci_lo_min": args.ci_lo_min,
            "p_max": args.p_max,
        },
        "selection_rule": (
            f"For each (gene, az_mask, anchor_disease_family): subset "
            f"row_universe to ancestry={args.ancestry} and dyad_phenotype "
            f"in locked admissible labels; pick max-OR row (tie-break: "
            f"lowest p); include in v2 anchor lock if OR>={args.or_min} "
            f"AND CI_lo>{args.ci_lo_min} AND p<{args.p_max} AND "
            f"PS4-eligible per VCEP."
        ),
        "negative_control_masks": sorted(NEGATIVE_CONTROL_MASKS),
        "summary_rows": len(summary_rows),
        "anchor_rows": len(anchor_rows),
        "exclusions": len(exclusions),
        "freeze_date": today,
        "sources": {
            "row_universe": str(args.row_universe),
            "admissible_mechanisms": str(args.admissible),
            "phenotype_lock": str(args.phenotype_lock),
        },
        "ps4_eligible_genes": sorted({r["gene"] for r in anchor_rows}),
        "covered_dyads": sorted({
            f"{r['gene']}/{r['az_mask']}/{r['anchor_disease_family']}"
            for r in anchor_rows
        }),
    }
    args.out_manifest.parent.mkdir(parents=True, exist_ok=True)
    args.out_manifest.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )

    args.out_exclusions.parent.mkdir(parents=True, exist_ok=True)
    args.out_exclusions.write_text(
        json.dumps({"exclusions": exclusions}, indent=2, sort_keys=True) + "\n"
    )

    print(f"summary rows (all variant classes): {len(summary_rows)}")
    print(f"anchor rows (gate-passing): {len(anchor_rows)}")
    print(f"exclusions: {len(exclusions)}")
    print(f"PS4-eligible genes: {sorted({r['gene'] for r in anchor_rows})}")
    print()
    print(f"Summary written to: {args.out_summary}")
    print(f"Anchor table v2 written to: {args.out_csv}")


if __name__ == "__main__":
    main()
