#!/usr/bin/env python3
"""Validate the separate main and supplementary PDFs for a medRxiv deposit."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from scripts.validators.validate_preprint_pdf import (
    DEFAULT_EXPECTED_AUTHOR,
    DEFAULT_EXPECTED_TITLE,
    validate_pdf,
    write_report,
)

SCHEMA_ID = "medrxiv_pdf_bundle_audit_v1"


def validate_bundle(
    main_pdf: str | Path,
    supplement_pdf: str | Path,
    *,
    expected_title: str = DEFAULT_EXPECTED_TITLE,
    expected_author: str = DEFAULT_EXPECTED_AUTHOR,
) -> dict[str, object]:
    main_report = validate_pdf(
        main_pdf,
        expected_title=expected_title,
        expected_author=expected_author,
        required_headings=("References",),
    )
    supplement_report = validate_pdf(
        supplement_pdf,
        expected_title="Supplementary Material",
        expected_author=expected_author,
        required_headings=("Supplementary Material", "References"),
    )
    failures = int(main_report["hard_fail_count"]) + int(supplement_report["hard_fail_count"])
    return {
        "schema_id": SCHEMA_ID,
        "status": "PASS" if failures == 0 else "FAIL",
        "hard_fail_count": failures,
        "main_pdf": main_report,
        "supplement_pdf": supplement_report,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate a medRxiv main PDF and separate supplementary PDF.")
    parser.add_argument("--main-pdf", required=True)
    parser.add_argument("--supplement-pdf", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--expected-title", default=DEFAULT_EXPECTED_TITLE)
    parser.add_argument("--expected-author", default=DEFAULT_EXPECTED_AUTHOR)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = validate_bundle(
        args.main_pdf,
        args.supplement_pdf,
        expected_title=args.expected_title,
        expected_author=args.expected_author,
    )
    write_report(args.out, report)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
