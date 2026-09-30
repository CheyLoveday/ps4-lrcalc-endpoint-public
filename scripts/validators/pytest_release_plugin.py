"""Emit exact pytest skip node IDs for the release-candidate gate."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest


_SKIPS: list[dict[str, Any]] = []
_OUTCOMES: dict[str, str] = {}


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("ps4lr-release")
    group.addoption(
        "--release-skip-report",
        action="store",
        default="",
        help="Write exact skipped test node IDs and reasons to this JSON file.",
    )


def pytest_configure(config: pytest.Config) -> None:
    global _SKIPS, _OUTCOMES
    _SKIPS = []
    _OUTCOMES = {}


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    if report.failed:
        _OUTCOMES[report.nodeid] = "failed"
    elif report.skipped:
        _OUTCOMES[report.nodeid] = "skipped"
    elif report.when == "call":
        _OUTCOMES[report.nodeid] = "passed"
    if not report.skipped:
        return
    reason: str
    if isinstance(report.longrepr, tuple):
        reason = str(report.longrepr[2])
    else:
        reason = str(report.longrepr)
    _SKIPS.append({"nodeid": report.nodeid, "reason": reason})


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    raw_path = session.config.getoption("release_skip_report")
    if not raw_path:
        return
    path = Path(raw_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {"schema_id": "ps4lr_pytest_skips_v1", "exitstatus": exitstatus, "skipped": _SKIPS,
             "counts": {outcome: sum(v == outcome for v in _OUTCOMES.values()) for outcome in ("passed", "failed", "skipped")},
             "failed_nodes": [node for node, outcome in sorted(_OUTCOMES.items()) if outcome == "failed"]},
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
