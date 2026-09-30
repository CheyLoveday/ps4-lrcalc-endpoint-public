#!/usr/bin/env python3
from __future__ import annotations

import argparse
import glob
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd

from scripts.clinical_analysis.common import (
    coerce_numeric,
    mechanism_from_consequence,
    mechanism_from_mask,
    mask_from_consequence,
    normalize_mask,
    repo_relative,
    resolve_azphewas_snapshot,
    sha256_file,
    stable_record_hash,
    validate_required_columns,
    write_csv,
    write_json,
)


STAGE_NAME = "azphewas_snapshot_normalization"
NORMALIZER_VERSION = "azphewas_snapshot_normalizer_v2"
REQUIRED_OUTPUT_COLUMNS = [
    "snapshot_row_id",
    "endpoint_family",
    "snapshot_id",
    "dataset_id",
    "traits_type",
    "official_acmg_sf_v32_gene",
    "gene",
    "phenotype_id",
    "phenotype_name",
    "category_id",
    "category_name",
    "category_short_name",
    "ancestry",
    "az_mask",
    "mechanism_class",
    "variant_id",
    "variant_name",
    "consequence_type",
    "a",
    "b",
    "c",
    "d",
    "N1",
    "N2",
    "OR_hat",
    "CI_lo",
    "CI_hi",
    "p",
    "carrier_count_total",
    "source_file",
    "source_row",
    "source_generation",
    "fresh_fetch_or_inherited",
    "raw_response_sha256",
    "downstream_analysis_label",
]
REQUIRED_SNAPSHOT_PROVENANCE_COLUMNS = [
    "snapshot_id",
    "source_file",
    "source_generation",
    "fresh_fetch_or_inherited",
    "raw_response_sha256",
    "official_acmg_sf_v32_gene",
    "downstream_analysis_label",
]
REQUIRED_PROVENANCE_COLUMNS = [
    "provenance_source",
    "provenance_snapshot_id",
    "provenance_dataset_id",
    "provenance_endpoint_family",
    "provenance_traits_type",
    "provenance_source_file",
    "provenance_source_sha256",
    "provenance_source_row",
    "provenance_normalizer_version",
]
INHERITED_VALUES = {"inherited", "allowed_inherited", "inherited_snapshot", "inherited_source"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Normalize flattened AZ PheWAS exports for deterministic downstream analysis."
    )
    parser.add_argument("--gene-level-csv", action="append", default=[])
    parser.add_argument("--gene-level-glob", action="append", default=[])
    parser.add_argument("--variant-level-csv", action="append", default=[])
    parser.add_argument("--variant-level-glob", action="append", default=[])
    parser.add_argument("--snapshot-id", default="clinical_analysis_v1_analysis_subset_probe")
    parser.add_argument("--traits-type", default="binary")
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--manifest-out", required=True)
    parser.add_argument("--source-reconciliation-out", required=True)
    parser.add_argument("--schema-reconciliation-out", required=True)
    parser.add_argument("--plan-csv", default="")
    parser.add_argument("--gene-level-manifest", action="append", default=[])
    parser.add_argument("--variant-level-manifest", action="append", default=[])
    parser.add_argument("--coverage-table", default="")
    parser.add_argument("--failure-table", default="")
    return parser.parse_args()


def expand_paths(explicit: list[str], patterns: list[str]) -> list[Path]:
    paths = [Path(path) for path in explicit]
    for pattern in patterns:
        paths.extend(Path(path) for path in sorted(glob.glob(pattern)))
    unique_paths: list[Path] = []
    seen: set[str] = set()
    for path in paths:
        key = str(path)
        if key in seen:
            continue
        if not path.exists():
            raise SystemExit(f"source CSV not found: {path}")
        seen.add(key)
        unique_paths.append(path)
    return unique_paths


def read_source_csv(path: Path, *, endpoint_family: str) -> pd.DataFrame:
    frame = pd.read_csv(path, low_memory=False).fillna("")
    frame["source_file"] = repo_relative(path)
    frame["source_sha256"] = sha256_file(path)
    frame["source_row"] = range(1, len(frame) + 1)
    if "endpoint_family" not in frame.columns or frame["endpoint_family"].eq("").all():
        frame["endpoint_family"] = endpoint_family
    return frame


def first_present(frame: pd.DataFrame, names: list[str], default: Any = "") -> pd.Series:
    for name in names:
        if name in frame.columns:
            return frame[name]
    return pd.Series([default] * len(frame), index=frame.index)


