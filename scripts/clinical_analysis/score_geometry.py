#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math

import numpy as np
import pandas as pd

from scripts.clinical_analysis.common import (
    coerce_numeric,
    sha256_file,
    tier_label,
    validate_required_columns,
    write_csv,
    write_table_manifest,
)
from scripts.pipeline.delta_EP_kernel import delta_EP_kernel, tier_from_ep


SCHEMA_ID = "geometry_computed_v1"
OUTPUT_COLUMNS = [
    "row_id",
    "anchor_key",
    "gene",
    "mechanism_class",
    "scored_variant_class",
    "x_probe_label",
    "x_probe",
    "K_1",
    "K_x",
    "log_OR_ratio",
    "EP_plug_in",
    "EP_fixed_margin",
    "delta_EP",
    "plug_in_tier_index",
    "fixed_margin_tier_index",
    "plug_in_tier_label",
    "fixed_margin_tier_label",
    "tier_shift_signed",
    "M_tier_shift",
    "M_interior",
    "M_boundary",
    "M_EP_mag",
    "comparison_scoreable",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Score plug-in versus fixed-margin geometry for admissible rows.")
    parser.add_argument("--row-universe", required=True)
    parser.add_argument("--admissibility-decisions", required=True)
    parser.add_argument("--selection-config", default="artifacts/source/clinical_analysis_v1/selection_config.yaml")
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--manifest-out", required=True)
    return parser.parse_args()


def scalar(value: object) -> float:
    return float(np.asarray(value).item())


def main() -> None:
    args = parse_args()
    rows = pd.read_csv(args.row_universe, low_memory=False)
    decisions = pd.read_csv(args.admissibility_decisions, low_memory=False)
    validate_required_columns(
        rows,
        ["row_id", "gene", "mechanism_class", "scored_variant_class", "a", "b", "N1", "N2", "OR_hat"],
        label="row universe",
    )
    validate_required_columns(
        decisions,
        [
            "row_id",
            "anchor_key",
            "x_probe_label",
            "x_probe",
            "G1_mechanism_admissibility",
            "G2_target_or_credibility",
            "G3_geometry_coverage",
        ],
        label="admissibility decisions",
    )

    rows["a"] = coerce_numeric(rows["a"], "a")
    rows["b"] = coerce_numeric(rows["b"], "b")
    rows["N1"] = coerce_numeric(rows["N1"], "N1")
    rows["N2"] = coerce_numeric(rows["N2"], "N2")
    rows["OR_hat"] = coerce_numeric(rows["OR_hat"], "OR_hat")

    admissible = decisions[
        decisions["G1_mechanism_admissibility"].eq("pass")
        & decisions["G2_target_or_credibility"].eq("pass")
        & decisions["G3_geometry_coverage"].eq("pass")
    ].copy()
    admissible["x_probe"] = coerce_numeric(admissible["x_probe"], "x_probe")
    joined = admissible.merge(rows, on="row_id", how="left", validate="many_to_one", suffixes=("", "_row"))
    missing_rows = joined["gene_row"].isna() if "gene_row" in joined.columns else joined["gene"].isna()
    if missing_rows.any():
        raise SystemExit(f"{int(missing_rows.sum())} admissibility decisions have no row-universe match")

    records: list[dict] = []
    for row in joined.sort_values(["gene", "row_id", "x_probe_label"]).itertuples(index=False):
        a = int(row.a)
        b = int(row.b)
        n1 = int(row.N1)
        n2 = int(row.N2)
        x = float(row.x_probe)
        kernel = delta_EP_kernel(a, b, n1, n2, x, with_null=False)
        ep_plug = scalar(kernel["plug_in_EP"])
        ep_fixed = scalar(kernel["fixed_EP"])
        delta_ep = scalar(kernel["delta_EP"])
        k1 = scalar(kernel["K_1"])
        kx = scalar(kernel["K_x"])
        comparison_scoreable = bool(np.asarray(kernel["comparison_scoreable"]).item())
        plug_rank = int(tier_from_ep(np.asarray([ep_plug], dtype=float))[0])
        fixed_rank = int(tier_from_ep(np.asarray([ep_fixed], dtype=float))[0])
        tier_shift = plug_rank - fixed_rank
        finite_delta = math.isfinite(delta_ep)
        ep_mag = bool(finite_delta and abs(delta_ep) >= 1.0)
        plug_actionable = math.isfinite(ep_plug) and -8.0 <= ep_plug <= 8.0
        fixed_actionable = math.isfinite(ep_fixed) and -8.0 <= ep_fixed <= 8.0
        interior = bool(comparison_scoreable and ep_mag and plug_actionable and fixed_actionable)
        boundary = bool(comparison_scoreable and ep_mag and not interior and (plug_actionable or fixed_actionable))
        or_hat = float(row.OR_hat)
        log_or_ratio = math.log(or_hat / x) if or_hat > 0 and x > 0 else math.nan
        records.append(
            {
                "row_id": row.row_id,
                "anchor_key": row.anchor_key,
                "gene": row.gene,
                "mechanism_class": row.mechanism_class,
                "scored_variant_class": row.scored_variant_class,
                "x_probe_label": row.x_probe_label,
                "x_probe": x,
                "K_1": k1,
                "K_x": kx,
                "log_OR_ratio": log_or_ratio,
                "EP_plug_in": ep_plug,
                "EP_fixed_margin": ep_fixed,
                "delta_EP": delta_ep,
                "plug_in_tier_index": plug_rank,
                "fixed_margin_tier_index": fixed_rank,
                "plug_in_tier_label": tier_label(plug_rank),
                "fixed_margin_tier_label": tier_label(fixed_rank),
                "tier_shift_signed": tier_shift,
                "M_tier_shift": bool(comparison_scoreable and tier_shift != 0),
                "M_interior": interior,
                "M_boundary": boundary,
                "M_EP_mag": ep_mag,
                "comparison_scoreable": comparison_scoreable,
            }
        )

    out = pd.DataFrame.from_records(records, columns=OUTPUT_COLUMNS)
    if not out.empty:
        out = out.sort_values(["gene", "row_id", "x_probe_label"])
    write_csv(args.out_csv, out, OUTPUT_COLUMNS)
    write_table_manifest(
        table_path=args.out_csv,
        manifest_path=args.manifest_out,
        schema_id=SCHEMA_ID,
        stage="geometry_computed",
        frame=out,
        sources=[args.selection_config, args.row_universe, args.admissibility_decisions],
        parameters={"requires_G1": "pass", "requires_G2": "pass", "requires_G3": "pass"},
        notes=[
            "Geometry uses the canonical scripts.pipeline.delta_EP_kernel implementation.",
            f"selection_config_sha256={sha256_file(args.selection_config)}",
        ],
    )


if __name__ == "__main__":
    main()
