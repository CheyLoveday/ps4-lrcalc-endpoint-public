#!/usr/bin/env python3
"""Download AZ PheWAS bulk phenotype associations for prioritized genes.

The portal endpoint is gene-first: one request returns all phenotype
associations for a gene. This script therefore starts from a gene-priority
triage CSV, not from pre-committed disease-gene dyads.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd


DEFAULT_TRIAGE = Path("artifacts/source/azphewas_triage/azphewas_dyad_triage.csv")
DEFAULT_OUTPUT = Path("artifacts/source/azphewas_gene_downloads")
TIER_RANK = {"S": 0, "A": 1, "B": 2, "C": 3}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--triage", type=Path, default=DEFAULT_TRIAGE)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--base-url", help="Portal root, e.g. https://azphewas.example.org")
    parser.add_argument("--dataset-id", help="AZ PheWAS dataset id, e.g. UKB WGS v2 id")
    parser.add_argument("--traits-type", default="binary")
    parser.add_argument("--priority-tiers", default="S,A,B")
    parser.add_argument("--genes", default="", help="Optional comma-separated gene override.")
    parser.add_argument("--limit", type=int, default=0, help="Optional first-N genes after filtering.")
    parser.add_argument("--dry-run", action="store_true", help="Write the plan only; do not call the API.")
    parser.add_argument("--fail-fast", action="store_true")
    parser.add_argument("--sleep-seconds", type=float, default=0.0)
    parser.add_argument("--model-id", help="Explicit collapsing-model UUID/id to pass to the association API.")
    parser.add_argument(
        "--model-name-contains",
        default="dominant",
        help="Substring used to select a discovered collapsing model when --model-id is absent.",
    )
    parser.add_argument(
        "--model-query-param",
        default="collapsing_model_ids",
        help="Query parameter name used by the association endpoint. Empty string disables it.",
    )
    parser.add_argument("--no-model-query", action="store_true", help="Do not discover or pass a model id.")
    parser.add_argument(
        "--extra-query",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Additional query parameter; can be supplied multiple times.",
    )
    return parser.parse_args()


def read_triage(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    required = {"gene", "disease", "priority_tier", "n_vars", "acute_zone", "pct_acute", "median_carriers"}
    missing = sorted(required.difference(df.columns))
    if missing:
        raise ValueError(f"{path} missing required columns: {', '.join(missing)}")
    for col in ("n_vars", "acute_zone", "pct_acute", "median_carriers"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["priority_tier"] = df["priority_tier"].astype(str).str.upper()
    df["tier_rank"] = df["priority_tier"].map(TIER_RANK).fillna(99).astype(int)
    return df


def build_download_plan(args: argparse.Namespace) -> pd.DataFrame:
    triage = read_triage(args.triage)
    tiers = {item.strip().upper() for item in args.priority_tiers.split(",") if item.strip()}
    if tiers:
        triage = triage[triage["priority_tier"].isin(tiers)].copy()

    gene_override = [item.strip().upper() for item in args.genes.split(",") if item.strip()]
    if gene_override:
        triage["gene_upper"] = triage["gene"].str.upper()
        triage = triage[triage["gene_upper"].isin(gene_override)].copy()
        present = set(triage["gene_upper"])
        missing = [gene for gene in gene_override if gene not in present]
        if missing:
            missing_rows = pd.DataFrame(
                {
                    "gene": missing,
                    "disease": "",
                    "priority_tier": "UNTRIAGED",
                    "n_vars": pd.NA,
                    "acute_zone": pd.NA,
                    "pct_acute": pd.NA,
                    "median_carriers": pd.NA,
                    "vcep": "",
                    "ps4_relevance": "Explicit gene request; not present in triage CSV.",
                    "tier_rank": 50,
                    "gene_upper": missing,
                }
            )
            triage = pd.concat([triage, missing_rows], ignore_index=True, sort=False)
        order = {gene: idx for idx, gene in enumerate(gene_override)}
        triage["requested_order"] = triage["gene_upper"].map(order)
        triage = triage.sort_values(["requested_order", "gene"]).reset_index(drop=True)
    else:
        triage = triage.sort_values(
            ["tier_rank", "acute_zone", "pct_acute", "gene"],
            ascending=[True, False, False, True],
        ).reset_index(drop=True)

    if args.limit:
        triage = triage.head(args.limit).copy()

    triage.insert(0, "download_order", range(1, len(triage) + 1))
    triage["download_batch"] = triage["priority_tier"].map(
        {"S": "1_immediate", "A": "2_high_value", "B": "3_context_or_complex"}
    ).fillna("9_other")
    triage["download_scope"] = "all_phenotypes_for_gene"
    triage["ps4_caveat"] = triage.apply(ps4_caveat, axis=1)
    drop_cols = [col for col in ("tier_rank", "gene_upper", "requested_order") if col in triage.columns]
    return triage.drop(columns=drop_cols)


def ps4_caveat(row: pd.Series) -> str:
    gene = str(row.get("gene", "")).upper()
    disease = str(row.get("disease", ""))
    if gene in {"MLH1", "MSH2", "MSH6", "PMS2"}:
        return "Download for algebraic/phenotype stress tests; prior ledger flags MMR count-based PS4 retirement."
    if gene in {"BRCA1", "BRCA2", "PALB2", "ATM", "CHEK2"}:
        return "Prioritize ancestry and founder-stratified cancer phenotypes; sex/phenotype denominators need scrutiny."
    if gene == "PKD1":
        return "Large, difficult locus; use as high-volume context after checking variant mapping quality."
    if "HCM" in disease or "DCM" in disease or "ARVC" in disease or "ACM" in disease:
        return "Cardiac VCEP-adjacent; strong candidate for cross-gene evidence-assignment drift."
    return ""


def parse_extra_query(values: list[str]) -> dict[str, str]:
    query: dict[str, str] = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"--extra-query must be KEY=VALUE, got {value!r}")
        key, val = value.split("=", 1)
        query[key] = val
    return query


def fetch_json(url: str) -> Any:
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "ps4lr-refutation/azphewas"})
    with urlopen(request, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def records_from_payload(payload: Any, model_id: str | None = None) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [record for record in payload if isinstance(record, dict)]
    if isinstance(payload, dict):
        association_records = records_from_azphewas_association_payload(payload, model_id)
        if association_records is not None:
            return association_records
        for key in ("data", "results", "associations", "rows", "items"):
            value = payload.get(key)
            if isinstance(value, list):
                return [record for record in value if isinstance(record, dict)]
        for value in payload.values():
            if isinstance(value, list) and (not value or isinstance(value[0], dict)):
                return [record for record in value if isinstance(record, dict)]
    raise ValueError("Could not find a list of association records in API payload.")


def records_from_azphewas_association_payload(payload: dict[str, Any], model_id: str | None) -> list[dict[str, Any]] | None:
    """Handle AZ PheWAS association payloads.

    Observed shape:
    {
      "data": {
        "associations": {
          "<collapsing_model_uuid>": [
            {"variant_name": "...", "stats": {...}},
            ...
          ]
        }
      }
    }
    """

    data = payload.get("data")
    if not isinstance(data, dict):
        return None
    associations = data.get("associations")
    if not isinstance(associations, dict):
        return None

    selected: Any = None
    if model_id and model_id in associations:
        selected = associations[model_id]
    elif len(associations) == 1:
        selected = next(iter(associations.values()))
    elif model_id:
        for key, value in associations.items():
            if str(key).lower() == str(model_id).lower():
                selected = value
                break

    if not isinstance(selected, list):
        return None

    records: list[dict[str, Any]] = []
    for record in selected:
        if not isinstance(record, dict):
            continue
        stats = record.get("stats")
        if isinstance(stats, dict):
            flattened = {key: value for key, value in record.items() if key != "stats"}
            flattened.update(stats)
            records.append(flattened)
        else:
            records.append(record)
    return records


def model_id_from_record(record: dict[str, Any]) -> str | None:
    for key in ("id", "uuid", "model_id", "collapsing_model_id", "modelUuid"):
        value = record.get(key)
        if value:
            return str(value)
    return None


def discover_model_id(base_url: str, dataset_id: str, needle: str) -> tuple[str | None, Any]:
    url = f"{base_url.rstrip('/')}/api/datasets/v1/{dataset_id}/collapsing_models"
    payload = fetch_json(url)
    records = records_from_payload(payload)
    lowered_needle = needle.lower()
    for record in records:
        haystack = json.dumps(record, sort_keys=True).lower()
        if lowered_needle in haystack:
            return model_id_from_record(record), payload
    return None, payload


def association_url(
    base_url: str,
    dataset_id: str,
    gene: str,
    traits_type: str,
    model_id: str | None,
    model_query_param: str,
    extra_query: dict[str, str],
) -> str:
    url = f"{base_url.rstrip('/')}/api/vlr/v1/{dataset_id}/gene/{gene}/associations/{traits_type}"
    query = dict(extra_query)
    if model_id and model_query_param:
        query[model_query_param] = model_id
    if query:
        url = f"{url}?{urlencode(query)}"
    return url


def normalized_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def first_col(df: pd.DataFrame, aliases: tuple[str, ...]) -> str | None:
    by_norm = {normalized_name(col): col for col in df.columns}
    for alias in aliases:
        match = by_norm.get(alias)
        if match is not None:
            return match
    return None


def add_derived_columns(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()
    case_total_col = first_col(out, ("no_cases", "n_cases", "num_cases", "cases_n"))
    control_total_col = first_col(out, ("no_controls", "n_controls", "num_controls", "controls_n"))
    case_carrier_col = first_col(out, ("carriers_cases", "case_carriers", "n_carriers_cases"))
    control_carrier_col = first_col(out, ("carriers_controls", "control_carriers", "n_carriers_controls"))
    ab_case_col = first_col(out, ("no_ab_cases", "ab_cases", "het_cases"))
    bb_case_col = first_col(out, ("no_bb_cases", "bb_cases", "hom_cases"))
    ab_control_col = first_col(out, ("no_ab_controls", "ab_controls", "het_controls"))
    bb_control_col = first_col(out, ("no_bb_controls", "bb_controls", "hom_controls"))

    if case_carrier_col:
        out["derived_case_carriers"] = pd.to_numeric(out[case_carrier_col], errors="coerce")
    elif ab_case_col and bb_case_col:
        out["derived_case_carriers"] = pd.to_numeric(out[ab_case_col], errors="coerce").fillna(0) + pd.to_numeric(
            out[bb_case_col], errors="coerce"
        ).fillna(0)

    if control_carrier_col:
        out["derived_control_carriers"] = pd.to_numeric(out[control_carrier_col], errors="coerce")
    elif ab_control_col and bb_control_col:
        out["derived_control_carriers"] = pd.to_numeric(out[ab_control_col], errors="coerce").fillna(0) + pd.to_numeric(
            out[bb_control_col], errors="coerce"
        ).fillna(0)

    if case_total_col and "derived_case_carriers" in out:
        denom = pd.to_numeric(out[case_total_col], errors="coerce")
        out["derived_case_carrier_fraction"] = out["derived_case_carriers"] / denom
    if control_total_col and "derived_control_carriers" in out:
        denom = pd.to_numeric(out[control_total_col], errors="coerce")
        out["derived_control_carrier_fraction"] = out["derived_control_carriers"] / denom
    if {"derived_case_carriers", "derived_control_carriers"}.issubset(out.columns):
        out["derived_case_minus_control_carriers"] = out["derived_case_carriers"] - out["derived_control_carriers"]
    if "derived_case_carrier_fraction" in out:
        out["derived_case_fraction_bucket"] = out["derived_case_carrier_fraction"].apply(case_fraction_bucket)
    return out


def case_fraction_bucket(value: Any) -> str:
    try:
        fraction = float(value)
    except (TypeError, ValueError):
        return ""
    if pd.isna(fraction):
        return ""
    if fraction >= 0.10:
        return "very_high_case_fraction"
    if fraction >= 0.03:
        return "high_case_fraction"
    if fraction >= 0.01:
        return "moderate_case_fraction"
    return "low_case_fraction"


def write_manifest(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    args.output_root.mkdir(parents=True, exist_ok=True)
    raw_dir = args.output_root / "raw_json"
    gene_dir = args.output_root / "genes"
    raw_dir.mkdir(parents=True, exist_ok=True)
    gene_dir.mkdir(parents=True, exist_ok=True)

    plan = build_download_plan(args)
    plan_path = args.output_root / "azphewas_gene_download_priority.csv"
    plan.to_csv(plan_path, index=False)

    manifest: dict[str, Any] = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "triage_csv": str(args.triage),
        "plan_csv": str(plan_path),
        "dry_run": bool(args.dry_run),
        "traits_type": args.traits_type,
        "priority_tiers": args.priority_tiers,
        "genes": plan["gene"].tolist(),
        "base_url": args.base_url,
        "dataset_id": args.dataset_id,
        "model_id": args.model_id,
        "model_query_param": "" if args.no_model_query else args.model_query_param,
        "outputs": {},
        "errors": [],
    }

    if args.dry_run:
        write_manifest(args.output_root / "download_manifest.json", manifest)
        print(f"Wrote dry-run plan: {plan_path}")
        return 0

    if not args.base_url or not args.dataset_id:
        raise SystemExit("--base-url and --dataset-id are required unless --dry-run is used.")

    model_id = args.model_id
    model_payload: Any = None
    if not args.no_model_query and not model_id:
        model_id, model_payload = discover_model_id(args.base_url, args.dataset_id, args.model_name_contains)
        manifest["model_discovery_payload_path"] = str(raw_dir / "_collapsing_models.json")
        (raw_dir / "_collapsing_models.json").write_text(json.dumps(model_payload, indent=2) + "\n", encoding="utf-8")
        manifest["model_id"] = model_id
        if not model_id:
            raise SystemExit(f"No collapsing model matched {args.model_name_contains!r}. Use --model-id or --no-model-query.")

    extra_query = parse_extra_query(args.extra_query)
    all_frames: list[pd.DataFrame] = []
    for record in plan.to_dict(orient="records"):
        gene = record["gene"]
        url = association_url(
            args.base_url,
            args.dataset_id,
            gene,
            args.traits_type,
            model_id,
            "" if args.no_model_query else args.model_query_param,
            extra_query,
        )
        try:
            payload = fetch_json(url)
            raw_path = raw_dir / f"{gene}.json"
            raw_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            rows = records_from_payload(payload, model_id=model_id)
            df = pd.json_normalize(rows)
            for key, value in record.items():
                df[f"triage_{key}"] = value
            df["gene_query"] = gene
            df["api_url"] = url
            df = add_derived_columns(df)
            gene_path = gene_dir / f"{gene}.csv"
            df.to_csv(gene_path, index=False)
            all_frames.append(df)
            manifest["outputs"][gene] = {
                "raw_json": str(raw_path),
                "csv": str(gene_path),
                "rows": int(len(df)),
            }
            print(f"{gene}: {len(df)} rows")
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            error = {"gene": gene, "url": url, "error": repr(exc)}
            manifest["errors"].append(error)
            print(f"{gene}: ERROR {exc}")
            if args.fail_fast:
                raise
        if args.sleep_seconds:
            time.sleep(args.sleep_seconds)

    if all_frames:
        all_path = args.output_root / "azphewas_all_gene_associations.csv"
        pd.concat(all_frames, ignore_index=True, sort=False).to_csv(all_path, index=False)
        manifest["all_associations_csv"] = str(all_path)
        manifest["all_associations_rows"] = int(sum(len(frame) for frame in all_frames))

    write_manifest(args.output_root / "download_manifest.json", manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
