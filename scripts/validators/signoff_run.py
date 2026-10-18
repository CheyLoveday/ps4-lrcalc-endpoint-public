#!/usr/bin/env python3
from __future__ import annotations

import argparse

from scripts.pipeline_common import load_json, write_json


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--validation", required=True)
    parser.add_argument("--stray-digits", default=None)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    validation = load_json(args.validation)
    validation_fail_count = int(validation.get("hard_fail_count", 0))
    stray_digits = load_json(args.stray_digits) if args.stray_digits else {}
    stray_fail_count = int(stray_digits.get("hard_fail_count", 0)) if stray_digits else 0
    total_fail_count = validation_fail_count + stray_fail_count
    ready = total_fail_count == 0
    write_json(
        args.out,
        {
            "status": "PASS" if ready else "FAIL",
            "document_ready": ready,
            "hard_fail_count": total_fail_count,
            "validation_hard_fail_count": validation_fail_count,
            "stray_digits_hard_fail_count": stray_fail_count,
        },
    )
    if not ready:
        raise SystemExit("validation failed")


if __name__ == "__main__":
    main()
