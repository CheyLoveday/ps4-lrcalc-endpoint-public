#!/usr/bin/env python3
# ruff: noqa: E402
"""Build manuscript-shaped full-panel Stage 8 summary tables.

The scored wide tables remain row-level transparency artifacts. This script
emits compact panel tables at the intended assay unit: gene-disease dyad,
burden first, variant second where available.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.summarize_stage8 import headline_base
from scripts.pipeline_common import write_json

CANCER_GENES = {"ATM", "BRCA1", "BRCA2", "CDH1", "CHEK2", "PALB2"}
MULTISYSTEM_TUMOUR_GENES = {"NF1", "PTEN", "RET", "STK11"}
CARDIAC_DYADS = {"ACM_ARVC", "DCM", "HCM", "conduction"}
AORTOPATHY_DYADS = {"marfan", "thoracic_aortic_aneurysm"}
METABOLIC_GENES = {"GLA", "HNF1A", "LDLR", "PKD1"}

SUMMARY_COLUMNS = [
    "domain",
    "gene",
    "dyad",
    "granularity",
    "variant_class_or_mask",
    "n_unique_comparisons",
    "n_clipped_disagree",
    "fraction_clipped_disagree",
    "n_raw_disagree",
    "n_tier_flip",
    "median_abs_log10_LR_fold",
    "p95_abs_log10_LR_fold",
    "max_abs_log10_LR_fold",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant-wide", required=True, type=Path)
    parser.add_argument("--burden-wide", required=True, type=Path)
    parser.add_argument("--review-csv", type=Path)
    parser.add_argument("--output-csv", required=True, type=Path)
    parser.add_argument("--domain-rollup-csv", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    return parser.parse_args()


def domain_for(gene: str, dyad: str) -> str:
    dyad_core = dyad.removeprefix(f"{gene}_")
    if dyad_core in CARDIAC_DYADS:
        return "cardiomyopathy_arrhythmia"
    if dyad_core in AORTOPATHY_DYADS:
        return "aortopathy_connective_tissue"
    if gene in MULTISYSTEM_TUMOUR_GENES:
        return "multi_system_tumour_syndrome"
    if gene in CANCER_GENES:
        return "cancer_predisposition"
    if gene in METABOLIC_GENES:
        return "renal_metabolic_lipid"
    return "other"


def finite_metric(series: pd.Series, op: str) -> float:
    values = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    if values.empty:
        return float("nan")
    if op == "median":
        return float(values.median())
    if op == "p95":
        return float(values.quantile(0.95))
    if op == "max":
        return float(values.max())
    raise ValueError(op)


def bool_count(df: pd.DataFrame, column: str) -> int:
    if column not in df.columns:
        return 0
    return int(df[column].fillna(False).astype(bool).sum())


def summarize_group(sub: pd.DataFrame, granularity: str, class_value: str) -> dict[str, object]:
    n = len(sub)
    n_clipped = bool_count(sub, "mask_clipped_disagree_MLE")
    gene = str(sub["gene"].iloc[0])
    dyad = str(sub["dyad"].iloc[0])
    return {
        "domain": domain_for(gene, dyad),
        "gene": gene,
        "dyad": dyad,
        "granularity": granularity,
        "variant_class_or_mask": class_value,
        "n_unique_comparisons": n,
        "n_clipped_disagree": n_clipped,
        "fraction_clipped_disagree": n_clipped / n if n else float("nan"),
        "n_raw_disagree": bool_count(sub, "mask_raw_disagree_MLE"),
        "n_tier_flip": bool_count(sub, "mask_tier_flip_MLE"),
        "median_abs_log10_LR_fold": finite_metric(sub["abs_log10_LR_fold_MLE"], "median"),
        "p95_abs_log10_LR_fold": finite_metric(sub["abs_log10_LR_fold_MLE"], "p95"),
        "max_abs_log10_LR_fold": finite_metric(sub["abs_log10_LR_fold_MLE"], "max"),
    }


def summarize_frame(df: pd.DataFrame, *, granularity: str) -> pd.DataFrame:
    base = headline_base(df)
    if base.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)

    class_col = "az_mask" if granularity == "burden" and "az_mask" in base.columns else "scored_variant_class"
    if granularity == "variant" and "consequence_class" in base.columns:
        class_col = "consequence_class"
    elif granularity == "variant" and "variant_class" in base.columns:
        class_col = "variant_class"

    rows: list[dict[str, object]] = []
    for (_, _, class_value), sub in base.groupby(["gene", "dyad", class_col], dropna=False):
        rows.append(summarize_group(sub, granularity, str(class_value)))
    out = pd.DataFrame(rows, columns=SUMMARY_COLUMNS)
    return out.sort_values(["granularity", "domain", "gene", "dyad", "variant_class_or_mask"]).reset_index(drop=True)


def domain_rollup(summary: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for (domain, granularity), sub in summary.groupby(["domain", "granularity"], dropna=False):
        n = int(sub["n_unique_comparisons"].sum())
        n_clipped = int(sub["n_clipped_disagree"].sum())
        rows.append(
            {
                "domain": domain,
                "granularity": granularity,
                "n_genes": int(sub["gene"].nunique()),
                "n_dyads": int(sub[["gene", "dyad"]].drop_duplicates().shape[0]),
                "n_unique_comparisons": n,
                "n_clipped_disagree": n_clipped,
                "fraction_clipped_disagree": n_clipped / n if n else float("nan"),
                "n_raw_disagree": int(sub["n_raw_disagree"].sum()),
                "n_tier_flip": int(sub["n_tier_flip"].sum()),
                "median_abs_log10_LR_fold": finite_metric(sub["median_abs_log10_LR_fold"], "median"),
                "p95_abs_log10_LR_fold": finite_metric(sub["p95_abs_log10_LR_fold"], "p95"),
                "max_abs_log10_LR_fold": finite_metric(sub["max_abs_log10_LR_fold"], "max"),
            }
        )
    return pd.DataFrame(rows).sort_values(["granularity", "domain"]).reset_index(drop=True)


def review_scope(review_csv: Path | None) -> dict[str, object]:
    if not review_csv or not review_csv.exists():
        return {"review_csv": None}
    review = pd.read_csv(review_csv)
    usable = review[
        review["review_priority"].astype(str).isin(["A", "B", "C"])
        & review["review_class"].astype(str).isin(["ready_burden_and_variant", "burden_anchor_only"])
    ]
    return {
        "review_csv": str(review_csv),
        "usable_review_genes": int(usable["gene"].nunique()),
        "usable_review_dyads": len(usable),
        "usable_review_class_counts": {
            str(k): int(v) for k, v in usable["review_class"].value_counts().items()
        },
    }


def main() -> None:
    args = parse_args()
    variant = pd.read_csv(args.variant_wide)
    burden = pd.read_csv(args.burden_wide)

    summary = pd.concat(
        [
            summarize_frame(burden, granularity="burden"),
            summarize_frame(variant, granularity="variant"),
        ],
        ignore_index=True,
    )
    rollup = domain_rollup(summary)

    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    args.domain_rollup_csv.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(args.output_csv, index=False)
    rollup.to_csv(args.domain_rollup_csv, index=False)
    write_json(
        args.manifest,
        {
            "schema_id": "stage8_full_panel_summary_v1",
            "variant_wide": str(args.variant_wide),
            "burden_wide": str(args.burden_wide),
            "summary_csv": str(args.output_csv),
            "domain_rollup_csv": str(args.domain_rollup_csv),
            "counting_unit": "unique_clinical_comparison",
            "default_policy": "P_MLE",
            "default_predicate": "mask_clipped_disagree_MLE",
            "headline_filters": [
                "filter_dyad_permissive",
                "filter_observed",
                "mask_meaningful_lr",
                "filter_target_gt1_MLE",
            ],
            "n_summary_rows": len(summary),
            "n_domain_rollup_rows": len(rollup),
            **review_scope(args.review_csv),
        },
    )


if __name__ == "__main__":
    main()
