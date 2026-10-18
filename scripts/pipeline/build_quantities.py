#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from scripts.pipeline_common import load_json, markdown_table, write_json


def int_text(value: int) -> str:
    return f"{value:,}"


def float_text(value: float, digits: int = 3) -> str:
    return f"{value:.{digits}f}"


def ratio_text(value: float) -> str:
    if value != 0 and (abs(value) >= 1_000_000 or abs(value) < 0.001):
        return f"{value:.3e}"
    return f"{value:.3f}"


def prob_text(value: float) -> str:
    if value < 0.001:
        return f"{value:.4f}"
    return f"{value:.3f}"


def sci_text(value: float) -> str:
    return f"{value:.2e}"


def percent_text(value: float, digits: int = 1) -> str:
    return f"{100.0 * float(value):.{digits}f}%"


def base_quantity(value: Any, display: str, *, unit: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"value": value, "display": display}
    if unit is not None:
        payload["unit"] = unit
    return payload


def count_quantity(value: Any, *, source_file: str, unit: str = "count") -> dict[str, Any]:
    return {
        **base_quantity(int(value), int_text(int(value)), unit=unit),
        "source_file": source_file,
    }


def fraction_quantity(value: float, *, source_file: str) -> dict[str, Any]:
    value = float(value)
    return {
        "value": value,
        "display": prob_text(value),
        "percent_0dp": percent_text(value, 0),
        "percent_1dp": percent_text(value, 1),
        "percent_2dp": percent_text(value, 2),
        "unit": "fraction",
        "source_file": source_file,
    }


def ratio_count_quantity(
    *,
    numerator: int,
    denominator: int,
    fraction: float,
    source_file: str,
) -> dict[str, Any]:
    return {
        **fraction_quantity(fraction, source_file=source_file),
        "numerator": int(numerator),
        "denominator": int(denominator),
        "ratio_display": f"{int_text(int(numerator))}/{int_text(int(denominator))}",
    }


def probability_quantity(row: dict[str, Any], *, source_file: str) -> dict[str, Any]:
    payload = {
        "value": float(row["value"]),
        "display": prob_text(float(row["value"])),
        "percent_0dp": f"{100.0 * float(row['value']):.0f}%",
        "percent_1dp": f"{100.0 * float(row['value']):.1f}%",
        "percent_2dp": f"{100.0 * float(row['value']):.2f}%",
        "unit": "probability",
        "coords": {
            "grid_id": row["grid_id"],
            "grid_label": row["grid_label"],
            "n": int(row["n"]),
            "x": float(row["x"]),
            "x_display": f"{float(row['x']):.1f}",
        },
        "source_file": source_file,
    }
    if "ci95" in row:
        payload["ci95"] = row["ci95"]
    if "ci95_method" in row:
        payload["ci95_method"] = row["ci95_method"]
    if "median_ratio" in row:
        payload["median_ratio"] = float(row["median_ratio"])
        payload["median_ratio_display"] = ratio_text(float(row["median_ratio"]))
    if "median_ratio_truth" in row:
        payload["median_ratio_truth"] = row["median_ratio_truth"]
    if "cutpoint_label" in row:
        payload["cutpoint_label"] = row["cutpoint_label"]
    if "truth" in row:
        payload["truth"] = row["truth"]
    if "truth_label" in row:
        payload["truth_label"] = row["truth_label"]
    return payload


