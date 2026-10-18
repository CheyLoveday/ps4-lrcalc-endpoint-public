#!/usr/bin/env python3
"""Download a frozen ClinVar release and emit a 15-gene panel CSV with manifest.

Stage 8 ClinVar snapshot fetcher. Downloads the dated GRCh38 VCF and the
variant_summary tab-delimited table from NCBI ClinVar FTP, sha256-pins both,
filters to the Stage 8 gene panel, and emits a normalised CSV joinable to the
AZ PheWAS variant pool by chr-pos-ref-alt.

Output: artifacts/source/clinvar_<release_date>/{
    clinvar_<date>.vcf.gz,
    variant_summary_<date>.txt.gz,
    clinvar_panel.csv,
    manifest.json,
}
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PANEL = [
    "ATM", "BRCA1", "BRCA2", "CHEK2", "DSP", "LMNA", "MLH1", "MSH2",
    "MSH6", "MYBPC3", "MYH7", "PALB2", "PKP2", "PMS2", "TTN",
]
FTP_ROOT = "https://ftp.ncbi.nlm.nih.gov/pub/clinvar"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, dest: Path, retries: int = 3) -> None:
    import httpx
    for attempt in range(1, retries + 1):
        try:
            with httpx.stream(
                "GET", url, timeout=120.0, follow_redirects=True
            ) as response:
                response.raise_for_status()
                with dest.open("wb") as fh:
                    for chunk in response.iter_bytes(1 << 20):
                        fh.write(chunk)
            return
        except Exception as exc:  # noqa: BLE001
            if attempt == retries:
                raise SystemExit(f"download failed for {url}: {exc}")


def filter_variant_summary(
    raw_path: Path, panel: list[str], assembly: str
) -> "pandas.DataFrame":
    import pandas as pd

    rows = pd.read_csv(
        raw_path, sep="\t", compression="gzip", dtype=str, low_memory=False
    )
    return rows[
        (rows["Assembly"] == assembly) & (rows["GeneSymbol"].isin(panel))
    ].copy()


def filter_vcf(raw_path: Path, panel: list[str]) -> "pandas.DataFrame":
    import pandas as pd
    import pysam

    panel_set = set(panel)
    records: list[dict] = []
    with pysam.VariantFile(str(raw_path)) as vcf:
        for record in vcf:
            gene_field = record.info.get("GENEINFO", "") or ""
            genes = {pair.split(":")[0] for pair in gene_field.split("|") if pair}
            if not (genes & panel_set):
                continue
            records.append(
                {
                    "chrom": str(record.chrom),
                    "pos": int(record.pos),
                    "ref": record.ref,
                    "alt": record.alts[0] if record.alts else "",
                    "vcv_id": str(record.id) if record.id else "",
                    "allele_id": record.info.get("ALLELEID", ""),
                    "hgvs_g": record.info.get("CLNHGVS", ""),
                    "clnsig_vcf": "|".join(record.info.get("CLNSIG", []) or []),
                    "clnsigconf_vcf": "|".join(
                        record.info.get("CLNSIGCONF", []) or []
                    ),
                    "review_status_vcf": "|".join(
                        record.info.get("CLNREVSTAT", []) or []
                    ),
                    "variant_type_vcf": record.info.get("CLNVC", ""),
                    "condition_names_vcf": "|".join(
                        record.info.get("CLNDN", []) or []
                    ),
                    "condition_db_ids_vcf": "|".join(
                        record.info.get("CLNDISDB", []) or []
                    ),
                }
            )
    return pd.DataFrame(records)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--release-date", required=True,
        help="YYYYMMDD of the dated ClinVar VCF (first Thursday of month)",
    )
    parser.add_argument(
        "--out-dir", required=True, type=Path,
        help="parent directory; snapshot is written to <out-dir>/clinvar_<date>/",
    )
    parser.add_argument(
        "--assembly", default="GRCh38", choices=["GRCh38"],
    )
    return parser.parse_args()


def main() -> None:
    import pandas as pd

    args = parse_args()
    release_date = args.release_date
    snapshot_dir = args.out_dir / f"clinvar_{release_date}"
    snapshot_dir.mkdir(parents=True, exist_ok=True)

    sources = [
        (
            f"{FTP_ROOT}/vcf_{args.assembly}/clinvar_{release_date}.vcf.gz",
            snapshot_dir / f"clinvar_{release_date}.vcf.gz",
        ),
        (
            f"{FTP_ROOT}/vcf_{args.assembly}/clinvar_{release_date}.vcf.gz.md5",
            snapshot_dir / f"clinvar_{release_date}.vcf.gz.md5",
        ),
        (
            f"{FTP_ROOT}/vcf_{args.assembly}/clinvar_{release_date}.vcf.gz.tbi",
            snapshot_dir / f"clinvar_{release_date}.vcf.gz.tbi",
        ),
        (
            f"{FTP_ROOT}/tab_delimited/variant_summary.txt.gz",
            snapshot_dir / f"variant_summary_{release_date}.txt.gz",
        ),
        (
            f"{FTP_ROOT}/tab_delimited/variant_summary.txt.gz.md5",
            snapshot_dir / f"variant_summary_{release_date}.txt.gz.md5",
        ),
    ]

    for url, dest in sources:
        download(url, dest)

    vs = filter_variant_summary(
        snapshot_dir / f"variant_summary_{release_date}.txt.gz",
        PANEL,
        args.assembly,
    )
    vcf = filter_vcf(snapshot_dir / f"clinvar_{release_date}.vcf.gz", PANEL)

    panel = vs.merge(
        vcf, left_on="VariationID", right_on="vcv_id",
        how="outer", indicator=True,
    )
    panel.to_csv(snapshot_dir / "clinvar_panel.csv", index=False)

    manifest = {
        "release_date": f"{release_date[:4]}-{release_date[4:6]}-{release_date[6:]}",
        "assembly": args.assembly,
        "panel_genes": PANEL,
        "fetched_utc": datetime.now(timezone.utc).isoformat(),
        "fetcher": "scripts/heavy/stage8/fetch_clinvar_snapshot.py",
        "sources": [
            {
                "url": url,
                "filename": dest.name,
                "sha256": sha256_file(dest),
                "bytes": dest.stat().st_size,
            }
            for url, dest in sources
        ],
        "rows_kept_after_panel_filter": int(len(panel)),
        "vs_rows_kept": int(len(vs)),
        "vcf_rows_kept": int(len(vcf)),
    }
    (snapshot_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )
    print(f"snapshot written to {snapshot_dir}")
    print(f"panel rows: {len(panel)}")


if __name__ == "__main__":
    main()
