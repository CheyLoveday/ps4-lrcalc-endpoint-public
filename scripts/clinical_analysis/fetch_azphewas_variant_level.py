#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

import pandas as pd

from scripts.clinical_analysis.common import (
    AZPHEWAS_BASE_URL,
    DEFAULT_AZPHEWAS_TRAITS,
    DEFAULT_CLINICAL_ANALYSIS_SEED,
    LOCKED_ANALYSIS_SUBSET,
    REQUEST_STATUS_FAILURE,
    REQUEST_STATUS_SOURCE_NO_DATA,
    REQUEST_STATUS_SUCCESS,
    azphewas_geneview_url,
    build_azphewas_url,
    fetch_collapsing_models,
    flatten_azphewas_payload,
    load_official_seed_genes,
    normalize_azphewas_family,
    resolve_azphewas_snapshot,
    sha256_bytes,
    stable_record_hash,
    write_json,
)


TARGET_FAMILY = "vlr"
STAGE_NAME = "azphewas_variant_level_fetch"
DEFAULT_SNAPSHOT_ROOT = "artifacts/raw/azphewas/{snapshot_id}/variant_level"
DEFAULT_OUT_CSV = "artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}/variant_level.csv"
DEFAULT_MANIFEST_OUT = DEFAULT_SNAPSHOT_ROOT + "/manifest.json"
DEFAULT_MANIFEST_CSV_OUT = DEFAULT_SNAPSHOT_ROOT + "/manifest.csv"
FETCH_SCOPE = "locked_10_gene_analysis_subset"
DOWNSTREAM_ANALYSIS_LABEL = "locked_10_gene_analysis_subset"
EXPECTED_GENE_COUNT = len(LOCKED_ANALYSIS_SUBSET)
EXPECTED_ENDPOINT_FAMILY_COUNT = 1
AGGREGATE_DROP_COLUMNS = {
    "endpoint_url",
    "request_params",
    "model_ids",
    "model_names",
    "raw_json_path",
}
DEFAULT_LIVE_SLEEP_SECONDS = 30.0
DEFAULT_STOP_ON_HTTP_STATUS = "403,429"
DEFAULT_DOMINANT_VARIANT_MODEL_ID = "7dd3518d-dbbc-437c-b0d6-af0ade7ca368"
DEFAULT_DOMINANT_VARIANT_MODEL_NAME = "dominant"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch AZ PheWAS variant-level payloads for ACMG SF v3.2 genes."
    )
    parser.add_argument("--snapshot-id", default="clinical_analysis_v1_analysis_subset_probe")
    parser.add_argument("--traits-type", default=DEFAULT_AZPHEWAS_TRAITS)
    parser.add_argument("--base-url", default=AZPHEWAS_BASE_URL)
    parser.add_argument("--official-seed-csv", default=str(DEFAULT_CLINICAL_ANALYSIS_SEED))
    parser.add_argument("--plan-csv", default="")
    parser.add_argument("--source-generation", default="fresh_fetch")
    parser.add_argument("--source-label", default="fresh_fetch")
    parser.add_argument(
        "--output-root",
        default=DEFAULT_SNAPSHOT_ROOT,
        help="Root directory for raw JSON and per-request CSV outputs.",
    )
    parser.add_argument("--raw-json-dir", default="", help="Directory for per-request raw JSON payloads.")
    parser.add_argument(
        "--request-csv-dir",
        default="",
        help="Directory for per-request flattened CSV payloads.",
    )
    parser.add_argument(
        "--out-csv",
        default=DEFAULT_OUT_CSV,
        help="Aggregate flattened CSV from successful requests.",
    )
    parser.add_argument("--manifest-out", default=DEFAULT_MANIFEST_OUT, help="Request manifest JSON output.")
    parser.add_argument(
        "--manifest-csv-out",
        default=DEFAULT_MANIFEST_CSV_OUT,
        help="Per-request manifest CSV output.",
    )
    parser.add_argument(
        "--dry-run",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Skip API calls and emit request metadata only.",
    )
    parser.add_argument("--timeout-seconds", type=float, default=90.0)
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument(
        "--min-live-sleep-seconds",
        type=float,
        default=DEFAULT_LIVE_SLEEP_SECONDS,
        help="Minimum delay between live API requests, regardless of --sleep-seconds.",
    )
    parser.add_argument(
        "--stop-on-http-status",
        default=DEFAULT_STOP_ON_HTTP_STATUS,
        help="Comma-separated HTTP status codes that stop the live run after recording the failed request.",
    )
    parser.add_argument(
        "--max-requests",
        type=int,
        default=0,
        help="Optional live-run cap for polite chunked acquisition. 0 means all planned requests.",
    )
    parser.add_argument(
        "--respect-rate-limits",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enforce conservative live pacing and stop-on-block behavior.",
    )
    parser.add_argument(
        "--discover-models",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Discover collapsing model IDs from AZPheWAS instead of using plan payload.",
    )
    parser.add_argument(
        "--variant-model-name-contains",
        default=DEFAULT_DOMINANT_VARIANT_MODEL_NAME,
        help="When discovering variant-level models, keep model names containing this text.",
    )
    parser.add_argument(
        "--variant-model-id",
        default=DEFAULT_DOMINANT_VARIANT_MODEL_ID,
        help=(
            "Explicit variant-level collapsing model ID. Defaults to the dominant model "
            "used by the prior successful AZ PheWAS variant acquisition."
        ),
    )
    return parser.parse_args()


