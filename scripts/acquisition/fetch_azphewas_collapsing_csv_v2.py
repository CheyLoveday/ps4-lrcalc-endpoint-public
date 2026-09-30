#!/usr/bin/env python3
"""Fetch AZ PheWAS gene-centric collapsing-analysis data and write to CSV.

KEY FIX vs original: collapsing_model_ids must be passed as REPEATED query
parameters (e.g. ?collapsing_model_ids=X&collapsing_model_ids=Y), NOT
comma-separated. The server treats a comma-separated value as a single
unrecognised ID and returns 404.

Usage:
    uv run python fetch_azphewas_collapsing_csv_v2.py \\
        --output-dir artifacts/source/azphewas_collapsing_csv \\
        --genes BRCA1,BRCA2,DSP,LMNA,MYBPC3,MYH7,PKP2
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = "https://azphewas.com"

DATASETS = {
    "500k": "6319c068-fd59-46d8-85ee-82d82482eb14",
    "470k": "ba08a93f-501e-44e6-a332-98ce2f852279",
}

DEFAULT_VERSION = "500k"
DEFAULT_TRAITS = "binary"
DEFAULT_GENES = "BRCA1,BRCA2,DSP,LMNA,MYBPC3,MYH7,PKP2"

FIELDNAMES = [
    "gene", "traits_type", "phenotype_id", "phenotype_name",
    "category_name", "category_short_name", "ancestry",
    "collapsing_model", "p_value", "samples",
    "cases", "controls", "case_frequency", "control_frequency",
    "odds_ratio", "odds_ratio_lci", "odds_ratio_uci",
    "n_cases_with_qv", "n_controls_with_qv",
]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", default=DEFAULT_VERSION, choices=list(DATASETS))
    p.add_argument("--traits-type", default=DEFAULT_TRAITS,
                   choices=["binary", "continuous", "both"])
    p.add_argument("--genes", default=DEFAULT_GENES)
    p.add_argument("--output-dir", type=Path,
                   default=Path("artifacts/source/azphewas_collapsing_csv"))
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--retries", type=int, default=3)
    return p.parse_args()


HEADERS = {
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
    "Origin": BASE,
    "Referer": BASE + "/",
}


def http_get_json(url: str, timeout: int) -> dict:
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get_gene_model_ids(version_id: str, timeout: int) -> tuple[list[str], dict[str, str]]:
    """Returns (id_list, id_to_name_map) for gene-level collapsing models."""
    url = f"{BASE}/api/datasets/v1/{version_id}/collapsing_models"
    data = http_get_json(url, timeout)
    models = [m for m in data.get("data", []) if m.get("kind") == "gene_level"]
    ids = [m["id"] for m in models]
    names = {m["id"]: m["name"] for m in models}
    return ids, names


def build_url(version_id: str, gene: str, traits_type: str, model_ids: list[str]) -> str:
    # CRITICAL: repeated params, not comma-separated
    base = f"{BASE}/api/glr/v1/{version_id}/gene/{gene}/associations/{traits_type}"
    qs = "&".join(f"collapsing_model_ids={mid}" for mid in model_ids)
    return f"{base}?{qs}"


def associations_to_rows(gene: str, traits_type: str, data: dict,
                          id_to_name: dict[str, str]) -> list[dict]:
    rows = []
    for model_id, assocs in data.get("associations", {}).items():
        model_name = id_to_name.get(model_id, model_id)
        for a in assocs:
            stats = a.get("stats", {})
            rows.append({
                "gene": gene,
                "traits_type": traits_type,
                "phenotype_id": a.get("phenotype_id", ""),
                "phenotype_name": a.get("phenotype_name", ""),
                "category_name": a.get("category_name", ""),
                "category_short_name": a.get("category_short_name", ""),
                "ancestry": a.get("ancestry", ""),
                "collapsing_model": model_name,
                "p_value": a.get("pvalue", ""),
                "samples": a.get("samples", ""),
                "cases": stats.get("cases", ""),
                "controls": stats.get("controls", ""),
                "case_frequency": stats.get("case_frequency", ""),
                "control_frequency": stats.get("control_frequency", ""),
                "odds_ratio": stats.get("odds_ratio", ""),
                "odds_ratio_lci": stats.get("odds_ratio_lci", ""),
                "odds_ratio_uci": stats.get("odds_ratio_uci", ""),
                "n_cases_with_qv": stats.get("qv_cases", ""),
                "n_controls_with_qv": stats.get("qv_controls", ""),
            })
    return rows


def fetch_gene(gene: str, traits_type: str, version_id: str,
               model_ids: list[str], id_to_name: dict[str, str],
               timeout: int, retries: int, out_dir: Path) -> dict:
    url = build_url(version_id, gene, traits_type, model_ids)
    last_err = None
    for attempt in range(retries):
        try:
            data = http_get_json(url, timeout)
            inner = data.get("data", {})
            if isinstance(inner, dict) and "error" in inner:
                return {"gene": gene, "traits_type": traits_type, "url": url,
                        "error": inner["error"].get("message", "api error")}

            rows = associations_to_rows(gene, traits_type, inner, id_to_name)
            if not rows:
                return {"gene": gene, "traits_type": traits_type, "url": url,
                        "error": "empty associations"}

            out = out_dir / f"{gene}_{traits_type}_500kWGS_AZPheWAS.csv"
            with open(out, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
                writer.writeheader()
                writer.writerows(rows)

            return {"gene": gene, "traits_type": traits_type, "url": url,
                    "path": str(out), "rows": len(rows)}

        except HTTPError as e:
            last_err = f"HTTP {e.code}"
            if e.code in (404, 410): break
            time.sleep(1.5 ** attempt)
        except (URLError, TimeoutError) as e:
            last_err = str(e)
            time.sleep(1.5 ** attempt)
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
            break

    return {"gene": gene, "traits_type": traits_type, "url": url, "error": last_err}


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    version_id = DATASETS[args.version]
    genes = [g.strip().upper() for g in args.genes.split(",") if g.strip()]
    traits_list = (["binary", "continuous"] if args.traits_type == "both"
                   else [args.traits_type])

    print(f"Fetching collapsing model IDs for {args.version} ({version_id})...")
    model_ids, id_to_name = get_gene_model_ids(version_id, args.timeout)
    print(f"  {len(model_ids)} gene-level models: {list(id_to_name.values())}")

    tasks = [(g, t) for g in genes for t in traits_list]
    results: list[dict] = []

    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {
            ex.submit(fetch_gene, g, t, version_id, model_ids, id_to_name,
                      args.timeout, args.retries, args.output_dir): (g, t)
            for g, t in tasks
        }
        for fut in cf.as_completed(futures):
            r = fut.result()
            results.append(r)
            if "error" in r:
                print(f"  [FAIL] {r['gene']} {r['traits_type']}: {r['error']}", file=sys.stderr)
            else:
                print(f"  [OK]   {r['gene']} {r['traits_type']}: {r['rows']:,} rows -> {r['path']}")

    ok = [r for r in results if "error" not in r]
    fail = [r for r in results if "error" in r]
    print(f"\nDone. {len(ok)}/{len(results)} succeeded.")

    manifest = args.output_dir / "fetch_manifest.json"
    manifest.write_text(json.dumps({
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "version_id": version_id,
        "dataset_version": args.version,
        "collapsing_model_ids": model_ids,
        "collapsing_model_names": id_to_name,
        "genes": genes,
        "traits_types": traits_list,
        "results": results,
        "api_note": "collapsing_model_ids must be repeated params, not comma-separated",
    }, indent=2) + "\n")
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