def add_stage6_quantities(
    quantities: dict[str, Any],
    *,
    signoff_path: str | None,
    summary_path: str | None,
    clinical_path: str | None,
) -> None:
    if not (signoff_path and summary_path and clinical_path):
        return

    signoff = load_json(signoff_path)
    summary = load_json(summary_path)
    clinical = load_json(clinical_path)
    signoff_summary = signoff.get("summary", {})
    direction = summary.get("direction_summary", {})

    full_rows = int(summary.get("rows", signoff_summary.get("full_plan_cells", 0)))
    nonzero = int(
        direction.get(
            "nonzero_discordance_cells",
            signoff_summary.get("full_nonzero_discordance_cells", 0),
        )
    )
    max_discordance = float(
        direction.get(
            "max_tier_discordance",
            signoff_summary.get("full_max_tier_discordance", 0.0),
        )
    )
    clinical_rows = int(clinical.get("comparison_scoreable_rows", clinical.get("rows", 0)))
    tier_shift_count = int(clinical.get("tier_shift_count", 0))
    tier_shift_rate = float(clinical.get("tier_shift_rate_probe_rows", 0.0))
    unique_shift_rows = int(clinical.get("unique_row_ids_with_any_shift", 0))
    myh7 = clinical.get("tier_shift_by_gene", {}).get("MYH7", {})
    myh7_rows = int(myh7.get("comparison_scoreable_rows", 0))
    myh7_shifts = int(myh7.get("tier_shift_count", 0))
    myh7_row_share = (myh7_rows / clinical_rows) if clinical_rows else 0.0
    myh7_shift_share = (myh7_shifts / tier_shift_count) if tier_shift_count else 0.0

    quantities["stage6_full_atlas_rows"] = count_quantity(full_rows, source_file=summary_path)
    quantities["stage6_historical_parity_nonzero_discordance_cells"] = count_quantity(
        nonzero, source_file=summary_path
    )
    quantities["stage6_historical_parity_nonzero_discordance_cells"]["scope"] = (
        "historical_parity_only"
    )
    quantities["stage6_historical_parity_max_tier_discordance"] = fraction_quantity(
        max_discordance, source_file=summary_path
    )
    quantities["stage6_historical_parity_max_tier_discordance"]["scope"] = (
        "historical_parity_only"
    )
    quantities["stage6_mc_rows"] = count_quantity(
        signoff_summary.get("mc_rows", 0), source_file=signoff_path
    )
    quantities["stage6_mc_reps"] = count_quantity(
        signoff_summary.get("mc_reps", 0), source_file=signoff_path
    )
    quantities["stage6_clinical_probe_rows"] = count_quantity(
        clinical_rows, source_file=clinical_path
    )
    quantities["stage6_clinical_tier_shift_count"] = count_quantity(
        tier_shift_count, source_file=clinical_path
    )
    quantities["stage6_clinical_tier_shift_rate"] = ratio_count_quantity(
        numerator=tier_shift_count,
        denominator=clinical_rows,
        fraction=tier_shift_rate,
        source_file=clinical_path,
    )
    quantities["stage6_clinical_unique_shift_rows"] = count_quantity(
        unique_shift_rows, source_file=clinical_path
    )
    quantities["stage6_myh7_probe_rows"] = count_quantity(myh7_rows, source_file=clinical_path)
    quantities["stage6_myh7_tier_shift_count"] = count_quantity(
        myh7_shifts, source_file=clinical_path
    )
    quantities["stage6_myh7_probe_row_share"] = fraction_quantity(
        myh7_row_share, source_file=clinical_path
    )
    quantities["stage6_myh7_shift_share"] = fraction_quantity(
        myh7_shift_share, source_file=clinical_path
    )


