#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.pipeline_common import sha256_file

ACCEPTED_SIGNED_STATUSES = {"READY_FOR_REVIEW", "PASS"}
EXPECTED_CONTENT_FINDING_IDS = frozenset(
    {
        "stage6_top_cells_two_regimes",
        "clinical_shift_gene_concentration",
        "mc_parity_sampling_rule",
        "stage7b_numeric_registry",
    }
)


def content_findings_inventory_errors(payload: dict) -> list[str]:
    findings = payload.get("findings", [])
    ids = [item.get("id") for item in findings if isinstance(item, dict)]
    if (
        payload.get("schema_id") != "stage7_content_findings_v1"
        or payload.get("finding_count") != len(EXPECTED_CONTENT_FINDING_IDS)
        or len(findings) != len(EXPECTED_CONTENT_FINDING_IDS)
        or len(ids) != len(set(ids))
        or set(ids) != EXPECTED_CONTENT_FINDING_IDS
    ):
        return ["Stage 7 content findings must contain the exact expected unique finding IDs/count"]
    return []


def verify_content_findings(review_root: Path, signoff: dict) -> dict:
    path = review_root / "audit/content_findings.json"
    record = signoff.get("content_findings", {})
    if not path.is_file():
        raise SystemExit(f"Missing signed Stage 7A content findings: {path}")
    expected_hash = record.get("sha256", "")
    if not isinstance(expected_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
        raise SystemExit("Refusing Stage 7B package build: Stage 7A content findings lack a valid signed digest")
    if (
        not record.get("path")
        or Path(record["path"]).resolve() != path.resolve()
        or record.get("bytes") != path.stat().st_size
        or sha256_file(path) != expected_hash
    ):
        raise SystemExit("Refusing Stage 7B package build because signed Stage 7A content findings changed")
    payload = json.loads(path.read_text(encoding="utf-8"))
    errors = content_findings_inventory_errors(payload)
    if record.get("finding_count") != len(EXPECTED_CONTENT_FINDING_IDS) or record.get("finding_ids") != sorted(
        EXPECTED_CONTENT_FINDING_IDS
    ):
        errors.append("signed Stage 7A finding inventory is incomplete or inconsistent")
    if errors:
        raise SystemExit("Refusing Stage 7B package build: " + "; ".join(errors))
    return payload


def verify_source_hashes(review_root: Path, signoff: dict) -> dict:
    source_hashes_record = signoff.get("source_hashes", {})
    source_hashes_path = review_root / "audit" / "source_hashes.json"
    if not source_hashes_path.exists():
        raise SystemExit(f"Missing Stage 7A source hash manifest: {source_hashes_path}")
    expected_manifest_hash = source_hashes_record.get("sha256")
    if not isinstance(expected_manifest_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_manifest_hash):
        raise SystemExit("Refusing Stage 7B package build: Stage 7A source manifest lacks a valid signed digest")
    actual_manifest_hash = sha256_file(source_hashes_path)
    if actual_manifest_hash != expected_manifest_hash:
        raise SystemExit(
            "Refusing Stage 7B package build because Stage 7A source_hashes.json changed "
            f"(expected {expected_manifest_hash}, found {actual_manifest_hash})."
        )
    source_hashes = json.loads(source_hashes_path.read_text(encoding="utf-8"))
    drift: list[str] = []
    for path_text, record in sorted(source_hashes.items()):
        path = Path(path_text)
        if not path.exists():
            drift.append(f"{path_text}: missing")
            continue
        current_hash = sha256_file(path)
        if current_hash != record.get("sha256"):
            drift.append(f"{path_text}: expected {record.get('sha256')}, found {current_hash}")
    if drift:
        preview = "; ".join(drift[:5])
        extra = "" if len(drift) <= 5 else f"; plus {len(drift) - 5} more"
        raise SystemExit("Refusing Stage 7B package build because Stage 7A source inputs changed: " + preview + extra)
    return source_hashes


def verify_source_run_binding(source_run: Path, signoff: dict, source_hashes: dict) -> None:
    signed_root = signoff.get("stage5", {}).get("root")
    if not signed_root or Path(signed_root).resolve() != source_run.resolve():
        raise SystemExit("Refusing Stage 7B package build: source run differs from the signed Stage 7A Stage 5 root")
    consumed = {
        source_run / "quantities/quantities.json",
        source_run / "reporter/sections/tier_distortion.json",
        source_run / "reporter/sections/clinical_overlap.json",
        Path("config/result_registry.yaml"),
        Path("runs/stage9-exact-threshold-atlas/audit/summary.json"),
        Path("runs/stage8-panel32/audit/publication_status.json"),
    }
    for directory in (source_run / "quantities", source_run / "reporter/sections"):
        consumed.update(path for path in directory.rglob("*") if path.is_file())
    signed_paths = {Path(path).resolve() for path in source_hashes}
    unsigned = sorted(str(path) for path in consumed if path.resolve() not in signed_paths)
    if unsigned:
        raise SystemExit(
            "Refusing Stage 7B package build: consumed source paths absent from signed Stage 7A inventory: "
            + ", ".join(unsigned)
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--review-root", default="runs/stage7-analysis-review")
    args = parser.parse_args()
    signoff_path = Path(args.review_root) / "audit" / "signoff.json"
    if not signoff_path.exists():
        raise SystemExit(f"Missing Stage 7A signoff: {signoff_path}. Run make review-walkthrough first.")
    payload = json.loads(signoff_path.read_text(encoding="utf-8"))
    if payload.get("status") not in ACCEPTED_SIGNED_STATUSES or payload.get("stage7a_signed_off") is not True:
        raise SystemExit(
            "Refusing Stage 7B package build until Stage 7A is manually signed off "
            f"(status={payload.get('status')}, "
            f"stage7a_signed_off={payload.get('stage7a_signed_off')})."
        )
    source_hashes = verify_source_hashes(Path(args.review_root), payload)
    verify_content_findings(Path(args.review_root), payload)
    verify_source_run_binding(Path(payload.get("stage5", {}).get("root", ".")), payload, source_hashes)


if __name__ == "__main__":
    main()
