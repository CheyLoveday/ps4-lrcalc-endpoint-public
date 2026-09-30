#!/usr/bin/env python3
# ruff: noqa: E402
"""Build a Stage 8 variant_id -> clinvar_status TSV from a frozen ClinVar VCF.

This creates the `--clinvar-status-tsv` input used by `score_stage8.py`.
Mapping key is exact variant coordinate parsed from AZ `variant_name`:
`chrom-pos-ref-alt`.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import sys
from typing import Any

import pandas as pd
import pysam

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.score_stage8 import normalize_clinvar_status
from scripts.pipeline_common import write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant-level", type=Path, required=True)
    parser.add_argument("--clinvar-vcf", type=Path, required=True)
    parser.add_argument("--output-tsv", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=None)
    return parser.parse_args()


def parse_variant_name(value: object) -> tuple[str, int, str, str] | None:
    text = str(value)
    parts = text.split("-", maxsplit=3)
    if len(parts) != 4:
        return None
    chrom = parts[0].replace("chr", "")
    try:
        pos = int(parts[1])
    except ValueError:
        return None
    ref = parts[2]
    alt = parts[3]
    if not chrom or not ref or not alt:
        return None
    return (chrom, pos, ref, alt)


def aggregate_status(statuses: list[str]) -> str:
    clean = [s for s in statuses if s and s != "no_entry"]
    if not clean:
        return "no_entry"
    bag = set(clean)
    if "P/LP" in bag and "B/LB" in bag:
        return "VUS"
    if "P/LP" in bag:
        return "P/LP"
    if "B/LB" in bag:
        return "B/LB"
    if "VUS" in bag:
        return "VUS"
    if "other" in bag:
        return "other"
    return sorted(bag)[0]


def load_variant_keys(variant_level_path: Path) -> tuple[pd.DataFrame, dict[tuple[str, int, str, str], list[str]]]:
    frame = pd.read_csv(
        variant_level_path,
        usecols=["variant_id", "variant_name", "gene"],
        low_memory=False,
    )
    frame = frame.dropna(subset=["variant_id", "variant_name"]).copy()
    frame["variant_id"] = frame["variant_id"].astype(str)
    frame["variant_key"] = frame["variant_name"].apply(parse_variant_name)
    frame = frame[frame["variant_key"].notna()].copy()
    frame = frame.sort_values(["variant_id", "variant_name", "gene"], kind="mergesort")
    frame = frame.drop_duplicates("variant_id", keep="first")

    coord_to_ids: dict[tuple[str, int, str, str], list[str]] = defaultdict(list)
    for variant_id, key in zip(frame["variant_id"], frame["variant_key"], strict=False):
        coord_to_ids[key].append(variant_id)
    return frame, coord_to_ids


def build_status_map(
    coord_to_ids: dict[tuple[str, int, str, str], list[str]],
    clinvar_vcf: Path,
) -> dict[str, str]:
    variant_statuses: dict[str, list[str]] = defaultdict(list)
    vcf = pysam.VariantFile(str(clinvar_vcf))
    for rec in vcf:
        clnsig_raw = rec.info.get("CLNSIG", ())
        clnsig_vals = [str(v).replace("_", " ") for v in clnsig_raw] if clnsig_raw else []
        normalized = [normalize_clinvar_status(v) for v in clnsig_vals]
        if not normalized:
            normalized = ["no_entry"]
        for alt in rec.alts or ():
            key = (str(rec.chrom).replace("chr", ""), int(rec.pos), rec.ref, str(alt))
            if key not in coord_to_ids:
                continue
            for variant_id in coord_to_ids[key]:
                variant_statuses[variant_id].extend(normalized)

    out: dict[str, str] = {}
    for variant_id, statuses in variant_statuses.items():
        out[variant_id] = aggregate_status(statuses)
    return out


def main() -> None:
    args = parse_args()
    variant_frame, coord_to_ids = load_variant_keys(args.variant_level)
    status_map = build_status_map(coord_to_ids, args.clinvar_vcf)

    out = variant_frame[["variant_id"]].copy()
    out["clinvar_status"] = out["variant_id"].map(status_map).fillna("no_entry")
    out = out.drop_duplicates("variant_id").sort_values("variant_id").reset_index(drop=True)

    args.output_tsv.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output_tsv, sep="\t", index=False)

    if args.manifest is not None:
        counts = out["clinvar_status"].value_counts(dropna=False).to_dict()
        payload: dict[str, Any] = {
            "variant_level": str(args.variant_level),
            "clinvar_vcf": str(args.clinvar_vcf),
            "output_tsv": str(args.output_tsv),
            "n_variant_ids_in_input": int(variant_frame["variant_id"].nunique()),
            "n_variant_ids_with_clinvar_match": int((out["clinvar_status"] != "no_entry").sum()),
            "clinvar_status_counts": {str(k): int(v) for k, v in counts.items()},
        }
        write_json(args.manifest, payload)


if __name__ == "__main__":
    main()