def add_stage9_exact_quantities(
    quantities: dict[str, Any],
    *,
    summary_path: str | None,
) -> None:
    if not summary_path:
        return

    summary = load_json(summary_path)
    if summary.get("status") != "PASS":
        raise SystemExit(
            "refusing to ingest exact-atlas manuscript quantities because "
            f"{summary_path} is not PASS"
        )
    direction = summary["direction_summary"]
    tier_contract_id = str(summary["tier_contract_id"])
    source = summary.get("source")
    if not isinstance(source, dict):
        raise SystemExit(
            "refusing to ingest exact-atlas manuscript quantities because "
            f"{summary_path} has no source provenance"
        )
    exact_csv = source.get("exact_csv")
    exact_sha256 = source.get("exact_sha256")
    exact_manifest_sha256 = source.get("exact_manifest_sha256")
    if not all(isinstance(value, str) and value for value in (exact_csv, exact_sha256, exact_manifest_sha256)):
        raise SystemExit(
            "refusing to ingest exact-atlas manuscript quantities because "
            f"{summary_path} has incomplete source provenance"
        )

    atlas_provenance = {
        "source_file": summary_path,
        "exact_csv": exact_csv,
        "exact_csv_sha256": exact_sha256,
        "exact_manifest_sha256": exact_manifest_sha256,
    }
    quantities["stage9_exact_atlas_provenance"] = atlas_provenance

    def signed_count(value: int) -> dict[str, Any]:
        payload = count_quantity(value, source_file=summary_path)
        payload.update(
            {
                "tier_contract_id": tier_contract_id,
                "exact_csv_sha256": exact_sha256,
                "exact_manifest_sha256": exact_manifest_sha256,
            }
        )
        return payload

    def signed_fraction(value: float) -> dict[str, Any]:
        payload = fraction_quantity(value, source_file=summary_path)
        payload.update(
            {
                "tier_contract_id": tier_contract_id,
                "exact_csv_sha256": exact_sha256,
                "exact_manifest_sha256": exact_manifest_sha256,
            }
        )
        return payload

    quantities["stage9_exact_signed_atlas_rows"] = signed_count(int(summary["rows"]))
    quantities["stage9_exact_signed_nonzero_tier_change_cells"] = signed_count(
        int(direction["nonzero_discordance_cells"])
    )
    quantities["stage9_exact_signed_zero_tier_change_cells"] = signed_count(
        int(direction["zero_discordance_cells"])
    )
    quantities["stage9_exact_signed_upgrade_cells"] = signed_count(
        int(direction["cells_with_upgrade_probability"])
    )
    quantities["stage9_exact_signed_downgrade_cells"] = signed_count(
        int(direction["cells_with_downgrade_probability"])
    )
    quantities["stage9_exact_signed_both_direction_cells"] = signed_count(
        int(direction["cells_with_both_upgrade_and_downgrade_probability"])
    )
    quantities["stage9_exact_signed_cells_ge_5_percent"] = signed_count(
        int(summary["threshold_counts"]["cells_ge_0_05"])
    )
    quantities["stage9_exact_signed_cells_ge_10_percent"] = signed_count(
        int(summary["threshold_counts"]["cells_ge_0_1"])
    )
    quantities["stage9_exact_positive_only_discordance_cells"] = signed_count(
        int(direction["positive_tier_discordance_cells"])
    )
    quantities["stage9_exact_signed_max_tier_change_probability"] = signed_fraction(
        float(direction["max_tier_discordance"])
    )
    quantities["stage9_exact_signed_max_upgrade_probability"] = signed_fraction(
        float(direction["max_upgrade_probability"])
    )
    quantities["stage9_exact_signed_max_downgrade_probability"] = signed_fraction(
        float(direction["max_downgrade_probability"])
    )


def add_policy_quantities(
    quantities: dict[str, Any],
    *,
    prefix: str,
    row: dict[str, Any],
    source_file: str,
) -> None:
    numerator = int(row.get("n_disagree", 0))
    denominator = int(row.get("n_admissible", 0))
    fraction = float(row.get("fraction_disagree", 0.0) or 0.0)
    quantities[f"{prefix}_disagree_count"] = count_quantity(numerator, source_file=source_file)
    quantities[f"{prefix}_denominator"] = count_quantity(denominator, source_file=source_file)
    quantities[f"{prefix}_disagree_fraction"] = ratio_count_quantity(
        numerator=numerator,
        denominator=denominator,
        fraction=fraction,
        source_file=source_file,
    )