def first_nonempty(frame: pd.DataFrame, names: list[str], default: Any = "") -> pd.Series:
    result = pd.Series([default] * len(frame), index=frame.index).astype(str)
    for name in reversed(names):
        if name not in frame.columns:
            continue
        candidate = frame[name].astype(str)
        result = candidate.where(candidate.str.strip().ne(""), result)
    return result


def _int_series(value: Any, *, column: str) -> pd.Series:
    series = coerce_numeric(pd.Series(value), column)
    return series.round().astype("Int64")


def _float_series(value: Any, *, column: str) -> pd.Series:
    return coerce_numeric(pd.Series(value), column).astype(float)


def _float_series_nullable(value: Any) -> pd.Series:
    return pd.to_numeric(pd.Series(value), errors="coerce").astype(float)


def _sum_int_columns(frame: pd.DataFrame, columns: list[str], *, column: str) -> pd.Series:
    total = pd.Series([0] * len(frame), index=frame.index, dtype="Int64")
    for source_column in columns:
        total = total + _int_series(frame[source_column], column=column).fillna(0)
    return total.astype("Int64")


def _normalized_mask_series(series: pd.Series) -> pd.Series:
    return series.map(normalize_mask)


def normalize_gene_level(frame: pd.DataFrame, *, snapshot_id: str, dataset_id: str, traits_type: str) -> pd.DataFrame:
    required = ["phenotype_id", "phenotype_name", "ancestry", "odds_ratio"]
    for required_column in required:
        if required_column not in frame.columns:
            raise SystemExit(
                f"gene-level source missing required column: {required_column}"
            )
    frame = frame.copy()
    out = pd.DataFrame(index=frame.index)
    out["endpoint_family"] = first_present(frame, ["endpoint_family"]).where(
        first_present(frame, ["endpoint_family"]).ne(""), "glr"
    )
    out["snapshot_id"] = first_present(frame, ["snapshot_id"], default=snapshot_id).astype(str)
    out["dataset_id"] = first_present(frame, ["dataset_id"], default=dataset_id).astype(str)
    out["traits_type"] = first_present(frame, ["traits_type"], default=traits_type).astype(str)
    out["official_acmg_sf_v32_gene"] = first_present(frame, ["official_acmg_sf_v32_gene", "gene"]).str.upper()
    out["gene"] = out["official_acmg_sf_v32_gene"]
    out["phenotype_id"] = first_present(frame, ["phenotype_id"]).astype(str)
    out["phenotype_name"] = first_present(frame, ["phenotype_name"]).astype(str)
    out["category_id"] = first_present(frame, ["category_id"], default="").astype(str)
    out["category_name"] = first_present(frame, ["category_name"], default="").astype(str)
    out["category_short_name"] = first_present(frame, ["category_short_name"], default="").astype(str)
    out["ancestry"] = first_present(frame, ["ancestry"]).astype(str)
    out["az_mask"] = _normalized_mask_series(first_present(frame, ["az_mask", "collapsing_model"]).astype(str)).fillna("other")
    out["mechanism_class"] = out["az_mask"].map(mechanism_from_mask).fillna("other")
    out["variant_id"] = ""
    out["variant_name"] = ""
    out["consequence_type"] = ""
    out["a"] = _int_series(first_present(frame, ["n_cases_with_qv", "a", "case_carriers", "qv_cases"]), column="a")
    out["b"] = _int_series(first_present(frame, ["n_controls_with_qv", "b", "control_carriers", "qv_controls"]), column="b")
    out["N1"] = _int_series(first_present(frame, ["cases", "N1"]), column="N1")
    out["N2"] = _int_series(first_present(frame, ["controls", "N2"]), column="N2")
    out["c"] = (
        _int_series(frame["case_noncarriers"], column="c")
        if "case_noncarriers" in frame.columns
        else (out["N1"] - out["a"]).astype("Int64")
    )
    out["d"] = (
        _int_series(frame["control_noncarriers"], column="d")
        if "control_noncarriers" in frame.columns
        else (out["N2"] - out["b"]).astype("Int64")
    )
    out["OR_hat"] = _float_series_nullable(first_present(frame, ["odds_ratio"]))
    out["CI_lo"] = _float_series_nullable(first_present(frame, ["odds_ratio_lci", "odds_ratio_ci_lo", "CI_lo"], default=1.0))
    out["CI_hi"] = _float_series_nullable(first_present(frame, ["odds_ratio_uci", "odds_ratio_ci_hi", "CI_hi"], default=1.0))
    out["p"] = _float_series_nullable(first_present(frame, ["p_value", "pvalue", "p"]))
    out["carrier_count_total"] = (
        _int_series(frame["carrier_count_total"], column="carrier_count_total")
        if "carrier_count_total" in frame.columns
        else (out["a"] + out["b"]).astype("Int64")
    )
    out["source_file"] = first_present(frame, ["source_file"], default="").astype(str)
    out["source_row"] = _int_series(first_present(frame, ["source_row"], default=0), column="source_row")
    out["source_generation"] = first_present(frame, ["source_generation"], default="fresh_fetch").astype(str)
    out["fresh_fetch_or_inherited"] = first_present(
        frame, ["fresh_fetch_or_inherited"], default="fresh_fetch"
    ).astype(str)
    out["raw_response_sha256"] = first_nonempty(frame, ["raw_response_sha256", "source_sha256"], default="")
    out["downstream_analysis_label"] = first_present(
        frame, ["downstream_analysis_label"], default="locked_10_gene_analysis_subset"
    ).astype(str)
    return out


