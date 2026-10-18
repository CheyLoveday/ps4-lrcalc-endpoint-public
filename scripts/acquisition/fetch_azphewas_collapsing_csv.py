#!/usr/bin/env python3
"""Fetch AZ PheWAS gene-centric collapsing-analysis CSVs in parallel.

This hits the same endpoint that the portal's "Download CSV" button triggers
on the Gene page, producing rows of (phenotype, ancestry, collapsing model, OR,
p-value, carrier counts, OR CI). One CSV per gene, matches the format of the
uploaded BRCA2_binary_*.csv reference file.

Usage:
    uv run python scripts/fetch_azphewas_collapsing_csv.py \
        --output-dir artifacts/source/azphewas_collapsing_csv \
        --genes BRCA1,BRCA2,DSP,LMNA,MYBPC3,MYH7,PKP2

If the portal rejects the default URL template, pass --url-template with the
exact pattern observed in the browser's network tab, e.g.
    --url-template 'https://azphewas.com/api/collapsing/v1/{dataset}/gene/{gene}/csv?traits_type={traits_type}'

DEPRECATED 2026-04-23: use ``scripts/fetch_azphewas_collapsing_csv_v2.py``
instead. The v1 candidate URL templates below were guesses that the
azphewas.com portal no longer serves (the `/api/collapsing/...` endpoint
returns 404); v2 uses the correct `/api/glr/v1/.../associations/...` path
with repeated `collapsing_model_ids=X&collapsing_model_ids=Y` query params.
All 19 on-disk ``<GENE>_binary_500kWGS_AZPheWAS.csv`` files under
``artifacts/source/azphewas_collapsing_csv/`` were produced by v2.
This file is kept for git history only; do not run it.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_DATASET = "6319c068-fd59-46d8-85ee-82d82482eb14"  # UKB 470k WGS, inferred from raw_json URLs
DEFAULT_BASE = "https://azphewas.com"
DEFAULT_TRAITS = "binary"
DEFAULT_GENES = "BRCA1,BRCA2,DSP,LMNA,MYBPC3,MYH7,PKP2"

# Candidate URL templates, tried in order. The portal's CSV export endpoint is
# not publicly documented; these are the three most-likely shapes based on the
# known variant-level endpoint and the uploaded CSV filename pattern.
CANDIDATE_TEMPLATES: tuple[str, ...] = (
    "{base}/api/collapsing/v1/{dataset}/gene/{gene}/csv?traits_type={traits_type}",
    "{base}/api/vlr/v1/{dataset}/gene/{gene}/collapsing/{traits_type}/csv",
    "{base}/api/vlr/v1/{dataset}/gene/{gene}/associations/{traits_type}/csv",
    "{base}/download/gene/{gene}/{traits_type}",
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-url", default=DEFAULT_BASE)
    p.add_argument("--dataset-id", default=DEFAULT_DATASET)
    p.add_argument("--traits-type", default=DEFAULT_TRAITS)
    p.add_argument("--genes", default=DEFAULT_GENES)
    p.add_argument("--output-dir", type=Path,
                   default=Path("artifacts/source/azphewas_collapsing_csv"))
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--timeout", type=int, default=90)
    p.add_argument("--retries", type=int, default=3)
    p.add_argument("--url-template", default=None,
                   help="Explicit URL template with {base}, {dataset}, {gene}, {traits_type} placeholders.")
    return p.parse_args()


def http_get(url: str, timeout: int) -> bytes:
    req = Request(url, headers={
        "Accept": "text/csv, application/csv, */*",
        "User-Agent": "ps4lr-refutation/collapsing-csv",
    })
    with urlopen(req, timeout=timeout) as r:
        return r.read()


def looks_like_csv(body: bytes) -> bool:
    head = body[:512].decode("utf-8", errors="replace").lower()
    return ("phenotype" in head and "collapsing model" in head) or head.startswith("phenotype,")


def fetch_gene(gene: str, templates: tuple[str, ...], args: argparse.Namespace,
               out_dir: Path) -> dict:
    last_err: str | None = None
    last_url: str | None = None
    for tpl in templates:
        url = tpl.format(base=args.base_url.rstrip("/"),
                         dataset=args.dataset_id,
                         gene=gene,
                         traits_type=args.traits_type)
        last_url = url
        for attempt in range(args.retries):
            try:
                body = http_get(url, args.timeout)
                if not looks_like_csv(body):
                    last_err = f"non-CSV body ({len(body)} bytes) from {url}"
                    break
                stamp = datetime.now(timezone.utc).strftime("%m%dT%H%M%SZ")
                out = out_dir / f"{gene}_{args.traits_type}_{stamp}_AZ_PheWAS_Portal.csv"
                out.write_bytes(body)
                return {"gene": gene, "url": url, "path": str(out), "bytes": len(body),
                        "rows": body.count(b"\n") - 1}
            except HTTPError as e:
                last_err = f"HTTP {e.code} from {url}"
                if e.code in (404, 410):
                    break  # try next template
                time.sleep(1.5 ** attempt)
            except (URLError, TimeoutError) as e:
                last_err = f"{type(e).__name__}: {e} from {url}"
                time.sleep(1.5 ** attempt)
    return {"gene": gene, "url": last_url, "error": last_err}


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    genes = [g.strip().upper() for g in args.genes.split(",") if g.strip()]
    templates = (args.url_template,) if args.url_template else CANDIDATE_TEMPLATES

    results: list[dict] = []
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {ex.submit(fetch_gene, g, templates, args, args.output_dir): g
                   for g in genes}
        for fut in cf.as_completed(futures):
            r = fut.result()
            results.append(r)
            if "error" in r:
                print(f"  [FAIL] {r['gene']}: {r['error']}", file=sys.stderr)
            else:
                print(f"  [OK]   {r['gene']}: {r['rows']} rows -> {r['path']}")

    ok = [r for r in results if "error" not in r]
    fail = [r for r in results if "error" in r]
    print(f"\nDone. {len(ok)}/{len(results)} succeeded; {len(fail)} failed.")
    manifest = args.output_dir / "fetch_manifest.json"
    import json
    manifest.write_text(json.dumps({
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "base_url": args.base_url,
        "dataset_id": args.dataset_id,
        "traits_type": args.traits_type,
        "genes": genes,
        "results": results,
    }, indent=2, sort_keys=True) + "\n")
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