def add_stage8_quantities(
    quantities: dict[str, Any],
    *,
    input_contract_path: str | None,
    summary_manifest_path: str | None,
    s2_policy_path: str | None,
    publication_status_path: str | None,
) -> None:
    if not (input_contract_path and summary_manifest_path and s2_policy_path and publication_status_path):
        return

    status = load_json(publication_status_path)
    if status.get("status") != "PASS":
        raise SystemExit(
            "refusing to ingest Stage 8 manuscript quantities because "
            f"{publication_status_path} is not PASS"
        )
    contract = load_json(input_contract_path)
    manifest = load_json(summary_manifest_path)
    s2_policy = load_json(s2_policy_path)
    by_granularity = s2_policy["by_granularity"]

    dropped_genes = contract.get("full_panel_stage8_locked_dropped_genes", [])
    quantities["stage8_full_panel_gene_count"] = count_quantity(
        manifest.get("usable_review_genes", contract.get("n_glr_compatible_genes", 0)),
        source_file=summary_manifest_path,
        unit="genes",
    )
    quantities["stage8_full_panel_dyad_count"] = count_quantity(
        manifest.get("usable_review_dyads", 0),
        source_file=summary_manifest_path,
        unit="gene-disease dyads",
    )
    quantities["stage8_excluded_gene_count"] = count_quantity(
        len(dropped_genes), source_file=input_contract_path, unit="genes"
    )
    quantities["stage8_excluded_gene_list"] = {
        "value": dropped_genes,
        "display": ", ".join(str(gene) for gene in dropped_genes),
        "unit": "gene_list",
        "source_file": input_contract_path,
    }
    quantities["stage8_publication_status"] = {
        "value": status.get("status"),
        "display": str(status.get("status")),
        "source_file": publication_status_path,
    }
    quantities["stage8_clinvar_anchor_status"] = {
        "value": status.get("clinvar_anchor_status"),
        "display": str(status.get("clinvar_anchor_status")),
        "source_file": publication_status_path,
    }

    add_policy_quantities(
        quantities,
        prefix="stage8_variant_mle",
        row=by_granularity["variant_level"]["MLE"],
        source_file=s2_policy_path,
    )
    add_policy_quantities(
        quantities,
        prefix="stage8_variant_mle_ci_upper",
        row=by_granularity["variant_level"]["MLE_CI_upper"],
        source_file=s2_policy_path,
    )
    add_policy_quantities(
        quantities,
        prefix="stage8_variant_anchor_chained",
        row=by_granularity["variant_level"]["anchor_chained"],
        source_file=s2_policy_path,
    )
    add_policy_quantities(
        quantities,
        prefix="stage8_burden_mle",
        row=by_granularity["class_burden"]["MLE"],
        source_file=s2_policy_path,
    )
    add_policy_quantities(
        quantities,
        prefix="stage8_burden_mle_ci_upper",
        row=by_granularity["class_burden"]["MLE_CI_upper"],
        source_file=s2_policy_path,
    )


def net_quantity(row: dict[str, Any], *, source_file: str) -> dict[str, Any]:
    payload = {
        "value": float(row["value"]),
        "display": f"{float(row['value']):.3f}",
        "unit": "probability_delta",
        "coords": {
            "grid_id": row["grid_id"],
            "grid_label": row["grid_label"],
            "n": int(row["n"]),
            "x": float(row["x"]),
            "x_display": f"{float(row['x']):.1f}",
        },
        "source_file": source_file,
    }
    if "truth" in row:
        payload["truth"] = row["truth"]
    if "truth_label" in row:
        payload["truth_label"] = row["truth_label"]
    if "u_alt" in row:
        payload["u_alt"] = float(row["u_alt"])
        payload["u_alt_display"] = prob_text(float(row["u_alt"]))
    if "u_null" in row:
        payload["u_null"] = float(row["u_null"])
        payload["u_null_display"] = prob_text(float(row["u_null"]))
    if "net_lambda10" in row:
        payload["net_lambda10"] = float(row["net_lambda10"])
        payload["net_lambda10_display"] = f"{float(row['net_lambda10']):.3f}"
    return payload


def ratio_quantity(value: float, *, source_file: str) -> dict[str, Any]:
    return {
        "value": float(value),
        "display": ratio_text(float(value)),
        "unit": "ratio",
        "source_file": source_file,
    }


def alt_table_markdown(rows: list[dict[str, Any]]) -> str:
    headers = ["Grid", "n", "x", "Median LR inflation", "U_alt", "95% CI"]
    body = [
        [
            row["grid_label"].replace("Grid ", ""),
            str(int(row["n"])),
            f"{float(row['x']):.1f}",
            ratio_text(float(row["median_ratio"])),
            prob_text(float(row["value"])),
            str(row["ci95"]),
        ]
        for row in rows
    ]
    return markdown_table(headers, body)


def null_table_markdown(rows: list[dict[str, Any]]) -> str:
    headers = ["Grid", "n", "x", "U_null", "95% CI"]
    body = [
        [
            row["grid_label"].replace("Grid ", ""),
            str(int(row["n"])),
            f"{float(row['x']):.1f}",
            prob_text(float(row["value"])),
            str(row["ci95"]),
        ]
        for row in rows
    ]
    return markdown_table(headers, body)


