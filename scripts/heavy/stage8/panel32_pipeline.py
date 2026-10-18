#!/usr/bin/env python3
# ruff: noqa: E402
"""Prepare and audit the locked Stage 8 panel32 AZ PheWAS bundle.

This script is deliberately conservative: it verifies the per-gene lock,
builds a schema-clean burden row universe only from GLR/collapsing-compatible
`gene_level.csv` files, concatenates all variant-level files, and emits a
phenotype-code candidate audit. It does not modify `dyads.yaml` or
`phenotype_lock.yaml`; full-panel scoring remains gated on that manual lock.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from typing import Any

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))


# Lock state — drop these four genes from panel32 (variant-style wide_export gene_level.csv
# files cannot serve as GLR burden inputs). Promoted 2026-05-05.
_PANEL32_DROPPED_GENES = frozenset({"GLA", "NF1", "JUP", "PKD1"})
_PANEL32_LOCKED_GENE_COUNT = 28


def _stage8_locked_yaml_paths() -> dict[str, Path]:
    return {
        "dyads": REPO_ROOT / "config" / "stage8" / "dyads.yaml",
        "anchor_policy": REPO_ROOT / "config" / "stage8" / "anchor_policy.yaml",
        "phenotype_lock": REPO_ROOT / "config" / "stage8" / "phenotype_lock.yaml",
    }


def _locked_dyads_gene_count() -> int:
    """Count gene keys in the locked dyads.yaml. Returns 0 if file missing/malformed."""
    path = _stage8_locked_yaml_paths()["dyads"]
    if not path.exists():
        return 0
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except yaml.YAMLError:
        return 0
    return sum(1 for k in data if not str(k).startswith("_"))


def _compute_lock_ready(glr_genes: list[str]) -> bool:
    """Lock is ready when locked dyads cover the GLR-compatible panel32 set."""
    locked_count = _locked_dyads_gene_count()
    panel_glr_set = set(glr_genes) - _PANEL32_DROPPED_GENES
    return locked_count >= len(panel_glr_set) and locked_count >= _PANEL32_LOCKED_GENE_COUNT


def _compute_lock_blockers(glr_genes: list[str]) -> list[str]:
    blockers: list[str] = []
    locked_count = _locked_dyads_gene_count()
    if locked_count == 0:
        blockers.append("config/stage8/dyads.yaml is missing or unreadable")
    elif locked_count < _PANEL32_LOCKED_GENE_COUNT:
        blockers.append(
            f"config/stage8/dyads.yaml has {locked_count} gene keys; "
            f"expected {_PANEL32_LOCKED_GENE_COUNT} for the panel32 lock"
        )
    panel_glr_set = set(glr_genes) - _PANEL32_DROPPED_GENES
    if not panel_glr_set:
        blockers.append("no GLR-compatible genes detected in panel manifest")
    # ClinVar overlay is post-lock work, not a lock blocker per se. Sex-strat is
    # intentionally not a blocker.
    return blockers

from scripts.clinical_analysis import normalize_row_universe as row_universe
from scripts.clinical_analysis.common import (
    required_columns,
    selection_config,
    sha256_file,
    stable_record_hash,
    validate_required_columns,
    write_csv,
    write_json,
    write_table_manifest,
)

GENE_LEVEL_REQUIRED = {
    "gene",
    "phenotype_id",
    "phenotype_name",
    "ancestry",
    "collapsing_model",
    "p_value",
    "cases",
    "controls",
    "odds_ratio",
    "odds_ratio_lci",
    "odds_ratio_uci",
    "n_cases_with_qv",
    "n_controls_with_qv",
}

VARIANT_LEVEL_REQUIRED = {
    "variant_id",
    "phenotype_id",
    "phenotype_name",
    "ancestry",
    "consequence_type",
    "no_cases",
    "no_controls",
    "no_ab_cases",
    "no_bb_cases",
    "no_ab_controls",
    "no_bb_controls",
    "odds_ratio",
    "odds_ratio_lci",
    "odds_ratio_uci",
    "pvalue",
}
VARIANT_GENE_ALIASES = ("gene", "official_acmg_sf_v32_gene", "gene_query", "triage_gene")

GENE_LEVEL_NUMERIC_COLUMNS = [
    "p_value",
    "cases",
    "controls",
    "odds_ratio",
    "odds_ratio_lci",
    "odds_ratio_uci",
    "n_cases_with_qv",
    "n_controls_with_qv",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/stage8/panel32_analysis.yaml"))
    parser.add_argument("--output-root", type=Path, default=Path("runs/stage8-panel32"))
    return parser.parse_args()


def load_config(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def read_panel_manifest(panel_root: Path) -> dict[str, Any]:
    path = panel_root / "panel_manifest.json"
    if not path.exists():
        raise SystemExit(f"panel manifest not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def classify_csv(
    path: Path,
    required: set[str],
    *,
    gene_alias_required: bool = False,
) -> tuple[bool, list[str], int]:
    header = pd.read_csv(path, nrows=0)
    columns = set(header.columns)
    missing = sorted(required.difference(columns))
    if gene_alias_required and not any(alias in columns for alias in VARIANT_GENE_ALIASES):
        missing.append("gene|official_acmg_sf_v32_gene|gene_query|triage_gene")
    rows = sum(1 for _ in path.open("r", encoding="utf-8")) - 1
    return not missing, missing, rows


def verify_and_classify(panel_root: Path, panel_manifest: dict[str, Any]) -> tuple[list[dict], list[dict]]:
    gene_records: list[dict] = []
    failures: list[dict] = []
    for entry in panel_manifest.get("genes", []):
        gene = str(entry["gene"]).upper()
        gene_manifest_path = panel_root / "by_gene" / gene / "manifest.json"
        if not gene_manifest_path.exists():
            failures.append({"gene": gene, "level": "manifest", "reason": "missing by_gene manifest"})
            continue
        gene_manifest = json.loads(gene_manifest_path.read_text(encoding="utf-8"))
        record: dict[str, Any] = {
            "gene": gene,
            "manifest": str(gene_manifest_path),
            "gene_level": {},
            "variant_level": {},
        }
        for level, required in (
            ("gene_level", GENE_LEVEL_REQUIRED),
            ("variant_level", VARIANT_LEVEL_REQUIRED),
        ):
            meta = gene_manifest[level]
            path = Path(meta["out_path"])
            if not path.exists():
                failures.append({"gene": gene, "level": level, "reason": f"missing file: {path}"})
                continue
            observed_sha = sha256_file(path)
            sha_ok = observed_sha == meta["sha256"]
            compatible, missing, observed_rows = classify_csv(
                path,
                required,
                gene_alias_required=(level == "variant_level"),
            )
            rows_ok = observed_rows == int(meta["rows"])
            record[level] = {
                "path": str(path),
                "source_label": meta.get("source_label", ""),
                "manifest_rows": int(meta["rows"]),
                "observed_rows": int(observed_rows),
                "manifest_sha256": meta["sha256"],
                "observed_sha256": observed_sha,
                "sha256_ok": sha_ok,
                "rows_ok": rows_ok,
                "schema_compatible": compatible,
                "missing_columns": missing,
            }
            if not sha_ok or not rows_ok:
                failures.append({
                    "gene": gene,
                    "level": level,
                    "reason": "sha256_or_row_count_mismatch",
                    "sha256_ok": sha_ok,
                    "rows_ok": rows_ok,
                })
        gene_records.append(record)
    return gene_records, failures


def write_contract(output_root: Path, config_path: Path, cfg: dict[str, Any], records: list[dict], failures: list[dict]) -> None:
    genes = [row["gene"] for row in records]
    glr_genes = [
        row["gene"] for row in records if row.get("gene_level", {}).get("schema_compatible")
    ]
    non_glr = [
        {
            "gene": row["gene"],
            "source_label": row.get("gene_level", {}).get("source_label", ""),
            "missing_columns": row.get("gene_level", {}).get("missing_columns", []),
        }
        for row in records
        if not row.get("gene_level", {}).get("schema_compatible")
    ]
    payload = {
        "config": str(config_path),
        "panel_root": cfg["panel_root"],
        "n_panel_genes": len(genes),
        "panel_genes": genes,
        "n_glr_compatible_genes": len(glr_genes),
        "glr_compatible_genes": glr_genes,
        "n_non_glr_gene_level_entries": len(non_glr),
        "non_glr_gene_level_entries": non_glr,
        "n_manifest_failures": len(failures),
        "manifest_failures": failures,
        # Lock state computed from on-disk YAML rather than hardcoded.
        # Drop set is the four genes with variant-style wide_export gene_level.csv that
        # cannot serve as GLR burden inputs (GLA/NF1/JUP/PKD1). Sex-strat is intentionally
        # NOT a blocker for autosomal late-onset cancer dyads — PS4 is allele-frequency
        # case-control and sex composition of controls does not change population allele
        # frequency for autosomal heritable variants. See feedback memory.
        "full_panel_stage8_scoring_ready": _compute_lock_ready(glr_genes),
        "full_panel_stage8_scoring_blockers": _compute_lock_blockers(glr_genes),
        "full_panel_stage8_locked_dropped_genes": ["GLA", "NF1", "JUP", "PKD1"],
        "full_panel_stage8_locked_panel_size": 28,
    }
    write_json(output_root / "audit" / "panel32_input_contract.json", payload)


def build_combined_variant(records: list[dict], output_root: Path) -> Path:
    paths = [
        Path(row["variant_level"]["path"])
        for row in records
        if row.get("variant_level", {}).get("schema_compatible")
    ]
    frames: list[pd.DataFrame] = []
    for path in paths:
        frame = pd.read_csv(path, low_memory=False)
        if "gene" not in frame.columns or frame["gene"].isna().all():
            for alias in VARIANT_GENE_ALIASES:
                if alias in frame.columns and not frame[alias].isna().all():
                    frame["gene"] = frame[alias].astype(str).str.upper()
                    break
        if "official_acmg_sf_v32_gene" not in frame.columns:
            frame["official_acmg_sf_v32_gene"] = frame["gene"].astype(str).str.upper()
        frame["panel32_source_file"] = str(path)
        frame["panel32_source_row"] = range(1, len(frame) + 1)
        frames.append(frame)
    combined = pd.concat(frames, ignore_index=True, sort=False)
    out = output_root / "inputs" / "panel32_variant_level.csv"
    write_csv(out, combined)
    write_table_manifest(
        table_path=out,
        manifest_path=output_root / "inputs" / "panel32_variant_level.manifest.json",
        schema_id="stage8_panel32_variant_level_concat_v1",
        stage="stage8_panel32_prepare",
        frame=combined,
        sources=paths,
        parameters={"source": "artifacts/source/azphewas_panel32/by_gene/*/variant_level.csv"},
    )
    return out


def build_row_universe(records: list[dict], output_root: Path, cfg: dict[str, Any]) -> Path:
    paths = [
        Path(row["gene_level"]["path"])
        for row in records
        if row.get("gene_level", {}).get("schema_compatible")
    ]
    raw = row_universe.read_sources(paths)
    numeric_ok = pd.Series([True] * len(raw), index=raw.index)
    for column in GENE_LEVEL_NUMERIC_COLUMNS:
        numeric_ok &= pd.to_numeric(raw[column], errors="coerce").notna()
    for column in ["gene", "phenotype_id", "phenotype_name", "ancestry", "collapsing_model"]:
        numeric_ok &= raw[column].astype(str).str.strip().ne("")
    drop_summary = (
        raw.loc[~numeric_ok]
        .groupby(["gene", "source_file"], dropna=False)
        .size()
        .reset_index(name="dropped_rows")
        .sort_values(["gene", "source_file"])
    )
    write_csv(output_root / "audit" / "panel32_row_universe_dropped_rows.csv", drop_summary)
    raw = raw.loc[numeric_ok].copy()
    if raw.empty:
        raise SystemExit("no GLR-compatible rows remain after numeric row-universe filtering")
    args = SimpleNamespace(
        primary_ancestry=str(cfg.get("primary_ancestry", "all")),
        row_source_type="registry_dyad",
        row_mode="all-rows",
        source_version=str(cfg.get("source_version", "azphewas_wgs_500k_panel32")),
        extraction_date=str(cfg.get("extraction_date", "2026-04-29")),
    )
    normalized = row_universe.normalize_gene_level(raw, args)
    out_frame = row_universe.finalize(normalized, args)
    sel_cfg = selection_config(cfg["selection_config"])
    validate_required_columns(
        out_frame,
        required_columns(sel_cfg, row_universe.SCHEMA_ID),
        label=row_universe.SCHEMA_ID,
    )
    out = output_root / "inputs" / "az_row_universe_panel32_glr.csv"
    write_csv(out, out_frame, row_universe.OUTPUT_COLUMNS)
    write_table_manifest(
        table_path=out,
        manifest_path=output_root / "inputs" / "az_row_universe_panel32_glr.manifest.json",
        schema_id=row_universe.SCHEMA_ID,
        stage="stage8_panel32_row_universe_extension",
        frame=out_frame,
        sources=[cfg["selection_config"], *paths],
        parameters={
            "primary_ancestry": args.primary_ancestry,
            "row_source_type": args.row_source_type,
            "row_mode": args.row_mode,
            "source_version": args.source_version,
            "extraction_date": args.extraction_date,
            "glr_compatible_gene_count": len(paths),
        },
        notes=[
            "Panel32 extension row universe built only from GLR/collapsing-compatible gene_level.csv files.",
            "Variant-style wide-export gene_level.csv entries are reported in panel32_input_contract.json and excluded from burden rows.",
            "Rows with missing OR/CI or count fields are excluded and counted in runs/stage8-panel32/audit/panel32_row_universe_dropped_rows.csv.",
        ],
    )
    return out


SOURCE_REPORT_CODE_RE = re.compile(r"\bSource of report of ([A-Z][0-9]{2,3})\b")


def parse_phenotype_name(value: object) -> tuple[str, str, str]:
    parts = str(value).split("#", maxsplit=2)
    prefix = parts[0] if parts else ""
    if len(parts) == 2:
        label = parts[1]
        match = SOURCE_REPORT_CODE_RE.search(label)
        code = match.group(1) if match else prefix
        return prefix, code, label
    code = parts[1] if len(parts) > 1 else ""
    label = parts[2] if len(parts) > 2 else ""
    return prefix, code, label


def phenotype_block(code: str) -> str:
    text = str(code).strip()
    if text.startswith("Block "):
        return text.removeprefix("Block ").split(" ", maxsplit=1)[0]
    if not text:
        return ""
    if text[0].isalpha():
        digits = ""
        for char in text[1:]:
            if not char.isdigit():
                break
            digits += char
        if len(digits) >= 2:
            return f"{text[0]}{digits[:2]}"
    return text


def audit_phenotype_codes(row_path: Path, output_root: Path, cfg: dict[str, Any]) -> None:
    rows = pd.read_csv(row_path, low_memory=False)
    thresholds = cfg["phenotype_audit_thresholds"]
    canonical_masks: dict[str, list[str]] = cfg["canonical_audit_masks"]
    records: list[dict[str, Any]] = []
    for gene, masks in sorted(canonical_masks.items()):
        sub = rows[(rows["gene"] == gene) & rows["az_mask"].isin(masks)].copy()
        if sub.empty:
            records.append({
                "gene": gene,
                "audit_status": "no_glr_rows_for_canonical_masks",
                "canonical_mask": ",".join(masks),
            })
            continue
        sub["meets_case_floor"] = sub["N1"] >= int(thresholds["case_count_min"])
        sub["meets_carrier_floor"] = sub["carrier_count_total"] >= int(thresholds["n_carriers_total_min"])
        sub["meets_or_floor"] = sub["OR_hat"] > float(thresholds["odds_ratio_min"])
        sub["meets_p_threshold"] = sub["p"] < float(thresholds["p_value_max"])
        candidate = sub[
            sub["meets_case_floor"] & sub["meets_carrier_floor"] & sub["meets_or_floor"]
        ].copy()
        if candidate.empty:
            records.append({
                "gene": gene,
                "audit_status": "no_candidate_rows_pass_thresholds",
                "canonical_mask": ",".join(masks),
            })
            continue
        for row in candidate.itertuples(index=False):
            prefix, code, label = parse_phenotype_name(row.dyad_phenotype)
            stat = bool(row.meets_p_threshold)
            audit_status = (
                "candidate_statistical"
                if stat
                else "case_count_viable_not_significant"
            )
            records.append({
                "audit_row_id": "phenoaudit_" + stable_record_hash([
                    row.gene,
                    row.az_mask,
                    row.phenotype_id,
                    row.ancestry,
                    row.row_id,
                ])[:20],
                "gene": row.gene,
                "canonical_mask": row.az_mask,
                "ancestry": row.ancestry,
                "phenotype_id": row.phenotype_id,
                "phenotype_name": row.dyad_phenotype,
                "phenotype_prefix": prefix,
                "icd_code": code,
                "phenotype_label": label,
                "icd_block": phenotype_block(code),
                "cases": int(row.N1),
                "controls": int(row.N2),
                "p_value": float(row.p),
                "odds_ratio": float(row.OR_hat),
                "ci_lo": float(row.CI_lo),
                "ci_hi": float(row.CI_hi),
                "n_cases_with_qv": int(row.a),
                "n_controls_with_qv": int(row.b),
                "n_carriers_total": int(row.carrier_count_total),
                "meets_p_threshold": stat,
                "meets_case_floor": bool(row.meets_case_floor),
                "meets_carrier_floor": bool(row.meets_carrier_floor),
                "meets_or_floor": bool(row.meets_or_floor),
                "audit_status": audit_status,
                "candidate_dyad": "",
                "dyad_locked": "",
                "inclusion_rationale": "",
            })

    audit_dir = output_root / "phenotype_audit"
    frame = pd.DataFrame(records)
    candidate_out = audit_dir / "candidate_rows.csv"
    write_csv(candidate_out, frame)

    candidate_rows = frame[frame["audit_status"].isin([
        "candidate_statistical",
        "case_count_viable_not_significant",
    ])].copy()
    if not candidate_rows.empty:
        candidate_rows["meets_p_threshold_count"] = (
            candidate_rows["meets_p_threshold"].astype(bool).astype(int)
        )
        block_summary = (
            candidate_rows.groupby(["gene", "canonical_mask", "icd_block"], dropna=False)
            .agg(
                n_rows=("audit_row_id", "size"),
                n_statistical=("meets_p_threshold_count", "sum"),
                n_ancestries=("ancestry", "nunique"),
                total_cases=("cases", "sum"),
                max_or=("odds_ratio", "max"),
                min_p=("p_value", "min"),
                total_carriers=("n_carriers_total", "sum"),
            )
            .reset_index()
            .sort_values(["gene", "n_statistical", "min_p", "icd_block"], ascending=[True, False, True, True])
        )
        per_gene = (
            candidate_rows.groupby("gene", dropna=False)
            .agg(
                n_candidate_rows=("audit_row_id", "size"),
                n_statistical_rows=("meets_p_threshold_count", "sum"),
                n_blocks=("icd_block", "nunique"),
                n_phenotypes=("phenotype_id", "nunique"),
                n_ancestries=("ancestry", "nunique"),
            )
            .reset_index()
            .sort_values("gene")
        )
    else:
        block_summary = pd.DataFrame()
        per_gene = pd.DataFrame()
    write_csv(audit_dir / "block_summary.csv", block_summary)
    write_csv(audit_dir / "per_gene_summary.csv", per_gene)
    for gene, sub in candidate_rows.groupby("gene", dropna=False):
        write_csv(audit_dir / "by_gene" / f"{str(gene).lower()}_candidate_rows.csv", sub)

    write_json(
        audit_dir / "manifest.json",
        {
            "stage": "stage8_panel32_phenotype_code_audit",
            "row_universe": str(row_path),
            "thresholds": thresholds,
            "canonical_audit_masks": canonical_masks,
            "candidate_rows": len(candidate_rows),
            "genes_with_candidate_rows": sorted(candidate_rows["gene"].unique().tolist()) if not candidate_rows.empty else [],
            "genes_without_glr_candidate_rows": sorted(
                frame.loc[
                    frame["audit_status"].isin([
                        "no_glr_rows_for_canonical_masks",
                        "no_candidate_rows_pass_thresholds",
                    ]),
                    "gene",
                ].unique().tolist()
            ),
            "does_not_lock_dyads": True,
        },
    )


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    panel_root = Path(cfg["panel_root"])
    manifest = read_panel_manifest(panel_root)
    records, failures = verify_and_classify(panel_root, manifest)
    args.output_root.mkdir(parents=True, exist_ok=True)
    write_contract(args.output_root, args.config, cfg, records, failures)
    if failures:
        raise SystemExit(f"panel32 lock verification failed: {len(failures)} issue(s)")
    variant_path = build_combined_variant(records, args.output_root)
    row_path = build_row_universe(records, args.output_root, cfg)
    audit_phenotype_codes(row_path, args.output_root, cfg)
    write_json(
        args.output_root / "manifest.json",
        {
            "stage": "stage8_panel32_prepare_and_audit",
            "config": str(args.config),
            "panel_root": str(panel_root),
            "combined_variant_level": str(variant_path),
            "row_universe_glr": str(row_path),
            "input_contract": str(args.output_root / "audit" / "panel32_input_contract.json"),
            "phenotype_audit": str(args.output_root / "phenotype_audit"),
        },
    )


if __name__ == "__main__":
    main()
