#!/usr/bin/env python3
# ruff: noqa: E402
"""Stage 8 generic scorer - emits wide tables at variant-level and class-burden granularities.

Reads dyad-permissive phenotype matchers, scoring policies, and the per-tuple
anchor targets from `compute_anchor_targets.py`, then scores each admissible
row against every manuscript-reported and transparency-only policy. Emits a
wide CSV with all per-policy kernel outputs, disagreement masks, direction
columns, log10_LR_fold magnitudes, target-validity gates, and admissibility
filter flags.

Locked design parameters per
`.dev/plans/2026-04-29_stage8_empirical_analysis_implementation.md`:

- 9 policies: P_MLE (S0 headline), P_MLE_CI_upper, P_MLE_CI_lower, P_MLE_x0.5,
  P_MLE_x2, P_anchor_chained, P_anchor_clinvar_only, P_anchor_canonical_only,
  P_anchor_gene_pooled.
- Three masks per policy: raw / clipped / tier-flip.
- LR-fold convention: emit `log10_LR_p`, `log10_LR_f`, `log10_LR_fold = p - f`.
- Quality gates `K_carrier`, `W_max` from `config/stage8/scoring_policies.yaml`.

Usage:

    python score_stage8.py \\
        --source <variant_level.csv | az_row_universe_frozen.csv> \\
        --anchor-targets runs/{run_id}/stage8/anchor_targets.csv \\
        --dyads config/stage8/dyads.yaml \\
        --policies config/stage8/scoring_policies.yaml \\
        --granularity {variant,burden} \\
        [--variant-level-for-phenotype-map <variant_level.csv>]   # burden only
        [--clinvar-status-tsv <variant_id,clinvar_status>.tsv]    # variant only
        --output runs/{run_id}/stage8/scored_{variant,burden}_wide.csv
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable
import math
from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline.delta_EP_kernel import delta_EP_kernel, tier_from_ep
from scripts.pipeline_common import LN10, OR_INTERVAL_WIDTH_LABEL, conservative_cp_or_bounds

# Locked grid edges per strategy memo.
CARRIER_BIN_EDGES: list[tuple[int, float]] = [
    (1, 2), (3, 5), (6, 15), (16, 50), (51, 200), (201, float("inf")),
]
CASE_FRAC_BIN_EDGES: list[tuple[float, float]] = [
    (0.0, 0.01), (0.01, 0.05), (0.05, 0.20), (0.20, 1.001),
]

POLICY_IDS: tuple[str, ...] = (
    "MLE", "MLE_CI_upper", "MLE_CI_lower", "MLE_x0.5", "MLE_x2",
    "anchor_chained", "anchor_clinvar_only", "anchor_canonical_only",
    "anchor_gene_pooled",
)
SOURCE_REPORT_CODE_RE = re.compile(r"\bSource of report of ([A-Z][0-9]{2,3})\b")
PRIMARY_PREFIX_RANK: dict[str, int] = {
    # Prefer the combined endpoint when AZ exposes it, then hospital/registry
    # sources, then source-report/self-report labels. Ties are broken by
    # phenotype_id for deterministic unique-comparison summaries.
    "Union": 0,
    "41202": 1,
    "40006": 2,
    "40001": 3,
    "40002": 4,
}
SOURCE_REPORT_PREFIXES: frozenset[str] = frozenset({
    "131338",
    "131339",
    "131350",
    "131351",
    "131352",
    "131353",
})

# Variant-level consequence mapping. `assign_variant_class` is retained as a
# legacy compact label; scored variant-level outputs also carry
# `consequence_class` and `class_definition_source` so VEP-only classes are not
# confused with AZ collapsing masks.
PTV_CONSEQUENCES: frozenset[str] = frozenset({
    "frameshift_variant", "stop_gained", "splice_acceptor_variant",
    "splice_donor_variant", "start_lost", "stop_lost",
})
RAREDMG_CONSEQUENCES: frozenset[str] = frozenset({
    "missense_variant",
    "conservative_inframe_deletion", "disruptive_inframe_deletion",
    "conservative_inframe_insertion", "disruptive_inframe_insertion",
    "splice_region_variant",
})
SYN_CONSEQUENCES: frozenset[str] = frozenset({"synonymous_variant"})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def carrier_bin(a_plus_b: float) -> str:
    for lo, hi in CARRIER_BIN_EDGES:
        if lo <= a_plus_b <= hi:
            hi_label = "inf" if hi == float("inf") else str(int(hi))
            return f"[{lo},{hi_label}]"
    return "none"


def case_frac_bin(p: float) -> str:
    if pd.isna(p):
        return "none"
    for lo, hi in CASE_FRAC_BIN_EDGES:
        if lo <= p < hi:
            return f"[{lo},{hi})"
    return "none"


def primary_prefix_rank(prefix: object) -> int:
    text = str(prefix)
    if text in PRIMARY_PREFIX_RANK:
        return PRIMARY_PREFIX_RANK[text]
    if text in SOURCE_REPORT_PREFIXES:
        return 50
    if text.startswith("20") or text in {"6150", "2443", "120007"}:
        return 60
    return 90


def comparison_code(prefix: object, code: object) -> str:
    """Clinical-code key used for unique-comparison summaries.

    ICD-like labels are deduplicated across ascertainment prefixes by code
    alone. Numeric field/self-report labels are source-qualified to avoid UKB
    field-code collisions such as `20001#1074` versus `20002#1074`.
    """
    prefix_text = str(prefix)
    code_text = str(code)
    if code_text.isdigit():
        return f"{prefix_text}#{code_text}"
    return code_text


def annotate_primary_comparisons(
    df: pd.DataFrame,
    *,
    entity_cols: list[str],
    class_col: str,
) -> pd.DataFrame:
    """Attach deterministic clinical-comparison identity columns."""
    df = df.copy()
    df["primary_prefix_rank"] = df["phenotype_prefix"].apply(primary_prefix_rank)
    df["clinical_comparison_code"] = [
        comparison_code(prefix, code)
        for prefix, code in zip(df["phenotype_prefix"], df["phenotype_icd_code"], strict=False)
    ]
    key_cols = [
        "gene",
        "dyad",
        "ancestry",
        class_col,
        *entity_cols,
        "clinical_comparison_code",
    ]
    df["comparison_key"] = df[key_cols].astype(str).agg("|".join, axis=1)
    tie_cols = [
        "comparison_key",
        "primary_prefix_rank",
        "phenotype_id",
        *[col for col in entity_cols if col in df.columns],
    ]
    primary_index = (
        df.sort_values(tie_cols, kind="mergesort")
        .groupby("comparison_key", dropna=False)
        .head(1)
        .index
    )
    df["is_primary_comparison"] = df.index.isin(primary_index)
    return df


def assign_variant_class(consequence_type: str | None) -> str:
    """Map AZ `consequence_type` to {ptv, raredmg, syn, other}.

    Joined consequence types (e.g. "missense_variant&splice_region_variant")
    are split on "&" and the highest-ranking class is returned in priority
    order PTV -> raredmg -> syn -> other.
    """
    if not isinstance(consequence_type, str):
        return "other"
    parts = consequence_type.split("&")
    if any(p in PTV_CONSEQUENCES for p in parts):
        return "ptv"
    if any(p in RAREDMG_CONSEQUENCES for p in parts):
        return "raredmg"
    if any(p in SYN_CONSEQUENCES for p in parts):
        return "syn"
    return "other"


def assign_consequence_class(consequence_type: str | None) -> str:
    """Map AZ `consequence_type` to the variant-level class vocabulary.

    These labels are deliberately not AZ burden-mask names. In particular,
    `missense_or_damaging_proxy` is consequence-derived and does not imply the
    rare/damaging frequency and score gates used by AZ `raredmg` masks.
    """
    legacy = assign_variant_class(consequence_type)
    return {
        "ptv": "ptv",
        "raredmg": "missense_or_damaging_proxy",
        "syn": "synonymous",
        "other": "other",
    }[legacy]


def parse_phenotype_parts(phenotype_name: str | None) -> tuple[str, str]:
    """Return `(prefix, clinical_code)` from an AZ phenotype label.

    Most labels are three-field values such as `41202#I42#Cardiomyopathy`.
    Source-report labels are two-field values such as
    `131339#Source of report of I42 (Cardiomyopathy)`; for those rows the
    clinical ICD code is embedded in the label rather than the second field.
    """
    if not isinstance(phenotype_name, str):
        return "", ""
    parts = phenotype_name.split("#", maxsplit=2)
    prefix = parts[0] if parts else ""
    if len(parts) == 2:
        match = SOURCE_REPORT_CODE_RE.search(parts[1])
        return prefix, match.group(1) if match else prefix
    code = parts[1] if len(parts) > 1 else ""
    return prefix, code


def phenotype_code_matches_pattern(code: str, pattern: str) -> bool:
    """Match exact ICD/block patterns plus leaf ICD codes."""
    code = str(code)
    pattern = str(pattern)
    if not code or not pattern:
        return False
    if pattern.startswith("Block "):
        return code == pattern
    return code == pattern or code.startswith(pattern)


def self_report_code_matches(prefix: str, code: str, configured_code: str) -> bool:
    """Match source-qualified self-report/field codes.

    Stage 8 configs use `prefix#code` strings, e.g. `20002#1074`.
    Unqualified codes are rejected because UKB self-report code numbers can
    collide across fields, such as `20001#1074#acute myeloid leukaemia`
    versus `20002#1074#angina`.
    """
    configured_code = str(configured_code)
    prefix = str(prefix)
    code = str(code)
    if "#" in configured_code:
        return configured_code == f"{prefix}#{code}"
    return False


def assign_dyad_to_phenotype(
    gene: str, phenotype_name: str | None, dyads_cfg: dict
) -> str | None:
    """Apply the dyad-permissive matcher.

    A phenotype is admitted to a dyad if its ICD code matches any of the
    dyad's `icd_patterns` (interpreted as ICD prefix or block) or any of
    the dyad's `self_report_codes`, regardless of source prefix
    (Union/41202/40006/20001/etc).
    """
    if not isinstance(phenotype_name, str):
        return None
    phenotype_prefix, clinical_code = parse_phenotype_parts(phenotype_name)
    gene_dyads = dyads_cfg.get(gene, {})
    for dyad_short, cfg in gene_dyads.items():
        if any(
            phenotype_code_matches_pattern(clinical_code, pat)
            for pat in cfg.get("exclude_icd_patterns", [])
        ):
            continue
        for pat in cfg.get("icd_patterns", []):
            if phenotype_code_matches_pattern(clinical_code, pat):
                return f"{gene}_{dyad_short}"
        for code in cfg.get("self_report_codes", []):
            if self_report_code_matches(phenotype_prefix, clinical_code, str(code)):
                return f"{gene}_{dyad_short}"
    return None


def compute_targets_per_policy(
    or_hat: float,
    or_lower: float,
    or_upper: float,
    target_or_anchor_chained: float,
    target_or_anchor_clinvar: float,
    target_or_anchor_canonical: float,
    target_or_anchor_gene_pooled: float,
) -> dict[str, float]:
    """Return a {policy_id: target_or} mapping for one row."""
    return {
        "MLE": or_hat,
        "MLE_CI_upper": or_upper,
        "MLE_CI_lower": or_lower,
        "MLE_x0.5": 0.5 * or_hat if not pd.isna(or_hat) else np.nan,
        "MLE_x2": 2.0 * or_hat if not pd.isna(or_hat) else np.nan,
        "anchor_chained": target_or_anchor_chained,
        "anchor_clinvar_only": target_or_anchor_clinvar,
        "anchor_canonical_only": target_or_anchor_canonical,
        "anchor_gene_pooled": target_or_anchor_gene_pooled,
    }


def normalize_clinvar_status(value: object) -> str:
    """Normalize ClinVar labels to the Stage 8 bucket vocabulary."""
    if value is None or pd.isna(value):
        return "no_entry"
    raw = str(value).strip()
    if not raw:
        return "no_entry"
    compact = raw.lower().replace("_", " ").replace("-", " ")
    compact = " ".join(compact.split())
    token = compact.replace(" ", "")

    if token in {"noentry", "none", "nan", "notprovided", "notclassified"}:
        return "no_entry"
    if token in {"p", "lp", "plp", "p/lp", "pathogenic", "likelypathogenic"}:
        return "P/LP"
    if token in {"b", "lb", "blb", "b/lb", "benign", "likelybenign"}:
        return "B/LB"
    if token in {"vus", "uncertainsignificance", "uncertain"}:
        return "VUS"
    if "conflicting" in compact:
        return "VUS"

    has_path = "pathogenic" in compact
    has_benign = "benign" in compact
    if has_path and not has_benign:
        return "P/LP"
    if has_benign and not has_path:
        return "B/LB"
    if "uncertain significance" in compact:
        return "VUS"
    return "other"


def load_clinvar_status_map(path: Path) -> dict[str, str]:
    """Load variant_id -> normalized ClinVar status from CSV/TSV.

    Accepts either a direct `clinvar_status` column or the bucket/significance
    columns emitted by the retained BRCA1 ClinVar pilot.
    """
    sep = "\t" if path.suffix.lower() in {".tsv", ".tab"} else ","
    frame = pd.read_csv(path, sep=sep, low_memory=False)
    if "variant_id" not in frame.columns:
        raise SystemExit(f"{path} missing required column: variant_id")
    status_col = next(
        (
            col for col in ("clinvar_status", "clinvar_bucket", "clinical_significance")
            if col in frame.columns
        ),
        None,
    )
    if status_col is None:
        raise SystemExit(
            f"{path} missing one of: clinvar_status, clinvar_bucket, clinical_significance"
        )
    slim = frame[["variant_id", status_col]].dropna(subset=["variant_id"]).copy()
    slim["variant_id"] = slim["variant_id"].astype(str)
    slim["clinvar_status"] = slim[status_col].apply(normalize_clinvar_status)
    slim = slim.drop_duplicates("variant_id", keep="first")
    return dict(zip(slim["variant_id"], slim["clinvar_status"], strict=False))


def score_cell(
    a: int, b: int, n1: int, n2: int, target_or: float
) -> dict[str, float | bool | int]:
    """Score a single (a, b, n1, n2, target_or) cell via the kernel.

    Returns a flat dict of float/bool/int scalars. Missing or non-positive
    target_or yields all-NaN/False/0 outputs (the row is treated as
    non-scoreable for that policy).
    """
    if pd.isna(target_or) or target_or <= 0:
        return {
            "EP_p": np.nan, "EP_f": np.nan,
            "log10_LR_p": np.nan, "log10_LR_f": np.nan,
            "saturated_p": False, "saturated_f": False,
            "tier_p": 0, "tier_f": 0,
        }
    res = delta_EP_kernel(int(a), int(b), int(n1), int(n2), float(target_or))
    ep_p = float(np.asarray(res["plug_in_EP"]).item())
    ep_f = float(np.asarray(res["fixed_EP"]).item())
    log_lr_p_nat = float(np.asarray(res["plug_in_logLR"]).item())
    log_lr_f_nat = float(np.asarray(res["fixed_logLR"]).item())
    return {
        "EP_p": ep_p,
        "EP_f": ep_f,
        "log10_LR_p": log_lr_p_nat / LN10 if math.isfinite(log_lr_p_nat) else np.nan,
        "log10_LR_f": log_lr_f_nat / LN10 if math.isfinite(log_lr_f_nat) else np.nan,
        "saturated_p": bool(np.asarray(res["saturated_plug_in"]).item()),
        "saturated_f": bool(np.asarray(res["saturated_fixed"]).item()),
        "tier_p": int(tier_from_ep(np.array([ep_p]))[0]),
        "tier_f": int(tier_from_ep(np.array([ep_f]))[0]),
    }


def policy_columns_for_row(
    a_plus_b: int,
    target_or: float,
    score: dict[str, float | bool | int],
    cap: float,
    threshold: float,
) -> dict[str, float | bool | int]:
    """Compute the per-policy column values for one (row, policy) pair."""
    ep_p = score["EP_p"]
    ep_f = score["EP_f"]
    log10_p = score["log10_LR_p"]
    log10_f = score["log10_LR_f"]
    finite = (
        not pd.isna(ep_p) and not pd.isna(ep_f)
        and not pd.isna(log10_p) and not pd.isna(log10_f)
    )
    scoreable = finite and (a_plus_b >= 1)

    if scoreable:
        ep_p_c = float(np.clip(ep_p, -cap, cap))
        ep_f_c = float(np.clip(ep_f, -cap, cap))
        delta_ep = ep_p - ep_f
        delta_ep_c = ep_p_c - ep_f_c
        delta_tier = score["tier_p"] - score["tier_f"]
        log10_lr_fold = log10_p - log10_f
        mask_raw = abs(delta_ep) >= threshold
        mask_clipped = abs(delta_ep_c) >= threshold
        mask_tier = delta_tier != 0
        sign_raw = int(np.sign(delta_ep))
        sign_clipped = int(np.sign(delta_ep_c))
    else:
        ep_p_c = ep_f_c = np.nan
        delta_ep = delta_ep_c = log10_lr_fold = np.nan
        delta_tier = 0
        mask_raw = mask_clipped = mask_tier = False
        sign_raw = sign_clipped = 0

    target_gt1 = bool(
        target_or is not None and not pd.isna(target_or) and target_or > 1.0
    )

    return {
        "target_or": target_or,
        "EP_p": ep_p,
        "EP_f": ep_f,
        "EP_p_clipped": ep_p_c,
        "EP_f_clipped": ep_f_c,
        "delta_EP": delta_ep,
        "delta_EP_clipped": delta_ep_c,
        "delta_tier": delta_tier,
        "tier_p": score["tier_p"],
        "tier_f": score["tier_f"],
        "saturated_p": score["saturated_p"],
        "saturated_f": score["saturated_f"],
        "log10_LR_p": score["log10_LR_p"],
        "log10_LR_f": score["log10_LR_f"],
        "log10_LR_fold": log10_lr_fold,
        "abs_log10_LR_fold": abs(log10_lr_fold) if scoreable else np.nan,
        "mask_raw_disagree": bool(mask_raw),
        "mask_clipped_disagree": bool(mask_clipped),
        "mask_tier_flip": bool(mask_tier),
        "sign_raw": sign_raw,
        "sign_clipped": sign_clipped,
        "tier_upgrade": bool(scoreable and delta_tier > 0),
        "tier_downgrade": bool(scoreable and delta_tier < 0),
        "filter_target_gt1": target_gt1,
    }


# ---------------------------------------------------------------------------
# Shared row-pipeline (used by both granularities)
# ---------------------------------------------------------------------------


def attach_filters_and_estimators(
    df: pd.DataFrame, k_carrier: int, w_max: float
) -> pd.DataFrame:
    """Add conservative CP-derived OR bounds and shared filter flags.

    Expects `df` to already carry integer `a, b, c, d, N1, N2` columns and
    string `phenotype_name`. Mutates a copy.
    """
    df = df.copy()
    cp = conservative_cp_or_bounds(df["a"].values, df["b"].values, df["c"].values, df["d"].values)
    df["OR_hat"] = cp["or_hat"]
    df["OR_hat_conservative_cp_lower"] = cp["or_lower"]
    df["OR_hat_conservative_cp_upper"] = cp["or_upper"]
    # Public-facing names make the construction explicit. They are endpoint
    # combinations of marginal CP intervals, not a 95% OR confidence interval.
    df["OR_hat_CP_endpoint_lower"] = df["OR_hat_conservative_cp_lower"]
    df["OR_hat_CP_endpoint_upper"] = df["OR_hat_conservative_cp_upper"]
    df["OR_hat_CP_endpoint_label"] = (
        "CP_endpoint_lower/CP_endpoint_upper conservative marginal construction; "
        "not a 95% OR confidence interval"
    )
    # Historical compatibility aliases retained for existing Stage 8 summaries
    # and notebooks. New public-facing materials use CP_endpoint_* names.
    df["OR_hat_CP_lower"] = df["OR_hat_conservative_cp_lower"]
    df["OR_hat_CP_upper"] = df["OR_hat_conservative_cp_upper"]
    df["OR_hat_interval_method"] = cp["or_interval_method"]
    df["OR_hat_interval_label"] = cp["or_interval_label"]
    df["OR_hat_interval_is_conditional_exact"] = cp["or_interval_is_conditional_exact"]
    df["OR_hat_interval_alpha"] = cp["or_interval_alpha"]
    df["log10_LR_p_OR_hat"] = cp["log10_lr_hat"]
    df["log10_OR_conservative_cp_lower_OR_hat"] = cp["log10_lr_lower"]
    df["log10_OR_conservative_cp_upper_OR_hat"] = cp["log10_lr_upper"]
    df["log10_OR_conservative_cp_width_OR_hat"] = cp["log10_lr_ci_width"]
    # Compatibility aliases retained for existing Stage 8 summaries and notebooks.
    df["log10_LR_CP_lower_OR_hat"] = df["log10_OR_conservative_cp_lower_OR_hat"]
    df["log10_LR_CP_upper_OR_hat"] = df["log10_OR_conservative_cp_upper_OR_hat"]
    df["log10_LR_CI_width_OR_hat"] = df["log10_OR_conservative_cp_width_OR_hat"]
    df["log10_LR_CI_width_OR_hat_method"] = OR_INTERVAL_WIDTH_LABEL
    df["a_plus_b"] = df["a"] + df["b"]

    with np.errstate(divide="ignore", invalid="ignore"):
        df["case_carrier_fraction"] = df["a"] / df["N1"].replace(0, np.nan)
        df["control_carrier_fraction"] = df["b"] / df["N2"].replace(0, np.nan)

    df["filter_dyad_permissive"] = df["dyad"].notna()
    df["filter_observed"] = df["a_plus_b"] >= 1
    df["filter_finite"] = (
        (df["a"] >= 1) & (df["b"] >= 1) & (df["c"] >= 1) & (df["d"] >= 1)
    )
    df["filter_carrier_floor"] = df["a_plus_b"] >= k_carrier
    df["filter_lr_stable"] = df["log10_LR_CI_width_OR_hat"] <= w_max
    df["mask_meaningful_lr"] = (
        df["filter_finite"] & df["filter_carrier_floor"] & df["filter_lr_stable"]
    )

    parsed_phenotypes = df["phenotype_name"].apply(parse_phenotype_parts)
    df["phenotype_prefix"] = parsed_phenotypes.str[0]
    df["phenotype_icd_code"] = parsed_phenotypes.str[1]
    df["filter_ascertainment_Union"] = df["phenotype_prefix"] == "Union"
    df["filter_ascertainment_hospital"] = df["phenotype_prefix"].isin(
        ["41202", "40001", "40002"]
    )
    df["filter_ascertainment_registry"] = df["phenotype_prefix"] == "40006"
    df["filter_ascertainment_selfreport"] = (
        df["phenotype_prefix"].astype(str).str.startswith("20")
    )
    df["filter_ancestry_european"] = df["ancestry"] == "European"

    df["bin_carrier"] = df["a_plus_b"].apply(carrier_bin)
    df["bin_case_carrier_fraction"] = df["case_carrier_fraction"].apply(case_frac_bin)
    return df


def score_rows_against_policies(
    df: pd.DataFrame,
    anchor_lookup: dict,
    *,
    cap: float,
    threshold: float,
    policy_ids: Iterable[str] = POLICY_IDS,
) -> pd.DataFrame:
    """Score each row against each policy and append per-policy columns.

    Builds a {column_name: list[value]} dict in one pass over rows, then
    concatenates with the input frame. Uses pre-allocated lists to avoid
    setdefault-per-cell overhead.
    """
    pids = tuple(policy_ids)
    # Pre-allocate output column lists.
    per_policy_subkeys = (
        "target_or", "EP_p", "EP_f", "EP_p_clipped", "EP_f_clipped",
        "delta_EP", "delta_EP_clipped", "delta_tier", "tier_p", "tier_f",
        "saturated_p", "saturated_f", "log10_LR_p", "log10_LR_f",
        "log10_LR_fold", "abs_log10_LR_fold",
        "mask_raw_disagree", "mask_clipped_disagree", "mask_tier_flip",
        "sign_raw", "sign_clipped", "tier_upgrade", "tier_downgrade",
        "filter_target_gt1",
    )
    out: dict[str, list] = {
        f"{sub}_{pid}": [] for pid in pids for sub in per_policy_subkeys
    }
    out["anchor_priority_used"] = []
    out["x_g_clinvar"] = []
    out["x_g_canonical"] = []
    out["x_g_gene_pooled"] = []
    out["clinvar_anchor_status"] = []
    out["clinvar_carrier_union_method"] = []
    out["anchor_row_found"] = []
    out["anchor_mask_union_method"] = []
    out["canonical_mask_union_method"] = []
    out["gene_pooled_mask_union_method"] = []

    for _, row in df.iterrows():
        a, b = int(row["a"]), int(row["b"])
        n1, n2 = int(row["N1"]), int(row["N2"])
        a_plus_b = int(row["a_plus_b"])
        anchor_key = (row["gene"], row["ancestry"], row["phenotype_id"], row["dyad"])
        anchor = anchor_lookup.get(anchor_key)
        anchor_row_found = anchor is not None
        if anchor is None:
            anchor = {}
        targets = compute_targets_per_policy(
            or_hat=row["OR_hat"],
            or_lower=row["OR_hat_conservative_cp_lower"],
            or_upper=row["OR_hat_conservative_cp_upper"],
            target_or_anchor_chained=anchor.get("target_or_anchor", np.nan),
            target_or_anchor_clinvar=anchor.get("x_g_clinvar", np.nan),
            target_or_anchor_canonical=anchor.get("x_g_canonical", np.nan),
            target_or_anchor_gene_pooled=anchor.get("x_g_gene_pooled", np.nan),
        )
        for pid in pids:
            target_or = targets[pid]
            target_or_f = float(target_or) if not pd.isna(target_or) else np.nan
            score = score_cell(a, b, n1, n2, target_or_f)
            cells = policy_columns_for_row(a_plus_b, target_or_f, score, cap=cap, threshold=threshold)
            for subkey, value in cells.items():
                out[f"{subkey}_{pid}"].append(value)

        out["anchor_priority_used"].append(anchor.get("anchor_priority_used", "none"))
        out["x_g_clinvar"].append(anchor.get("x_g_clinvar", np.nan))
        out["x_g_canonical"].append(anchor.get("x_g_canonical", np.nan))
        out["x_g_gene_pooled"].append(anchor.get("x_g_gene_pooled", np.nan))
        out["clinvar_anchor_status"].append(
            anchor.get(
                "clinvar_anchor_status",
                "unknown" if anchor_row_found else "no_anchor_row_for_phenotype_id",
            )
        )
        out["clinvar_carrier_union_method"].append(
            anchor.get(
                "clinvar_carrier_union_method",
                "unknown" if anchor_row_found else "no_anchor_row_for_phenotype_id",
            )
        )
        out["anchor_row_found"].append(anchor_row_found)
        out["anchor_mask_union_method"].append(
            anchor.get("anchor_mask_union_method", "unknown")
        )
        out["canonical_mask_union_method"].append(
            anchor.get("canonical_mask_union_method", "unknown")
        )
        out["gene_pooled_mask_union_method"].append(
            anchor.get("gene_pooled_mask_union_method", "unknown")
        )

    out_df = pd.DataFrame(out)
    return pd.concat([df.reset_index(drop=True), out_df], axis=1)


# ---------------------------------------------------------------------------
# Granularity entry points
# ---------------------------------------------------------------------------


def _gates(policies_cfg: dict) -> tuple[int, float, float, float]:
    g = policies_cfg["gates"]
    return int(g["K_carrier"]), float(g["W_max"]), float(g["ep_clip_cap"]), float(g["disagreement_threshold"])


def _filter_to_target_genes_and_dyad(
    df: pd.DataFrame, dyads_cfg: dict
) -> pd.DataFrame:
    target_genes = sorted(dyads_cfg.keys())
    df = df[df["gene"].isin(target_genes)].copy()
    df["dyad"] = [
        assign_dyad_to_phenotype(g, n, dyads_cfg)
        for g, n in zip(df["gene"], df["phenotype_name"], strict=False)
    ]
    return df[df["dyad"].notna()].reset_index(drop=True)


def score_burden_granularity(
    row_universe: pd.DataFrame,
    anchor_targets: pd.DataFrame,
    dyads_cfg: dict,
    policies_cfg: dict,
    phenotype_name_map: dict[str, str],
) -> pd.DataFrame:
    """Score class-burden rows from az_row_universe_frozen.csv."""
    K, W, cap, thr = _gates(policies_cfg)

    df = row_universe.copy()
    mapped_phenotype = df["phenotype_id"].map(phenotype_name_map)
    if "phenotype_name" in df.columns:
        df["phenotype_name"] = df["phenotype_name"].fillna(mapped_phenotype)
    elif "dyad_phenotype" in df.columns:
        dyad_phenotype = df["dyad_phenotype"]
        df["phenotype_name"] = dyad_phenotype.where(
            dyad_phenotype.astype(str).str.contains("#", regex=False),
            mapped_phenotype,
        ).fillna(mapped_phenotype)
    else:
        df["phenotype_name"] = mapped_phenotype
    df = _filter_to_target_genes_and_dyad(df, dyads_cfg)
    df["class_definition_source"] = "az_collapsing_mask"
    df["burden_cell_id"] = (
        df["gene"].astype(str)
        + "|"
        + df["dyad"].astype(str)
        + "|"
        + df["ancestry"].astype(str)
        + "|"
        + df["scored_variant_class"].astype(str)
    )

    df = attach_filters_and_estimators(df, k_carrier=K, w_max=W)
    df = annotate_primary_comparisons(
        df,
        entity_cols=[],
        class_col="scored_variant_class",
    )

    # Burden-level placeholders: no per-row clinvar_status; placebo flag
    # tracks the synonymous variant class.
    df["filter_clinvar_classified"] = False
    df["filter_clinvar_plp"] = False
    df["filter_clinvar_vus"] = False
    df["filter_clinvar_lb_b"] = False
    df["filter_synonymous_placebo"] = df["scored_variant_class"] == "syn"
    df["clinvar_composition_status"] = "not_available_no_variant_composition_table"
    df["n_variants_in_burden"] = pd.NA
    df["n_variants_clinvar_classified"] = pd.NA
    df["n_variants_clinvar_plp"] = pd.NA
    df["n_variants_clinvar_vus"] = pd.NA
    df["n_variants_clinvar_lb_b"] = pd.NA

    anchor_lookup = anchor_targets.set_index(
        ["gene", "ancestry", "phenotype_id", "dyad"]
    ).to_dict(orient="index")

    return score_rows_against_policies(df, anchor_lookup, cap=cap, threshold=thr)


def score_variant_granularity(
    variant_level: pd.DataFrame,
    anchor_targets: pd.DataFrame,
    dyads_cfg: dict,
    policies_cfg: dict,
    clinvar_status_map: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Score variant-level rows from variant_level.csv.

    Constructs (a, b, c, d, N1, N2) per variant-phenotype-ancestry row.
    Carriers under the dominant model are the sum of heterozygous (no_ab_*)
    and homozygous (no_bb_*) columns. The fractional `ab_or_bb_*` columns
    in this snapshot are NOT counts - using them gives all-zero a/b.
    """
    K, W, cap, thr = _gates(policies_cfg)

    df = variant_level.copy()
    df = _filter_to_target_genes_and_dyad(df, dyads_cfg)

    df["a"] = (df["no_ab_cases"].fillna(0) + df["no_bb_cases"].fillna(0)).astype(int)
    df["b"] = (df["no_ab_controls"].fillna(0) + df["no_bb_controls"].fillna(0)).astype(int)
    df["N1"] = df["no_cases"].fillna(0).astype(int)
    df["N2"] = df["no_controls"].fillna(0).astype(int)
    df["c"] = df["N1"] - df["a"]
    df["d"] = df["N2"] - df["b"]

    df["legacy_variant_class"] = df["consequence_type"].apply(assign_variant_class)
    df["consequence_class"] = df["consequence_type"].apply(assign_consequence_class)
    df["variant_class"] = df["consequence_class"]
    df["scored_variant_class"] = df["consequence_class"]
    df["class_definition_source"] = "vep_consequence_only"

    if clinvar_status_map:
        df["clinvar_status"] = (
            df["variant_id"].map(clinvar_status_map).apply(normalize_clinvar_status)
        )
    else:
        df["clinvar_status"] = "no_entry"

    df = attach_filters_and_estimators(df, k_carrier=K, w_max=W)
    df = annotate_primary_comparisons(
        df,
        entity_cols=["variant_id"],
        class_col="consequence_class",
    )

    df["filter_clinvar_classified"] = df["clinvar_status"].isin({"P/LP", "VUS", "B/LB"})
    df["filter_clinvar_plp"] = df["clinvar_status"] == "P/LP"
    df["filter_clinvar_vus"] = df["clinvar_status"] == "VUS"
    df["filter_clinvar_lb_b"] = df["clinvar_status"] == "B/LB"
    df["filter_synonymous_placebo"] = df["consequence_class"] == "synonymous"

    anchor_lookup = anchor_targets.set_index(
        ["gene", "ancestry", "phenotype_id", "dyad"]
    ).to_dict(orient="index")

    return score_rows_against_policies(df, anchor_lookup, cap=cap, threshold=thr)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--anchor-targets", type=Path, required=True)
    parser.add_argument("--dyads", type=Path, required=True)
    parser.add_argument("--policies", type=Path, required=True)
    parser.add_argument("--granularity", choices=["variant", "burden"], required=True)
    parser.add_argument("--variant-level-for-phenotype-map", type=Path, default=None,
                        help="Required for burden granularity: provides phenotype_id -> name map.")
    parser.add_argument("--clinvar-status-tsv", type=Path, default=None,
                        help="Optional CSV/TSV with variant_id plus clinvar_status, clinvar_bucket, or clinical_significance.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    dyads_cfg = yaml.safe_load(args.dyads.read_text(encoding="utf-8"))
    policies_cfg = yaml.safe_load(args.policies.read_text(encoding="utf-8"))
    anchor_targets = pd.read_csv(args.anchor_targets)

    if args.granularity == "burden":
        if args.variant_level_for_phenotype_map is None:
            raise SystemExit(
                "--variant-level-for-phenotype-map required for burden granularity"
            )
        row_universe = pd.read_csv(args.source)
        vl = pd.read_csv(
            args.variant_level_for_phenotype_map,
            usecols=["phenotype_id", "phenotype_name"],
            low_memory=False,
        )
        ph_map = (
            vl.drop_duplicates("phenotype_id")
            .set_index("phenotype_id")["phenotype_name"]
            .to_dict()
        )
        out = score_burden_granularity(
            row_universe, anchor_targets, dyads_cfg, policies_cfg, ph_map
        )
    else:
        clinvar_status_map: dict[str, str] | None = None
        if args.clinvar_status_tsv:
            clinvar_status_map = load_clinvar_status_map(args.clinvar_status_tsv)
        variant_level = pd.read_csv(args.source, low_memory=False)
        out = score_variant_granularity(
            variant_level, anchor_targets, dyads_cfg, policies_cfg, clinvar_status_map
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)


if __name__ == "__main__":
    main()
