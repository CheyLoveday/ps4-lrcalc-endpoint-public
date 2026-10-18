#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from scripts.clinical_analysis.common import (
    AZPHEWAS_BASE_URL,
    DEFAULT_AZPHEWAS_TRAITS,
    DEFAULT_CLINICAL_ANALYSIS_SEED,
    LOCKED_ANALYSIS_SUBSET,
    build_azphewas_url,
    azphewas_geneview_url,
    load_official_seed_genes,
    repo_path,
    resolve_azphewas_snapshot,
    source_record,
    stable_record_hash,
    write_json,
)


STAGE_NAME = "azphewas_fetch_plan"
ENDPOINT_FAMILIES = ["glr", "vlr"]
DEFAULT_SNAPSHOT_ID = "clinical_analysis_v1_analysis_subset_probe"
DEFAULT_FETCH_SCOPE = "locked_10_gene_analysis_subset"
DEFAULT_DOWNSTREAM_ANALYSIS_LABEL = "locked_10_gene_analysis_subset"
DEFAULT_SOURCE_GENERATION = "fresh_fetch"
DEFAULT_FRESH_FETCH_OR_INHERITED = "fresh_fetch"
DEFAULT_REQUEST_STATUS = "planned"
EXPECTED_GENE_COUNT = len(LOCKED_ANALYSIS_SUBSET)
DEFAULT_SNAPSHOT_ROOT = "artifacts/source/clinical_analysis_v1/azphewas/{snapshot_id}"
DEFAULT_PLAN_OUT = "{snapshot_root}/fetch_plan.csv"
DEFAULT_MANIFEST_OUT = "{snapshot_root}/fetch_plan.manifest.json"
DEFAULT_SEED_FALLBACK = (
    "workflow/clinical_analysis/seeds/acmg_sf_v32_official_gene_list_seed.csv"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build the official-gene AZ PheWAS fetch plan for a locked snapshot."
    )
    parser.add_argument("--official-seed-csv", default=str(DEFAULT_CLINICAL_ANALYSIS_SEED))
    parser.add_argument("--snapshot-id", default=DEFAULT_SNAPSHOT_ID)
    parser.add_argument("--traits-type", default=DEFAULT_AZPHEWAS_TRAITS)
    parser.add_argument("--base-url", default=AZPHEWAS_BASE_URL)
    parser.add_argument(
        "--snapshot-root",
        default=DEFAULT_SNAPSHOT_ROOT,
        help="Snapshot output root (supports {snapshot_id})",
    )
    parser.add_argument("--plan-out", default=DEFAULT_PLAN_OUT)
    parser.add_argument("--manifest-out", default=DEFAULT_MANIFEST_OUT)
    parser.add_argument("--fetch-scope", default=DEFAULT_FETCH_SCOPE)
    parser.add_argument("--downstream-analysis-label", default=DEFAULT_DOWNSTREAM_ANALYSIS_LABEL)
    parser.add_argument("--source-generation", default=DEFAULT_SOURCE_GENERATION)
    parser.add_argument("--fresh-fetch-or-inherited", default=DEFAULT_FRESH_FETCH_OR_INHERITED)
    parser.add_argument(
        "--dry-run",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Compatibility no-op: the planner never calls the AZ PheWAS API.",
    )
    return parser.parse_args()


def _resolve_path(value: str, snapshot_id: str, snapshot_root: str) -> str:
    return str(value.format(snapshot_id=snapshot_id, snapshot_root=snapshot_root))