def _required_plan_columns() -> set[str]:
    return {
        "official_acmg_sf_v32_gene",
        "endpoint_family",
        "traits_type",
        "snapshot_id",
        "dataset_id",
        "endpoint_url",
    }


def _resolve_path(value: str, snapshot_id: str) -> str:
    return str(value.format(snapshot_id=snapshot_id))


def _parse_query(url: str) -> dict[str, Any]:
    raw = parse_qs(urlparse(url).query)
    return {key: value[0] if len(value) == 1 else value for key, value in raw.items()}


def _parse_json_array(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    if not isinstance(raw, str):
        return []
    text = raw.strip()
    if not text:
        return []
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return [item.strip() for item in text.split(",") if item.strip()]
    if isinstance(payload, list):
        return [str(item).strip() for item in payload if str(item).strip()]
    return []


def _select_variant_models(
    model_ids: list[str],
    model_names_by_id: dict[str, str],
    needle: str,
) -> tuple[list[str], dict[str, str]]:
    text = str(needle or "").strip().lower()
    if not text:
        return model_ids, model_names_by_id
    selected = [
        model_id
        for model_id in model_ids
        if text in model_names_by_id.get(model_id, model_id).lower()
    ]
    if not selected:
        raise SystemExit(f"no variant-level AZ PheWAS model matched {needle!r}")
    return selected, {model_id: model_names_by_id.get(model_id, model_id) for model_id in selected}


def _normalize_gene_column(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    if "official_acmg_sf_v32_gene" not in out.columns:
        if "gene" in out.columns:
            out["official_acmg_sf_v32_gene"] = out["gene"]
        elif "official_gene" in out.columns:
            out["official_acmg_sf_v32_gene"] = out["official_gene"]
    out["official_acmg_sf_v32_gene"] = out["official_acmg_sf_v32_gene"].astype(str).str.strip().str.upper()
    return out


def _coalesce_request_field(row: pd.Series, names: list[str], default: Any = "") -> Any:
    for name in names:
        value = row.get(name)
        if value not in (None, ""):
            return value
    return default


def _load_plan_or_seed(args: argparse.Namespace) -> pd.DataFrame:
    traits_type = str(args.traits_type).strip().lower() or DEFAULT_AZPHEWAS_TRAITS
    snapshot_id = str(args.snapshot_id)
    dataset_id = resolve_azphewas_snapshot(snapshot_id)

    if not args.plan_csv:
        seed_genes = set(load_official_seed_genes(args.official_seed_csv))
        genes = sorted(seed_genes & LOCKED_ANALYSIS_SUBSET)
        missing_genes = sorted(LOCKED_ANALYSIS_SUBSET - seed_genes)
        if missing_genes:
            raise SystemExit(f"official seed is missing locked analysis genes: {', '.join(missing_genes)}")
        if len(genes) != EXPECTED_GENE_COUNT or len(set(genes)) != EXPECTED_GENE_COUNT:
            raise SystemExit(f"locked analysis subset did not resolve to {EXPECTED_GENE_COUNT} unique genes: {len(genes)}")

        model_ids: list[str] = _parse_json_array(args.variant_model_id)
        model_names_by_id = {
            model_id: str(args.variant_model_name_contains or DEFAULT_DOMINANT_VARIANT_MODEL_NAME)
            for model_id in model_ids
        }
        model_names: list[str] = [model_names_by_id.get(model_id, model_id) for model_id in model_ids]
        if args.discover_models or not args.dry_run:
            if not model_ids:
                model_ids, model_names_map = fetch_collapsing_models(
                    base_url=str(args.base_url),
                    dataset_id=dataset_id,
                    timeout_seconds=float(args.timeout_seconds),
                    kind="variant_level",
                )
                model_ids, model_names_by_id = _select_variant_models(
                    model_ids,
                    model_names_map,
                    args.variant_model_name_contains,
                )
            model_names = [model_names_by_id.get(model_id, model_id) for model_id in model_ids]
            if not model_names and model_ids:
                model_names = model_ids

        rows = []
        for gene in genes:
            request_id = stable_record_hash([snapshot_id, gene, TARGET_FAMILY, traits_type])[:20]
            endpoint_url, query = build_azphewas_url(
                base_url=str(args.base_url),
                family=TARGET_FAMILY,
                dataset_id=dataset_id,
                gene=gene,
                traits_type=traits_type,
                model_ids=model_ids,
            )
            portal_url = azphewas_geneview_url(
                base_url=str(args.base_url),
                family=TARGET_FAMILY,
                dataset_id=dataset_id,
                gene=gene,
                traits_type=traits_type,
            )
            rows.append(
                {
                    "request_id": request_id,
                    "gene": gene,
                    "official_acmg_sf_v32_gene": gene,
                    "snapshot_id": snapshot_id,
                    "dataset_id": dataset_id,
                    "endpoint_family": TARGET_FAMILY,
                    "traits_type": traits_type,
                    "downstream_analysis_label": DOWNSTREAM_ANALYSIS_LABEL,
                    "fetch_scope": FETCH_SCOPE,
                    "source_generation": "fresh_fetch",
                    "fresh_fetch_or_inherited": "fresh_fetch",
                    "endpoint_url": endpoint_url,
                    "portal_url": portal_url,
                    "request_params": json.dumps(_parse_query(endpoint_url), sort_keys=True),
                    "model_ids": json.dumps(model_ids, sort_keys=True),
                    "model_names": json.dumps(model_names, sort_keys=True),
                    "request_status": "planned",
                    "status": "planned",
                    "expected_gene_count": EXPECTED_GENE_COUNT,
                    "expected_endpoint_family_count": EXPECTED_ENDPOINT_FAMILY_COUNT,
                }
            )
        return pd.DataFrame(rows)

    plan_path = Path(args.plan_csv)
    if not plan_path.exists():
        raise SystemExit(f"plan CSV not found: {plan_path}")

    plan = _normalize_gene_column(pd.read_csv(plan_path, dtype=str).fillna(""))
    missing = _required_plan_columns().difference(plan.columns)
    if missing:
        raise SystemExit(f"plan CSV missing required columns: {', '.join(sorted(missing))}")

    plan["endpoint_family"] = plan["endpoint_family"].map(normalize_azphewas_family)
    plan = plan[plan["endpoint_family"] == TARGET_FAMILY].copy()
    if plan.empty:
        raise SystemExit(f"plan CSV has no {TARGET_FAMILY} rows: {plan_path}")

    plan["official_acmg_sf_v32_gene"] = plan["official_acmg_sf_v32_gene"].astype(str).str.strip().str.upper()
    plan = plan[plan["official_acmg_sf_v32_gene"] != ""].copy()
    if plan.empty:
        raise SystemExit("plan CSV has no usable gene rows")
    out_of_scope = sorted(set(plan["official_acmg_sf_v32_gene"]) - LOCKED_ANALYSIS_SUBSET)
    if out_of_scope:
        raise SystemExit(
            "plan CSV contains genes outside the locked ten-gene analysis scope: "
            + ", ".join(out_of_scope[:10])
        )

    model_ids = _parse_json_array(plan.iloc[0].get("model_ids", "")) if not plan.empty else []
    if not model_ids:
        model_ids = _parse_json_array(args.variant_model_id)
    model_names_map: dict[str, str] = {
        model_id: str(args.variant_model_name_contains or DEFAULT_DOMINANT_VARIANT_MODEL_NAME)
        for model_id in model_ids
    }
    if not model_ids and (args.discover_models or not args.dry_run):
        model_ids, model_names_map = fetch_collapsing_models(
            base_url=str(args.base_url),
            dataset_id=dataset_id,
            timeout_seconds=float(args.timeout_seconds),
            kind="variant_level",
        )
        model_ids, model_names_map = _select_variant_models(
            model_ids,
            model_names_map,
            args.variant_model_name_contains,
        )
    model_names = [model_names_map.get(model_id, model_id) for model_id in model_ids]

    plan["traits_type"] = plan["traits_type"].where(plan["traits_type"].str.len() > 0, traits_type)
    plan["snapshot_id"] = plan["snapshot_id"].where(plan["snapshot_id"].str.len() > 0, snapshot_id)
    plan["dataset_id"] = plan["dataset_id"].where(plan["dataset_id"].str.len() > 0, dataset_id)
    plan["gene"] = plan["gene"].where(plan["gene"].str.len() > 0, plan["official_acmg_sf_v32_gene"])
    plan["gene"] = plan["gene"].astype(str).str.strip().str.upper()
    plan["downstream_analysis_label"] = _coalesce_request_field(
        plan.iloc[0],
        ["downstream_analysis_label"],
        default=DOWNSTREAM_ANALYSIS_LABEL,
    )
    if "fetch_scope" not in plan.columns:
        plan["fetch_scope"] = FETCH_SCOPE
    if "source_generation" not in plan.columns:
        plan["source_generation"] = args.source_generation
    if "fresh_fetch_or_inherited" not in plan.columns:
        plan["fresh_fetch_or_inherited"] = args.source_label
    if "model_ids" not in plan.columns:
        plan["model_ids"] = ""
    if "model_names" not in plan.columns:
        plan["model_names"] = ""
    if "portal_url" not in plan.columns:
        plan["portal_url"] = ""
    if model_ids:
        empty_model_ids = plan["model_ids"].astype(str).str.strip().isin({"", "[]"})
        empty_model_names = plan["model_names"].astype(str).str.strip().isin({"", "[]"})
        plan.loc[empty_model_ids, "model_ids"] = json.dumps(model_ids, sort_keys=True)
        plan.loc[empty_model_names, "model_names"] = json.dumps(model_names, sort_keys=True)
    if "request_id" not in plan.columns:
        plan["request_id"] = ""
    if "status" not in plan.columns:
        plan["status"] = plan.get("request_status", "planned")
    if "request_status" not in plan.columns:
        plan["request_status"] = plan.get("status", "planned")
    if "expected_gene_count" not in plan.columns:
        plan["expected_gene_count"] = EXPECTED_GENE_COUNT
    if "expected_endpoint_family_count" not in plan.columns:
        plan["expected_endpoint_family_count"] = EXPECTED_ENDPOINT_FAMILY_COUNT

    plan = plan.reset_index(drop=True)
    for idx, row in plan.iterrows():
        existing_query = _parse_query(str(row.get("endpoint_url", "")))
        if not str(row.get("endpoint_url", "")).strip() or (
            model_ids and "collapsing_model_ids" not in existing_query
        ):
            url, query = build_azphewas_url(
                base_url=str(args.base_url),
                family=TARGET_FAMILY,
                dataset_id=str(_coalesce_request_field(row, ["dataset_id"], default=dataset_id)),
                gene=str(_coalesce_request_field(row, ["official_acmg_sf_v32_gene", "gene"])),
                traits_type=str(_coalesce_request_field(row, ["traits_type"], default=traits_type)),
                model_ids=_parse_json_array(_coalesce_request_field(row, ["model_ids"], default="")) or model_ids,
            )
            plan.at[idx, "endpoint_url"] = url
            plan.at[idx, "request_params"] = json.dumps(query, sort_keys=True)
        else:
            existing_query = _parse_query(str(row["endpoint_url"]))
            if not str(row.get("request_params", "")).strip():
                plan.at[idx, "request_params"] = json.dumps(existing_query, sort_keys=True)
        if not str(row.get("portal_url", "")).strip():
            plan.at[idx, "portal_url"] = azphewas_geneview_url(
                base_url=str(args.base_url),
                family=TARGET_FAMILY,
                dataset_id=str(_coalesce_request_field(row, ["dataset_id"], default=dataset_id)),
                gene=str(_coalesce_request_field(row, ["official_acmg_sf_v32_gene", "gene"])),
                traits_type=str(_coalesce_request_field(row, ["traits_type"], default=traits_type)),
            )
    return plan[["request_id", "gene", "official_acmg_sf_v32_gene"] + sorted(set(plan.columns) - {"request_id", "gene", "official_acmg_sf_v32_gene"})]


def _build_request_rows(args: argparse.Namespace) -> pd.DataFrame:
    return _load_plan_or_seed(args).copy()


def _ensure_request_ids(plan: pd.DataFrame, snapshot_id: str | None = None) -> pd.DataFrame:
    frame = plan.copy().reset_index(drop=True)
    for idx, row in frame.iterrows():
        if not str(row.get("request_id", "")).strip():
            traits_type = str(row.get("traits_type", DEFAULT_AZPHEWAS_TRAITS)).strip().lower() or DEFAULT_AZPHEWAS_TRAITS
            gene = str(row.get("official_acmg_sf_v32_gene", row.get("gene", "")))
            source = str(row.get("dataset_id", "")) or snapshot_id or ""
            frame.at[idx, "request_id"] = stable_record_hash([source, gene, str(row.get("endpoint_family", "")), traits_type])[:20]
    return frame


def _fetch_payload(url: str, headers: dict[str, str], timeout_seconds: float) -> tuple[dict[str, Any], bytes]:
    request = Request(url, headers=headers)
    with urlopen(request, timeout=timeout_seconds) as response:
        body = response.read()
        payload = json.loads(body.decode("utf-8"))
        return payload, body


def _extract_error(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    if "error" in payload:
        error = payload["error"]
        if isinstance(error, str):
            return error
        if isinstance(error, dict):
            return str(error.get("message", error.get("detail", "")))
        return str(error)
    if "status" in payload and str(payload.get("status", "")).lower().strip() in {"error", "failed", "failure"}:
        return str(payload.get("message", payload.get("detail", "api status error")))
    return ""


def _fetch_and_flatten(
    row: pd.Series,
    headers: dict[str, str],
    timeout_seconds: float,
    dry_run: bool,
) -> tuple[str, int, dict[str, Any], pd.DataFrame, str]:
    request_start = datetime.now(timezone.utc)
    metadata: dict[str, Any] = {
        "response_timestamp": request_start.isoformat(),
        "raw_response_bytes": 0,
        "raw_response_sha256": "",
        "request_id": str(row["request_id"]),
    }
    if dry_run:
        metadata["dry_run"] = True
        metadata["reason"] = "dry_run"
        return (
            REQUEST_STATUS_SOURCE_NO_DATA,
            0,
            metadata,
            pd.DataFrame(),
            "{}",
        )

    try:
        payload, raw = _fetch_payload(
            url=str(row["endpoint_url"]),
            headers=headers,
            timeout_seconds=float(timeout_seconds),
        )
        metadata["raw_response_bytes"] = len(raw)
        metadata["raw_response_sha256"] = sha256_bytes(raw)
        payload_error = _extract_error(payload)
        if payload_error:
            metadata["error"] = payload_error
            return (
                REQUEST_STATUS_SOURCE_NO_DATA,
                0,
                metadata,
                pd.DataFrame(),
                json.dumps(payload, sort_keys=True),
            )

        flat = flatten_azphewas_payload(
            payload,
            fallback_gene=str(_coalesce_request_field(row, ["official_acmg_sf_v32_gene", "gene"])),
            include_model_id=True,
        )
        if flat.empty:
            return (
                REQUEST_STATUS_SOURCE_NO_DATA,
                0,
                metadata,
                pd.DataFrame(),
                json.dumps(payload, sort_keys=True),
            )

        metadata["row_count"] = int(len(flat))
        return (
            REQUEST_STATUS_SUCCESS,
            int(len(flat)),
            metadata,
            flat,
            json.dumps(payload, sort_keys=True),
        )
    except HTTPError as exc:
        metadata["error"] = f"HTTP {exc.code}: {exc.reason}"
        try:
            metadata["http_status"] = int(exc.code)
        except (TypeError, ValueError):
            pass
        try:
            raw_error = exc.read().decode("utf-8")
            if raw_error:
                metadata["error_body"] = raw_error
                metadata["raw_response_bytes"] = len(raw_error)
                metadata["raw_response_sha256"] = sha256_bytes(raw_error.encode("utf-8"))
        except Exception:
            pass
        return REQUEST_STATUS_FAILURE, 0, metadata, pd.DataFrame(), "{}"
    except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
        metadata["error"] = repr(exc)
        return REQUEST_STATUS_FAILURE, 0, metadata, pd.DataFrame(), "{}"


def _coerce_fetch_result(result: tuple[Any, ...]) -> tuple[str, int, dict[str, Any], pd.DataFrame, str]:
    if len(result) == 5:
        status, row_count, metadata, frame, payload_json = result
        return str(status), int(row_count), dict(metadata), frame, str(payload_json)
    if len(result) == 4:
        status, row_count, metadata, frame = result
        return str(status), int(row_count), dict(metadata), frame, "{}"
    raise ValueError(f"_fetch_and_flatten returned {len(result)} values; expected 4 or 5")


def _parse_status_codes(value: str) -> set[int]:
    codes: set[int] = set()
    for item in str(value or "").split(","):
        text = item.strip()
        if not text:
            continue
        try:
            codes.add(int(text))
        except ValueError as exc:
            raise SystemExit(f"invalid HTTP status in --stop-on-http-status: {text!r}") from exc
    return codes


def _http_status_from_error(error: str) -> int | None:
    parts = str(error or "").split()
    if len(parts) >= 2 and parts[0] == "HTTP":
        try:
            return int(parts[1].rstrip(":"))
        except ValueError:
            return None
    return None


def _http_status_from_metadata(metadata: dict[str, Any]) -> int | None:
    raw_status = metadata.get("http_status")
    if raw_status is not None:
        try:
            return int(raw_status)
        except (TypeError, ValueError):
            pass
    return _http_status_from_error(str(metadata.get("error", "")))


def _row_fields_for_success(
    frame: pd.DataFrame,
    row: pd.Series,
    raw_payload_path: Path,
    metadata: dict[str, Any],
    request_start: datetime,
    request_done: datetime,
) -> pd.DataFrame:
    request_id = str(row["request_id"])
    request_frame = frame.copy()
    official_gene = str(_coalesce_request_field(row, ["official_acmg_sf_v32_gene", "gene"], default="")).upper()
    if "official_acmg_sf_v32_gene" not in request_frame.columns:
        request_frame["official_acmg_sf_v32_gene"] = official_gene
    if "gene" not in request_frame.columns:
        request_frame["gene"] = request_frame["official_acmg_sf_v32_gene"]
    request_frame["gene"] = request_frame["gene"].fillna("").astype(str).str.upper()
    request_frame["official_acmg_sf_v32_gene"] = request_frame["official_acmg_sf_v32_gene"].astype(str).str.upper()
    request_frame["request_id"] = request_id
    request_frame["snapshot_id"] = _coalesce_request_field(row, ["snapshot_id"], default="")
    request_frame["dataset_id"] = _coalesce_request_field(row, ["dataset_id"], default="")
    request_frame["traits_type"] = _coalesce_request_field(row, ["traits_type"], default=DEFAULT_AZPHEWAS_TRAITS)
    request_frame["endpoint_family"] = TARGET_FAMILY
    request_frame["downstream_analysis_label"] = _coalesce_request_field(row, ["downstream_analysis_label"], default=DOWNSTREAM_ANALYSIS_LABEL)
    request_frame["fetch_scope"] = _coalesce_request_field(row, ["fetch_scope"], default=FETCH_SCOPE)
    request_frame["source_generation"] = _coalesce_request_field(row, ["source_generation"], default="fresh_fetch")
    request_frame["fresh_fetch_or_inherited"] = _coalesce_request_field(
        row,
        ["fresh_fetch_or_inherited"],
        default="fresh_fetch",
    )
    request_frame["endpoint_url"] = _coalesce_request_field(row, ["endpoint_url"], default="")
    request_frame["portal_url"] = _coalesce_request_field(row, ["portal_url"], default="")
    request_frame["request_params"] = _coalesce_request_field(row, ["request_params"], default="{}")
    request_frame["model_ids"] = json.dumps(_parse_json_array(_coalesce_request_field(row, ["model_ids", "model_id_csv"], default="")))
    request_frame["model_names"] = _coalesce_request_field(row, ["model_names"], default="[]")
    request_frame["source_file"] = str(raw_payload_path)
    request_frame["source_generation"] = _coalesce_request_field(row, ["source_generation"], default="fresh_fetch")
    request_frame["fresh_fetch_or_inherited"] = _coalesce_request_field(row, ["fresh_fetch_or_inherited"], default="fresh_fetch")
    request_frame["raw_response_sha256"] = str(metadata.get("raw_response_sha256", ""))
    request_frame["raw_response_bytes"] = int(metadata.get("raw_response_bytes", 0))
    request_frame["response_timestamp"] = str(metadata.get("response_timestamp", request_done.isoformat()))
    request_frame["request_status"] = REQUEST_STATUS_SUCCESS
    request_frame["status"] = REQUEST_STATUS_SUCCESS
    request_frame["row_count"] = int(metadata.get("row_count", len(request_frame)))
    request_frame["row_index"] = range(1, len(request_frame) + 1)
    request_frame["started_utc"] = request_start.isoformat()
    request_frame["finished_utc"] = request_done.isoformat()
    request_frame["elapsed_seconds"] = (request_done - request_start).total_seconds()
    request_frame["raw_json_path"] = str(raw_payload_path)
    return request_frame


def _row_fields_for_failure(
    row: pd.Series,
    metadata: dict[str, Any],
    raw_payload_path: Path,
    request_start: datetime,
    request_done: datetime,
    status: str,
    row_count: int,
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "request_id": str(row["request_id"]),
                "gene": str(_coalesce_request_field(row, ["official_acmg_sf_v32_gene", "gene", "official_gene"], default="")),
                "official_acmg_sf_v32_gene": str(
                    _coalesce_request_field(row, ["official_acmg_sf_v32_gene", "gene", "official_gene"], default="")
                ).upper(),
                "endpoint_family": TARGET_FAMILY,
                "snapshot_id": _coalesce_request_field(row, ["snapshot_id"], default=""),
                "dataset_id": _coalesce_request_field(row, ["dataset_id"], default=""),
                "traits_type": _coalesce_request_field(row, ["traits_type"], default=DEFAULT_AZPHEWAS_TRAITS),
                "downstream_analysis_label": _coalesce_request_field(row, ["downstream_analysis_label"], default=DOWNSTREAM_ANALYSIS_LABEL),
                "fetch_scope": _coalesce_request_field(row, ["fetch_scope"], default=FETCH_SCOPE),
                "source_generation": _coalesce_request_field(row, ["source_generation"], default="fresh_fetch"),
                "fresh_fetch_or_inherited": _coalesce_request_field(row, ["fresh_fetch_or_inherited"], default="fresh_fetch"),
                "endpoint_url": _coalesce_request_field(row, ["endpoint_url"], default=""),
                "portal_url": _coalesce_request_field(row, ["portal_url"], default=""),
                "request_params": _coalesce_request_field(row, ["request_params"], default="{}"),
                "model_ids": _coalesce_request_field(row, ["model_ids"], default="[]"),
                "model_names": _coalesce_request_field(row, ["model_names"], default="[]"),
                "source_file": str(raw_payload_path),
                "raw_response_sha256": str(metadata.get("raw_response_sha256", "")),
                "raw_response_bytes": int(metadata.get("raw_response_bytes", 0)),
                "response_timestamp": str(metadata.get("response_timestamp", request_done.isoformat())),
                "request_status": status,
                "status": status,
                "error": str(metadata.get("error", "")),
                "row_count": int(row_count),
                "row_index": 0,
                "elapsed_seconds": (request_done - request_start).total_seconds(),
                "started_utc": request_start.isoformat(),
                "finished_utc": request_done.isoformat(),
                "raw_json_path": str(raw_payload_path),
            }
        ]
    )


def _manifest_row(
    row: pd.Series,
    metadata: dict[str, Any],
    status: str,
    row_count: int,
    request_start: datetime,
    request_done: datetime,
    raw_json_path: Path,
    request_csv_path: Path,
) -> dict[str, Any]:
    return {
        "request_id": str(row["request_id"]),
        "gene": str(_coalesce_request_field(row, ["gene"], default="")),
        "official_acmg_sf_v32_gene": str(_coalesce_request_field(row, ["official_acmg_sf_v32_gene", "gene"], default="")).upper(),
        "snapshot_id": str(_coalesce_request_field(row, ["snapshot_id"], default="")),
        "dataset_id": str(_coalesce_request_field(row, ["dataset_id"], default="")),
        "traits_type": str(_coalesce_request_field(row, ["traits_type"], default=DEFAULT_AZPHEWAS_TRAITS)),
        "endpoint_family": TARGET_FAMILY,
        "downstream_analysis_label": str(_coalesce_request_field(row, ["downstream_analysis_label"], default=DOWNSTREAM_ANALYSIS_LABEL)),
        "fetch_scope": str(_coalesce_request_field(row, ["fetch_scope"], default=FETCH_SCOPE)),
        "source_generation": str(_coalesce_request_field(row, ["source_generation"], default="fresh_fetch")),
        "fresh_fetch_or_inherited": str(_coalesce_request_field(row, ["fresh_fetch_or_inherited"], default="fresh_fetch")),
        "endpoint_url": str(_coalesce_request_field(row, ["endpoint_url"], default="")),
        "portal_url": str(_coalesce_request_field(row, ["portal_url"], default="")),
        "request_params": str(_coalesce_request_field(row, ["request_params"], default="{}")),
        "request_model_ids": json.dumps(_parse_json_array(_coalesce_request_field(row, ["model_ids"], default=""))),
        "request_model_names": str(_coalesce_request_field(row, ["model_names"], default="[]")),
        "status": status,
        "request_status": status,
        "row_count": int(row_count),
        "raw_response_bytes": int(metadata.get("raw_response_bytes", 0)),
        "raw_response_sha256": str(metadata.get("raw_response_sha256", "")),
        "response_timestamp": str(metadata.get("response_timestamp", request_done.isoformat())),
        "started_utc": request_start.isoformat(),
        "finished_utc": request_done.isoformat(),
        "elapsed_seconds": (request_done - request_start).total_seconds(),
        "raw_json_path": str(raw_json_path),
        "request_csv_path": str(request_csv_path),
        "error": str(metadata.get("error", "")),
        "dry_run": bool(metadata.get("dry_run", False)),
        "reason": str(metadata.get("reason", "")),
    }


def main() -> None:
    args = parse_args()
    snapshot_id = str(args.snapshot_id).strip()
    dataset_id = resolve_azphewas_snapshot(snapshot_id)
    output_root = Path(_resolve_path(args.output_root, snapshot_id))
    raw_json_root = Path(args.raw_json_dir or output_root / "raw_json")
    request_csv_root = Path(args.request_csv_dir or output_root / "csv")
    manifest_out = Path(_resolve_path(args.manifest_out, snapshot_id))
    manifest_csv_out = Path(_resolve_path(args.manifest_csv_out, snapshot_id))
    out_csv = Path(_resolve_path(args.out_csv, snapshot_id))

    for path in (
        output_root,
        raw_json_root,
        request_csv_root,
        manifest_out.parent,
        manifest_csv_out.parent,
        out_csv.parent,
    ):
        path.mkdir(parents=True, exist_ok=True)

    requests = _ensure_request_ids(_build_request_rows(args))
    if int(args.max_requests) > 0:
        requests = requests.head(int(args.max_requests)).copy()
    headers = {
        "Accept": "application/json",
        "User-Agent": "ps4lr-refutation/azphewas-clinical-fetch",
        "Origin": str(args.base_url).rstrip("/"),
        "Referer": f"{str(args.base_url).rstrip('/')}/",
    }

    manifest_rows: list[dict[str, Any]] = []
    flattened_frames: list[pd.DataFrame] = []
    started_utc = datetime.now(timezone.utc)
    stop_http_statuses = _parse_status_codes(args.stop_on_http_status)
    effective_sleep_seconds = max(
        float(args.sleep_seconds),
        float(args.min_live_sleep_seconds) if not args.dry_run and args.respect_rate_limits else 0.0,
    )
    stopped_early = False
    stop_reason = ""

    for idx, row in requests.iterrows():
        request_id = str(row["request_id"]).strip()
        gene = str(_coalesce_request_field(row, ["official_acmg_sf_v32_gene", "gene"], default="")).upper()
        request_start = datetime.now(timezone.utc)

        status, row_count, metadata, frame, payload_json = _coerce_fetch_result(
            _fetch_and_flatten(
                row=row,
                headers=headers,
                timeout_seconds=float(args.timeout_seconds),
                dry_run=bool(args.dry_run),
            )
        )
        request_done = datetime.now(timezone.utc)
        row_count = int(metadata.get("row_count", row_count))

        raw_json_path = raw_json_root / f"{gene}_{request_id}_{TARGET_FAMILY}.json"
        request_csv_path = request_csv_root / f"{gene}_{request_id}_{TARGET_FAMILY}.csv"

        raw_payload = {
            "request_id": request_id,
            "official_acmg_sf_v32_gene": gene,
            "snapshot_id": str(_coalesce_request_field(row, ["snapshot_id"], default=snapshot_id)),
            "dataset_id": str(_coalesce_request_field(row, ["dataset_id"], default=dataset_id)),
            "traits_type": str(_coalesce_request_field(row, ["traits_type"], default=DEFAULT_AZPHEWAS_TRAITS)),
            "endpoint_family": TARGET_FAMILY,
            "downstream_analysis_label": str(_coalesce_request_field(row, ["downstream_analysis_label"], default=DOWNSTREAM_ANALYSIS_LABEL)),
            "fetch_scope": str(_coalesce_request_field(row, ["fetch_scope"], default=FETCH_SCOPE)),
            "source_generation": str(_coalesce_request_field(row, ["source_generation"], default="fresh_fetch")),
            "fresh_fetch_or_inherited": str(_coalesce_request_field(row, ["fresh_fetch_or_inherited"], default="fresh_fetch")),
            "endpoint_url": str(_coalesce_request_field(row, ["endpoint_url"], default="")),
            "portal_url": str(_coalesce_request_field(row, ["portal_url"], default="")),
            "request_params": str(_coalesce_request_field(row, ["request_params"], default="{}")),
            "model_ids": json.dumps(_parse_json_array(_coalesce_request_field(row, ["model_ids"], default=""))),
            "model_names": str(_coalesce_request_field(row, ["model_names"], default="[]")),
            "raw_response_bytes": int(metadata.get("raw_response_bytes", 0)),
            "raw_response_sha256": str(metadata.get("raw_response_sha256", "")),
            "response_timestamp": str(metadata.get("response_timestamp", request_done.isoformat())),
            "started_utc": request_start.isoformat(),
            "finished_utc": request_done.isoformat(),
            "elapsed_seconds": (request_done - request_start).total_seconds(),
            "status": status,
            "error": str(metadata.get("error", "")),
            "raw_json_payload": payload_json,
            "dry_run": bool(args.dry_run),
            "reason": str(metadata.get("reason", "")),
        }
        write_json(raw_json_path, raw_payload)

        if status == REQUEST_STATUS_SUCCESS:
            request_frame = _row_fields_for_success(
                frame.copy(),
                row=row,
                raw_payload_path=raw_json_path,
                metadata=metadata,
                request_start=request_start,
                request_done=request_done,
            )
            request_frame.to_csv(request_csv_path, index=False)
            flattened_frames.append(request_frame)
        else:
            failure = _row_fields_for_failure(
                row=row,
                metadata=metadata,
                raw_payload_path=raw_json_path,
                request_start=request_start,
                request_done=request_done,
                status=status,
                row_count=row_count,
            )
            failure.to_csv(request_csv_path, index=False)

        manifest_rows.append(
            _manifest_row(
                row=row,
                metadata=metadata,
                status=status,
                row_count=row_count,
                request_start=request_start,
                request_done=request_done,
                raw_json_path=raw_json_path,
                request_csv_path=request_csv_path,
            )
        )

        http_status = _http_status_from_metadata(metadata)
        if (
            not args.dry_run
            and args.respect_rate_limits
            and http_status in stop_http_statuses
        ):
            stopped_early = True
            stop_reason = f"stopped_after_http_{http_status}"
            break

        if effective_sleep_seconds and idx + 1 < len(requests):
            time.sleep(effective_sleep_seconds)

    aggregate = pd.concat(flattened_frames, ignore_index=True) if flattened_frames else pd.DataFrame()
    aggregate = aggregate.drop(columns=sorted(AGGREGATE_DROP_COLUMNS), errors="ignore")
    aggregate.to_csv(out_csv, index=False)

    request_rows = pd.DataFrame(manifest_rows)
    request_rows.to_csv(manifest_csv_out, index=False)

    manifest = {
        "stage": STAGE_NAME,
        "created_utc": started_utc.isoformat(),
        "snapshot_id": snapshot_id,
        "resolved_dataset_id": dataset_id,
        "traits_type": str(args.traits_type).strip().lower() or DEFAULT_AZPHEWAS_TRAITS,
        "endpoint_family": TARGET_FAMILY,
        "expected_gene_count": EXPECTED_GENE_COUNT,
        "observed_gene_count": int(requests["official_acmg_sf_v32_gene"].nunique()) if not requests.empty else 0,
        "expected_request_count": EXPECTED_GENE_COUNT,
        "base_url": str(args.base_url),
        "dry_run": bool(args.dry_run),
        "timeout_seconds": float(args.timeout_seconds),
        "sleep_seconds": float(args.sleep_seconds),
        "effective_sleep_seconds": float(effective_sleep_seconds),
        "respect_rate_limits": bool(args.respect_rate_limits),
        "stop_on_http_status": sorted(stop_http_statuses),
        "stopped_early": bool(stopped_early),
        "stop_reason": stop_reason,
        "planned_request_count": int(len(requests)),
        "max_requests": int(args.max_requests),
        "plan_source": "plan_csv" if args.plan_csv else "official_seed",
        "plan_csv": str(args.plan_csv),
        "request_count": int(len(manifest_rows)),
        "request_status_counts": {
            REQUEST_STATUS_SUCCESS: int((request_rows["status"] == REQUEST_STATUS_SUCCESS).sum()) if not request_rows.empty else 0,
            REQUEST_STATUS_SOURCE_NO_DATA: int((request_rows["status"] == REQUEST_STATUS_SOURCE_NO_DATA).sum()) if not request_rows.empty else 0,
            REQUEST_STATUS_FAILURE: int((request_rows["status"] == REQUEST_STATUS_FAILURE).sum()) if not request_rows.empty else 0,
        },
        "outputs": {
            "flattened_csv": str(out_csv),
            "manifest_csv": str(manifest_csv_out),
            "raw_json_root": str(raw_json_root),
            "request_csv_root": str(request_csv_root),
        },
        "requests": manifest_rows,
    }
    write_json(manifest_out, manifest)


if __name__ == "__main__":
    main()