def normalize_variant_level(
    frame: pd.DataFrame, *, snapshot_id: str, dataset_id: str, traits_type: str
) -> pd.DataFrame:
    required = ["phenotype_id", "phenotype_name", "ancestry", "consequence_type"]
    for required_column in required:
        if required_column not in frame.columns:
            raise SystemExit(
                f"variant-level source missing required column: {required_column}"
            )
    frame = frame.copy()
    out = pd.DataFrame(index=frame.index)
    out["endpoint_family"] = first_present(frame, ["endpoint_family"]).where(
        first_present(frame, ["endpoint_family"]).ne(""), "vlr"
    )
    out["snapshot_id"] = first_present(frame, ["snapshot_id"], default=snapshot_id).astype(str)
    out["dataset_id"] = first_present(frame, ["dataset_id"], default=dataset_id).astype(str)
    out["traits_type"] = first_present(frame, ["traits_type"], default=traits_type).astype(str)
    out["official_acmg_sf_v32_gene"] = first_present(
        frame, ["official_acmg_sf_v32_gene", "gene", "gene_query", "triage_gene"]
    ).str.upper()
    out["gene"] = out["official_acmg_sf_v32_gene"]
    out["phenotype_id"] = first_present(frame, ["phenotype_id"]).astype(str)
    out["phenotype_name"] = first_present(frame, ["phenotype_name"]).astype(str)
    out["category_id"] = first_present(frame, ["category_id"], default="").astype(str)
    out["category_name"] = first_present(frame, ["category_name"], default="").astype(str)
    out["category_short_name"] = first_present(frame, ["category_short_name"], default="").astype(str)
    out["ancestry"] = first_present(frame, ["ancestry"]).astype(str)
    out["consequence_type"] = first_present(frame, ["consequence_type"]).astype(str)
    out["az_mask"] = first_present(
        frame, ["az_mask", "variant_mask"]
    ).where(first_present(frame, ["az_mask", "variant_mask"]).ne(""), out["consequence_type"].map(mask_from_consequence))
    out["az_mask"] = _normalized_mask_series(out["az_mask"]).fillna("other")
    out["mechanism_class"] = out["consequence_type"].map(mechanism_from_consequence).fillna("other")
    out["variant_id"] = first_present(frame, ["variant_id"], default="").astype(str)
    out["variant_name"] = first_present(frame, ["variant_name"], default="").astype(str)
    if {"case_carriers", "a"}.intersection(frame.columns):
        out["a"] = _int_series(first_present(frame, ["case_carriers", "a"]), column="a")
    elif {"no_ab_cases", "no_bb_cases"}.issubset(frame.columns):
        out["a"] = _sum_int_columns(frame, ["no_ab_cases", "no_bb_cases"], column="a")
    else:
        out["a"] = _int_series(first_present(frame, ["case_carriers", "a"]), column="a")

    if {"control_carriers", "b"}.intersection(frame.columns):
        out["b"] = _int_series(first_present(frame, ["control_carriers", "b"]), column="b")
    elif {"no_ab_controls", "no_bb_controls"}.issubset(frame.columns):
        out["b"] = _sum_int_columns(frame, ["no_ab_controls", "no_bb_controls"], column="b")
    else:
        out["b"] = _int_series(first_present(frame, ["control_carriers", "b"]), column="b")
    out["N1"] = _int_series(first_present(frame, ["no_cases", "N1"]), column="N1")
    out["N2"] = _int_series(first_present(frame, ["no_controls", "N2"]), column="N2")
    out["c"] = (
        _int_series(frame["case_noncarriers"], column="c")
        if "case_noncarriers" in frame.columns
        else (out["N1"] - out["a"]).astype("Int64")
    )
    out["d"] = (
        _int_series(frame["control_noncarriers"], column="d")
        if "control_noncarriers" in frame.columns
        else (out["N2"] - out["b"]).astype("Int64")
    )
    out["OR_hat"] = _float_series_nullable(first_present(frame, ["odds_ratio", "or_hat"]))
    out["CI_lo"] = _float_series_nullable(first_present(frame, ["odds_ratio_lci", "ci_lo", "CI_lo"], default=1.0))
    out["CI_hi"] = _float_series_nullable(first_present(frame, ["odds_ratio_uci", "ci_hi", "CI_hi"], default=1.0))
    out["p"] = _float_series_nullable(first_present(frame, ["pvalue", "p", "p_value"], default=1.0))
    out["carrier_count_total"] = (
        _int_series(first_present(frame, ["carrier_count_total", "n_carriers"]), column="carrier_count_total")
        if {"carrier_count_total", "n_carriers"}.intersection(frame.columns)
        else (out["a"] + out["b"]).astype("Int64")
    )
    out["source_file"] = first_present(frame, ["source_file"], default="").astype(str)
    out["source_row"] = _int_series(first_present(frame, ["source_row"], default=0), column="source_row")
    out["source_generation"] = first_present(frame, ["source_generation"], default="fresh_fetch").astype(str)
    out["fresh_fetch_or_inherited"] = first_present(
        frame, ["fresh_fetch_or_inherited"], default="fresh_fetch"
    ).astype(str)
    out["raw_response_sha256"] = first_nonempty(frame, ["raw_response_sha256", "source_sha256"], default="")
    out["downstream_analysis_label"] = first_present(
        frame, ["downstream_analysis_label"], default="locked_10_gene_analysis_subset"
    ).astype(str)
    return out


