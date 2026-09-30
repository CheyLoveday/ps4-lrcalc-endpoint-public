#!/usr/bin/env python3
"""Build the Stage 8 v2 anchor table from admissible mechanisms + x_g sources.

Joins config/stage8/admissible_mechanisms.yaml with config/stage8/x_g_sources.yaml
to produce artifacts/source/stage8_anchor_table_v2.csv. Each row is a
(gene, mechanism_class, scored_variant_class, anchor_disease_family) tuple
that has both an admissible-mechanism declaration and a published x_g source.

Tuples without a clean x_g source are EXCLUDED with a documented reason.
PS4-disabled genes (per VCEP) are EXCLUDED with a documented reason.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml


COLUMNS = [
    "anchor_key", "gene", "mechanism_class", "scored_variant_class",
    "anchor_disease_family", "x_g", "x_g_CI_lo", "x_g_CI_hi",
    "ps4_threshold_convention", "vcep", "cspec_url", "cspec_version",
    "source_pmid", "source_doi", "provenance_study", "match_quality",
    "domain_constraint", "caveat", "freeze_date", "checksum",
]


def sha256_short(values: list[str]) -> str:
    raw = "|".join(values).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--admissible", required=True, type=Path,
        help="config/stage8/admissible_mechanisms.yaml",
    )
    parser.add_argument(
        "--x-g-sources", required=True, type=Path,
        help="config/stage8/x_g_sources.yaml",
    )
    parser.add_argument(
        "--phenotype-lock", required=True, type=Path,
        help="config/stage8/phenotype_lock.yaml",
    )
    parser.add_argument(
        "--out-csv", required=True, type=Path,
        help="output anchor table CSV path",
    )
    parser.add_argument(
        "--out-manifest", required=True, type=Path,
        help="output manifest JSON path",
    )
    parser.add_argument(
        "--out-exclusions", required=True, type=Path,
        help="output exclusions JSON path (tuples dropped with reason)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    admissible = yaml.safe_load(args.admissible.read_text(encoding="utf-8"))
    x_g_sources = yaml.safe_load(args.x_g_sources.read_text(encoding="utf-8"))
    phenotype_lock = yaml.safe_load(args.phenotype_lock.read_text(encoding="utf-8"))

    threshold_conventions = x_g_sources.get("threshold_conventions", {})
    rows: list[dict] = []
    exclusions: list[dict] = []
    today = datetime.now(timezone.utc).date().isoformat()

    for source_key, entry in x_g_sources.items():
        if source_key == "threshold_conventions":
            continue
        if not isinstance(entry, dict):
            continue

        gene = entry.get("gene")
        scored = entry.get("scored_variant_class")
        anchor_disease = entry.get("anchor_disease")

        if not entry.get("use_for_x_g", False):
            exclusions.append(
                {
                    "source_key": source_key,
                    "gene": gene,
                    "scored_variant_class": scored,
                    "anchor_disease": anchor_disease,
                    "reason": entry.get("exclusion_reason")
                              or entry.get("caveat")
                              or "use_for_x_g flag false",
                }
            )
            continue

        gene_admissible = admissible.get(gene, {})
        if not gene_admissible.get("ps4_eligible", False):
            exclusions.append(
                {
                    "source_key": source_key,
                    "gene": gene,
                    "scored_variant_class": scored,
                    "anchor_disease": anchor_disease,
                    "reason": (
                        f"PS4 disabled per VCEP: "
                        f"{gene_admissible.get('ps4_disabled_reason', 'no reason given')}"
                    ),
                }
            )
            continue

        # locate matching admissible class
        matched_class = next(
            (c for c in gene_admissible.get("admissible_classes", [])
             if c.get("scored_variant_class") == scored),
            None,
        )
        if matched_class is None:
            exclusions.append(
                {
                    "source_key": source_key,
                    "gene": gene,
                    "scored_variant_class": scored,
                    "anchor_disease": anchor_disease,
                    "reason": (
                        f"no admissible class with scored_variant_class={scored} "
                        f"for {gene}"
                    ),
                }
            )
            continue

        # Locate matching phenotype lock entry by gene + disease family
        matched_phenotype_key = next(
            (
                key for key, pheno in phenotype_lock.items()
                if isinstance(pheno, dict)
                and pheno.get("gene") == gene
                and (
                    anchor_disease in pheno.get("anchor_disease_family", "")
                    or pheno.get("anchor_disease_family", "").startswith(
                        anchor_disease.split("_")[0]
                    )
                )
            ),
            None,
        )

        x_g = entry.get("or_central")
        ci_lo = entry.get("ci_low")
        ci_hi = entry.get("ci_high")
        convention = entry.get("ps4_threshold_convention", "")
        if convention and convention not in threshold_conventions:
            exclusions.append(
                {
                    "source_key": source_key,
                    "gene": gene,
                    "scored_variant_class": scored,
                    "anchor_disease": anchor_disease,
                    "reason": f"unknown threshold_convention: {convention}",
                }
            )
            continue

        anchor_key_components = [
            gene, str(matched_class.get("mechanism_class")), scored,
            anchor_disease, str(x_g),
        ]
        anchor_key = f"anchor_{sha256_short(anchor_key_components)[:20]}"
        checksum = sha256_short(anchor_key_components + [
            today,
            entry.get("source", ""),
            str(entry.get("source_pmid", "")),
        ])

        row = {
            "anchor_key": anchor_key,
            "gene": gene,
            "mechanism_class": matched_class.get("mechanism_class", ""),
            "scored_variant_class": scored,
            "anchor_disease_family": anchor_disease,
            "x_g": x_g,
            "x_g_CI_lo": ci_lo,
            "x_g_CI_hi": ci_hi,
            "ps4_threshold_convention": convention,
            "vcep": gene_admissible.get("vcep", ""),
            "cspec_url": gene_admissible.get("cspec_url") or "",
            "cspec_version": gene_admissible.get("cspec_version") or "",
            "source_pmid": entry.get("source_pmid", ""),
            "source_doi": entry.get("source_doi", "") or "",
            "provenance_study": entry.get("source", ""),
            "match_quality": entry.get("match_quality", ""),
            "domain_constraint": (
                entry.get("domain_constraint")
                or matched_class.get("domain_constraint", "")
                or ""
            ),
            "caveat": entry.get("caveat") or "",
            "freeze_date": today,
            "checksum": checksum,
        }
        rows.append(row)

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.out_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    manifest = {
        "schema_id": "stage8_anchor_table_v2",
        "rows": len(rows),
        "exclusions": len(exclusions),
        "freeze_date": today,
        "sources": {
            "admissible_mechanisms": str(args.admissible),
            "x_g_sources": str(args.x_g_sources),
            "phenotype_lock": str(args.phenotype_lock),
        },
        "ps4_eligible_genes": sorted({
            row["gene"] for row in rows
        }),
        "covered_disease_families": sorted({
            row["anchor_disease_family"] for row in rows
        }),
    }
    args.out_manifest.parent.mkdir(parents=True, exist_ok=True)
    args.out_manifest.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )

    args.out_exclusions.parent.mkdir(parents=True, exist_ok=True)
    args.out_exclusions.write_text(
        json.dumps({"exclusions": exclusions}, indent=2, sort_keys=True) + "\n"
    )

    print(f"anchor table v2 rows: {len(rows)}")
    print(f"exclusions: {len(exclusions)}")
    print(f"PS4-eligible genes: {sorted({r['gene'] for r in rows})}")


if __name__ == "__main__":
    main()
