#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from validate_archetypes import validate_variant_dir
from workpacks.ps4lr_profile_run.methods import (
    ci_dampened_or_boundary,
    fixed_boundary_p,
    log_partial_beta,
    ps4_llr,
    rowlands_p_boundary,
    tier_from_ps4_llr,
)

PROFILE_OUTPUTS = {
    "profile_a": "profile_A",
    "profile_b": "profile_B",
    "profile_c1": "profile_C1",
    "profile_c2": "profile_C2",
    "saturation": "saturation",
    "profile_s13": "profile_S13",
    "profile_d": "profile_D",
    "profile_f": "profile_F",
}
EXPECTED_ROWS = {
    "profile_a": 16,
    "profile_b": 432,
    "profile_c1": 42,
    "profile_c2": 224,
    "saturation": 60,
    "profile_s13": 142,
}
SYNTHETIC_PROFILES = {"profile_d", "profile_f"}
TIER_RANK = {
    "very_strong_benign": -8,
    "strong_benign": -4,
    "moderate_benign": -2,
    "supporting_benign": -1,
    "vus": 0,
    "supporting_path": 1,
    "moderate_path": 2,
    "strong_path": 4,
    "very_strong_path": 8,
}
CUTPOINTS_EP = (-8.0, -4.0, -2.0, -1.0, 1.0, 2.0, 4.0, 8.0)
B_N_LEVELS = (1_000, 10_000, 100_000, 1_000_000, 5_000_000, 10_000_000)
B_MULTIPLIERS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
C1_NONASSOC = (1.0, 2.0, 5.0)
C2_ASSOC_LABELS = ("2", "bespoke", "4", "5")
C2_CI = (None, 70.0, 90.0, 95.0)
SAT_N_OVER_N = (0.05, 0.10, 0.20, 0.40, 0.80)
S13_AF = tuple(float(x) for x in np.geomspace(1e-5, 3e-4, 7))
S13_OR = tuple(float(x) for x in np.linspace(0.4, 1.6, 10))


@dataclass(frozen=True)
class Condition:
    condition_index: int
    condition_id: str
    profile: str
    subprofile: str
    source: str
    variant_id: str
    gene: str
    N1: int
    N2: int
    n: int
    true_or: float
    association_target_or: float
    nonassociation_boundary_or: float
    ci_dampening: float | None
    exploratory_note: str = ""

    @property
    def N(self) -> int:
        return self.N1 + self.N2

    @property
    def case_fraction(self) -> float:
        return self.N1 / self.N


@dataclass(frozen=True)
class Score:
    lr_c: float
    lr_d: float
    ep_c: float
    ep_d: float
    tier_c: str
    tier_d: str
    occupancy: float
    occupancy_c: float
    occupancy_d: float


def _stable_seed(*parts: object) -> int:
    digest = hashlib.sha256("|".join(str(part) for part in parts).encode("utf-8")).hexdigest()
    return int(digest[:16], 16) & 0xFFFFFFFF


def _git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, text=True).strip()
    except Exception:
        return "UNKNOWN"