def _build_snapshot_id(frame: pd.DataFrame) -> pd.Series:
    frame["snapshot_row_id"] = [
        "azsnap_" + stable_record_hash(
            [
                row.endpoint_family,
                row.snapshot_id,
                row.official_acmg_sf_v32_gene,
                row.phenotype_id,
                row.ancestry,
                row.az_mask,
                row.variant_id,
                str(row.source_file),
                str(row.source_row),
            ]
        )[:24]
        for row in frame.itertuples(index=False)
    ]
    return frame["snapshot_row_id"]


def _add_backward_compatibility_aliases(frame: pd.DataFrame) -> pd.DataFrame:
    if "provenance_source" not in frame.columns:
        frame["provenance_source"] = "azphewas_api"
    if "provenance_snapshot_id" not in frame.columns:
        frame["provenance_snapshot_id"] = frame["snapshot_id"]
    if "provenance_dataset_id" not in frame.columns:
        frame["provenance_dataset_id"] = frame["dataset_id"]
    if "provenance_endpoint_family" not in frame.columns:
        frame["provenance_endpoint_family"] = frame["endpoint_family"]
    if "provenance_traits_type" not in frame.columns:
        frame["provenance_traits_type"] = frame["traits_type"]
    if "provenance_source_file" not in frame.columns:
        frame["provenance_source_file"] = frame["source_file"]
    if "provenance_source_sha256" not in frame.columns:
        frame["provenance_source_sha256"] = frame["raw_response_sha256"]
    if "provenance_source_row" not in frame.columns:
        frame["provenance_source_row"] = frame["source_row"]
    if "provenance_normalizer_version" not in frame.columns:
        frame["provenance_normalizer_version"] = NORMALIZER_VERSION
    if "source_generation" not in frame.columns:
        frame["source_generation"] = "fresh_fetch"
    if "fresh_fetch_or_inherited" not in frame.columns:
        frame["fresh_fetch_or_inherited"] = "fresh_fetch"
    return frame


