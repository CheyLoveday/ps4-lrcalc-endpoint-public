#!/usr/bin/env python3
# ruff: noqa: E402
"""[LEGACY] BRCA1-first Stage 8 ClinVar API pilot.

SUPERSEDED 2026-04-29 by `score_stage8.py` + `compute_anchor_targets.py` +
`summarize_stage8.py` (the generic Stage 8 scorer extends this to MYH7
and emits the wide-table architecture defined in
`.dev/plans/2026-04-29_stage8_empirical_analysis_implementation.md`).

This file is retained for:

- D2 parity validation against the new generic scorer (planned).
- The ClinVar E-utilities fetch path used to populate
  `artifacts/source/clinvar_api_<date>/`.

Do not extend this script. New Stage 8 logic lives in `score_stage8.py`.
This file will be removed once D2 parity is signed off.

The ClinVar annotation path deliberately uses NCBI E-utilities in batches:
one BRCA1 ESearch call followed by batched ESummary calls. The AZ variant
universe is then annotated by a local vectorized coordinate join.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline.beta_tails import beta_log_lr
from scripts.pipeline.delta_EP_kernel import tier_from_ep
from scripts.pipeline.fixed_boundary import fixed_boundary_p_vector as _shared_fixed_boundary_p_vector

EUTILS_ROOT = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
GENE = "BRCA1"
DYAD = "BRCA1_HBOC"
ANCESTRY = "European"
MULTIPLIERS = (0.5, 1.0, 2.0)
EP_LOG_BASE = math.log(2.08)
CLASS_ORDER = ("ptv", "raredmg", "UR", "syn")
PTV_TERMS = (
    "frameshift_variant",
    "stop_gained",
    "splice_acceptor_variant",
    "splice_donor_variant",
    "start_lost",
)
TIER_LABEL_BY_RANK = {
    -4: "very_strong_benign",
    -3: "strong_benign",
    -2: "moderate_benign",
    -1: "supporting_benign",
    0: "vus",
    1: "supporting_path",
    2: "moderate_path",
    3: "strong_path",
    4: "very_strong_path",
}


def repo_path(path: str | Path) -> Path:
    value = Path(path)
    return value if value.is_absolute() else REPO_ROOT / value


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: str | Path, payload: Any) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def read_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def request_json(endpoint: str, params: dict[str, str | int]) -> dict[str, Any]:
    url = f"{EUTILS_ROOT}/{endpoint}?{urlencode(params)}"
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "ps4lr-refutation-stage8/0.1",
        },
    )
    with urlopen(request, timeout=120.0) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_clinvar_gene_cache(
    *,
    gene: str,
    retmax: int,
    batch_size: int,
    api_key: str | None,
) -> dict[str, Any]:
    base_params: dict[str, str | int] = {
        "db": "clinvar",
        "retmode": "json",
        "tool": "ps4lr_refutation_stage8",
    }
    if api_key:
        base_params["api_key"] = api_key

    search_params = {
        **base_params,
        "term": f"{gene}[gene] AND single_gene[prop]",
        "retmax": retmax,
    }
    search_payload = request_json("esearch.fcgi", search_params)
    search_result = search_payload.get("esearchresult", {})
    ids = [str(item) for item in search_result.get("idlist", [])]
    total_count = int(search_result.get("count", len(ids)))
    if total_count > len(ids):
        raise SystemExit(
            f"ClinVar API returned {len(ids)} ids but count is {total_count}; "
            f"increase --clinvar-retmax above {retmax}."
        )

    delay = 0.12 if api_key else 0.35
    summary_payloads: list[dict[str, Any]] = []
    for start in range(0, len(ids), batch_size):
        batch = ids[start : start + batch_size]
        if start:
            time.sleep(delay)
        summary_payloads.append(
            request_json(
                "esummary.fcgi",
                {
                    **base_params,
                    "db": "clinvar",
                    "id": ",".join(batch),
                    "retmode": "json",
                },
            )
        )

    return {
        "schema_id": "stage8_clinvar_eutils_gene_cache_v1",
        "gene": gene,
        "query": search_params["term"],
        "api": "NCBI ClinVar E-utilities esearch+batched esummary",
        "api_docs": "https://www.ncbi.nlm.nih.gov/clinvar/docs/programmatic_access/",
        "fetched_utc": datetime.now(UTC).isoformat(),
        "retmax": retmax,
        "batch_size": batch_size,
        "id_count": len(ids),
        "search_payload": search_payload,
        "summary_payloads": summary_payloads,
    }


def load_or_fetch_clinvar_cache(args: argparse.Namespace) -> tuple[dict[str, Any], Path, bool]:
    cache_path = repo_path(args.clinvar_cache_json)
    if cache_path.exists() and not args.refresh_clinvar_api:
        return read_json(cache_path), cache_path, False

    api_key = os.environ.get(args.ncbi_api_key_env) if args.ncbi_api_key_env else None
    cache = fetch_clinvar_gene_cache(
        gene=args.gene,
        retmax=args.clinvar_retmax,
        batch_size=args.clinvar_batch_size,
        api_key=api_key,
    )
    write_json(cache_path, cache)
    return cache, cache_path, True


def iter_esummary_docs(cache: dict[str, Any]) -> list[dict[str, Any]]:
    docs: list[dict[str, Any]] = []
    for payload in cache.get("summary_payloads", []):
        result = payload.get("result", {})
        for uid in result.get("uids", []):
            record = result.get(str(uid))
            if isinstance(record, dict):
                docs.append(record)
    return docs


def nc_accession_to_chrom(accession: str) -> str:
    match = re.match(r"NC_0*([0-9]+)\.", accession)
    if match:
        chrom_number = int(match.group(1))
        if 1 <= chrom_number <= 22:
            return str(chrom_number)
        if chrom_number == 23:
            return "X"
        if chrom_number == 24:
            return "Y"
    if accession.startswith("NC_012920"):
        return "MT"
    return ""


def parse_canonical_spdi(spdi: str) -> dict[str, Any]:
    if not spdi or spdi.count(":") < 3:
        return {"chrom": "", "pos": pd.NA, "ref": "", "alt": ""}
    seq_id, pos0, deleted, inserted = spdi.split(":", 3)
    try:
        pos = int(pos0) + 1
    except ValueError:
        pos = pd.NA
    return {
        "chrom": nc_accession_to_chrom(seq_id),
        "pos": pos,
        "ref": deleted,
        "alt": inserted,
    }


def grch38_location(variation: dict[str, Any]) -> dict[str, Any]:
    for loc in variation.get("variation_loc", []) or []:
        if str(loc.get("assembly_name", "")) != "GRCh38":
            continue
        return {
            "chrom_loc": str(loc.get("chr", "")),
            "pos_loc": pd.to_numeric(loc.get("start", pd.NA), errors="coerce"),
            "ref_loc": str(loc.get("ref", "") or ""),
            "alt_loc": str(loc.get("alt", "") or ""),
        }
    return {"chrom_loc": "", "pos_loc": pd.NA, "ref_loc": "", "alt_loc": ""}


def normalize_clinvar_bucket(significance: str | None) -> str:
    text = str(significance or "").strip().lower().replace("_", " ")
    if not text:
        return "no_entry"
    has_path = "pathogenic" in text
    has_benign = "benign" in text
    if "conflicting" in text or (has_path and has_benign):
        return "conflicting"
    if has_path:
        return "P/LP"
    if has_benign:
        return "B/LB"
    if "uncertain significance" in text or text == "vus":
        return "VUS"
    return "other"


def bucket_from_many(values: pd.Series) -> str:
    buckets = {normalize_clinvar_bucket(value) for value in values.dropna().astype(str)}
    if not buckets:
        return "no_entry"
    if "conflicting" in buckets or ({"P/LP", "B/LB"} <= buckets):
        return "conflicting"
    for bucket in ("P/LP", "B/LB", "VUS", "other"):
        if bucket in buckets:
            return bucket
    return "no_entry"


def join_unique(values: pd.Series) -> str:
    unique = sorted({str(value).strip() for value in values.dropna() if str(value).strip()})
    return "|".join(unique)


def clinvar_panel_from_cache(cache: dict[str, Any], gene: str) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for doc in iter_esummary_docs(cache):
        gene_symbols = sorted(
            {str(item.get("symbol", "")).strip() for item in doc.get("genes", []) if item.get("symbol")}
        )
        if gene not in gene_symbols and str(doc.get("gene_sort", "")).strip() != gene:
            continue
        classification = doc.get("germline_classification", {}) or {}
        significance = str(classification.get("description", "") or "")
        trait_names = join_unique(
            pd.Series(
                [
                    str(item.get("trait_name", "") or "")
                    for item in classification.get("trait_set", []) or []
                ]
            )
        )
        variation_set = doc.get("variation_set", []) or []
        for variation in variation_set:
            coords = parse_canonical_spdi(str(variation.get("canonical_spdi", "") or ""))
            loc = grch38_location(variation)
            chrom = coords["chrom"] or loc["chrom_loc"]
            pos = coords["pos"] if not pd.isna(coords["pos"]) else loc["pos_loc"]
            ref = coords["ref"] or loc["ref_loc"]
            alt = coords["alt"] or loc["alt_loc"]
            rows.append(
                {
                    "gene": gene,
                    "clinvar_variation_id": str(doc.get("uid", "")),
                    "clinvar_accession": str(doc.get("accession", "") or ""),
                    "clinvar_accession_version": str(doc.get("accession_version", "") or ""),
                    "title": str(doc.get("title", "") or ""),
                    "obj_type": str(doc.get("obj_type", "") or ""),
                    "variation_name": str(variation.get("variation_name", "") or ""),
                    "variation_measure_id": str(variation.get("measure_id", "") or ""),
                    "canonical_spdi": str(variation.get("canonical_spdi", "") or ""),
                    "chrom": str(chrom),
                    "pos": pd.to_numeric(pos, errors="coerce"),
                    "ref": str(ref),
                    "alt": str(alt),
                    "clinical_significance": significance,
                    "clinvar_bucket": normalize_clinvar_bucket(significance),
                    "review_status": str(classification.get("review_status", "") or ""),
                    "last_evaluated": str(classification.get("last_evaluated", "") or ""),
                    "trait_names": trait_names,
                    "variant_type": str(variation.get("variant_type", "") or doc.get("variant_type", "") or ""),
                    "molecular_consequence": join_unique(
                        pd.Series(doc.get("molecular_consequence_list", []) or [])
                    ),
                    "gene_symbols": "|".join(gene_symbols),
                    "variation_set_size": len(variation_set),
                }
            )
    panel = pd.DataFrame(rows)
    if panel.empty:
        return pd.DataFrame(
            columns=[
                "gene",
                "clinvar_variation_id",
                "clinvar_accession",
                "clinvar_accession_version",
                "title",
                "variation_name",
                "canonical_spdi",
                "chrom",
                "pos",
                "ref",
                "alt",
                "clinical_significance",
                "clinvar_bucket",
                "review_status",
                "trait_names",
            ]
        )
    panel["pos"] = pd.to_numeric(panel["pos"], errors="coerce").astype("Int64")
    return panel.sort_values(["chrom", "pos", "ref", "alt", "clinvar_variation_id"]).reset_index(drop=True)


def parse_az_variant_name(frame: pd.DataFrame) -> pd.DataFrame:
    parts = frame["variant_name"].astype(str).str.split("-", n=3, expand=True)
    out = frame.copy()
    out["chrom"] = parts[0].astype(str).str.replace("chr", "", regex=False)
    out["pos"] = pd.to_numeric(parts[1], errors="coerce").astype("Int64")
    out["ref"] = parts[2].astype(str)
    out["alt"] = parts[3].astype(str)
    return out


def classify_az_variant_class(consequence: pd.Series) -> np.ndarray:
    text = consequence.fillna("").astype(str).str.lower()
    is_ptv = np.logical_or.reduce([text.str.contains(term, regex=False) for term in PTV_TERMS])
    is_syn = text.str.contains("synonymous_variant", regex=False) & ~is_ptv
    is_missense = text.str.contains("missense_variant", regex=False) & ~is_ptv
    return np.select([is_ptv, is_syn, is_missense], ["ptv", "syn", "raredmg"], default="UR")


def mechanism_for_class(values: pd.Series) -> pd.Series:
    return values.map(
        {
            "ptv": "LoF_haploinsufficiency",
            "raredmg": "missense_RING_BRCT",
            "UR": "broad_class_sensitivity",
            "syn": "null_control",
        }
    ).fillna("unclassified")


def build_variant_membership(variant_level: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    base = variant_level[
        (variant_level["gene"] == GENE) & (variant_level["ancestry"] == ANCESTRY)
    ].copy()
    base = base.sort_values(["variant_name", "pvalue"], na_position="last").drop_duplicates("variant_name")
    base = parse_az_variant_name(base)
    base["az_variant_class"] = classify_az_variant_class(base["consequence_type"])
    base["admissible_mechanism"] = mechanism_for_class(base["az_variant_class"])

    exact_cols = [
        "gene",
        "chrom",
        "pos",
        "ref",
        "alt",
        "clinvar_variation_id",
        "clinvar_accession_version",
        "title",
        "clinical_significance",
        "clinvar_bucket",
        "review_status",
        "trait_names",
        "canonical_spdi",
    ]
    exact = panel.dropna(subset=["pos"]).copy()
    for optional_column in ("title",):
        if optional_column not in exact.columns:
            exact[optional_column] = ""
    exact["pos"] = exact["pos"].astype("Int64")
    exact = (
        exact[exact["ref"].astype(str).ne("") & exact["alt"].astype(str).ne("")]
        .groupby(["gene", "chrom", "pos", "ref", "alt"], as_index=False)
        .agg(
            clinvar_variation_id=("clinvar_variation_id", join_unique),
            clinvar_accession_version=("clinvar_accession_version", join_unique),
            title=("title", join_unique),
            clinical_significance=("clinical_significance", join_unique),
            clinvar_bucket=("clinical_significance", bucket_from_many),
            review_status=("review_status", join_unique),
            trait_names=("trait_names", join_unique),
            canonical_spdi=("canonical_spdi", join_unique),
        )
    )
    annotated = base.merge(exact[exact_cols], on=["gene", "chrom", "pos", "ref", "alt"], how="left")
    annotated["clinvar_match_basis"] = np.where(
        annotated["clinvar_variation_id"].notna(), "exact_canonical_spdi", "no_entry"
    )
    annotated["clinvar_bucket"] = annotated["clinvar_bucket"].fillna("no_entry")
    annotated["clinical_significance"] = annotated["clinical_significance"].fillna("")
    annotated["gene_disease_dyad"] = DYAD
    annotated["ancestry"] = ANCESTRY
    return annotated.reset_index(drop=True)


def load_brca1_lock(path: Path) -> dict[str, Any]:
    lock = yaml.safe_load(path.read_text(encoding="utf-8"))
    if DYAD not in lock:
        raise SystemExit(f"{DYAD} missing from phenotype lock: {path}")
    return lock[DYAD]


def carrier_count_columns(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    numeric_cols = ["no_ab_cases", "no_bb_cases", "no_ab_controls", "no_bb_controls", "no_cases", "no_controls"]
    for column in numeric_cols:
        out[column] = pd.to_numeric(out[column], errors="coerce")
    out["case_carriers"] = out["no_ab_cases"].fillna(0.0) + out["no_bb_cases"].fillna(0.0)
    out["control_carriers"] = out["no_ab_controls"].fillna(0.0) + out["no_bb_controls"].fillna(0.0)
    out["case_noncarriers"] = out["no_cases"] - out["case_carriers"]
    out["control_noncarriers"] = out["no_controls"] - out["control_carriers"]
    return out


def choose_class_anchors(row_universe: pd.DataFrame, lock: dict[str, Any]) -> pd.DataFrame:
    locked_labels = set(lock.get("admissible_phenotype_labels", []))
    rows = row_universe[
        (row_universe["gene"] == GENE)
        & (row_universe["ancestry"] == ANCESTRY)
        & (row_universe["dyad_phenotype"].isin(locked_labels))
    ].copy()
    for column in ("p", "a", "OR_hat", "CI_lo", "CI_hi", "N1", "N2", "b"):
        rows[column] = pd.to_numeric(rows[column], errors="coerce")

    selected: list[dict[str, Any]] = []
    primary_null_phenotype = ""
    primary_null_id = ""
    for class_name in ("ptv", "raredmg", "UR"):
        sub = rows[rows["az_mask"] == class_name].copy()
        if sub.empty:
            continue
        sub = sub.sort_values(["p", "a", "OR_hat"], ascending=[True, False, False])
        best = sub.iloc[0]
        if class_name in {"ptv", "raredmg"} and not primary_null_phenotype:
            primary_null_phenotype = str(best["dyad_phenotype"])
            primary_null_id = str(best["phenotype_id"])
        selected.append(
            {
                "gene": GENE,
                "gene_disease_dyad": DYAD,
                "az_variant_class": class_name,
                "selected_phenotype_label": str(best["dyad_phenotype"]),
                "selected_phenotype_id": str(best["phenotype_id"]),
                "class_pooled_OR_hat": float(best["OR_hat"]),
                "class_pooled_CI_lo": float(best["CI_lo"]),
                "class_pooled_CI_hi": float(best["CI_hi"]),
                "class_pooled_p_value": float(best["p"]),
                "class_pooled_a": int(best["a"]),
                "class_pooled_b": int(best["b"]),
                "class_pooled_N1": int(best["N1"]),
                "class_pooled_N2": int(best["N2"]),
            }
        )
    if primary_null_phenotype:
        selected.append(
            {
                "gene": GENE,
                "gene_disease_dyad": DYAD,
                "az_variant_class": "syn",
                "selected_phenotype_label": primary_null_phenotype,
                "selected_phenotype_id": primary_null_id,
                "class_pooled_OR_hat": 1.0,
                "class_pooled_CI_lo": np.nan,
                "class_pooled_CI_hi": np.nan,
                "class_pooled_p_value": np.nan,
                "class_pooled_a": np.nan,
                "class_pooled_b": np.nan,
                "class_pooled_N1": np.nan,
                "class_pooled_N2": np.nan,
            }
        )
    return pd.DataFrame(selected)


def haldane_or(a: float, b: float, n1: float, n2: float) -> float:
    c = n1 - a
    d = n2 - b
    if min(a, b, c, d) < 0:
        return float("nan")
    return float(((a + 0.5) * (d + 0.5)) / ((b + 0.5) * (c + 0.5)))


def aggregate_bucket_or(
    *,
    membership: pd.DataFrame,
    variant_level: pd.DataFrame,
    az_class: str,
    bucket: str,
    phenotype_label: str,
) -> dict[str, Any]:
    variants = membership[
        (membership["az_variant_class"] == az_class) & (membership["clinvar_bucket"] == bucket)
    ][["variant_name"]].drop_duplicates()
    if variants.empty:
        return {"n_variants": 0, "n_scored_variants": 0, "or_haldane": np.nan, "a": 0.0, "b": 0.0}

    counts = variant_level[
        (variant_level["gene"] == GENE)
        & (variant_level["ancestry"] == ANCESTRY)
        & (variant_level["phenotype_name"] == phenotype_label)
    ].copy()
    counts = carrier_count_columns(counts)
    counts = counts.merge(variants, on="variant_name", how="inner")
    counts = counts.drop_duplicates("variant_name")
    if counts.empty:
        return {
            "n_variants": len(variants),
            "n_scored_variants": 0,
            "or_haldane": np.nan,
            "a": 0.0,
            "b": 0.0,
        }

    n1 = float(pd.to_numeric(counts["no_cases"], errors="coerce").dropna().max())
    n2 = float(pd.to_numeric(counts["no_controls"], errors="coerce").dropna().max())
    a = float(counts["case_carriers"].sum())
    b = float(counts["control_carriers"].sum())
    return {
        "n_variants": len(variants),
        "n_scored_variants": int(counts["variant_name"].nunique()),
        "or_haldane": haldane_or(a, b, n1, n2),
        "a": a,
        "b": b,
        "N1": n1,
        "N2": n2,
    }


def build_calibration(
    *,
    anchors: pd.DataFrame,
    membership: pd.DataFrame,
    variant_level: pd.DataFrame,
    min_plp_variants: int,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    bucket_counts = (
        membership.groupby(["az_variant_class", "clinvar_bucket"], dropna=False)["variant_name"]
        .nunique()
        .unstack(fill_value=0)
    )
    for _, anchor in anchors.iterrows():
        class_name = str(anchor["az_variant_class"])
        phenotype = str(anchor["selected_phenotype_label"])
        plp = aggregate_bucket_or(
            membership=membership,
            variant_level=variant_level,
            az_class=class_name,
            bucket="P/LP",
            phenotype_label=phenotype,
        )
        blb = aggregate_bucket_or(
            membership=membership,
            variant_level=variant_level,
            az_class=class_name,
            bucket="B/LB",
            phenotype_label=phenotype,
        )
        class_counts = bucket_counts.loc[class_name] if class_name in bucket_counts.index else pd.Series(dtype=int)
        class_pooled_or = float(anchor["class_pooled_OR_hat"])
        selected_x_g = class_pooled_or
        policy = "class_pooled_AZ"
        fallback_reason = ""
        if class_name == "syn":
            selected_x_g = 1.0
            policy = "null_control_x1"
            fallback_reason = "synonymous variants are null-control, not pathogenic-anchor variants"
        elif class_name == "UR":
            policy = "broad_class_sensitivity"
            if (
                plp["n_scored_variants"] >= min_plp_variants
                and math.isfinite(float(plp["or_haldane"]))
                and float(plp["or_haldane"]) > 0
            ):
                selected_x_g = float(plp["or_haldane"])
                policy = "ClinVar_PLP_variant_row_sum_AZ_approx_sensitivity"
            else:
                fallback_reason = "UR is broad sensitivity; ClinVar P/LP union OR unavailable or underpowered"
        elif (
            plp["n_scored_variants"] >= min_plp_variants
            and math.isfinite(float(plp["or_haldane"]))
            and float(plp["or_haldane"]) > 0
        ):
            selected_x_g = float(plp["or_haldane"])
            policy = "ClinVar_PLP_variant_row_sum_AZ_approx"
        else:
            fallback_reason = "ClinVar P/LP variants unavailable in selected AZ phenotype rows; class-pooled AZ fallback"

        rows.append(
            {
                **anchor.to_dict(),
                "admissible_mechanism": mechanism_for_class(pd.Series([class_name])).iloc[0],
                "target_or_policy": policy,
                "x_g": selected_x_g,
                "target_or_base": selected_x_g,
                "fallback_reason": fallback_reason,
                "clinvar_plp_n_variants": plp.get("n_variants", 0),
                "clinvar_plp_n_scored_variants": plp.get("n_scored_variants", 0),
                "clinvar_plp_OR_haldane_union_approx": plp.get("or_haldane", np.nan),
                "clinvar_plp_a_sum": plp.get("a", np.nan),
                "clinvar_plp_b_sum": plp.get("b", np.nan),
                "clinvar_blb_n_variants": blb.get("n_variants", 0),
                "clinvar_blb_n_scored_variants": blb.get("n_scored_variants", 0),
                "clinvar_blb_OR_haldane_union_approx": blb.get("or_haldane", np.nan),
                "n_variants_total": int(membership[membership["az_variant_class"] == class_name]["variant_name"].nunique()),
                "n_clinvar_PLP": int(class_counts.get("P/LP", 0)),
                "n_clinvar_BLB": int(class_counts.get("B/LB", 0)),
                "n_clinvar_VUS": int(class_counts.get("VUS", 0)),
                "n_clinvar_conflicting": int(class_counts.get("conflicting", 0)),
                "n_clinvar_other": int(class_counts.get("other", 0)),
                "n_clinvar_no_entry": int(class_counts.get("no_entry", 0)),
                "calibration_note": (
                    "ClinVar P/LP OR is approximated from summed rare variant-level carrier counts; "
                    "AZ individual-level carrier-union data are not present in this source table."
                ),
            }
        )
    calibration = pd.DataFrame(rows)
    calibration["az_variant_class"] = pd.Categorical(
        calibration["az_variant_class"], categories=list(CLASS_ORDER), ordered=True
    )
    return calibration.sort_values("az_variant_class").reset_index(drop=True)


def fixed_boundary_p_vector_array(
    x: float,
    n1: np.ndarray,
    n2: np.ndarray,
    n: np.ndarray,
) -> np.ndarray:
    return _shared_fixed_boundary_p_vector(x, n1, n2, n)


def beta_lr_ep_array(
    a: np.ndarray,
    b: np.ndarray,
    p_assoc: np.ndarray,
    p_non: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    log_lr = beta_log_lr(a + 1.0, b + 1.0, p_assoc, p_non)["log_lr"]
    return log_lr, log_lr / EP_LOG_BASE


def apply_kernel_scores(scored: pd.DataFrame, scoreable: pd.Series) -> pd.DataFrame:
    out = scored.copy()
    for column in (
        "plug_in_EP",
        "fixed_margin_EP",
        "delta_EP",
        "plug_in_logLR",
        "fixed_margin_logLR",
        "K_1",
        "K_x",
        "OR_hat",
    ):
        out[column] = np.nan
    out["comparison_scoreable"] = False
    out["tier_rank_plug_in"] = 0
    out["tier_rank_fixed_margin"] = 0

    for target_or, index in out.loc[scoreable].groupby("target_or").groups.items():
        sub = out.loc[index]
        n1 = sub["no_cases"].to_numpy(dtype=float)
        n2 = sub["no_controls"].to_numpy(dtype=float)
        a = sub["case_carriers"].to_numpy(dtype=float)
        b = sub["control_carriers"].to_numpy(dtype=float)
        c = sub["case_noncarriers"].to_numpy(dtype=float)
        d = sub["control_noncarriers"].to_numpy(dtype=float)
        n = a + b
        x = float(target_or)

        leaky_scoreable = (c + d) > 0.0
        p_leaky_assoc = np.full_like(c, np.nan, dtype=float)
        p_leaky_non = np.full_like(c, np.nan, dtype=float)
        np.divide(x * c, x * c + d, out=p_leaky_assoc, where=leaky_scoreable)
        np.divide(c, c + d, out=p_leaky_non, where=leaky_scoreable)
        p_leaky_assoc = np.clip(p_leaky_assoc, 0.0, 1.0)
        p_leaky_non = np.clip(p_leaky_non, 0.0, 1.0)

        p_fixed_assoc = fixed_boundary_p_vector_array(x, n1, n2, n)
        p_fixed_non = n1 / (n1 + n2)
        log_lr_leaky, ep_leaky = beta_lr_ep_array(a, b, p_leaky_assoc, p_leaky_non)
        log_lr_fixed, ep_fixed = beta_lr_ep_array(a, b, p_fixed_assoc, p_fixed_non)
        ep_leaky = np.where(leaky_scoreable, ep_leaky, np.nan)
        log_lr_leaky = np.where(leaky_scoreable, log_lr_leaky, np.nan)
        delta_ep = ep_leaky - ep_fixed
        comparison_scoreable = leaky_scoreable & np.isfinite(delta_ep)
        geometry_k1 = a * d - b * c
        geometry_kx = a * d - x * b * c
        bc = b * c
        or_hat = np.full_like(a, np.nan, dtype=float)
        np.divide(a * d, bc, out=or_hat, where=bc > 0.0)

        out.loc[index, "plug_in_EP"] = ep_leaky
        out.loc[index, "fixed_margin_EP"] = ep_fixed
        out.loc[index, "delta_EP"] = delta_ep
        out.loc[index, "plug_in_logLR"] = log_lr_leaky
        out.loc[index, "fixed_margin_logLR"] = log_lr_fixed
        out.loc[index, "K_1"] = geometry_k1
        out.loc[index, "K_x"] = geometry_kx
        out.loc[index, "OR_hat"] = or_hat
        out.loc[index, "comparison_scoreable"] = comparison_scoreable
        out.loc[index, "tier_rank_plug_in"] = tier_from_ep(ep_leaky)
        out.loc[index, "tier_rank_fixed_margin"] = tier_from_ep(ep_fixed)

    out["tier_plug_in"] = out["tier_rank_plug_in"].map(TIER_LABEL_BY_RANK)
    out["tier_fixed_margin"] = out["tier_rank_fixed_margin"].map(TIER_LABEL_BY_RANK)
    out["tier_flip"] = out["comparison_scoreable"] & (
        out["tier_rank_plug_in"] != out["tier_rank_fixed_margin"]
    )
    out["tier_upgrade"] = out["comparison_scoreable"] & (
        out["tier_rank_plug_in"] > out["tier_rank_fixed_margin"]
    )
    out["tier_downgrade"] = out["comparison_scoreable"] & (
        out["tier_rank_plug_in"] < out["tier_rank_fixed_margin"]
    )
    return out


def score_variants(
    *,
    membership: pd.DataFrame,
    calibration: pd.DataFrame,
    variant_level: pd.DataFrame,
) -> pd.DataFrame:
    cal_cols = [
        "az_variant_class",
        "selected_phenotype_label",
        "selected_phenotype_id",
        "admissible_mechanism",
        "target_or_policy",
        "x_g",
    ]
    requests = membership.merge(calibration[cal_cols], on="az_variant_class", how="left", suffixes=("", "_cal"))
    requests["admissible_mechanism"] = requests["admissible_mechanism_cal"].fillna(
        requests["admissible_mechanism"]
    )
    requests = requests.drop(columns=["admissible_mechanism_cal"])

    counts = variant_level[
        (variant_level["gene"] == GENE) & (variant_level["ancestry"] == ANCESTRY)
    ].copy()
    counts = carrier_count_columns(counts)
    counts = counts.sort_values(["variant_name", "phenotype_name", "pvalue"], na_position="last")
    counts = counts.drop_duplicates(["variant_name", "phenotype_name"])

    count_cols = [
        "variant_name",
        "phenotype_name",
        "no_cases",
        "no_controls",
        "case_carriers",
        "control_carriers",
        "case_noncarriers",
        "control_noncarriers",
    ]
    collision_cols = [
        column for column in count_cols[1:] if column in requests.columns
    ]
    requests = requests.drop(columns=collision_cols, errors="ignore")
    scored = requests.merge(
        counts[count_cols],
        left_on=["variant_name", "selected_phenotype_label"],
        right_on=["variant_name", "phenotype_name"],
        how="left",
    )
    multiplier_frame = pd.DataFrame({"target_or_multiplier": MULTIPLIERS})
    scored = scored.merge(multiplier_frame, how="cross")
    scored["target_or"] = pd.to_numeric(scored["x_g"], errors="coerce") * scored["target_or_multiplier"]

    required = ["no_cases", "no_controls", "case_carriers", "control_carriers", "target_or"]
    scoreable = scored[required].notna().all(axis=1) & (scored["target_or"] > 0)
    scored["score_status"] = np.where(scoreable, "scored", "no_matching_variant_phenotype_row")
    scored["score_scope"] = "locked_dyad_exact_phenotype"

    return apply_kernel_scores(scored, scoreable)


def score_available_variant_phenotypes(
    *,
    membership: pd.DataFrame,
    calibration: pd.DataFrame,
    variant_level: pd.DataFrame,
    lock: dict[str, Any],
) -> pd.DataFrame:
    annotation_cols = [
        "variant_name",
        "variant_id",
        "chrom",
        "pos",
        "ref",
        "alt",
        "az_variant_class",
        "gene_disease_dyad",
        "clinvar_bucket",
        "clinvar_match_basis",
        "clinvar_variation_id",
        "clinvar_accession_version",
        "title",
        "clinical_significance",
        "review_status",
        "trait_names",
        "canonical_spdi",
    ]
    annotations = membership[[column for column in annotation_cols if column in membership.columns]].drop_duplicates(
        "variant_name"
    )
    cal_cols = [
        "az_variant_class",
        "admissible_mechanism",
        "target_or_policy",
        "x_g",
    ]
    counts = variant_level[
        (variant_level["gene"] == GENE) & (variant_level["ancestry"] == ANCESTRY)
    ].copy()
    counts = carrier_count_columns(counts)
    counts = counts.sort_values(["variant_name", "phenotype_name", "pvalue"], na_position="last")
    counts = counts.merge(annotations, on="variant_name", how="left")
    counts = counts.merge(calibration[cal_cols], on="az_variant_class", how="left")
    locked_labels = set(lock.get("admissible_phenotype_labels", []))
    counts["phenotype_lock_status"] = np.where(
        counts["phenotype_name"].isin(locked_labels),
        "locked_dyad_phenotype",
        "available_nonlocked_phenotype",
    )
    multiplier_frame = pd.DataFrame({"target_or_multiplier": MULTIPLIERS})
    scored = counts.merge(multiplier_frame, how="cross")
    scored["target_or"] = pd.to_numeric(scored["x_g"], errors="coerce") * scored["target_or_multiplier"]
    required = ["no_cases", "no_controls", "case_carriers", "control_carriers", "target_or"]
    scoreable = scored[required].notna().all(axis=1) & (scored["target_or"] > 0)
    scored["score_status"] = np.where(scoreable, "scored", "missing_counts_or_target_or")
    scored["score_scope"] = "available_variant_phenotype_sensitivity"
    return apply_kernel_scores(scored, scoreable)


def summarize_scores(scored: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    def summarize(group_cols: list[str]) -> pd.DataFrame:
        grouped = scored.groupby(group_cols, dropna=False)
        return grouped.agg(
            n_rows=("variant_name", "size"),
            n_variants=("variant_name", "nunique"),
            n_scored=("comparison_scoreable", "sum"),
            n_tier_flip=("tier_flip", "sum"),
            n_tier_upgrade=("tier_upgrade", "sum"),
            n_tier_downgrade=("tier_downgrade", "sum"),
            median_delta_EP=("delta_EP", "median"),
            max_abs_delta_EP=("delta_EP", lambda x: float(pd.to_numeric(x, errors="coerce").abs().max())),
        ).reset_index()

    bucket_cols = [
        "gene",
        "gene_disease_dyad",
        "ancestry",
        "az_variant_class",
        "clinvar_bucket",
        "target_or_policy",
        "target_or_multiplier",
    ]
    class_cols = [
        "gene",
        "gene_disease_dyad",
        "ancestry",
        "az_variant_class",
        "target_or_policy",
        "target_or_multiplier",
    ]
    return summarize(bucket_cols), summarize(class_cols)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gene", default=GENE)
    parser.add_argument("--variant-level", type=Path, default=repo_path("artifacts/source/clinical_analysis_v1/azphewas/clinical_analysis_v1_analysis_subset_probe/variant_level.csv"))
    parser.add_argument("--row-universe", type=Path, default=repo_path("artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv"))
    parser.add_argument("--phenotype-lock", type=Path, default=repo_path("config/stage8/phenotype_lock.yaml"))
    parser.add_argument("--out-root", type=Path, default=repo_path("runs/stage8-clinical-overlay"))
    parser.add_argument(
        "--clinvar-cache-json",
        type=Path,
        default=repo_path("artifacts/source/clinvar_api_20260428/brca1_eutils_cache.json"),
    )
    parser.add_argument("--refresh-clinvar-api", action="store_true")
    parser.add_argument("--clinvar-retmax", type=int, default=50000)
    parser.add_argument("--clinvar-batch-size", type=int, default=200)
    parser.add_argument("--ncbi-api-key-env", default="NCBI_API_KEY")
    parser.add_argument("--min-plp-variants", type=int, default=1)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.gene != GENE:
        raise SystemExit("This pilot is intentionally locked to BRCA1.")

    variant_level_path = repo_path(args.variant_level)
    row_universe_path = repo_path(args.row_universe)
    phenotype_lock_path = repo_path(args.phenotype_lock)
    out_root = repo_path(args.out_root)

    cache, cache_path, fetched = load_or_fetch_clinvar_cache(args)
    panel = clinvar_panel_from_cache(cache, args.gene)
    variant_level = pd.read_csv(variant_level_path, dtype=str, low_memory=False)
    row_universe = pd.read_csv(row_universe_path, low_memory=False)
    lock = load_brca1_lock(phenotype_lock_path)

    membership = build_variant_membership(variant_level, panel)
    anchors = choose_class_anchors(row_universe, lock)
    calibration = build_calibration(
        anchors=anchors,
        membership=membership,
        variant_level=variant_level,
        min_plp_variants=args.min_plp_variants,
    )
    scored = score_variants(membership=membership, calibration=calibration, variant_level=variant_level)
    available_scored = score_available_variant_phenotypes(
        membership=membership,
        calibration=calibration,
        variant_level=variant_level,
        lock=lock,
    )
    summary_by_bucket, summary_by_class = summarize_scores(scored)
    available_summary_by_bucket, available_summary_by_class = summarize_scores(available_scored)

    inputs_dir = out_root / "inputs" / "brca1"
    analysis_dir = out_root / "analysis" / "brca1"
    reporter_dir = out_root / "reporter" / "brca1"
    audit_dir = out_root / "audit"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    analysis_dir.mkdir(parents=True, exist_ok=True)
    reporter_dir.mkdir(parents=True, exist_ok=True)
    audit_dir.mkdir(parents=True, exist_ok=True)

    panel.to_csv(inputs_dir / "clinvar_panel.csv", index=False)
    membership.to_csv(inputs_dir / "variant_class_membership.csv", index=False)
    calibration.to_csv(inputs_dir / "calibration_by_class.csv", index=False)
    calibration[
        [
            "gene",
            "gene_disease_dyad",
            "az_variant_class",
            "admissible_mechanism",
            "selected_phenotype_label",
            "selected_phenotype_id",
            "target_or_policy",
            "x_g",
            "fallback_reason",
        ]
    ].to_csv(inputs_dir / "stage8_anchor_table_v2.csv", index=False)
    scored.to_csv(analysis_dir / "scored_variants.csv", index=False)
    available_scored.to_csv(analysis_dir / "scored_available_variant_phenotypes.csv", index=False)
    summary_by_bucket.to_csv(reporter_dir / "summary_by_bucket.csv", index=False)
    summary_by_class.to_csv(reporter_dir / "summary_by_class.csv", index=False)
    available_summary_by_bucket.to_csv(reporter_dir / "summary_available_by_bucket.csv", index=False)
    available_summary_by_class.to_csv(reporter_dir / "summary_available_by_class.csv", index=False)

    locked_variant_rows = variant_level[
        (variant_level["gene"] == GENE)
        & (variant_level["ancestry"] == ANCESTRY)
        & (variant_level["phenotype_name"].isin(lock.get("admissible_phenotype_labels", [])))
    ].copy()
    logic_audit = {
        "schema_id": "stage8_brca1_logic_audit_v1",
        "gene": GENE,
        "gene_disease_dyad": DYAD,
        "ancestry": ANCESTRY,
        "clinvar_panel_bucket_counts": panel["clinvar_bucket"].value_counts(dropna=False).to_dict(),
        "az_overlap_bucket_counts": membership["clinvar_bucket"].value_counts(dropna=False).to_dict(),
        "az_overlap_class_by_bucket": (
            pd.crosstab(membership["az_variant_class"], membership["clinvar_bucket"])
            .astype(int)
            .to_dict()
        ),
        "locked_dyad_variant_rows": len(locked_variant_rows),
        "locked_dyad_unique_variants": int(locked_variant_rows["variant_name"].nunique()),
        "strict_fixed_dyad_scoreable_rows": int(scored["comparison_scoreable"].sum()),
        "available_phenotype_scoreable_rows": int(available_scored["comparison_scoreable"].sum()),
        "available_phenotype_tier_flips": int(available_scored["tier_flip"].sum()),
        "available_phenotype_tier_flips_by_clinvar_bucket": (
            available_scored.groupby("clinvar_bucket", dropna=False)["tier_flip"].sum().astype(int).to_dict()
        ),
        "issues": [
            {
                "issue": "AZ BRCA1 variant-level source is sparse at locked HBOC phenotypes",
                "evidence": (
                    f"{len(locked_variant_rows)} locked-phenotype rows across "
                    f"{locked_variant_rows['variant_name'].nunique()} variants"
                ),
                "handling": (
                    "Keep strict fixed-dyad output as primary, and add available-phenotype "
                    "sensitivity to show tier behavior without pretending those rows are "
                    "locked HBOC dyad rows."
                ),
            },
            {
                "issue": "No ClinVar P/LP labels overlap the AZ BRCA1 variant set by exact canonical-SPDI allele join",
                "evidence": (
                    f"ClinVar API panel P/LP rows={int((panel['clinvar_bucket'] == 'P/LP').sum())}; "
                    f"AZ overlap P/LP variants={int((membership['clinvar_bucket'] == 'P/LP').sum())}"
                ),
                "handling": (
                    "Use class-pooled AZ target OR for ptv/raredmg in the BRCA1 pilot; "
                    "retain B/LB, VUS, conflicting, and no-entry variants in scoring."
                ),
            },
        ],
    }
    write_json(audit_dir / "brca1_logic_audit.json", logic_audit)

    manifest = {
        "schema_id": "stage8_brca1_clinvar_api_pilot_v1",
        "created_utc": datetime.now(UTC).isoformat(),
        "gene": GENE,
        "gene_disease_dyad": DYAD,
        "ancestry": ANCESTRY,
        "clinvar_api": {
            "mode": "NCBI E-utilities esearch plus batched esummary",
            "docs": [
                "https://www.ncbi.nlm.nih.gov/clinvar/docs/programmatic_access/",
                "https://www.ncbi.nlm.nih.gov/clinvar/docs/maintenance_use/",
            ],
            "cache_json": str(cache_path.relative_to(REPO_ROOT) if cache_path.is_relative_to(REPO_ROOT) else cache_path),
            "cache_sha256": sha256_file(cache_path),
            "fetched_this_run": fetched,
            "fetched_utc": cache.get("fetched_utc", ""),
            "id_count": cache.get("id_count", 0),
            "batch_size": cache.get("batch_size", args.clinvar_batch_size),
        },
        "source_inputs": {
            "variant_level": {
                "path": str(variant_level_path.relative_to(REPO_ROOT)),
                "sha256": sha256_file(variant_level_path),
            },
            "row_universe": {
                "path": str(row_universe_path.relative_to(REPO_ROOT)),
                "sha256": sha256_file(row_universe_path),
            },
            "phenotype_lock": {
                "path": str(phenotype_lock_path.relative_to(REPO_ROOT)),
                "sha256": sha256_file(phenotype_lock_path),
            },
        },
        "outputs": {
            "clinvar_panel_rows": len(panel),
            "az_unique_variants": int(membership["variant_name"].nunique()),
            "scored_rows": len(scored),
            "scoreable_rows": int(scored["comparison_scoreable"].sum()),
            "available_phenotype_scored_rows": len(available_scored),
            "available_phenotype_scoreable_rows": int(available_scored["comparison_scoreable"].sum()),
            "available_phenotype_tier_flips": int(available_scored["tier_flip"].sum()),
            "clinvar_bucket_counts": membership["clinvar_bucket"].value_counts(dropna=False).to_dict(),
            "clinvar_match_basis_counts": membership["clinvar_match_basis"].value_counts(dropna=False).to_dict(),
            "az_variant_class_counts": membership["az_variant_class"].value_counts(dropna=False).to_dict(),
        },
        "target_or_policy": {
            "primary": "ClinVar_PLP_variant_row_sum_AZ_approx when populated; otherwise class_pooled_AZ",
            "sensitivity": "target OR multipliers 0.5, 1.0, 2.0 for every retained variant",
            "null_control": "synonymous variants retained with x_g=1.0",
            "caveat": (
                "ClinVar P/LP pooled OR is computed from summed AZ variant-level carrier counts; "
                "this is an approximation because individual-level carrier-union data are unavailable."
            ),
        },
    }
    write_json(audit_dir / "brca1_api_pilot_manifest.json", manifest)


if __name__ == "__main__":
    main()
