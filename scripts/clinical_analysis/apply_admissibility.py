#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math

import pandas as pd

from scripts.clinical_analysis.common import (
    coerce_numeric,
    required_columns,
    selection_config,
    sha256_file,
    validate_required_columns,
    write_csv,
    write_table_manifest,
)


SCHEMA_ID = "admissibility_decisions_v1"
JOIN_KEYS = ["gene", "mechanism_class", "scored_variant_class"]
PROBES = [
    ("0.5x_g", 0.5),
    ("x_g", 1.0),
    ("2x_g", 2.0),
    ("1", None),
]
OUTPUT_COLUMNS = [
    "row_id",
    "anchor_key",
    "gene",
    "mechanism_class",
    "scored_variant_class",
    "x_probe_label",
    "x_probe",
    "G1_mechanism_admissibility",
    "G1_rationale",
    "G2_target_or_credibility",
    "G2_rationale",
    "G3_geometry_coverage",
    "G3_rationale",
    "G4_presentation_clarity",
    "G4_rationale",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Apply locked G1-G4 admissibility decisions.")
    parser.add_argument("--row-universe", required=True)
    parser.add_argument("--anchor-table", required=True)
    parser.add_argument("--selection-config", default="artifacts/source/clinical_analysis_v1/selection_config.yaml")
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--manifest-out", required=True)
    return parser.parse_args()


def mechanism_matched(mechanism: str, mask: str) -> bool:
    allowed = {
        "LoF_haploinsufficiency": {"ptv"},
        "DN_missense": {"raredmg", "raredmg_mtr", "flexdmg", "flexnonsynmtr"},
        "activating_missense": {"raredmg", "raredmg_mtr", "flexdmg", "flexnonsynmtr"},
        "toxic_misfolding": {"raredmg", "raredmg_mtr", "flexdmg", "flexnonsynmtr"},
        "mixed": {"UR", "URmtr"},
    }
    return mask in allowed.get(str(mechanism), set())


def _status(passed: bool) -> str:
    return "pass" if bool(passed) else "fail"


def main() -> None:
    args = parse_args()
    config = selection_config(args.selection_config)

    rows = pd.read_csv(args.row_universe, low_memory=False)
    anchors = pd.read_csv(args.anchor_table, low_memory=False)
    validate_required_columns(rows, required_columns(config, "az_row_universe_frozen_v1"), label="row universe")
    validate_required_columns(anchors, required_columns(config, "anchor_table_frozen_v1"), label="anchor table")
    validate_required_columns(rows, ["scored_variant_class"], label="row universe")
    validate_required_columns(anchors, ["anchor_key"], label="anchor table")

    duplicates = anchors.duplicated(JOIN_KEYS)
    if duplicates.any():
        sample = anchors.loc[duplicates, JOIN_KEYS].head(5).to_dict(orient="records")
        raise SystemExit(f"anchor table is not unique on join keys {JOIN_KEYS}: {sample}")

    rows["a"] = coerce_numeric(rows["a"], "a")
    rows["b"] = coerce_numeric(rows["b"], "b")
    anchors["x_g"] = coerce_numeric(anchors["x_g"], "x_g")
    anchors["x_g_CI_lo"] = coerce_numeric(anchors["x_g_CI_lo"], "x_g_CI_lo")
    anchors["x_g_CI_hi"] = coerce_numeric(anchors["x_g_CI_hi"], "x_g_CI_hi")

    joined = rows.merge(
        anchors,
        on=JOIN_KEYS,
        how="left",
        suffixes=("", "_anchor"),
        validate="many_to_one",
    )

    threshold = (
        config.get("gates", {})
        .get("G2_target_or_credibility", {})
        .get("thresholds", {})
        .get("minimum_anchor_ci_low")
    )
    threshold_value = None if threshold is None else float(threshold)
    min_a = int(config["gates"]["G4_presentation_clarity"]["thresholds"]["minimum_case_carriers_a"])
    min_b = int(config["gates"]["G4_presentation_clarity"]["thresholds"]["minimum_control_carriers_b"])

    decisions: list[dict] = []
    for row in joined.sort_values(["gene", "row_id"]).itertuples(index=False):
        mask = str(row.az_mask)
        mechanism = str(row.mechanism_class)
        g1_pass = mechanism_matched(mechanism, mask)
        anchor_found = isinstance(row.anchor_key, str) and bool(row.anchor_key)
        x_g = float(row.x_g) if anchor_found and not pd.isna(row.x_g) else math.nan
        ci_low = float(row.x_g_CI_lo) if anchor_found and not pd.isna(row.x_g_CI_lo) else math.nan
        ci_high = float(row.x_g_CI_hi) if anchor_found and not pd.isna(row.x_g_CI_hi) else math.nan
        ci_ok = anchor_found and math.isfinite(ci_low) and math.isfinite(ci_high) and ci_low <= x_g <= ci_high
        threshold_ok = threshold_value is None or (math.isfinite(ci_low) and ci_low >= threshold_value)
        g2_pass = bool(anchor_found and math.isfinite(x_g) and x_g > 1.0 and ci_ok and threshold_ok)
        g4_pass = bool(float(row.a) >= min_a and float(row.b) >= min_b)

        for label, multiplier in PROBES:
            if multiplier is None:
                x_probe = 1.0
            elif math.isfinite(x_g):
                x_probe = x_g * multiplier
            else:
                x_probe = math.nan
            g3_status = "pass" if (g1_pass and g2_pass) else "not_applicable"
            decisions.append(
                {
                    "row_id": row.row_id,
                    "anchor_key": row.anchor_key if anchor_found else "",
                    "gene": row.gene,
                    "mechanism_class": mechanism,
                    "scored_variant_class": row.scored_variant_class,
                    "x_probe_label": label,
                    "x_probe": x_probe,
                    "G1_mechanism_admissibility": _status(g1_pass),
                    "G1_rationale": "mechanism and AZ mask are matched" if g1_pass else f"mechanism={mechanism} is not matched to az_mask={mask}",
                    "G2_target_or_credibility": _status(g2_pass),
                    "G2_rationale": "independent anchor found and CI passes threshold" if g2_pass else "no usable independent anchor for row join key",
                    "G3_geometry_coverage": g3_status,
                    "G3_rationale": "geometry probe retained for admissible row" if g3_status == "pass" else "geometry skipped until G1/G2 pass",
                    "G4_presentation_clarity": _status(g4_pass),
                    "G4_rationale": f"display-only counts a={row.a:g}, b={row.b:g}, thresholds a>={min_a}, b>={min_b}",
                }
            )

    out = pd.DataFrame(decisions)
    out["x_probe_label"] = pd.Categorical(out["x_probe_label"], [label for label, _ in PROBES], ordered=True)
    out = out.sort_values(["gene", "row_id", "x_probe_label"])
    out["x_probe_label"] = out["x_probe_label"].astype(str)
    validate_required_columns(out, required_columns(config, SCHEMA_ID), label=SCHEMA_ID)
    write_csv(args.out_csv, out, OUTPUT_COLUMNS)
    write_table_manifest(
        table_path=args.out_csv,
        manifest_path=args.manifest_out,
        schema_id=SCHEMA_ID,
        stage="gate_decisions",
        frame=out,
        sources=[args.selection_config, args.row_universe, args.anchor_table],
        parameters={
            "join_keys": JOIN_KEYS,
            "minimum_anchor_ci_low": threshold_value,
            "minimum_case_carriers_a": min_a,
            "minimum_control_carriers_b": min_b,
        },
        notes=[
            "G4 is display-only and does not remove rows from the admissible pool.",
            f"selection_config_sha256={sha256_file(args.selection_config)}",
        ],
    )


if __name__ == "__main__":
    main()