def finalize(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        raise SystemExit("no rows to normalize")
    required_numeric = ["a", "b", "c", "d", "N1", "N2", "OR_hat", "CI_lo", "CI_hi", "p", "carrier_count_total"]
    frame = frame.dropna(subset=required_numeric).copy()
    if frame.empty:
        raise SystemExit("no rows remain after filtering rows without required numeric statistics")
    counts = (frame["a"] + frame["b"]).astype("Int64")
    count_columns = ["a", "b", "c", "d", "N1", "N2", "carrier_count_total"]
    negative_counts = frame[count_columns].lt(0).any(axis=1)
    if negative_counts.any():
        raise SystemExit(f"{int(negative_counts.sum())} rows have negative count values")
    mismatch = frame[(frame["a"] + frame["c"] != frame["N1"]) | (frame["b"] + frame["d"] != frame["N2"])]
    if not mismatch.empty:
        raise SystemExit(f"{len(mismatch)} rows violate count identities a+c==N1 and b+d==N2")
    if not (frame["carrier_count_total"].eq(counts)).all():
        raise SystemExit(
            f"{int((frame['carrier_count_total'] != counts).sum())} rows violate a+b==carrier_count_total"
        )
    frame["snapshot_row_id"] = _build_snapshot_id(frame)
    frame = _add_backward_compatibility_aliases(frame)
    _enforce_required_provenance(frame)
    frame = frame.sort_values(
        ["endpoint_family", "official_acmg_sf_v32_gene", "phenotype_id", "source_file", "source_row"],
        ignore_index=True,
    )
    return frame


def _enforce_required_provenance(frame: pd.DataFrame) -> None:
    required = [*REQUIRED_SNAPSHOT_PROVENANCE_COLUMNS, *REQUIRED_PROVENANCE_COLUMNS]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise SystemExit(f"normalized snapshot missing required provenance columns: {', '.join(missing)}")
    empty_columns = [
        column
        for column in required
        if frame[column].astype(str).str.strip().eq("").any()
    ]
    if empty_columns:
        raise SystemExit(f"normalized snapshot has empty required provenance columns: {', '.join(empty_columns)}")


def source_reconciliation(frame: pd.DataFrame, source_frames: list[pd.DataFrame]) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(
            columns=[
                "source_file",
                "source_sha256",
                "source_rows",
                "normalized_rows",
                "dropped_rows",
                "status",
            ]
        )
    expected_counts: dict[str, int] = {}
    source_sha: dict[str, str] = {}
    for source in source_frames:
        if source.empty:
            continue
        source_file = str(source["source_file"].iloc[0])
        expected_counts[source_file] = expected_counts.get(source_file, 0) + int(len(source))
        source_sha[source_file] = str(source["source_sha256"].iloc[0])
    source_counts = frame.groupby("source_file").size().to_dict()
    source_payload: list[dict[str, Any]] = []
    for source_file in sorted(set(expected_counts) | set(source_counts)):
        normalized_count = int(source_counts.get(source_file, 0))
        raw_rows = int(expected_counts.get(source_file, 0))
        mismatch = raw_rows - normalized_count
        status = "pass" if mismatch >= 0 else "normalized_rows_exceed_source_rows"
        source_payload.append(
            {
                "source_file": source_file,
                "source_sha256": source_sha.get(source_file, ""),
                "source_rows": int(raw_rows),
                "normalized_rows": int(normalized_count),
                "dropped_rows": int(mismatch),
                "dropped_rows_policy": "unscorable_rows_without_required_numeric_statistics",
                "status": status,
            }
        )
    return pd.DataFrame(source_payload)


def schema_reconciliation(frame: pd.DataFrame) -> pd.DataFrame:
    checks = []
    missing = [
        column
        for column in [*REQUIRED_OUTPUT_COLUMNS, *REQUIRED_SNAPSHOT_PROVENANCE_COLUMNS, *REQUIRED_PROVENANCE_COLUMNS]
        if column not in frame.columns
    ]
    checks.append({"check": "required_columns", "status": "pass" if not missing else "fail", "detail": ", ".join(missing)})
    checks.append(
        {
            "check": "snapshot_row_id_unique",
            "status": "pass" if frame["snapshot_row_id"].is_unique else "fail",
            "detail": "",
        }
    )
    checks.append(
        {
            "check": "endpoint_family_values",
            "status": "pass" if set(frame["endpoint_family"]).issubset({"glr", "vlr"}) else "fail",
            "detail": "",
        }
    )
    checks.append(
        {
            "check": "provenance_source_required",
            "status": "pass"
            if all(
                frame[column].astype(str).str.strip().ne("").all()
                for column in [*REQUIRED_SNAPSHOT_PROVENANCE_COLUMNS, *REQUIRED_PROVENANCE_COLUMNS]
            )
            else "fail",
            "detail": "",
        }
    )
    checks.append(
        {
            "check": "provenance_sha256_64",
            "status": "pass" if frame["provenance_source_sha256"].astype(str).str.len().eq(64).all() else "fail",
            "detail": "",
        }
    )
    return pd.DataFrame(checks)


def _parse_manifests(paths: list[str | Path]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for manifest_path in paths:
        if not str(manifest_path):
            continue
        path = Path(manifest_path)
        if not path.exists():
            raise SystemExit(f"manifest missing: {path}")
        if path.suffix == ".csv":
            records.extend(pd.read_csv(path, dtype=str).fillna("").to_dict(orient="records"))
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        manifest_requests = payload.get("requests", [])
        if isinstance(manifest_requests, list):
            for request in manifest_requests:
                if isinstance(request, dict):
                    records.append(request)
        # legacy manifests store request rows in other shapes
        elif isinstance(payload, list):
            for request in payload:
                if isinstance(request, dict):
                    records.append(request)
    return records


def _build_coverage_frame(
    plan_rows: pd.DataFrame, manifest_requests: list[dict[str, Any]], normalized: pd.DataFrame
) -> pd.DataFrame:
    planned: dict[tuple[str, str], bool] = {}
    for _, row in plan_rows.iterrows():
        pair = (
            str(row["official_acmg_sf_v32_gene"]).strip().upper(),
            str(row.get("endpoint_family", "")).strip().lower(),
        )
        planned[pair] = planned.get(pair, False) or _is_inherited_allowed(row)
    status_by_pair: dict[tuple[str, str], list[str]] = defaultdict(list)
    inherited_by_pair: dict[tuple[str, str], bool] = defaultdict(bool)
    rows_by_pair = (
        normalized.groupby(["official_acmg_sf_v32_gene", "endpoint_family"]).size().to_dict()
        if not normalized.empty
        else {}
    )
    for request in manifest_requests:
        gene = str(request.get("official_acmg_sf_v32_gene", request.get("gene", ""))).strip().upper()
        family = str(request.get("endpoint_family", "")).strip().lower()
        status = str(request.get("status", request.get("request_status", ""))).strip().lower()
        if gene and family:
            status_by_pair[(gene, family)].append(status)
            inherited_by_pair[(gene, family)] = inherited_by_pair[(gene, family)] or _is_inherited_allowed(request)
    rows = []
    for gene, family in sorted(planned):
        statuses = status_by_pair.get((gene, family), [])
        normalized_rows = int(rows_by_pair.get((gene, family), 0))
        inherited_allowed = bool(planned[(gene, family)] or inherited_by_pair[(gene, family)])
        if normalized_rows > 0:
            status = "success"
        elif inherited_allowed:
            status = "inherited_allowed_missing"
        elif not statuses:
            status = "missing_request_record"
        elif "failure" in statuses:
            status = "failure"
        elif "source-no-data" in statuses:
            status = "source-no-data"
        elif all(status == "success" for status in statuses) and normalized_rows > 0:
            status = "success"
        elif all(status == "success" for status in statuses):
            status = "success_no_normalized_rows"
        else:
            status = sorted(set(statuses))[0]
        rows.append(
            {
                "official_acmg_sf_v32_gene": gene,
                "endpoint_family": family,
                "status": status,
                "status_values": sorted(set(statuses)) if statuses else [],
                "status_count": int(len(statuses)),
                "normalized_rows": normalized_rows,
                "inherited_allowed": inherited_allowed,
            }
        )
    return pd.DataFrame(rows)


def _is_inherited_allowed(row: Any) -> bool:
    getter = row.get if hasattr(row, "get") else lambda key, default="": getattr(row, key, default)
    values = [
        str(getter("fresh_fetch_or_inherited", "")).strip().lower(),
        str(getter("source_generation", "")).strip().lower(),
    ]
    return any(value in INHERITED_VALUES for value in values)


def _build_failure_table(coverage: pd.DataFrame) -> pd.DataFrame:
    if coverage.empty:
        return pd.DataFrame(
            columns=[
                "official_acmg_sf_v32_gene",
                "endpoint_family",
                "status",
                "status_values",
                "status_count",
                "normalized_rows",
                "inherited_allowed",
            ]
        )
    failures = coverage[~coverage["status"].isin(["success", "inherited_allowed_missing"])].copy()
    if failures.empty:
        return pd.DataFrame(
            columns=[
                "official_acmg_sf_v32_gene",
                "endpoint_family",
                "status",
                "status_values",
                "status_count",
                "normalized_rows",
                "inherited_allowed",
            ]
        )
    failures["status_values"] = failures["status_values"].astype(str)
    return failures.reset_index(drop=True)


def _require_plan_columns(plan: pd.DataFrame) -> pd.DataFrame:
    required = {"official_acmg_sf_v32_gene", "endpoint_family"}
    if not required.issubset(plan.columns):
        raise SystemExit(f"plan CSV missing required columns: {', '.join(sorted(required - set(plan.columns)))}")
    plan["official_acmg_sf_v32_gene"] = plan["official_acmg_sf_v32_gene"].astype(str).str.strip().str.upper()
    plan["endpoint_family"] = plan["endpoint_family"].astype(str).str.strip().str.lower()
    if "fresh_fetch_or_inherited" not in plan.columns:
        plan["fresh_fetch_or_inherited"] = "fresh_fetch"
    if "source_generation" not in plan.columns:
        plan["source_generation"] = "fresh_fetch"
    return plan


def build_manifest_payload(
    *,
    out_csv: Path,
    snapshot_id: str,
    dataset_id: str,
    traits_type: str,
    normalized: pd.DataFrame,
    source_recon: pd.DataFrame,
    schema_recon: pd.DataFrame,
    manifest_requests: list[dict[str, Any]],
    coverage: pd.DataFrame | None,
    plan_rows: pd.DataFrame | None,
    failure_rows: pd.DataFrame | None,
) -> dict[str, Any]:
    output = {
        "stage": STAGE_NAME,
        "normalizer_version": NORMALIZER_VERSION,
        "snapshot_id": snapshot_id,
        "dataset_id": dataset_id,
        "traits_type": traits_type,
        "row_count": int(len(normalized)),
        "output": {
            "snapshot_csv": str(out_csv),
            "source_reconciliation_csv": "source_reconciliation.csv",
            "schema_reconciliation_csv": "schema_reconciliation.csv",
        },
        "endpoint_family_counts": normalized["endpoint_family"].value_counts().sort_index().to_dict(),
        "schema_checks": schema_recon.to_dict(orient="records"),
        "source_checks": source_recon.to_dict(orient="records"),
        "manifest_request_count": int(len(manifest_requests)),
        "source_manifests": {
            "request_count": int(len(manifest_requests)),
            "statuses": sorted({str(row.get("status", row.get("request_status", ""))) for row in manifest_requests}),
        },
        "coverage": {},
        "checks": {
            "source_reconciliation_ok": bool(source_recon["status"].eq("pass").all()) if not source_recon.empty else False,
            "schema_ok": bool((schema_recon["status"] == "pass").all()) if not schema_recon.empty else False,
            "coverage_ok": True,
        },
    }
    if coverage is not None:
        failure_count = int(len(failure_rows)) if failure_rows is not None else 0
        output["coverage"] = {
            "rows": int(len(coverage)),
            "failures": failure_count,
            "failure_rows": failure_count,
            "inherited_allowed_missing": int(coverage["status"].eq("inherited_allowed_missing").sum()),
        }
        output["checks"]["coverage_ok"] = failure_count == 0
        output["coverage_rows"] = coverage.to_dict(orient="records")
    if plan_rows is not None and not plan_rows.empty:
        output["plan_rows"] = int(len(plan_rows))
    return output


def main() -> None:
    args = parse_args()
    gene_paths = expand_paths(args.gene_level_csv, args.gene_level_glob)
    variant_paths = expand_paths(args.variant_level_csv, args.variant_level_glob)

    if not gene_paths and not variant_paths:
        raise SystemExit("at least one gene-level or variant-level source CSV is required")

    snapshot_id = str(args.snapshot_id)
    traits_type = str(args.traits_type).strip().lower() or "binary"
    dataset_id = resolve_azphewas_snapshot(snapshot_id)

    frames: list[pd.DataFrame] = []
    source_frames: list[pd.DataFrame] = []
    if gene_paths:
        gene_frames = [read_source_csv(path, endpoint_family="glr") for path in gene_paths]
        source_frames.extend(gene_frames)
        frames.append(normalize_gene_level(pd.concat(gene_frames, ignore_index=True), snapshot_id=snapshot_id, dataset_id=dataset_id, traits_type=traits_type))
    if variant_paths:
        variant_frames = [read_source_csv(path, endpoint_family="vlr") for path in variant_paths]
        source_frames.extend(variant_frames)
        frames.append(
            normalize_variant_level(
                pd.concat(variant_frames, ignore_index=True),
                snapshot_id=snapshot_id,
                dataset_id=dataset_id,
                traits_type=traits_type,
            )
        )

    normalized = finalize(pd.concat(frames, ignore_index=True))
    source_recon = source_reconciliation(normalized, source_frames)
    schema_recon = schema_reconciliation(normalized)

    # Coverage checks against explicit plan and fetch manifests.
    coverage: pd.DataFrame | None = None
    failure_rows: pd.DataFrame | None = None
    plan_rows: pd.DataFrame | None = None
    manifest_requests: list[dict[str, Any]] = []
    manifest_requests.extend(_parse_manifests(args.gene_level_manifest))
    manifest_requests.extend(_parse_manifests(args.variant_level_manifest))
    if args.plan_csv:
        plan = _require_plan_columns(pd.read_csv(args.plan_csv, dtype=str).fillna(""))
        plan_rows = plan
        if "endpoint_family" in plan.columns:
            if "official_acmg_sf_v32_gene" not in plan.columns:
                raise SystemExit("fetch plan is missing official_acmg_sf_v32_gene column")
        if manifest_requests:
            coverage = _build_coverage_frame(plan, manifest_requests, normalized)
            failure_rows = _build_failure_table(coverage)
        else:
            # explicit no-manifest failure mode if plan is present but fetch logs missing
            coverage = pd.DataFrame(
                {
                    "official_acmg_sf_v32_gene": plan["official_acmg_sf_v32_gene"],
                    "endpoint_family": plan["endpoint_family"],
                    "status": ["missing_request_record"] * len(plan),
                    "status_values": ["missing_request_record"] * len(plan),
                    "status_count": [0] * len(plan),
                    "normalized_rows": [0] * len(plan),
                }
            )
            failure_rows = coverage.copy()

    out_csv = Path(args.out_csv)
    source_recon_out = Path(args.source_reconciliation_out)
    schema_recon_out = Path(args.schema_reconciliation_out)

    for path in (out_csv, source_recon_out, schema_recon_out):
        path.parent.mkdir(parents=True, exist_ok=True)

    write_csv(out_csv, normalized, REQUIRED_OUTPUT_COLUMNS + [
        "provenance_source",
        "provenance_snapshot_id",
        "provenance_dataset_id",
        "provenance_endpoint_family",
        "provenance_traits_type",
        "provenance_source_file",
        "provenance_source_sha256",
        "provenance_source_row",
        "provenance_normalizer_version",
    ])
    write_csv(source_recon_out, source_recon)
    write_csv(schema_recon_out, schema_recon)
    failure_out_path: Path | None = None
    if args.failure_table or coverage is not None:
        failure_out = Path(args.failure_table) if args.failure_table else Path(args.manifest_out).with_suffix(".coverage_failures.csv")
        failure_out_path = failure_out
        failure_out.parent.mkdir(parents=True, exist_ok=True)
        if failure_rows is None:
            failure_rows = pd.DataFrame(
                columns=[
                    "official_acmg_sf_v32_gene",
                    "endpoint_family",
                    "status",
                    "status_values",
                    "status_count",
                    "normalized_rows",
                    "inherited_allowed",
                ]
            )
        write_csv(failure_out, failure_rows)
    if args.coverage_table:
        coverage_out = Path(args.coverage_table)
        coverage_out.parent.mkdir(parents=True, exist_ok=True)
        coverage_payload = coverage if coverage is not None else pd.DataFrame(
            columns=[
                "official_acmg_sf_v32_gene",
                "endpoint_family",
                "status",
                "status_values",
                "status_count",
                "normalized_rows",
            ]
        )
        write_csv(coverage_out, coverage_payload)

    manifest = build_manifest_payload(
        out_csv=out_csv,
        snapshot_id=snapshot_id,
        dataset_id=dataset_id,
        traits_type=traits_type,
        normalized=normalized,
        source_recon=source_recon,
        schema_recon=schema_recon,
        manifest_requests=manifest_requests,
        coverage=coverage,
        plan_rows=plan_rows,
        failure_rows=failure_rows,
    )
    if failure_out_path is not None:
        manifest["output"]["failure_table_csv"] = str(failure_out_path)
    if args.coverage_table:
        manifest["output"]["coverage_table_csv"] = str(Path(args.coverage_table))
    write_json(args.manifest_out, manifest)
    hard_failures: list[str] = []
    if not source_recon["status"].eq("pass").all():
        hard_failures.append("source reconciliation failed")
    if not schema_recon["status"].eq("pass").all():
        hard_failures.append("schema reconciliation failed")
    if failure_rows is not None and not failure_rows.empty:
        hard_failures.append(f"coverage failed for {len(failure_rows)} planned gene/family pairs")
    if hard_failures:
        raise SystemExit("; ".join(hard_failures))


if __name__ == "__main__":
    main()