def build_plan(args: argparse.Namespace) -> pd.DataFrame:
    traits_type = str(getattr(args, "traits_type", DEFAULT_AZPHEWAS_TRAITS) or DEFAULT_AZPHEWAS_TRAITS).strip().lower()
    snapshot_id = str(getattr(args, "snapshot_id", DEFAULT_SNAPSHOT_ID) or DEFAULT_SNAPSHOT_ID).strip()
    dataset_id = resolve_azphewas_snapshot(snapshot_id)
    seed_genes = set(load_official_seed_genes(args.official_seed_csv))
    genes = sorted(seed_genes & LOCKED_ANALYSIS_SUBSET)
    missing = sorted(LOCKED_ANALYSIS_SUBSET - seed_genes)
    if missing:
        raise SystemExit(f"official seed is missing locked analysis genes: {', '.join(missing)}")
    if len(genes) != EXPECTED_GENE_COUNT:
        raise SystemExit(
            f"locked analysis subset did not resolve to {EXPECTED_GENE_COUNT} unique genes: "
            f"total={len(genes)} unique={len(set(genes))}"
        )

    fetch_scope = str(getattr(args, "fetch_scope", DEFAULT_FETCH_SCOPE) or DEFAULT_FETCH_SCOPE)
    downstream_analysis_label = str(
        getattr(args, "downstream_analysis_label", DEFAULT_DOWNSTREAM_ANALYSIS_LABEL)
        or DEFAULT_DOWNSTREAM_ANALYSIS_LABEL
    )
    source_generation = str(getattr(args, "source_generation", DEFAULT_SOURCE_GENERATION) or DEFAULT_SOURCE_GENERATION)
    fresh_fetch_or_inherited = str(
        getattr(args, "fresh_fetch_or_inherited", DEFAULT_FRESH_FETCH_OR_INHERITED)
        or DEFAULT_FRESH_FETCH_OR_INHERITED
    )
    base_url = str(getattr(args, "base_url", AZPHEWAS_BASE_URL) or AZPHEWAS_BASE_URL).rstrip("/")

    rows: list[dict[str, str]] = []
    for gene in genes:
        for family in ENDPOINT_FAMILIES:
            request_id = stable_record_hash([snapshot_id, gene, family, traits_type])[:20]
            endpoint_url, query = build_azphewas_url(
                base_url=base_url,
                family=family,
                dataset_id=dataset_id,
                gene=gene,
                traits_type=traits_type,
            )
            portal_url = azphewas_geneview_url(
                base_url=base_url,
                family=family,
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
                    "endpoint_family": family,
                    "traits_type": traits_type,
                    "downstream_analysis_label": downstream_analysis_label,
                    "fetch_scope": fetch_scope,
                    "source_generation": source_generation,
                    "fresh_fetch_or_inherited": fresh_fetch_or_inherited,
                    "endpoint_url": endpoint_url,
                    "portal_url": portal_url,
                    "request_params": json.dumps(dict(query), sort_keys=True),
                    "model_ids": "[]",
                    "model_names": "[]",
                    "request_status": DEFAULT_REQUEST_STATUS,
                    "status": DEFAULT_REQUEST_STATUS,
                    "expected_gene_count": EXPECTED_GENE_COUNT,
                    "expected_endpoint_families": json.dumps(ENDPOINT_FAMILIES, sort_keys=True),
                    "dry_run": True,
                }
            )
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    return frame.sort_values(["official_acmg_sf_v32_gene", "endpoint_family"]).reset_index(drop=True)


def _resolved_seed_path(value: str | Path) -> Path:
    candidate = repo_path(value)
    if candidate.exists():
        return candidate
    fallback = repo_path(DEFAULT_SEED_FALLBACK)
    if fallback.exists():
        return fallback
    return candidate


def _manifest_payload(
    plan: pd.DataFrame,
    args: argparse.Namespace,
    snapshot_root: str,
    plan_out: Path,
) -> dict:
    seed_path = _resolved_seed_path(args.official_seed_csv)
    return {
        "stage": STAGE_NAME,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "snapshot_id": str(args.snapshot_id),
        "resolved_dataset_id": resolve_azphewas_snapshot(str(args.snapshot_id)),
        "traits_type": str(args.traits_type or DEFAULT_AZPHEWAS_TRAITS).strip().lower(),
        "endpoint_families": ENDPOINT_FAMILIES,
        "expected_gene_count": EXPECTED_GENE_COUNT,
        "expected_request_count": EXPECTED_GENE_COUNT * len(ENDPOINT_FAMILIES),
        "rows": int(len(plan)),
        "genes": int(plan["official_acmg_sf_v32_gene"].nunique()) if not plan.empty else 0,
        "endpoint_family_counts": {
            str(family): int(count)
            for family, count in plan["endpoint_family"].value_counts().sort_index().items()
        } if not plan.empty else {},
        "dry_run": bool(getattr(args, "dry_run", True)),
        "source_seed": str(seed_path),
        "plan_out": str(plan_out),
        "sources": [
            {"path": seed_path.as_posix(), "status": "source", **source_record(seed_path)},
        ],
        "outputs": {
            "snapshot_root": snapshot_root,
            "manifest_json": _resolve_path(args.manifest_out, snapshot_id=args.snapshot_id, snapshot_root=snapshot_root),
            "plan_csv": _resolve_path(args.plan_out, snapshot_id=args.snapshot_id, snapshot_root=snapshot_root),
        },
        "selection": {
            "fetch_scope": str(args.fetch_scope or DEFAULT_FETCH_SCOPE),
            "downstream_analysis_label": str(args.downstream_analysis_label or DEFAULT_DOWNSTREAM_ANALYSIS_LABEL),
            "source_generation": str(args.source_generation or DEFAULT_SOURCE_GENERATION),
            "fresh_fetch_or_inherited": str(args.fresh_fetch_or_inherited or DEFAULT_FRESH_FETCH_OR_INHERITED),
        },
    }


def main() -> None:
    args = parse_args()
    snapshot_root = str(args.snapshot_root)
    plan_out = Path(_resolve_path(args.plan_out, snapshot_id=args.snapshot_id, snapshot_root=snapshot_root))
    manifest_out = Path(_resolve_path(args.manifest_out, snapshot_id=args.snapshot_id, snapshot_root=snapshot_root))
    plan = build_plan(args)
    if plan.empty:
        raise SystemExit("no rows generated by fetch-plan builder")

    plan_out.parent.mkdir(parents=True, exist_ok=True)
    plan.to_csv(plan_out, index=False)

    write_json(manifest_out, _manifest_payload(plan, args, snapshot_root, plan_out))


if __name__ == "__main__":
    main()
