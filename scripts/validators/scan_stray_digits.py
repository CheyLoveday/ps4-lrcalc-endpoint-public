#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from notebooks._helpers import scan_stray_digits


def _read_text(path: str | None, stdin_text: str | None) -> str:
    if path:
        return Path(path).read_text(encoding="utf-8")
    if stdin_text:
        return stdin_text
    return ""


def parse_token_args(path: str | None) -> set[str]:
    if not path:
        return set()
    payload = Path(path).read_text(encoding="utf-8")
    data = json.loads(payload)
    values = set()
    if isinstance(data, dict):
        for value in data.values():
            if isinstance(value, str):
                values.add(value)
    elif isinstance(data, list):
        for value in data:
            if isinstance(value, str):
                values.add(value)
    return values


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--text-path", help="Path to text/HTML file to scan")
    parser.add_argument("--stdin-text", default=None, help="Explicit text value (tests/debug)")
    parser.add_argument("--allowlist", action="append", default=[], help="Allowlist token or token path")
    parser.add_argument(
        "--tracked",
        action="append",
        default=[],
        help="Tracked token, or JSON file containing tracked token entries",
    )
    parser.add_argument("--out", default=None, help="Optional output path for scan JSON report")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print results to stdout")
    args = parser.parse_args()

    text = _read_text(args.text_path, args.stdin_text)
    allowlist: set[str] = set()
    for value in args.allowlist:
        candidate = Path(value)
        if candidate.exists():
            allowlist.update(parse_token_args(str(value)))
        else:
            allowlist.add(value)

    tracked: set[str] = set()
    for value in args.tracked:
        candidate = Path(value)
        if candidate.exists():
            tracked.update(parse_token_args(str(value)))
        else:
            tracked.add(value)

    report = scan_stray_digits(text, allowlist=allowlist, tracked=tracked)

    if args.pretty:
        print(json.dumps(report, indent=2, sort_keys=True))
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not args.pretty and not args.out:
        print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