def _read_plan(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"missing Tier 1 output-row plan: {path}")
    with path.open("r", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SystemExit(f"empty Tier 1 output-row plan: {path}")
    return rows


def _load_variants(variant_dir: Path) -> dict[str, dict[str, Any]]:
    variants: dict[str, dict[str, Any]] = {}
    for path in sorted(variant_dir.glob("*.yaml")):
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise SystemExit(f"{path}: YAML root must be mapping")
        variant_id = str(payload.get("variant_id") or path.stem)
        rep = payload["representative"]
        inputs = rep["inputs"]
        derived = rep["derived"]
        variants[variant_id] = {
            "variant_id": variant_id,
            "gene": payload.get("gene", variant_id),
            "consequence": payload.get("consequence", "unknown"),
            "N1": int(inputs["N1"]),
            "N2": int(inputs["N2"]),
            "f": float(inputs["f"]),
            "or_bespoke": float(inputs["or_bespoke"]),
            "a": int(derived["a"]),
            "b": int(derived["b"]),
            "c": int(derived["c"]),
            "d": int(derived["d"]),
            "n": int(derived["n"]),
            "r": float(derived["r"]),
        }
    return variants


def _load_pdf_cells(path: Path) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    with path.open("r", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            key = row["cell_id"]
            parsed = dict(row)
            for field in ("a", "b", "c", "d"):
                parsed[field] = int(row[field])
            for field in ("association_target_or", "nonassociation_boundary_or"):
                parsed[field] = float(row[field])
            ci = row["ci_dampening"].strip().lower()
            parsed["ci_dampening"] = None if ci in {"", "none"} else float(ci)
            out[key] = parsed
    return out


def _observed_or(a: int, b: int, c: int, d: int) -> float:
    return (a / c) / (b / d)


def _condition_from_counts(
    *,
    condition_index: int,
    condition_id: str,
    profile: str,
    subprofile: str,
    source: str,
    variant_id: str,
    gene: str,
    a: int,
    b: int,
    c: int,
    d: int,
    true_or: float,
    association_target_or: float,
    nonassociation_boundary_or: float = 1.0,
    ci_dampening: float | None = 95.0,
    exploratory_note: str = "",
) -> Condition:
    return Condition(
        condition_index=condition_index,
        condition_id=condition_id,
        profile=profile,
        subprofile=subprofile,
        source=source,
        variant_id=variant_id,
        gene=gene,
        N1=a + c,
        N2=b + d,
        n=a + b,
        true_or=max(float(true_or), 1e-9),
        association_target_or=max(float(association_target_or), 1e-9),
        nonassociation_boundary_or=max(float(nonassociation_boundary_or), 1e-9),
        ci_dampening=ci_dampening,
        exploratory_note=exploratory_note,
    )


def _condition_from_variant(
    row: dict[str, str],
    variant: dict[str, Any],
    *,
    association_target_or: float | None = None,
    nonassociation_boundary_or: float = 1.0,
    ci_dampening: float | None = 95.0,
    N1: int | None = None,
    N2: int | None = None,
    n: int | None = None,
    true_or: float | None = None,
    note: str = "",
) -> Condition:
    base_N1 = int(N1 if N1 is not None else variant["N1"])
    base_N2 = int(N2 if N2 is not None else variant["N2"])
    base_n = int(n if n is not None else variant["n"])
    base_n = max(1, min(base_n, base_N1 + base_N2))
    return Condition(
        condition_index=int(row["condition_index"]),
        condition_id=row["condition_id"],
        profile=row["profile"],
        subprofile=row["subprofile"],
        source=row["source"],
        variant_id=variant["variant_id"],
        gene=variant["gene"],
        N1=base_N1,
        N2=base_N2,
        n=base_n,
        true_or=float(true_or if true_or is not None else variant["or_bespoke"]),
        association_target_or=float(association_target_or if association_target_or is not None else variant["or_bespoke"]),
        nonassociation_boundary_or=float(nonassociation_boundary_or),
        ci_dampening=ci_dampening,
        exploratory_note=note,
    )


def _optional_float(row: dict[str, str], key: str, default: float | None = None) -> float | None:
    value = row.get(key, "")
    if value is None or str(value).strip() == "":
        return default
    return float(value)


def _condition_from_explicit_row(row: dict[str, str]) -> Condition:
    N1 = int(float(row["N1"]))
    N2 = int(float(row["N2"]))
    n = int(float(row["n"]))
    return Condition(
        condition_index=int(row["condition_index"]),
        condition_id=row["condition_id"],
        profile=row["profile"],
        subprofile=row["subprofile"],
        source=row["source"],
        variant_id=row["condition_id"],
        gene="SYNTHETIC",
        N1=N1,
        N2=N2,
        n=max(1, min(n, N1 + N2 - 1)),
        true_or=max(_optional_float(row, "true_or", 1.0) or 1.0, 1e-9),
        association_target_or=max(
            _optional_float(row, "association_target_or", 4.0) or 4.0, 1e-9
        ),
        nonassociation_boundary_or=max(
            _optional_float(row, "nonassociation_boundary_or", 1.0) or 1.0, 1e-9
        ),
        ci_dampening=_optional_float(row, "ci_dampening", 95.0),
        exploratory_note="Synthetic Profile D/F condition from explicit plan margins.",
    )


def _build_conditions(plan_rows: list[dict[str, str]], variants: dict[str, dict[str, Any]], pdf_cells: dict[str, dict[str, Any]]) -> dict[int, Condition]:
    conditions: dict[int, Condition] = {}

    pdf_map = {
        "S1_row_1_pdf_hypothetical": "S1_row1_or4",
        "S1_row_2_pdf_hypothetical": "S1_row2_or4",
        "S1_row_3_pdf_hypothetical": "S1_row3_or4",
        "S3_row_S4_pdf_hypothetical": "S3_row_S4_non1",
        "S3_row_S6_pdf_hypothetical": "S3_row_S6_non1",
        "S3_row_S9_pdf_hypothetical": "S3_row_S9_non1",
        "S4_row_S10_95ci_pdf_hypothetical": "S4_row_S10_ci95",
        "S4_row_S12_95ci_pdf_hypothetical": "S4_row_S12_ci95",
        "S4_row_S13_95ci_pdf_hypothetical": "S4_row_S13_ci95",
    }

    first_rows: dict[int, dict[str, str]] = {}
    for row in plan_rows:
        first_rows.setdefault(int(row["condition_index"]), row)

    for condition_index, row in first_rows.items():
        cid = row["condition_id"]
        source = row["source"]
        profile = row["profile"]
        if profile in SYNTHETIC_PROFILES:
            conditions[condition_index] = _condition_from_explicit_row(row)
        elif source in variants and profile == "profile_a":
            variant = variants[source]
            assoc = 4.0 if source == "V7_PTV_S13_like" else variant["or_bespoke"]
            conditions[condition_index] = _condition_from_variant(row, variant, association_target_or=assoc, ci_dampening=95.0)
        elif source in pdf_map:
            pdf = pdf_cells[pdf_map[source]]
            conditions[condition_index] = _condition_from_counts(
                condition_index=condition_index,
                condition_id=cid,
                profile=profile,
                subprofile=row["subprofile"],
                source=source,
                variant_id=source,
                gene="PDF_HYPOTHETICAL",
                a=pdf["a"],
                b=pdf["b"],
                c=pdf["c"],
                d=pdf["d"],
                true_or=_observed_or(pdf["a"], pdf["b"], pdf["c"], pdf["d"]),
                association_target_or=pdf["association_target_or"],
                nonassociation_boundary_or=pdf["nonassociation_boundary_or"],
                ci_dampening=pdf["ci_dampening"],
                exploratory_note="PDF anchor sampled from published 2x2 margins.",
            )
        elif profile == "profile_b":
            variant = variants[source]
            suffix = cid.rsplit("_n", 1)[1]
            n_level_text, x_level_text = suffix.split("_x")
            n_level = int(n_level_text) - 1
            x_level = int(x_level_text) - 1
            total_N = B_N_LEVELS[n_level]
            multiplier = B_MULTIPLIERS[x_level]
            N1 = max(1, int(round(float(variant["r"]) * total_N)))
            N2 = max(1, total_N - N1)
            if row["subprofile"] == "B1_fixed_carrier_count":
                n = max(1, int(round(float(variant["n"]) * multiplier)))
            else:
                f_rep = float(variant["n"]) / float(variant["N1"] + variant["N2"])
                n = max(1, int(round(f_rep * multiplier * total_N)))
            n = min(n, N1 + N2)
            conditions[condition_index] = _condition_from_variant(
                row,
                variant,
                association_target_or=variant["or_bespoke"],
                ci_dampening=95.0,
                N1=N1,
                N2=N2,
                n=n,
                note="Exploratory Profile B axes derived from abstract n/x indices in preflight plan.",
            )
        elif profile == "profile_c1":
            variant_order = [variants[key] for key in sorted(variants)]
            index = int(cid.rsplit("_", 1)[1]) - 1
            variant = variant_order[index // 3]
            nonassoc = C1_NONASSOC[index % 3]
            conditions[condition_index] = _condition_from_variant(row, variant, association_target_or=5.0, nonassociation_boundary_or=nonassoc, ci_dampening=None)
        elif profile == "profile_c2":
            variant_order = [variants[key] for key in sorted(variants)]
            index = int(cid.rsplit("_", 1)[1]) - 1
            variant = variant_order[index // 16]
            rem = index % 16
            assoc_label = C2_ASSOC_LABELS[rem // 4]
            assoc = variant["or_bespoke"] if assoc_label == "bespoke" else float(assoc_label)
            ci = C2_CI[rem % 4]
            conditions[condition_index] = _condition_from_variant(row, variant, association_target_or=assoc, nonassociation_boundary_or=1.0, ci_dampening=ci)
        elif profile == "saturation":
            core_order = [variants[key] for key in sorted(k for k in variants if k != "V7_PTV_S13_like")]
            index = int(cid.rsplit("_", 1)[1]) - 1
            variant = core_order[index // 5]
            n_over_N = SAT_N_OVER_N[index % 5]
            total_N = 10_000
            N1 = max(1, int(round(float(variant["r"]) * total_N)))
            N2 = total_N - N1
            n = max(1, min(total_N, int(round(n_over_N * total_N))))
            conditions[condition_index] = _condition_from_variant(
                row,
                variant,
                association_target_or=variant["or_bespoke"],
                ci_dampening=95.0,
                N1=N1,
                N2=N2,
                n=n,
            )
        elif profile == "profile_s13":
            v7 = variants["V7_PTV_S13_like"]
            if cid == "S13_anchor_V7_PTV_S13_like":
                f = S13_AF[len(S13_AF) // 2]
                true_or = 1.0
                label = "S13_anchor"
            else:
                left, right = cid.split("_or")
                af_index = int(left.rsplit("af", 1)[1]) - 1
                or_index = int(right) - 1
                f = S13_AF[af_index]
                true_or = S13_OR[or_index]
                label = cid
            N1 = 50_000
            N2 = 100_000
            b = max(1, int(round(f * N2)))
            a = max(1, int(round(b * true_or * N1 / N2)))
            n = max(1, a + b)
            conditions[condition_index] = Condition(
                condition_index=condition_index,
                condition_id=cid,
                profile=profile,
                subprofile=row["subprofile"],
                source=row["source"],
                variant_id=label,
                gene="REPRESENTATIVE_PTV",
                N1=N1,
                N2=N2,
                n=n,
                true_or=max(true_or, 1e-9),
                association_target_or=4.0,
                nonassociation_boundary_or=1.0,
                ci_dampening=95.0,
                exploratory_note="Representative S13 AF/OR grid; not literal Table S13 ingestion.",
            )
        else:
            raise SystemExit(f"cannot build condition for {row}")
    return conditions


def _draw_case_carriers(condition: Condition, truth_or: float, replicate_index: int, truth: str, master_seed: int) -> tuple[int, int]:
    seed = _stable_seed(master_seed, condition.condition_index, truth, replicate_index)
    rng = np.random.default_rng(seed)
    lo = max(0, condition.n - condition.N2)
    hi = min(condition.n, condition.N1)
    p = fixed_boundary_p(max(truth_or, 1e-9), condition.N1, condition.N2, condition.n)
    clamp_count = 0
    for _ in range(50):
        a = int(rng.binomial(condition.n, p))
        if lo <= a <= hi:
            return a, clamp_count
        clamp_count += 1
    return min(max(a, lo), hi), clamp_count


def _exp_or(value: float) -> float:
    if value == float("inf"):
        return float("inf")
    if value > 709:
        return float("inf")
    if value < -745:
        return 0.0
    return math.exp(value)


def _score_table(a: int, condition: Condition) -> Score:
    b = condition.n - a
    c = condition.N1 - a
    d = condition.N2 - b
    if min(b, c, d) < 0:
        raise ValueError(f"infeasible simulated table for {condition.condition_id}: {(a, b, c, d)}")
    ci = condition.ci_dampening
    assoc_eff = ci_dampened_or_boundary(a, b, c, d, condition.association_target_or, ci, "assoc")
    non_eff = ci_dampened_or_boundary(a, b, c, d, condition.nonassociation_boundary_or, ci, "nonassoc")
    p_c_assoc = rowlands_p_boundary(c, d, assoc_eff)
    p_c_non = rowlands_p_boundary(c, d, non_eff)
    p_d_assoc = fixed_boundary_p(assoc_eff, condition.N1, condition.N2, condition.n)
    p_d_non = fixed_boundary_p(non_eff, condition.N1, condition.N2, condition.n)
    log_c_assoc = log_partial_beta(a, b, p_c_assoc, 1.0)
    log_c_non = log_partial_beta(a, b, 0.0, p_c_non)
    log_d_assoc = log_partial_beta(a, b, p_d_assoc, 1.0)
    log_d_non = log_partial_beta(a, b, 0.0, p_d_non)
    log_lr_c = log_c_assoc - log_c_non
    log_lr_d = log_d_assoc - log_d_non
    ep_c = ps4_llr(log_lr_c)
    ep_d = ps4_llr(log_lr_d)
    occ_c = _exp_or(log_c_assoc) + _exp_or(log_c_non)
    occ_d = _exp_or(log_d_assoc) + _exp_or(log_d_non)
    return Score(
        lr_c=_exp_or(log_lr_c),
        lr_d=_exp_or(log_lr_d),
        ep_c=ep_c,
        ep_d=ep_d,
        tier_c=tier_from_ps4_llr(ep_c),
        tier_d=tier_from_ps4_llr(ep_d),
        occupancy=min(occ_c, occ_d),
        occupancy_c=occ_c,
        occupancy_d=occ_d,
    )


def _safe_delta(left: float, right: float) -> float:
    if math.isinf(left) and math.isinf(right):
        if left > 0 and right > 0:
            return 0.0
        if left < 0 and right < 0:
            return 0.0
    return float(left - right)


def _quantile_array(values: list[float]) -> np.ndarray:
    arr = np.array(values, dtype=float)
    return np.nan_to_num(arr, nan=0.0, posinf=1e9, neginf=-1e9)


def _safe_quantile(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    return float(np.quantile(_quantile_array(values), q))


def _median(values: list[float]) -> float:
    if not values:
        return float("nan")
    return float(np.median(_quantile_array(values)))


def _expected_score(condition: Condition) -> Score:
    lo = max(0, condition.n - condition.N2)
    hi = min(condition.n, condition.N1)
    a = int(round(condition.n * fixed_boundary_p(condition.true_or, condition.N1, condition.N2, condition.n)))
    a = min(max(a, lo), hi)
    return _score_table(a, condition)


def _summarize_condition(payload: tuple[Condition, int, int, bool]) -> dict[str, Any]:
    condition, reps, master_seed, exploratory = payload
    started = time.time()
    truth_scores: dict[str, list[Score]] = {"alt": [], "null": []}
    clamp_count = 0
    numerical_errors: list[str] = []
    for truth, truth_or in (("alt", condition.true_or), ("null", 1.0)):
        for replicate_index in range(reps):
            try:
                a, clamps = _draw_case_carriers(condition, truth_or, replicate_index, truth, master_seed)
                clamp_count += clamps
                truth_scores[truth].append(_score_table(a, condition))
            except Exception as exc:
                numerical_errors.append(f"{truth}:{replicate_index}:{exc}")
    if numerical_errors:
        raise RuntimeError(f"{condition.condition_id} numerical errors: {numerical_errors[:5]}")

    alt = truth_scores["alt"]
    null = truth_scores["null"]
    all_scores = alt + null
    expected = _expected_score(condition)

    def values(scores: list[Score], attr: str) -> list[float]:
        return [float(getattr(score, attr)) for score in scores]

    def deltas(scores: list[Score]) -> list[float]:
        return [_safe_delta(float(score.ep_c), float(score.ep_d)) for score in scores]

    def upgrade_fraction(scores: list[Score]) -> float:
        return float(np.mean([TIER_RANK[score.tier_c] > TIER_RANK[score.tier_d] for score in scores])) if scores else float("nan")

    def flip_fraction(scores: list[Score]) -> float:
        return float(np.mean([score.tier_c != score.tier_d for score in scores])) if scores else float("nan")

    def path_fraction(scores: list[Score], method: str) -> float:
        attr = "tier_c" if method == "C" else "tier_d"
        return (
            float(np.mean([TIER_RANK[getattr(score, attr)] >= 1 for score in scores]))
            if scores
            else float("nan")
        )

    alt_deltas = deltas(alt)
    all_deltas = deltas(all_scores)
    occupancy_values = values(all_scores, "occupancy")
    expected_delta = _safe_delta(float(expected.ep_c), float(expected.ep_d))
    row = {
        "condition_index": condition.condition_index,
        "condition_id": condition.condition_id,
        "profile": condition.profile,
        "subprofile": condition.subprofile,
        "source": condition.source,
        "variant_id": condition.variant_id,
        "gene": condition.gene,
        "N": condition.N,
        "N1": condition.N1,
        "N2": condition.N2,
        "n": condition.n,
        "f": condition.n / condition.N,
        "r": condition.case_fraction,
        "case_fraction": condition.case_fraction,
        "true_or": condition.true_or,
        "association_target_or": condition.association_target_or,
        "nonassociation_boundary_or": condition.nonassociation_boundary_or,
        "ci_dampening": condition.ci_dampening,
        "replicates": reps,
        "LR_C_expected": expected.lr_c,
        "LR_D_expected": expected.lr_d,
        "EP_C_expected": expected.ep_c,
        "EP_D_expected": expected.ep_d,
        "tier_C_expected": expected.tier_c,
        "tier_D_expected": expected.tier_d,
        "occupancy_expected_C": expected.occupancy_c,
        "occupancy_expected_D": expected.occupancy_d,
        "LR_C_median": _median(values(alt, "lr_c")),
        "LR_D_median": _median(values(alt, "lr_d")),
        "LR_C_median_null": _median(values(null, "lr_c")),
        "LR_D_median_null": _median(values(null, "lr_d")),
        "EP_C_median": _median(values(alt, "ep_c")),
        "EP_D_median": _median(values(alt, "ep_d")),
        "EP_C_median_null": _median(values(null, "ep_c")),
        "EP_D_median_null": _median(values(null, "ep_d")),
        "delta_EP_median": _median(alt_deltas),
        "delta_EP_p05": _safe_quantile(alt_deltas, 0.05),
        "delta_EP_p95": _safe_quantile(alt_deltas, 0.95),
        "delta_EP_median_all_truths": _median(all_deltas),
        "u_alt": upgrade_fraction(alt),
        "u_null": upgrade_fraction(null),
        "fraction_C_in_pathogenic_tier": path_fraction(null, "C"),
        "fraction_D_in_pathogenic_tier": path_fraction(null, "D"),
        "fraction_C_in_pathogenic_tier_alt": path_fraction(alt, "C"),
        "fraction_D_in_pathogenic_tier_alt": path_fraction(alt, "D"),
        "tier_flip_fraction": flip_fraction(all_scores),
        "tier_flip_fraction_alt": flip_fraction(alt),
        "tier_flip_fraction_null": flip_fraction(null),
        "occupancy_median": _median(occupancy_values),
        "occupancy_p05": _safe_quantile(occupancy_values, 0.05),
        "occupancy_p95": _safe_quantile(occupancy_values, 0.95),
        "flag_candidate_fraction": float(np.mean([value < 0.05 for value in occupancy_values])) if occupancy_values else float("nan"),
        "master_seed": master_seed,
        "condition_seed": _stable_seed(master_seed, condition.condition_index),
        "replicate_range": f"0..{reps - 1}",
        "simulated_dataset_count": 2 * reps,
        "truth_axis": "on",
        "truth_labels": "alt;null",
        "smoke_scaffold": False,
        "exploratory": exploratory,
        "forced_placeholder": exploratory,
        "status": "ok" if clamp_count == 0 else "ok_with_clamped_binomial_draws",
        "binomial_clamp_count": clamp_count,
        "runtime_seconds": time.time() - started,
        "exploratory_note": condition.exploratory_note,
        "near_tier_cut_expected": min(abs(expected.ep_c - cut) for cut in CUTPOINTS_EP) <= 1.0 or min(abs(expected.ep_d - cut) for cut in CUTPOINTS_EP) <= 1.0,
        "direction_unstable": _safe_quantile(alt_deltas, 0.05) < 0.0 < _safe_quantile(alt_deltas, 0.95),
        "expected_delta_EP": expected_delta,
    }
    row["escalation_candidate"] = bool(0.005 <= row["tier_flip_fraction"] <= 0.03 or row["near_tier_cut_expected"] or (row["tier_flip_fraction"] > 0 and row["direction_unstable"]))
    return row


def _expand_to_output_rows(condition_summaries: dict[int, dict[str, Any]], plan_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row_index, plan in enumerate(plan_rows, start=1):
        condition_index = int(plan["condition_index"])
        summary = dict(condition_summaries[condition_index])
        method = plan["method"]
        summary.update(
            {
                "row_index": row_index,
                "method": method,
                "LR_median": summary["LR_C_median"] if method == "C" else summary["LR_D_median"] if method == "D" else None,
                "EP_median": summary["EP_C_median"] if method == "C" else summary["EP_D_median"] if method == "D" else None,
            }
        )
        out.append(summary)
    return out


def _write_outputs(rows: list[dict[str, Any]], out_dir: Path) -> None:
    df = pd.DataFrame(rows)
    df.to_csv(out_dir / "combined.csv", index=False)
    df.to_parquet(out_dir / "combined.parquet", index=False)
    for profile, stem in PROFILE_OUTPUTS.items():
        part = df[df["profile"] == profile]
        part.to_csv(out_dir / f"{stem}.csv", index=False)
        part.to_parquet(out_dir / f"{stem}.parquet", index=False)


def _plan_profiles(plan_rows: list[dict[str, str]]) -> set[str]:
    return {str(row["profile"]) for row in plan_rows}


def _write_queue(condition_summaries: dict[int, dict[str, Any]], out_dir: Path) -> dict[str, Any]:
    conditions = []
    for summary in condition_summaries.values():
        if summary.get("escalation_candidate"):
            conditions.append(
                {
                    "condition_index": int(summary["condition_index"]),
                    "condition_id": str(summary["condition_id"]),
                    "profile": str(summary["profile"]),
                    "tier_flip_fraction": float(summary["tier_flip_fraction"]),
                    "near_tier_cut_expected": bool(summary["near_tier_cut_expected"]),
                    "direction_unstable": bool(summary["direction_unstable"]),
                }
            )
    queue = {"status": "PASS", "flagged_condition_count": len(conditions), "conditions": conditions}
    (out_dir / "escalation_queue.json").write_text(json.dumps(queue, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return queue


def _smoke_run(plan_path: Path, variant_dir: Path, out_dir: Path | None, master_seed: int, reps: int, workers: int) -> dict[str, Any]:
    started = time.time()
    validation = validate_variant_dir(variant_dir, mode="loose")
    if validation.status != "PASS":
        raise SystemExit("loose archetype validation failed; cannot run Tier 1 smoke")
    if out_dir is None:
        out_dir = REPO_ROOT / "runs/tier1_smoke"
    if out_dir.name == "tier1":
        raise SystemExit("refusing to write runs/tier1 while placeholder archetypes are present")
    plan_rows = _read_plan(plan_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    run_rows = []
    for index, row in enumerate(plan_rows, start=1):
        run_rows.append({**row, "row_index": index, "reps": reps, "master_seed": master_seed, "smoke_scaffold": True, "exploratory": False, "forced_placeholder": False, "status": "SMOKE_PLACEHOLDER", "u_alt": None, "u_null": None, "tier_flip_fraction": None})
    _write_outputs(run_rows, out_dir)
    profile_counts = {
        profile: int(sum(1 for row in run_rows if row["profile"] == profile))
        for profile in sorted({row["profile"] for row in run_rows})
    }
    condition_count = len({int(row["condition_index"]) for row in plan_rows})
    manifest = {
        "status": "PASS",
        "smoke_mode": True,
        "exploratory": False,
        "forced_placeholder": False,
        "placeholder_archetypes": [item["variant_id"] for item in validation.variants if item.get("placeholder") is True],
        "master_seed": master_seed,
        "reps": reps,
        "workers": workers,
        "truth_axis": "on",
        "truth_labels": ["alt", "null"],
        "commit_hash": _git_commit(),
        "combined_row_count": len(run_rows),
        "condition_count": condition_count,
        "profile_row_counts": profile_counts,
        "simulated_dataset_count_before_escalation": 2 * condition_count * reps,
        "per_profile_timings": {profile: 0.0 for profile in profile_counts},
        "elapsed_seconds": time.time() - started,
        "note": "Smoke mode proves routing/counts only; stochastic scoring is gated on audited archetypes or --allow-placeholders exploratory mode.",
    }
    (out_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out_dir / "escalation_queue.json").write_text(json.dumps({"status": "PASS", "flagged_condition_count": 0, "conditions": []}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def run_tier1(
    plan_path: Path,
    variant_dir: Path,
    out_dir: Path | None,
    master_seed: int,
    reps: int,
    workers: int,
    allow_placeholders: bool,
) -> dict[str, Any]:
    plan_rows = _read_plan(plan_path)
    plan_profiles = _plan_profiles(plan_rows)
    synthetic_only = bool(plan_profiles) and plan_profiles <= SYNTHETIC_PROFILES
    if synthetic_only:
        placeholders: list[str] = []
        exploratory = False
        forced_placeholder = False
        if out_dir is None:
            profile_label = "_".join(sorted(plan_profiles))
            out_dir = REPO_ROOT / "runs" / f"tier1_{profile_label}"
    else:
        validation = validate_variant_dir(variant_dir, mode="loose")
        if validation.status != "PASS":
            raise SystemExit("loose archetype validation failed")
        placeholders = [item["variant_id"] for item in validation.variants if item.get("placeholder") is True]
        if placeholders and not allow_placeholders:
            return _smoke_run(plan_path, variant_dir, out_dir, master_seed, reps, workers)
        if not placeholders:
            strict = validate_variant_dir(variant_dir, mode="strict")
            if strict.status != "PASS":
                raise SystemExit("strict archetype validation failed; refusing real Tier 1 run")
            if out_dir is None:
                out_dir = REPO_ROOT / "runs/tier1"
            exploratory = False
            forced_placeholder = False
        else:
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            if out_dir is None:
                out_dir = REPO_ROOT / "runs" / "tier1_exploratory" / timestamp
            if out_dir.name == "tier1" or out_dir.as_posix().endswith("runs/tier1"):
                raise SystemExit("refusing to write runs/tier1 during forced-placeholder exploratory run")
            exploratory = True
            forced_placeholder = True

    if out_dir is None:
        out_dir = REPO_ROOT / "runs/tier1"

    started = time.time()
    if synthetic_only:
        variants = {}
        pdf_cells = {}
    else:
        variants = _load_variants(variant_dir)
        pdf_cells = _load_pdf_cells(REPO_ROOT / "artifacts/source/rowlands_2024/rowlands_published_cells.csv")
    conditions = _build_conditions(plan_rows, variants, pdf_cells)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "EXPLORATORY.md").write_text(
        "# Exploratory Tier 1 run\n\n"
        "This run used placeholder representative archetypes via `--allow-placeholders`.\n"
        "The numbers are exploratory and are not manuscript-ready. Do not copy figures or quantities from this directory into the manuscript pipeline.\n",
        encoding="utf-8",
    ) if exploratory else None

    condition_summaries: dict[int, dict[str, Any]] = {}
    payloads = [(condition, reps, master_seed, exploratory) for condition in conditions.values()]
    if workers <= 1:
        for payload in payloads:
            summary = _summarize_condition(payload)
            condition_summaries[int(summary["condition_index"])] = summary
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_summarize_condition, payload) for payload in payloads]
            for future in as_completed(futures):
                summary = future.result()
                condition_summaries[int(summary["condition_index"])] = summary

    output_rows = _expand_to_output_rows(condition_summaries, plan_rows)
    _write_outputs(output_rows, out_dir)
    queue = _write_queue(condition_summaries, out_dir)
    df = pd.DataFrame(output_rows)
    profile_counts = {
        profile: int((df["profile"] == profile).sum())
        for profile in sorted(df["profile"].unique())
    }
    timings = {
        profile: float(
            sum(
                summary["runtime_seconds"]
                for summary in condition_summaries.values()
                if summary["profile"] == profile
            )
        )
        for profile in profile_counts
    }
    manifest = {
        "status": "PASS",
        "smoke_mode": False,
        "exploratory": exploratory,
        "forced_placeholder": forced_placeholder,
        "placeholder_archetypes": placeholders,
        "master_seed": master_seed,
        "reps": reps,
        "workers": workers,
        "truth_axis": "on",
        "truth_labels": ["alt", "null"],
        "commit_hash": _git_commit(),
        "combined_row_count": len(output_rows),
        "condition_count": len(condition_summaries),
        "profile_row_counts": profile_counts,
        "simulated_dataset_count_before_escalation": 2 * len(condition_summaries) * reps,
        "per_profile_timings": timings,
        "elapsed_seconds": time.time() - started,
        "escalation_queue_size": queue["flagged_condition_count"],
        "binomial_clamp_count": int(sum(summary.get("binomial_clamp_count", 0) for summary in condition_summaries.values())),
        "notes": [
            "Synthetic profile run; no variant archetype lookup used." if synthetic_only else "Exploratory run uses placeholder archetypes; not manuscript-ready." if exploratory else "Audited-archetype run.",
            "Profile B axes are derived from abstract preflight n/x indices because the plan file does not carry full axis metadata.",
            "Simulation uses binomial draws at OR-implied fixed-boundary probability with rejection/clamp to fixed-margin feasible range.",
        ],
    }
    (out_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Run PS4-LR Tier 1 smoke, exploratory, or audited profile run.")
    parser.add_argument("--plan", type=Path, default=Path("runs/tier1_preflight/output_row_plan.csv"))
    parser.add_argument("--variant-dir", type=Path, default=Path("artifacts/source/variants"))
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--master-seed", type=int, default=20260418)
    parser.add_argument("--reps", type=int, default=500)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--allow-placeholders", action="store_true")
    args = parser.parse_args()
    manifest = run_tier1(args.plan, args.variant_dir, args.out_dir, args.master_seed, args.reps, args.workers, args.allow_placeholders)
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
