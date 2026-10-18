"""Shared fixtures for ps4lr-refutation regression tests."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest
import yaml


REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
BASELINE_RUN_ID = "contract-check"
BASELINE_RUN = REPO_ROOT / "runs" / BASELINE_RUN_ID


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def baseline_run() -> Path:
    if not BASELINE_RUN.exists():
        pytest.skip(f"Baseline run {BASELINE_RUN_ID} not found; run the build first")
    return BASELINE_RUN


@pytest.fixture(scope="session")
def validation(baseline_run: Path) -> dict:
    path = baseline_run / "audit" / "validation.json"
    return json.loads(path.read_text())


@pytest.fixture(scope="session")
def signoff(baseline_run: Path) -> dict:
    path = baseline_run / "audit" / "signoff.json"
    return json.loads(path.read_text())


@pytest.fixture(scope="session")
def quantities(baseline_run: Path) -> dict:
    path = baseline_run / "quantities" / "quantities.json"
    return json.loads(path.read_text())


@pytest.fixture(scope="session")
def walkthrough_config(repo_root: Path) -> dict:
    path = repo_root / "manuscript" / "walkthrough_config.yaml"
    return yaml.safe_load(path.read_text())


@pytest.fixture(scope="session")
def reporting_contract(repo_root: Path) -> dict:
    path = repo_root / "config" / "reporting_contract.yaml"
    return yaml.safe_load(path.read_text())


@pytest.fixture(scope="session")
def result_registry(repo_root: Path) -> dict:
    path = repo_root / "config" / "result_registry.yaml"
    return yaml.safe_load(path.read_text())


@pytest.fixture(scope="session")
def require_baseline(baseline_run: Path) -> Path:
    """Fixture to explicitly declare dependency on the baseline run."""
    return baseline_run


@pytest.fixture(scope="session")
def has_numpy() -> bool:
    try:
        import numpy as np  # noqa: F401
        return True
    except ImportError:
        return False
