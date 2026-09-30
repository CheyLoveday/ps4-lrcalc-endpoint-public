#!/usr/bin/env python3
"""Build the AZ PheWAS misspecification-probe regime decomposition.

Core outputs stay on the evidence-point scale. VCEP strength-scale commentary is
emitted only to vcep_tier_consequences.json.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

import pandas as pd

from scripts.pipeline.analyze_azphewas_boundary_comparison import add_lr_landscape_columns, score_target
from scripts.pipeline.target_azphewas_cells_by_mechanism import LADDER, normalize_columns

GENES = (
    "BRCA1",
    "BRCA2",
    "ATM",
    "PALB2",
    "CHEK2",
    "MLH1",
    "MSH2",
    "MSH6",
    "PMS2",
    "EPCAM",
    "CDH1",
    "RET",
    "RB1",
    "MYBPC3",
    "MYH7",
    "LMNA",
    "PKP2",
    "DSP",
    "TTN",
)
BONAFIDE_DATASET = "500k WGS (v2) Public"
ARM_LABEL = "misspecification_probe"
SECONDARY_LABEL = "vcep_tier_consequences"
TARGET_MULTIPLIERS = (0.5, 1.0, 2.0)
ANCHOR_MODELS = ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr")
BRCA2_ACCEPTANCE_PHENOTYPE = "Union#Block C50-C50#C50-C50 Malignant neoplasm of breast"

BONAFIDE_REQUIRED_COLUMNS = (
    "gene",
    "vcep_disease",
    "vcep_classification",
    "dataset",
    "phenotype_clean",
    "phenotype",
    "category",
    "collapsing_model",
    "ancestry",
    "p_value",
    "odds_ratio",
    "odds_ratio_lci",
    "odds_ratio_uci",
    "n_cases",
    "n_controls",
)
CLINGEN_REQUIRED_COLUMNS = (
    "gene",
    "clingen_disease",
    "mondo_id",
    "moi",
    "sop",
    "clingen_classification",
    "classification_date",
    "gcep",
)
ROWWISE_FIELDS = (
    "gene",
    "anchor_key",
    "arm_label",
    "phenotype",
    "phenotype_clean",
    "ancestry",
    "collapsing_model",
    "clingen_disease",
    "mondo_id",
    "moi",
    "gcep",
    "clingen_classification",
    "vcep_family",
    "dataset",
    "anchor_OR",
    "anchor_OR_LCI",
    "anchor_OR_UCI",
    "anchor_p",
    "n_cases",
    "n_controls",
    "cases_qv",
    "controls_qv",
    "case_noncarriers",
    "control_noncarriers",
    "target_OR_exact",
    "ladder_position",
    "ladder_multiplier",
    "score_target_OR",
    "plug_in_EP",
    "fixed_margin_EP",
    "delta_EP",
    "comparison_scoreable",
    "geometry_K1",
    "geometry_Kx",
    "geometry_null_regime",
    "geometry_target_regime",
    "divergence_direction",
    "regime_tag",
)

PHENOTYPE_CODE_RE = re.compile(r"(?:^|[#\s])(?P<code>[A-Z][0-9][0-9A-Z]{1,3})(?:[^0-9A-Z]|$)")
SIX_DIGIT_FLAG_RE = re.compile(r"^[0-9]{6}#")
SELF_REPORT_CODES = {"20001", "20002", "6150", "6152"}
EXCLUDED_TERMS = (
    "family history",
    "personal history",
    "prophylactic",
    "screening",
    "source of report",
)
EXCLUDED_Z_CODES = ("Z40", "Z80", "Z85", "Z86")
EXPECTED_NULL = {
    ("DSP", "hypertrophic cardiomyopathy"): "expected_null_definitive_adjacent",
    ("PKP2", "dilated cardiomyopathy"): "expected_null_definitive_adjacent",
    ("PKP2", "catecholaminergic polymorphic ventricular tachycardia"): "expected_null_definitive_adjacent",
    ("PKP2", "brugada syndrome 1"): "expected_null_definitive_adjacent",
}

MODEL_PREFERENCE = {
    "BRCA1": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "BRCA2": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "ATM": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "PALB2": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "CHEK2": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "MLH1": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "MSH2": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "MSH6": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "PMS2": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "EPCAM": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "CDH1": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "RET": ("raredmg", "flexnonsynmtr", "ptvraredmg", "URmtr", "ptv", "ptv5pcnt"),
    "RB1": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "MYBPC3": ("ptv", "ptv5pcnt", "ptvraredmg", "flexnonsynmtr", "raredmg", "URmtr"),
    "MYH7": ("raredmg", "ptvraredmg", "flexnonsynmtr", "URmtr", "ptv", "ptv5pcnt"),
    "DSP": ("ptv", "ptv5pcnt", "URmtr", "ptvraredmg", "raredmg", "flexnonsynmtr"),
    "LMNA": ("ptv", "ptv5pcnt", "URmtr", "ptvraredmg", "raredmg", "flexnonsynmtr"),
    "PKP2": ("ptv", "ptv5pcnt", "URmtr", "ptvraredmg", "raredmg", "flexnonsynmtr"),
    "TTN": ("ptv", "ptv5pcnt", "URmtr", "ptvraredmg", "raredmg", "flexnonsynmtr"),
}

VCEP_FAMILY = {
    "BRCA1": "ENIGMA",
    "BRCA2": "ENIGMA",
    "MYBPC3": "CardiomyopathyVCEP",
    "MYH7": "CardiomyopathyVCEP",
    "DSP": "CardiomyopathyVCEP",
    "LMNA": "CardiomyopathyVCEP",
    "PKP2": "CardiomyopathyVCEP",
    "TTN": "CardiomyopathyVCEP",
    "ATM": "HBOP_ATM",
    "PALB2": "HBOP_PALB2",
    "CHEK2": "HBOP_CHEK2",
    "MLH1": "InSiGHTMMR",
    "MSH2": "InSiGHTMMR",
    "MSH6": "InSiGHTMMR",
    "PMS2": "InSiGHTMMR",
    "EPCAM": "InSiGHTMMR",
    "CDH1": "CDH1VCEP",
    "RET": "MEN2RET",
    "RB1": "RB1",
}


def safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Expected numeric value, got {value!r}") from exc


def safe_int(value: Any) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Expected integer value, got {value!r}") from exc


def optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return safe_float(value)


def canonical_disease(value: str) -> str:
    normalized = value.casefold().replace("woolly", "wooly")
    normalized = re.sub(r"\([^)]*\)", " ", normalized)
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
    return " ".join(normalized.split())


def closest_ladder(value: float) -> float:
    return min(LADDER, key=lambda target: abs(target - value))


def phenotype_code(phenotype: str) -> str | None:
    match = PHENOTYPE_CODE_RE.search(phenotype)
    if match is None:
        return None
    return match.group("code").upper()


def phenotype_clean(phenotype: str) -> str:
    parts = phenotype.split("#")
    if len(parts) >= 3 and parts[0].casefold() == "union" and parts[1].startswith("Block "):
        return parts[2]
    if len(parts) >= 3 and parts[0].isdigit() and parts[1].startswith("Block "):
        return parts[2]
    if len(parts) >= 2:
        return parts[-1]
    return phenotype


def anchor_identity(row: dict[str, Any]) -> tuple[str, str, str]:
    return (str(row["phenotype"]).casefold(), str(row["ancestry"]), str(row["collapsing_model"]))


def excluded_phenotype(phenotype: str, category: str) -> str | None:
    lower = phenotype.casefold()
    for term in EXCLUDED_TERMS:
        if term in lower:
            return f"excluded_term:{term}"
    if SIX_DIGIT_FLAG_RE.match(phenotype):
        return "excluded_six_digit_flag"
    leading_code = phenotype.split("#", 1)[0]
    if leading_code in SELF_REPORT_CODES:
        return f"excluded_self_report:{leading_code}"
    if "Chapter XXI" in category:
        code = phenotype_code(phenotype)
        if code and any(code.startswith(prefix) for prefix in EXCLUDED_Z_CODES):
            return f"excluded_chapter_xxi:{code}"
    return None


def allowed_clinical_code(row: dict[str, Any]) -> tuple[bool, str]:
    disease = canonical_disease(row["clingen_disease"])
    gene = row["gene"]
    code = phenotype_code(row["phenotype"]) or ""
    phenotype = row["phenotype"].casefold()
    if "skeletal myopathy" in disease and gene == "MYH7":
        return False, "underpowered_detection_floor:myh7_skeletal_myopathy"
    if "lynch syndrome" in disease or "mismatch repair cancer syndrome" in disease:
        allowed = ("C18", "C19", "C20", "C54", "C16", "C15", "C25", "C65", "C67")
        return (code.startswith(allowed), "outside_lynch_phenotype_allowlist")
    if "cancer predisposition" in disease or gene in {"BRCA1", "BRCA2", "ATM", "PALB2", "CHEK2"}:
        if "fanconi" in disease:
            return (code.startswith(("D60", "D61", "D62", "D63", "D64")), "outside_fanconi_phenotype_allowlist")
        allowed = ("C50", "C56", "C61", "C25")
        return (code.startswith(allowed), "outside_hbop_phenotype_allowlist")
    if gene == "CDH1":
        return (code.startswith(("C16", "C50")), "outside_cdh1_phenotype_allowlist")
    if gene == "RET":
        allowed = code.startswith(("C73", "E21", "D35")) or "pheochromocytoma" in phenotype
        return (allowed, "outside_ret_phenotype_allowlist")
    if gene == "RB1":
        return (code.startswith("C69") or "retinoblastoma" in phenotype, "outside_rb1_phenotype_allowlist")
    if "cardiomyopathy" in disease or gene in {"MYBPC3", "MYH7", "LMNA", "PKP2", "DSP", "TTN"}:
        return (code.startswith(("I42", "I44", "I45", "I48", "I50")), "outside_cardiomyopathy_phenotype_allowlist")
    return True, "allowed"


def model_rank(gene: str, model: str) -> int:
    preference = MODEL_PREFERENCE[gene]
    try:
        return preference.index(model)
    except ValueError:
        return len(preference) + 1


def anchor_sort_key(row: dict[str, Any]) -> tuple[int, float, float, str]:
    return (
        model_rank(row["gene"], row["collapsing_model"]),
        safe_float(row["p_value"]),
        -safe_float(row["odds_ratio"]),
        row["phenotype"],
    )


def read_csv_rows(path: Path, required: tuple[str, ...]) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = [column for column in required if column not in (reader.fieldnames or ())]
        if missing:
            raise SystemExit(f"Missing required columns in {path}: " + ", ".join(missing))
        return [dict(row) for row in reader]


def read_clingen_curations(path: Path, genes: tuple[str, ...]) -> list[dict[str, str]]:
    rows = [row for row in read_csv_rows(path, CLINGEN_REQUIRED_COLUMNS) if row["gene"] in genes]
    missing = [gene for gene in genes if not any(row["gene"] == gene for row in rows)]
    if missing:
        raise SystemExit("No ClinGen curations for: " + ", ".join(missing))
    return rows


def curation_index(rows: list[dict[str, str]]) -> dict[tuple[str, str, str], dict[str, str]]:
    grouped: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        key = (
            row["gene"],
            row["clingen_classification"],
            canonical_disease(row["clingen_disease"]),
        )
        grouped[key].append(row)

    out: dict[tuple[str, str, str], dict[str, str]] = {}
    for key, values in grouped.items():
        combined = dict(values[0])
        for column in ("moi", "mondo_id", "sop", "classification_date", "gcep"):
            combined[column] = "; ".join(sorted({row[column] for row in values if row.get(column)}))
        out[key] = combined
    return out


def read_raw_binary_lookup(path: Path) -> dict[tuple[str, str, str], dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = normalize_columns(list(csv.DictReader(handle)))
    lookup: dict[tuple[str, str, str], dict[str, str]] = {}
    for row in rows:
        key = anchor_identity(row)
        if key in lookup:
            raise SystemExit(f"Duplicate raw AZ PheWAS row in {path}: {'|'.join(key)}")
        lookup[key] = row
    return lookup


def load_raw_by_gene(input_dir: Path, genes: tuple[str, ...]) -> dict[str, dict[tuple[str, str, str], dict[str, str]]]:
    out: dict[str, dict[tuple[str, str, str], dict[str, str]]] = {}
    for gene in genes:
        path = input_dir / f"{gene}_binary_500kWGS_AZPheWAS.csv"
        if not path.exists():
            raise SystemExit(f"Missing AZ PheWAS binary CSV for {gene}: {path}")
        out[gene] = read_raw_binary_lookup(path)
    return out


def enrich_best_hit(
    row: dict[str, str],
    raw_lookup: dict[tuple[str, str, str], dict[str, str]],
    curations: dict[tuple[str, str, str], dict[str, str]],
) -> dict[str, Any]:
    curation_key = (
        row["gene"],
        row["vcep_classification"],
        canonical_disease(row["vcep_disease"]),
    )
    if curation_key not in curations:
        raise SystemExit(
            "VCEP best-hit row is not backed by ClinGen curations: "
            f"{row['gene']} | {row['vcep_classification']} | {row['vcep_disease']}"
        )
    raw_key = anchor_identity(row)
    if raw_key not in raw_lookup:
        raise SystemExit(
            f"Curated anchor missing from raw binary CSV for {row['gene']}: "
            + "|".join(raw_key)
        )
    raw = raw_lookup[raw_key]
    if abs(safe_float(row["odds_ratio"]) - safe_float(raw["odds_ratio"])) > 1e-8:
        raise SystemExit(f"Curated/raw OR mismatch for {row['gene']}: {'|'.join(raw_key)}")
    p_scale = max(safe_float(row["p_value"]), safe_float(raw["p_value"]), 1e-300)
    if abs(safe_float(row["p_value"]) - safe_float(raw["p_value"])) / p_scale > 1e-8:
        raise SystemExit(f"Curated/raw p-value mismatch for {row['gene']}: {'|'.join(raw_key)}")
    curation = curations[curation_key]
    enriched: dict[str, Any] = dict(row)
    enriched.update(
        {
            "clingen_disease": curation["clingen_disease"],
            "mondo_id": curation["mondo_id"],
            "moi": curation["moi"],
            "sop": curation["sop"],
            "gcep": curation["gcep"],
            "clingen_classification": curation["clingen_classification"],
            "classification_date": curation["classification_date"],
            "cases_qv": safe_int(raw["cases_qv"]),
            "controls_qv": safe_int(raw["controls_qv"]),
            "case_freq": optional_float(raw.get("case_freq")),
            "control_freq": optional_float(raw.get("control_freq")),
        }
    )
    return enriched


def passes_core_filter(row: dict[str, Any]) -> tuple[bool, str]:
    if row["dataset"] != BONAFIDE_DATASET:
        return False, "noncanonical_dataset"
    if row["ancestry"] != "European":
        return False, "non_european"
    if row["collapsing_model"] not in ANCHOR_MODELS:
        return False, "excluded_model"
    if row["clingen_classification"] != "Definitive":
        return False, "non_definitive"
    if row["cases_qv"] < 2 or row["controls_qv"] < 2:
        return False, "degenerate_qv_counts"
    if safe_float(row["odds_ratio"]) <= 1.0:
        return False, "or_not_enriched"
    if safe_float(row["p_value"]) >= 0.01:
        return False, "p_ge_0_01"
    reason = excluded_phenotype(row["phenotype"], row["category"])
    if reason is not None:
        return False, reason
    allowed, allow_reason = allowed_clinical_code(row)
    if not allowed:
        return False, allow_reason
    return True, "passes"


def select_anchors(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    filtered: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for row in rows:
        ok, reason = passes_core_filter(row)
        row = dict(row)
        row["filter_status"] = reason
        if ok:
            filtered.append(row)
        else:
            rejected.append(row)

    primary = [row for row in filtered if row["cases_qv"] >= 10]
    extreme_tail = [row for row in filtered if row["cases_qv"] < 10]

    by_cell: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in primary:
        by_cell[(row["gene"], canonical_disease(row["clingen_disease"]), row["phenotype"].casefold())].append(row)

    anchors = [sorted(values, key=anchor_sort_key)[0] for values in by_cell.values()]
    anchors.sort(key=lambda row: (row["gene"], safe_float(row["p_value"]), row["phenotype"]))
    extreme_tail.sort(key=lambda row: (row["gene"], safe_float(row["p_value"]), row["phenotype"]))
    return anchors, extreme_tail, rejected


def read_baseline_summary(path: Path, genes: tuple[str, ...]) -> dict[str, dict[float, dict[str, str]]]:
    out: dict[str, dict[float, dict[str, str]]] = {gene: {} for gene in genes}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            gene = row["gene"]
            if gene in out:
                out[gene][safe_float(row["target_or"])] = row
    return out


def baseline_available(baseline: dict[str, dict[float, dict[str, str]]], gene: str) -> bool:
    return all(target in baseline.get(gene, {}) for target in LADDER)


def baseline_missing_reason(baseline: dict[str, dict[float, dict[str, str]]], gene: str) -> str:
    missing = [f"{target:g}" for target in LADDER if target not in baseline.get(gene, {})]
    if not missing:
        return ""
    return "missing_locked_baseline_target_or_rows:" + ",".join(missing)


def carrier_fraction_bucket(value: float) -> str:
    if value >= 0.10:
        return "ge_10pct"
    if value >= 0.03:
        return "ge_3pct"
    if value >= 0.01:
        return "ge_1pct"
    return "lt_1pct"


def score_anchor_row(row: dict[str, Any], target_or: float) -> dict[str, Any]:
    cases = safe_int(row["n_cases"])
    controls = safe_int(row["n_controls"])
    case_carriers = safe_int(row["cases_qv"])
    control_carriers = safe_int(row["controls_qv"])
    case_noncarriers = cases - case_carriers
    control_noncarriers = controls - control_carriers
    if case_noncarriers < 0 or control_noncarriers < 0:
        raise SystemExit(
            f"Invalid carrier counts for {row['gene']} {row['anchor_key']}: "
            f"cases={cases} case_carriers={case_carriers} "
            f"controls={controls} control_carriers={control_carriers}"
        )
    case_fraction = case_carriers / cases if cases else 0.0
    control_fraction = control_carriers / controls if controls else 0.0
    frame = pd.DataFrame(
        [
            {
                "source_row": 0,
                "row_id": f"{row['gene']}:collapsing:{row['collapsing_model']}:{row['anchor_key']}:{row['ancestry']}",
                "gene": row["gene"],
                "variant_name": f"collapsing_model:{row['collapsing_model']}",
                "consequence_type": f"collapsing_model:{row['collapsing_model']}",
                "consequence_scope": "gene_burden_collapsing_model",
                "cdna_change": "",
                "aa_change": "",
                "phenotype_id": row["phenotype"],
                "phenotype_name": row["phenotype"],
                "category_short_name": row["category"],
                "ancestry": row["ancestry"],
                "pvalue": safe_float(row["p_value"]),
                "odds_ratio": safe_float(row["odds_ratio"]),
                "odds_ratio_lci": optional_float(row["odds_ratio_lci"]),
                "odds_ratio_uci": optional_float(row["odds_ratio_uci"]),
                "no_cases": cases,
                "no_controls": controls,
                "case_carriers": case_carriers,
                "control_carriers": control_carriers,
                "case_noncarriers": case_noncarriers,
                "control_noncarriers": control_noncarriers,
                "n_total_carriers": case_carriers + control_carriers,
                "case_carrier_fraction": case_fraction,
                "control_carrier_fraction": control_fraction,
                "case_fraction_bucket": carrier_fraction_bucket(case_fraction),
                "strict_sparse_control_acute": case_carriers >= 1 and control_carriers <= 5,
                "case_fraction_ge_1pct": case_fraction >= 0.01,
                "case_fraction_ge_3pct": case_fraction >= 0.03,
                "case_fraction_ge_10pct": case_fraction >= 0.10,
            }
        ]
    )
    scored = score_target(add_lr_landscape_columns(frame), target_or).iloc[0]
    return {
        "score_target_OR": target_or,
        "plug_in_EP": float(scored["EP_leaky"]),
        "fixed_margin_EP": float(scored["EP_fixed"]),
        "delta_EP": float(scored["delta_EP_leaky_minus_fixed"]),
        "comparison_scoreable": bool(scored["comparison_scoreable"]),
        "geometry_K1": float(scored["geometry_K1"]),
        "geometry_Kx": float(scored["geometry_Kx"]),
        "geometry_null_regime": str(scored["geometry_null_regime"]),
        "geometry_target_regime": str(scored["geometry_target_regime"]),
    }


def regime_metrics(
    anchor: dict[str, Any],
    target_or: float,
) -> dict[str, Any]:
    anchor_score = score_anchor_row(anchor, target_or)
    delta = safe_float(anchor_score["delta_EP"])
    if abs(delta) < 0.5:
        tag = "concealed"
    elif abs(delta) < 2.0:
        tag = "intermediate"
    else:
        tag = "extreme"
    if delta > 0:
        direction = "positive_plugin_overstates_pathogenicity"
    elif delta < 0:
        direction = "negative_plugin_understates_pathogenicity"
    else:
        direction = "zero_no_directional_shift"
    return {
        **anchor_score,
        "divergence_direction": direction,
        "regime_tag": tag,
    }


def anchor_slug(row: dict[str, Any]) -> str:
    phenotype = row["phenotype"]
    code = phenotype_code(phenotype) or ""
    lower = phenotype.casefold()
    if "c50" in lower and "breast" in lower:
        return "breast_cancer_C50"
    if "c56" in lower and ("ovary" in lower or "ovarian" in lower):
        return "ovarian_cancer_C56"
    if "i420" in lower:
        return "dilated_cardiomyopathy_I420"
    if "i429" in lower:
        return "cardiomyopathy_unspecified_I429"
    if "i422" in lower:
        return "other_hypertrophic_cardiomyopathy_I422"
    if "i421" in lower:
        return "obstructive_hypertrophic_cardiomyopathy_I421"
    if "i428" in lower:
        return "other_cardiomyopathies_I428"
    label = row.get("phenotype_clean") or phenotype_clean(phenotype)
    if code:
        label = re.sub(rf"^{re.escape(code)}[-\s:]*", "", label, flags=re.IGNORECASE)
    label = re.sub(r"[^A-Za-z0-9]+", "_", label).strip("_").lower()[:56].strip("_")
    if code:
        return f"{label}_{code}"
    return label or "phenotype"


def assign_anchor_keys(anchors: list[dict[str, Any]]) -> None:
    used_by_gene: dict[str, set[str]] = defaultdict(set)
    for row in anchors:
        base = anchor_slug(row)
        slug = base
        suffix = 2
        used = used_by_gene[row["gene"]]
        while slug in used:
            slug = f"{base}_{suffix}"
            suffix += 1
        used.add(slug)
        row["anchor_key"] = slug


def probe_rows_for_anchor(
    row: dict[str, Any],
) -> list[dict[str, Any]]:
    anchor_or = safe_float(row["odds_ratio"])
    out: list[dict[str, Any]] = []
    for multiplier in TARGET_MULTIPLIERS:
        exact = anchor_or * multiplier
        ladder_position = closest_ladder(exact)
        metrics = regime_metrics(row, exact)
        out.append(
            {
                "gene": row["gene"],
                "anchor_key": row["anchor_key"],
                "arm_label": ARM_LABEL,
                "phenotype": row["phenotype"],
                "phenotype_clean": row.get("phenotype_clean") or phenotype_clean(row["phenotype"]),
                "ancestry": row["ancestry"],
                "collapsing_model": row["collapsing_model"],
                "clingen_disease": row["clingen_disease"],
                "mondo_id": row["mondo_id"],
                "moi": row["moi"],
                "gcep": row["gcep"],
                "clingen_classification": row["clingen_classification"],
                "vcep_family": VCEP_FAMILY[row["gene"]],
                "dataset": row["dataset"],
                "anchor_OR": anchor_or,
                "anchor_OR_LCI": optional_float(row["odds_ratio_lci"]),
                "anchor_OR_UCI": optional_float(row["odds_ratio_uci"]),
                "anchor_p": safe_float(row["p_value"]),
                "n_cases": safe_int(row["n_cases"]),
                "n_controls": safe_int(row["n_controls"]),
                "cases_qv": row["cases_qv"],
                "controls_qv": row["controls_qv"],
                "case_noncarriers": safe_int(row["n_cases"]) - safe_int(row["cases_qv"]),
                "control_noncarriers": safe_int(row["n_controls"]) - safe_int(row["controls_qv"]),
                "target_OR_exact": exact,
                "ladder_position": ladder_position,
                "ladder_multiplier": multiplier,
                **metrics,
            }
        )
    return out


def compact_anchor(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "anchor_key": row.get("anchor_key", ""),
        "phenotype": row["phenotype"],
        "phenotype_clean": row.get("phenotype_clean") or phenotype_clean(row["phenotype"]),
        "ancestry": row["ancestry"],
        "collapsing_model": row["collapsing_model"],
        "clingen_disease": row["clingen_disease"],
        "mondo_id": row["mondo_id"],
        "moi": row["moi"],
        "gcep": row["gcep"],
        "clingen_classification": row["clingen_classification"],
        "vcep_family": VCEP_FAMILY[row["gene"]],
        "anchor_OR": safe_float(row["odds_ratio"]),
        "anchor_OR_LCI": optional_float(row["odds_ratio_lci"]),
        "anchor_OR_UCI": optional_float(row["odds_ratio_uci"]),
        "anchor_p": safe_float(row["p_value"]),
        "n_cases": safe_int(row["n_cases"]),
        "n_controls": safe_int(row["n_controls"]),
        "cases_qv": row["cases_qv"],
        "controls_qv": row["controls_qv"],
    }


def build_gene_payload(
    gene: str,
    anchors: list[dict[str, Any]],
    tail: list[dict[str, Any]],
    probe_rows: list[dict[str, Any]],
    baseline_status: str,
    args: argparse.Namespace,
) -> dict[str, Any]:
    by_anchor: dict[str, dict[str, Any]] = {}
    for anchor in anchors:
        anchor_rows = [row for row in probe_rows if row["anchor_key"] == anchor["anchor_key"]]
        by_anchor[anchor["anchor_key"]] = {
            "anchor": compact_anchor(anchor),
            "probe": anchor_rows,
            "delta_ep_signature": [row["delta_EP"] for row in anchor_rows],
            "ladder_signature": [row["ladder_position"] for row in anchor_rows],
            "baseline_status": baseline_status,
        }
    underpowered = gene in {"RET", "RB1"} and not anchors
    return {
        "arm_label": ARM_LABEL,
        "baseline_source": args.baseline_csv.as_posix(),
        "baseline_status": baseline_status,
        "bonafide_best_hit_source": args.bonafide_best_hit_csv.as_posix(),
        "clingen_curations_source": args.clingen_curations_csv.as_posix(),
        "gene": gene,
        "underpowered_in_ukb": underpowered,
        "vcep_family": VCEP_FAMILY[gene],
        "locking_rule": {
            "ancestry": "European",
            "canonical_dataset": BONAFIDE_DATASET,
            "core_comparison_scale": "evidence_points",
            "clinical_relevance_filter": "ClinGen Definitive gene-disease validity only",
            "carrier_gate_primary": "cases_qv >= 10",
            "degenerate_carrier_gate": "cases_qv >= 2 and controls_qv >= 2",
            "phenotype_exclusions": [
                *EXCLUDED_TERMS,
                "Chapter XXI Z40/Z80/Z85/Z86",
                "six_digit_flags",
                "self_report_codes",
            ],
            "target_or_ladder": LADDER,
            "target_or_multipliers": list(TARGET_MULTIPLIERS),
        },
        "anchors": by_anchor,
        "primary_anchor": by_anchor,
        "extreme_tail_exemplars": [compact_anchor(row) for row in tail if row["gene"] == gene],
    }


def validate_brca2_acceptance(gene_payload: dict[str, Any]) -> None:
    try:
        breast = gene_payload["anchors"]["breast_cancer_C50"]
    except KeyError as exc:
        raise SystemExit("BRCA2 acceptance check failed: missing breast_cancer_C50") from exc
    one_x = next(row for row in breast["probe"] if math.isclose(row["ladder_multiplier"], 1.0))
    checks = [
        (abs(breast["anchor"]["anchor_OR"] - 6.6203) <= 0.01, "OR anchor"),
        (one_x["ladder_position"] == 7.5, "1x nearest ladder"),
        (
            abs(one_x["delta_EP"] - (one_x["plug_in_EP"] - one_x["fixed_margin_EP"])) <= 1e-12,
            "1x delta identity",
        ),
    ]
    failed = [label for passed, label in checks if not passed]
    if failed:
        raise SystemExit("BRCA2 acceptance check failed: " + ", ".join(failed))


def disease_terms(gene: str, disease: str) -> tuple[str, ...]:  # noqa: C901
    d = canonical_disease(disease)
    if "breast" in d or "cancer predisposition" in d:
        if gene == "CHEK2":
            return ("breast", "c50", "prostate", "c61")
        if gene in {"ATM", "PALB2", "BRCA1", "BRCA2"}:
            return ("breast", "c50", "ovary", "ovarian", "c56", "pancrea")
    if "lynch syndrome" in d or "mismatch repair cancer syndrome" in d:
        return (
            "colon",
            "colorectal",
            "rectum",
            "rectosigmoid",
            "endometrial",
            "c18",
            "c19",
            "c20",
            "c54",
            "gastric",
            "c16",
            "oesophageal",
            "c15",
            "pancreas",
            "c25",
            "ureter",
            "renal pelvis",
            "c65",
            "bladder",
            "c67",
        )
    if "fanconi" in d or "anemia" in d:
        return ("anaemia", "anemia", "aplastic", "d60", "d61", "d64")
    if "dilated cardiomyopathy" in d:
        return ("dilated cardiomyopathy", "i420")
    if "hypertrophic cardiomyopathy" in d:
        return ("hypertrophic cardiomyopathy", "i421", "i422")
    if "arrhythmogenic" in d:
        return ("arrhythmogenic", "other cardiomyopathies", "i428")
    if "catecholaminergic" in d:
        return ("catecholaminergic", "polymorphic ventricular tachycardia")
    if "brugada" in d:
        return ("brugada",)
    if "skeletal myopathy" in d or "ttn related myopathy" in d or "myopathy" in d or "muscular dystrophy" in d:
        return ("myopathy", "muscular dystrophy", "g71")
    if "lipodystrophy" in d:
        return ("lipodystrophy",)
    if "congenital heart disease" in d:
        return ("congenital heart",)
    if "colon cancer" in d or "nonpolyposis" in d:
        return ("colon", "colorectal", "c18", "c19", "c20")
    if "ovarian cancer" in d:
        return ("ovary", "ovarian", "c56")
    if "ataxia" in d:
        return ("ataxia",)
    return tuple(part for part in d.split() if len(part) > 4)


def best_raw_signal(
    gene: str,
    disease: str,
    raw_lookup: dict[tuple[str, str, str], dict[str, str]],
) -> dict[str, Any]:
    terms = disease_terms(gene, disease)
    candidates: list[dict[str, str]] = []
    for row in raw_lookup.values():
        phenotype = row["phenotype"]
        lower = phenotype.casefold()
        if row["ancestry"] != "European":
            continue
        if terms and not any(term in lower for term in terms):
            continue
        if excluded_phenotype(phenotype, row.get("category", "")):
            continue
        try:
            safe_float(row["p_value"])
            safe_float(row["odds_ratio"])
        except ValueError:
            continue
        candidates.append(row)
    if not candidates:
        return {"az_signal_status": "null_signal_no_matching_phenotype", "terms": terms}
    lead = sorted(candidates, key=lambda row: safe_float(row["p_value"]))[0]
    p_value = safe_float(lead["p_value"])
    odds_ratio = safe_float(lead["odds_ratio"])
    status = (
        "directional_signal"
        if p_value < 0.01 and odds_ratio > 1.0
        else "null_signal_p_ge_0_01"
    )
    return {
        "az_signal_status": status,
        "terms": terms,
        "best_phenotype": lead["phenotype"],
        "best_p": p_value,
        "best_OR": odds_ratio,
        "best_model": lead["collapsing_model"],
    }


def build_anchor_panel(
    curations: list[dict[str, str]],
    anchors: list[dict[str, Any]],
    combined_rows: list[dict[str, Any]],
    raw_by_gene: dict[str, dict[tuple[str, str, str], dict[str, str]]],
) -> dict[str, Any]:
    anchors_by_curation: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for anchor in anchors:
        key = (
            anchor["gene"],
            anchor["clingen_classification"],
            canonical_disease(anchor["clingen_disease"]),
        )
        anchors_by_curation[key].append(anchor)
    probes_by_key: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in combined_rows:
        probes_by_key[(row["gene"], row["anchor_key"])].append(row)

    entries: list[dict[str, Any]] = []
    for curation in curations:
        key = (
            curation["gene"],
            curation["clingen_classification"],
            canonical_disease(curation["clingen_disease"]),
        )
        entry: dict[str, Any] = {
            "gene": curation["gene"],
            "clingen_disease": curation["clingen_disease"],
            "mondo_id": curation["mondo_id"],
            "moi": curation["moi"],
            "gcep": curation["gcep"],
            "clingen_classification": curation["clingen_classification"],
            "vcep_family": VCEP_FAMILY.get(curation["gene"], ""),
            "classification_date": curation["classification_date"],
            "expected_null_flag": EXPECTED_NULL.get((curation["gene"], canonical_disease(curation["clingen_disease"])), ""),
            "underpowered_flag": "",
        }
        if curation["gene"] == "MYH7" and "skeletal myopathy" in canonical_disease(curation["clingen_disease"]):
            entry["underpowered_flag"] = "ukb_detection_floor_laing_distal_myopathy_prevalence_approximately_1_per_1M"
        if curation["gene"] == "RB1" and "retinoblastoma" in canonical_disease(curation["clingen_disease"]):
            entry["underpowered_flag"] = "adult_ukb_retinoblastoma_detection_floor"
        if curation["gene"] == "RET" and (
            "multiple endocrine neoplasia" in canonical_disease(curation["clingen_disease"])
            or "medullary thyroid" in canonical_disease(curation["clingen_disease"])
        ):
            entry["underpowered_flag"] = "ukb_detection_floor_men2_mtc_low_prevalence"
        matched = anchors_by_curation.get(key, [])
        if curation["clingen_classification"] == "Definitive" and matched:
            lead = sorted(matched, key=lambda row: safe_float(row["p_value"]))[0]
            probe = sorted(
                probes_by_key[(lead["gene"], lead["anchor_key"])],
                key=lambda row: safe_float(row["ladder_multiplier"]),
            )
            status = "anchored" if probe else "anchored_but_locked_baseline_missing"
            entry.update(
                {
                    "anchor_status": status,
                    "anchor": compact_anchor(lead),
                    "delta_ep_signature": [row["delta_EP"] for row in probe],
                    "ladder_signature": [row["ladder_position"] for row in probe],
                }
            )
        else:
            signal = best_raw_signal(curation["gene"], curation["clingen_disease"], raw_by_gene[curation["gene"]])
            entry.update(
                {
                    "anchor_status": "not_anchored",
                    "anchor": None,
                    "delta_ep_signature": [],
                    "ladder_signature": [],
                    **signal,
                }
            )
        entries.append(entry)
    return {
        "arm_label": ARM_LABEL,
        "purpose": "clinical_relevance_filter_sanity_check",
        "core_scale": "evidence_points",
        "entries": entries,
        "total_curations": len(entries),
    }


def ep_band(value: float) -> str:
    magnitude = abs(value)
    if magnitude >= 8:
        band = "very_strong"
    elif magnitude >= 4:
        band = "strong"
    elif magnitude >= 2:
        band = "moderate"
    elif magnitude >= 1:
        band = "supporting"
    else:
        band = "below_supporting"
    if value < 0:
        return f"{band}_benign_direction"
    return f"{band}_pathogenic_direction"


def lci_band(value: float | None) -> str:
    if value is None:
        return "missing"
    if value >= 20:
        return "lci_ge_20"
    if value >= 10:
        return "lci_ge_10"
    if value >= 5:
        return "lci_ge_5"
    return "lci_lt_5"


def build_vcep_consequences(
    anchors: list[dict[str, Any]],
    combined_rows: list[dict[str, Any]],
    baseline: dict[str, dict[float, dict[str, str]]],
) -> dict[str, Any]:
    by_anchor: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in combined_rows:
        by_anchor[(row["gene"], row["anchor_key"])].append(row)

    entries: list[dict[str, Any]] = []
    for anchor in anchors:
        authority = VCEP_FAMILY.get(anchor["gene"], "not_mapped")
        rows = sorted(
            by_anchor[(anchor["gene"], anchor["anchor_key"])],
            key=lambda row: safe_float(row["ladder_multiplier"]),
        )
        base = {
            "gene": anchor["gene"],
            "anchor_key": anchor["anchor_key"],
            "phenotype": anchor["phenotype"],
            "clingen_disease": anchor["clingen_disease"],
            "vcep_family": authority,
            "secondary_file_label": SECONDARY_LABEL,
            "not_core_claim": True,
            "baseline_status": "available" if rows else "missing_locked_baseline_or_no_probe_rows",
            "probe": [],
        }
        for row in rows:
            summary = baseline.get(anchor["gene"], {}).get(row["ladder_position"])
            probe = {
                "ladder_multiplier": row["ladder_multiplier"],
                "target_OR_exact": row["target_OR_exact"],
                "ladder_position": row["ladder_position"],
                "delta_EP": row["delta_EP"],
                "plug_in_EP": row["plug_in_EP"],
                "fixed_margin_EP": row["fixed_margin_EP"],
                "population_context_status": "available" if summary else "missing_gene_ladder_summary",
            }
            if summary:
                probe.update(
                    {
                        "tier_flip_count": safe_int(summary["tier_flip_count"]),
                        "tier_upgrade_count": safe_int(summary["tier_upgrade_count"]),
                        "tier_downgrade_count": safe_int(summary["tier_downgrade_count"]),
                    }
                )
            if authority == "ENIGMA":
                probe.update(
                    {
                        "strength_scale": "ENIGMA_PP4_BP5_base_2_08_EP",
                        "plug_in_strength_band": ep_band(row["plug_in_EP"]),
                        "fixed_margin_strength_band": ep_band(row["fixed_margin_EP"]),
                        "strength_band_differs": ep_band(row["plug_in_EP"]) != ep_band(row["fixed_margin_EP"]),
                    }
                )
            elif authority == "CardiomyopathyVCEP":
                observed_lci = optional_float(anchor["odds_ratio_lci"])
                band = lci_band(observed_lci)
                probe.update(
                    {
                        "strength_scale": "Cardiomyopathy_PS4_observed_OR_LCI",
                        "observed_OR_LCI": observed_lci,
                        "plug_in_lci_band": band,
                        "fixed_margin_lci_band": band,
                        "lci_band_differs": False,
                    }
                )
            elif authority in {"HBOP_ATM", "HBOP_PALB2", "HBOP_CHEK2"}:
                threshold = 2.0 if authority in {"HBOP_ATM", "HBOP_CHEK2"} else 3.0
                lci = optional_float(anchor["odds_ratio_lci"])
                point = safe_float(anchor["odds_ratio"])
                strong = safe_float(anchor["p_value"]) <= 0.05 and (
                    point >= threshold or (lci is not None and lci >= 1.5)
                )
                probe.update(
                    {
                        "strength_scale": authority,
                        "ps4_moderate_status": "do_not_use",
                        "point_or_threshold": threshold,
                        "observed_OR": point,
                        "observed_OR_LCI": lci,
                        "plug_in_band": "PS4_Strong" if strong else "below_PS4_Strong",
                        "fixed_margin_band": "PS4_Strong" if strong else "below_PS4_Strong",
                        "cspec_authority_pending": authority == "HBOP_CHEK2",
                    }
                )
            elif authority in {"InSiGHTMMR", "CDH1VCEP", "MEN2RET"}:
                probe.update(
                    {
                        "strength_scale": authority,
                        "cspec_authority_pending": True,
                        "placeholder_bands": "supporting OR>=2 LCI>=1.5; moderate OR>=5; strong OR>=10",
                        "association_mechanism_indirect": anchor["gene"] == "EPCAM",
                        "mechanism_direction_check": anchor["gene"] == "RET",
                    }
                )
            elif authority == "RB1":
                probe.update(
                    {
                        "strength_scale": "not_mapped",
                        "vcep_authority_absent": True,
                        "mapping_status": "no_dedicated_vcep_cspec_verified",
                    }
                )
            else:
                probe.update(
                    {
                        "strength_scale": "not_mapped",
                        "mapping_status": "not_in_secondary_mapping_scope",
                    }
                )
            base["probe"].append(probe)
        entries.append(base)
    return {
        "secondary_file_label": SECONDARY_LABEL,
        "scope_note": "Clinical strength-scale commentary only; core misspecification claim is EP-scale.",
        "entries": entries,
    }


def build_population_summary(
    baseline: dict[str, dict[float, dict[str, str]]],
    genes: tuple[str, ...],
    baseline_csv: Path,
) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    missing_gene_ladders: dict[str, list[float]] = {}
    for gene in genes:
        gene_rows = baseline.get(gene, {})
        missing = [target for target in LADDER if target not in gene_rows]
        if missing:
            missing_gene_ladders[gene] = missing
        for ladder_position in sorted(gene_rows):
            row = gene_rows[ladder_position]
            abs_0_5 = safe_float(row["abs_delta_ge_0_5_ep_share"])
            abs_2 = safe_float(row["abs_delta_ge_2_ep_share"])
            entries.append(
                {
                    "gene": gene,
                    "ladder_position": ladder_position,
                    "population_rows": safe_int(row["rows"]),
                    "comparison_scoreable_rows": safe_int(row["comparison_scoreable_rows"]),
                    "method_c_unscoreable_rows": safe_int(row["method_c_unscoreable_rows"]),
                    "unique_variants": safe_int(row["unique_variants"]),
                    "unique_phenotypes": safe_int(row["unique_phenotypes"]),
                    "concealed_share": 1.0 - abs_0_5,
                    "intermediate_share": abs_0_5 - abs_2,
                    "extreme_share": abs_2,
                    "paired_median_delta_EP": safe_float(row["median_delta_EP"]),
                    "paired_mean_delta_EP": safe_float(row["mean_delta_EP"]),
                    "p05_delta_EP": safe_float(row["p05_delta_EP"]),
                    "p95_delta_EP": safe_float(row["p95_delta_EP"]),
                    "max_abs_delta_EP": safe_float(row["max_abs_delta_EP"]),
                    "tier_flip_count": safe_int(row["tier_flip_count"]),
                    "tier_upgrade_count": safe_int(row["tier_upgrade_count"]),
                    "tier_downgrade_count": safe_int(row["tier_downgrade_count"]),
                }
            )
    return {
        "purpose": "gene_target_population_context_only",
        "key_fields": ["gene", "ladder_position"],
        "baseline_source": baseline_csv.as_posix(),
        "note": (
            "Population summaries are intentionally separated from "
            "all_genes_regime_rowwise.csv. They summarize the locked "
            "gene/target distribution and are not per-anchor measurements."
        ),
        "entries": entries,
        "missing_gene_ladders": missing_gene_ladders,
    }


def write_rowwise_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=ROWWISE_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(rows, key=combined_sort_key))


def combined_sort_key(row: dict[str, Any]) -> tuple[int, str, float]:
    gene_order = {gene: index for index, gene in enumerate(GENES)}
    return (
        gene_order.get(str(row["gene"]), len(GENES)),
        str(row["anchor_key"]),
        safe_float(row["ladder_multiplier"]),
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--bonafide-best-hit-csv", type=Path, required=True)
    parser.add_argument("--clingen-curations-csv", type=Path, required=True)
    parser.add_argument("--baseline-csv", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--combined-csv", type=Path, required=True)
    parser.add_argument("--population-summary-json", type=Path, required=True)
    parser.add_argument("--anchor-panel-json", type=Path, required=True)
    parser.add_argument("--vcep-consequences-json", type=Path, required=True)
    parser.add_argument("--genes", nargs="+", default=list(GENES))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    genes = tuple(args.genes)
    unknown = sorted(set(genes) - set(GENES))
    if unknown:
        raise SystemExit("Unknown genes requested: " + ", ".join(unknown))

    curations = read_clingen_curations(args.clingen_curations_csv, genes)
    curation_map = curation_index(curations)
    raw_by_gene = load_raw_by_gene(args.input_dir, genes)
    baseline = read_baseline_summary(args.baseline_csv, genes)

    best_hit_rows = [
        row
        for row in read_csv_rows(args.bonafide_best_hit_csv, BONAFIDE_REQUIRED_COLUMNS)
        if row["gene"] in genes and row["dataset"] == BONAFIDE_DATASET
    ]
    enriched = [
        enrich_best_hit(row, raw_by_gene[row["gene"]], curation_map)
        for row in best_hit_rows
    ]
    anchors, extreme_tail, rejected = select_anchors(enriched)
    assign_anchor_keys(anchors)

    combined_rows: list[dict[str, Any]] = []
    payloads: dict[str, dict[str, Any]] = {}
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for gene in genes:
        gene_anchors = [row for row in anchors if row["gene"] == gene]
        gene_probe_rows: list[dict[str, Any]] = []
        status = "available"
        if not baseline_available(baseline, gene):
            status = baseline_missing_reason(baseline, gene)
        for anchor in gene_anchors:
            gene_probe_rows.extend(probe_rows_for_anchor(anchor))
        payload = build_gene_payload(gene, gene_anchors, extreme_tail, gene_probe_rows, status, args)
        if gene == "BRCA2":
            validate_brca2_acceptance(payload)
        (args.output_dir / f"{gene.lower()}_regime_decomposition.json").write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        payloads[gene] = payload
        combined_rows.extend(gene_probe_rows)

    write_rowwise_csv(args.combined_csv, combined_rows)
    population_summary = build_population_summary(baseline, genes, args.baseline_csv)
    args.population_summary_json.write_text(
        json.dumps(population_summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    anchor_panel = build_anchor_panel(curations, anchors, combined_rows, raw_by_gene)
    args.anchor_panel_json.write_text(
        json.dumps(anchor_panel, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    consequences = build_vcep_consequences(anchors, combined_rows, baseline)
    args.vcep_consequences_json.write_text(
        json.dumps(consequences, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    sys.stderr.write(f"Wrote {len(payloads)} regime JSON files to {args.output_dir}\n")
    sys.stderr.write(f"Wrote {len(combined_rows)} row-wise core rows to {args.combined_csv}\n")
    sys.stderr.write(f"Wrote population summary to {args.population_summary_json}\n")
    sys.stderr.write(f"Wrote anchor panel to {args.anchor_panel_json}\n")
    sys.stderr.write(f"Wrote secondary consequences to {args.vcep_consequences_json}\n")
    sys.stderr.write(f"Rejected prefiltered rows after core hygiene: {len(rejected)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