def worst_table_markdown(rows: list[dict[str, Any]]) -> str:
    headers = ["Grid", "n", "x", "Median LR inflation", "U_alt", "U_null", "D1"]
    body = [
        [
            row["grid_label"].replace("Grid ", ""),
            str(int(row["n"])),
            f"{float(row['x']):.1f}",
            ratio_text(float(row["median_ratio"])),
            prob_text(float(row["u_alt"])),
            prob_text(float(row["u_null"])),
            f"{float(row['net_lambda1']):.3f}",
        ]
        for row in rows
    ]
    return markdown_table(headers, body)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--params", required=True)
    parser.add_argument("--tier-summary", required=True)
    parser.add_argument("--null-summary", required=True)
    parser.add_argument("--lr-geometry-summary", required=True)
    parser.add_argument("--net-summary", required=True)
    parser.add_argument("--replicate-summary", required=True)
    parser.add_argument("--leak-summary", required=True)
    parser.add_argument("--worst-summary", required=True)
    parser.add_argument("--stage6-signoff")
    parser.add_argument("--stage6-summary")
    parser.add_argument("--stage6-clinical-consequences")
    parser.add_argument("--stage9-exact-summary")
    parser.add_argument("--stage8-input-contract")
    parser.add_argument("--stage8-summary-manifest")
    parser.add_argument("--stage8-s2-policy")
    parser.add_argument("--stage8-publication-status")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    params = load_json(args.params)
    tier = load_json(args.tier_summary)
    null = load_json(args.null_summary)
    geometry = load_json(args.lr_geometry_summary)
    net = load_json(args.net_summary)
    replicate = load_json(args.replicate_summary)
    leak = load_json(args.leak_summary)
    worst = load_json(args.worst_summary)

    quantities: dict[str, Any] = {
        "run_id": base_quantity(args.run_id, args.run_id),
        "reps": base_quantity(params["reps"], int_text(int(params["reps"]))),
        "seed": base_quantity(params["seed"], str(params["seed"])),
        "n_value_count": base_quantity(params["n_value_count"], int_text(int(params["n_value_count"]))),
        "x_value_count": base_quantity(params["x_value_count"], int_text(int(params["x_value_count"]))),
        "total_cells": base_quantity(params["total_cells"], int_text(int(params["total_cells"]))),
        "gridA_N1": base_quantity(params["gridA_N1"], int_text(int(params["gridA_N1"]))),
        "gridA_N2": base_quantity(params["gridA_N2"], int_text(int(params["gridA_N2"]))),
        "gridB_N1": base_quantity(params["gridB_N1"], int_text(int(params["gridB_N1"]))),
        "gridB_N2": base_quantity(params["gridB_N2"], int_text(int(params["gridB_N2"]))),
        "supporting_cutpoint": base_quantity(params["supporting_cutpoint"], "2.08"),
        "moderate_cutpoint": base_quantity(params["moderate_cutpoint"], "4.3"),
        "strong_cutpoint": base_quantity(params["strong_cutpoint"], "18.7"),
        "vstrong_cutpoint": base_quantity(params["vstrong_cutpoint"], "350"),
    }

    quantities["max_u_alt_overall"] = probability_quantity(tier["overall_max"], source_file=args.tier_summary)
    quantities["max_u_null_overall"] = probability_quantity(null["overall_max"], source_file=args.null_summary)
    quantities["example_alt_gridA_n103_x2"] = probability_quantity(
        tier["example_gridA_n103_x2"], source_file=args.tier_summary
    )

    for key, row in tier["maxima_by_cutpoint"].items():
        quantities[f"max_u_alt_{key}"] = probability_quantity(row, source_file=args.tier_summary)
    for key, row in null["maxima_by_cutpoint"].items():
        quantities[f"max_u_null_{key}"] = probability_quantity(row, source_file=args.null_summary)
    if "max_u_alt_very_strong" in quantities:
        quantities["max_u_alt_vstrong"] = dict(quantities["max_u_alt_very_strong"])
    if "max_u_null_very_strong" in quantities:
        quantities["max_u_null_vstrong"] = dict(quantities["max_u_null_very_strong"])

    quantities["lr_geometry_max_median_ratio"] = ratio_quantity(
        geometry["median_ratio_max"], source_file=args.lr_geometry_summary
    )
    quantities["lr_geometry_max_median_ratio"]["log2_display"] = float_text(
        float(geometry["log2_median_ratio_max"]), 3
    )
    quantities["lr_geometry_example_gridA_n103_x2"] = probability_quantity(
        geometry["example_gridA_n103_x2"], source_file=args.lr_geometry_summary
    )
    quantities["lr_geometry_example_gridA_n103_x2"]["log2_display"] = float_text(
        float(geometry["example_gridA_n103_x2"]["log2_median_ratio"]), 3
    )
    quantities["lr_geometry_example_gridA_n103_x2"]["median_ratio_display"] = ratio_text(
        float(geometry["example_gridA_n103_x2"]["median_ratio"])
    )
    quantities["lr_geometry_example_gridB_n103_x2"] = probability_quantity(
        geometry["example_gridB_n103_x2"], source_file=args.lr_geometry_summary
    )
    quantities["lr_geometry_example_gridB_n103_x2"]["log2_display"] = float_text(
        float(geometry["example_gridB_n103_x2"]["log2_median_ratio"]), 3
    )
    quantities["lr_geometry_example_gridB_n103_x2"]["median_ratio_display"] = ratio_text(
        float(geometry["example_gridB_n103_x2"]["median_ratio"])
    )

    quantities["net_example_gridA_n103_x2"] = net_quantity(
        net["example_gridA_n103_x2"], source_file=args.net_summary
    )
    quantities["net_zero_share"] = {
        **base_quantity(net["zero_cell_share"], f"{100.0 * float(net['zero_cell_share']):.0f}%"),
        "percent_0dp": f"{100.0 * float(net['zero_cell_share']):.0f}%",
    }
    quantities["net_negative_cell_count"] = base_quantity(
        net["negative_cell_count"], int_text(int(net["negative_cell_count"]))
    )
    quantities["net_negative_cell_share"] = {
        **base_quantity(net["negative_cell_share"], f"{100.0 * float(net['negative_cell_share']):.2f}%"),
        "percent_2dp": f"{100.0 * float(net['negative_cell_share']):.2f}%",
    }
    quantities["net_most_negative"] = {
        **base_quantity(net["most_negative"], f"{float(net['most_negative']):.3f}"),
        "unit": "probability_delta",
    }

    quantities["replicate_seed"] = base_quantity(replicate["seed"], str(replicate["seed"]))
    quantities["replicate_reps"] = base_quantity(replicate["reps_per_cell"], int_text(int(replicate["reps_per_cell"])))
    quantities["replicate_alt_control"] = probability_quantity(replicate["alt_control"], source_file=args.replicate_summary)
    quantities["replicate_alt_hot"] = probability_quantity(replicate["alt_hot"], source_file=args.replicate_summary)
    quantities["replicate_null_hot"] = probability_quantity(replicate["null_hot"], source_file=args.replicate_summary)

    quantities["leak_residual_max_abs"] = {
        **base_quantity(leak["max_abs_residual"], sci_text(float(leak["max_abs_residual"]))),
        "unit": "residual",
    }

    quantities["top_u_alt_table_markdown"] = {
        "value": alt_table_markdown(tier["top_u_alt_rows"]),
        "source_file": args.tier_summary,
    }
    quantities["top_u_null_table_markdown"] = {
        "value": null_table_markdown(null["top_u_null_rows"]),
        "source_file": args.null_summary,
    }
    quantities["worst_alt_table_markdown"] = {
        "value": worst_table_markdown(worst["alt_top12"]),
        "source_file": args.worst_summary,
    }
    quantities["worst_null_table_markdown"] = {
        "value": worst_table_markdown(worst["null_top12"]),
        "source_file": args.worst_summary,
    }
    quantities["worst_net_table_markdown"] = {
        "value": worst_table_markdown(worst["net_top12"]),
        "source_file": args.worst_summary,
    }

    add_stage6_quantities(
        quantities,
        signoff_path=args.stage6_signoff,
        summary_path=args.stage6_summary,
        clinical_path=args.stage6_clinical_consequences,
    )
    add_stage9_exact_quantities(
        quantities,
        summary_path=args.stage9_exact_summary,
    )
    add_stage8_quantities(
        quantities,
        input_contract_path=args.stage8_input_contract,
        summary_manifest_path=args.stage8_summary_manifest,
        s2_policy_path=args.stage8_s2_policy,
        publication_status_path=args.stage8_publication_status,
    )

    write_json(args.out, quantities)


if __name__ == "__main__":
    main()
