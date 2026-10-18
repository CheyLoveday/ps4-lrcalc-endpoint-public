#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

from scripts.clinical_analysis.common import (
    coerce_numeric,
    mechanism_from_mask,
    normalize_mask,
    optional_numeric,
    required_columns,
    selection_config,
    sha256_file,
    stable_record_hash,
    validate_required_columns,
    write_csv,
    write_table_manifest,
)


SCHEMA_ID = "anchor_table_frozen_v1"
OUTPUT_COLUMNS = [
    "anchor_key",
    "gene",
    "mechanism_class",
    "scored_variant_class",
    "phenotype_family",
    "x_g",
    "x_g_CI_lo",
    "x_g_CI_hi",
    "provenance_source",
    "provenance_study",
    "admissibility_rationale",
    "freeze_date",
    "checksum",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the locked Stage 2 independent anchor table.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--source-anchor-json")
    group.add_argument("--source-anchor-csv")
    parser.add_argument("--selection-config", default="artifacts/source/clinical_analysis_v1/selection_config.yaml")
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--manifest-out", required=True)
    parser.add_argument("--freeze-date", default="2026-04-27")
    parser.add_argument("--require-moi", default="AD")
    parser.add_argument("--one-anchor-per-join-key", action=argparse.BooleanOptionalAction, default=True)
    return parser.parse_args()


def _anchor_entries(path: Path, *, require_moi: str) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    entries: list[dict[str, Any]] = []
    for entry in data.get("entries", []):
        if require_moi and str(entry.get("moi", "")).upper() != require_moi.upper():
            continue
        anchor = entry.get("anchor") or {}
        if anchor.get("anchor_OR") is None:
            continue
        mask = normalize_mask(anchor.get("collapsing_model", ""))
        if not mask:
            continue
        provenance_study = "; ".join(
            str(value)
            for value in (
                entry.get("vcep_family"),
                entry.get("clingen_disease"),
                anchor.get("phenotype_clean") or anchor.get("phenotype"),
            )
            if value
        )
        phenotype_family = entry.get("vcep_family") or entry.get("clingen_disease") or anchor.get("anchor_key")
        row_basis = [
            entry.get("gene"),
            mask,
            phenotype_family,
            anchor.get("anchor_OR"),
            anchor.get("anchor_OR_LCI"),
            anchor.get("anchor_OR_UCI"),
            anchor.get("anchor_p"),
            anchor.get("phenotype_clean") or anchor.get("phenotype"),
        ]
        checksum = stable_record_hash(row_basis)
        entries.append(
            {
                "anchor_key": "anchor_" + checksum[:20],
                "gene": str(entry.get("gene", "")).upper(),
                "mechanism_class": mechanism_from_mask(mask),
                "scored_variant_class": mask,
                "phenotype_family": phenotype_family,
                "x_g": anchor.get("anchor_OR"),
                "x_g_CI_lo": anchor.get("anchor_OR_LCI"),
                "x_g_CI_hi": anchor.get("anchor_OR_UCI"),
                "anchor_p": anchor.get("anchor_p"),
                "provenance_source": "UKB_meta",
                "provenance_study": provenance_study,
                "admissibility_rationale": "Frozen independent candidate anchor imported from the declared anchor-source artifact.",
                "freeze_date": "",
                "checksum": checksum,
            }
        )
    return entries


def from_json(args: argparse.Namespace) -> pd.DataFrame:
    entries = _anchor_entries(Path(args.source_anchor_json), require_moi=args.require_moi)
    if not entries:
        raise SystemExit("source anchor JSON yielded no usable anchors")
    frame = pd.DataFrame(entries)
    frame["freeze_date"] = args.freeze_date
    return frame


def from_csv(args: argparse.Namespace) -> pd.DataFrame:
    frame = pd.read_csv(args.source_anchor_csv, dtype=str).fillna("")
    required = [
        "gene",
        "mechanism_class",
        "scored_variant_class",
        "phenotype_family",
        "x_g",
        "x_g_CI_lo",
        "x_g_CI_hi",
        "provenance_source",
        "provenance_study",
        "admissibility_rationale",
    ]
    validate_required_columns(frame, required, label="manual anchor source")
    if "anchor_key" not in frame.columns:
        frame["anchor_key"] = [
            "anchor_" + stable_record_hash([row.gene, row.mechanism_class, row.scored_variant_class, row.phenotype_family])[:20]
            for row in frame.itertuples(index=False)
        ]
    if "freeze_date" not in frame.columns:
        frame["freeze_date"] = args.freeze_date
    if "checksum" not in frame.columns:
        frame["checksum"] = [
            stable_record_hash([row.gene, row.mechanism_class, row.scored_variant_class, row.phenotype_family, row.x_g])
            for row in frame.itertuples(index=False)
        ]
    return frame


def finalize(frame: pd.DataFrame, args: argparse.Namespace) -> pd.DataFrame:
    frame = frame.copy()
    frame["gene"] = frame["gene"].astype(str).str.upper()
    frame["scored_variant_class"] = frame["scored_variant_class"].map(normalize_mask)
    frame["x_g"] = coerce_numeric(frame["x_g"], "x_g")
    frame["x_g_CI_lo"] = coerce_numeric(frame["x_g_CI_lo"], "x_g_CI_lo")
    frame["x_g_CI_hi"] = coerce_numeric(frame["x_g_CI_hi"], "x_g_CI_hi")
    frame["anchor_p"] = optional_numeric(frame["anchor_p"]) if "anchor_p" in frame.columns else float("inf")

    invalid = frame[(frame["x_g"] <= 1) | (frame["x_g_CI_lo"] > frame["x_g"]) | (frame["x_g"] > frame["x_g_CI_hi"])]
    if not invalid.empty:
        raise SystemExit(f"{len(invalid)} anchors violate x_g or CI invariants")

    if args.one_anchor_per_join_key:
        frame = (
            frame.sort_values(
                ["gene", "mechanism_class", "scored_variant_class", "anchor_p", "phenotype_family", "anchor_key"],
                na_position="last",
            )
            .groupby(["gene", "mechanism_class", "scored_variant_class"], as_index=False, sort=False)
            .head(1)
        )

    duplicates = frame.duplicated(["gene", "mechanism_class", "scored_variant_class", "phenotype_family"])
    if duplicates.any():
        dupes = frame.loc[duplicates, ["gene", "mechanism_class", "scored_variant_class", "phenotype_family"]]
        raise SystemExit(f"duplicate anchor primary keys: {dupes.head(5).to_dict(orient='records')}")

    return frame.sort_values(["gene", "mechanism_class", "scored_variant_class", "phenotype_family"])[OUTPUT_COLUMNS]


def main() -> None:
    args = parse_args()
    source = args.source_anchor_json or args.source_anchor_csv
    frame = from_json(args) if args.source_anchor_json else from_csv(args)
    out = finalize(frame, args)

    config = selection_config(args.selection_config)
    validate_required_columns(out, required_columns(config, SCHEMA_ID), label=SCHEMA_ID)
    write_csv(args.out_csv, out, OUTPUT_COLUMNS)
    write_table_manifest(
        table_path=args.out_csv,
        manifest_path=args.manifest_out,
        schema_id=SCHEMA_ID,
        stage="stage2_anchor_table",
        frame=out,
        sources=[args.selection_config, source],
        parameters={
            "freeze_date": args.freeze_date,
            "require_moi": args.require_moi,
            "one_anchor_per_join_key": args.one_anchor_per_join_key,
        },
        notes=[
            "Anchor rows must be frozen independently of the scored AZ row universe.",
            f"selection_config_sha256={sha256_file(args.selection_config)}",
        ],
    )


if __name__ == "__main__":
    main()
