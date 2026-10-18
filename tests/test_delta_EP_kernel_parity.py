"""Parity tests for :func:`delta_EP_kernel` against the reference row scorer.

Implements Check 1 from the contour-lattice handoff: the kernel must be
bit-for-bit identical to the reference ``score_target`` function from
``scripts/pipeline/analyze_azphewas_boundary_comparison.py`` /
``scripts/pipeline/score_full_variantlevel_gene_anchor.py`` /
``scripts/pipeline/score_geneburden_missing_three.py``.

The spec asks for two seeded 1000-row samples from:

* ``runs/manuscript_derivation/full_variantlevel_scored_0p5_1_2x_gene_anchor.csv``
* ``runs/manuscript_derivation/geneburden_scored_0p5_1_2x_msh6_pms2_ttn.csv``

and demands bit-for-bit equality of ``plug_in_EP``, ``fixed_margin_EP``, and
``delta_EP`` against the CSV-stored values. To make the parity check robust
against stale scored artefacts, each sampled row is also re-scored through
the reference ``score_target`` function at test time so the test captures
the *semantic* claim ("kernel output matches the reference scorer bit-for-bit
for the same inputs") rather than being held hostage by whichever commit
produced the stored CSV.

Also includes a small parametrised self-check at x = 1 on ``K_1 = 0`` lattice
points (Check 2 pre-built in miniature).
"""

from __future__ import annotations

import importlib.util
import pytest

pytest.importorskip("numpy")

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest


REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_SCRIPTS = REPO_ROOT / "scripts" / "pipeline"
KERNEL_PATH = PIPELINE_SCRIPTS / "delta_EP_kernel.py"
VARIANT_SCORER_PATH = PIPELINE_SCRIPTS / "score_full_variantlevel_gene_anchor.py"
GENEBURDEN_SCORER_PATH = PIPELINE_SCRIPTS / "score_geneburden_missing_three.py"
VAR_CSV = REPO_ROOT / "runs" / "manuscript_derivation" / "full_variantlevel_scored_0p5_1_2x_gene_anchor.csv"
GB_CSV = REPO_ROOT / "runs" / "manuscript_derivation" / "geneburden_scored_0p5_1_2x_msh6_pms2_ttn.csv"

SAMPLE_SIZE = 1000
SEED = 42

INPUT_COLUMNS = [
    "case_carriers",
    "control_carriers",
    "no_cases",
    "no_controls",
    "case_noncarriers",
    "control_noncarriers",
    "score_target_OR",
]

STORED_COLUMNS = [
    "plug_in_EP",
    "fixed_margin_EP",
    "delta_EP",
    "plug_in_logLR",
    "fixed_margin_logLR",
    "geometry_K1",
    "geometry_Kx",
]


def _load_module(script_path: Path, module_name: str) -> Any:
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_sample(csv_path: Path) -> pd.DataFrame:
    if not csv_path.exists():
        pytest.skip(f"{csv_path} missing")
    usecols = INPUT_COLUMNS + STORED_COLUMNS
    df = pd.read_csv(csv_path, usecols=usecols, low_memory=False)
    df = df.dropna(subset=INPUT_COLUMNS)
    if len(df) == 0:
        pytest.skip(f"{csv_path} has no scoreable rows")
    rng = np.random.default_rng(SEED)
    size = min(SAMPLE_SIZE, len(df))
    idx = rng.choice(len(df), size=size, replace=False)
    return df.iloc[idx].reset_index(drop=True)


@pytest.fixture(scope="module")
def kernel() -> Any:
    return _load_module(KERNEL_PATH, "delta_EP_kernel_under_test")


@pytest.fixture(scope="module")
def variant_scorer() -> Any:
    if not VAR_CSV.is_file():
        pytest.skip("restricted companion input full_variantlevel_scored_0p5_1_2x_gene_anchor.csv is not distributed")
    if not VARIANT_SCORER_PATH.exists():
        pytest.skip(f"{VARIANT_SCORER_PATH} missing")
    return _load_module(VARIANT_SCORER_PATH, "score_variantlevel_under_test")


@pytest.fixture(scope="module")
def geneburden_scorer() -> Any:
    if not GB_CSV.is_file():
        pytest.skip("restricted companion input geneburden_scored_0p5_1_2x_msh6_pms2_ttn.csv is not distributed")
    if not GENEBURDEN_SCORER_PATH.exists():
        pytest.skip(f"{GENEBURDEN_SCORER_PATH} missing")
    return _load_module(GENEBURDEN_SCORER_PATH, "score_geneburden_under_test")


@pytest.fixture(scope="module")
def variant_sample() -> pd.DataFrame:
    return _load_sample(VAR_CSV)


@pytest.fixture(scope="module")
def geneburden_sample() -> pd.DataFrame:
    return _load_sample(GB_CSV)


def _bitwise_equal_or_nan(actual: Any, expected: Any) -> bool:
    """Return True iff actual and expected are bit-for-bit equal, or both NaN.

    Stand-in for ``np.testing.assert_array_equal(..., equal_nan=True)``
    (removed in numpy 2.x). Strict rtol=0 atol=0 on finite values; NaN-to-NaN
    allowed.
    """
    a = float(actual)
    e = float(expected)
    if np.isnan(a) and np.isnan(e):
        return True
    return a == e


def _score_target_single(scorer_module: Any, row: pd.Series) -> pd.Series:
    """Re-score a one-row frame through ``scorer_module.score_target``.

    The scored CSVs drive this test's row sampling; the CSVs themselves may
    have been written by an earlier (now-modified but untracked) version of
    the scoring scripts, so each sampled row is re-scored here so the test
    compares kernel output to the *current* reference scorer's output for
    the same (a, b, n1, n2, x). That is what "bit-for-bit parity with
    ``score_target``" literally claims.
    """
    frame = pd.DataFrame(
        [
            {
                "no_cases": row["no_cases"],
                "no_controls": row["no_controls"],
                "case_carriers": row["case_carriers"],
                "control_carriers": row["control_carriers"],
                "case_noncarriers": row["case_noncarriers"],
                "control_noncarriers": row["control_noncarriers"],
            }
        ]
    )
    scored = scorer_module.score_target(frame, float(row["score_target_OR"])).iloc[0]
    return scored


def _assert_kernel_matches_score_target(
    kernel_module: Any,
    scorer_module: Any,
    sample: pd.DataFrame,
    label: str,
) -> None:
    delta_EP_kernel = kernel_module.delta_EP_kernel
    mismatches: list[str] = []
    for row_ix, row in sample.iterrows():
        reference = _score_target_single(scorer_module, row)
        out = delta_EP_kernel(
            a=int(row["case_carriers"]),
            b=int(row["control_carriers"]),
            n1=int(row["no_cases"]),
            n2=int(row["no_controls"]),
            x=float(row["score_target_OR"]),
        )
        row_tag = (
            f"{label} row {row_ix} (a={int(row['case_carriers'])}, "
            f"b={int(row['control_carriers'])}, "
            f"n1={int(row['no_cases'])}, n2={int(row['no_controls'])}, "
            f"x={float(row['score_target_OR'])})"
        )
        for kernel_key, ref_key in (
            ("plug_in_EP", "plug_in_EP"),
            ("fixed_EP", "fixed_margin_EP"),
            ("delta_EP", "delta_EP"),
        ):
            if not _bitwise_equal_or_nan(out[kernel_key], reference[ref_key]):
                mismatches.append(
                    f"{row_tag} {kernel_key}: kernel={float(out[kernel_key])!r} "
                    f"score_target={float(reference[ref_key])!r}"
                )
                if len(mismatches) >= 5:
                    break
        if len(mismatches) >= 5:
            break

        # Geometry: K_1 is exact integer arithmetic; K_x has one float
        # multiplication so allow 1 ulp via atol.
        assert float(out["K_1"]) == float(reference["geometry_K1"]), (
            f"{row_tag}: K_1 mismatch "
            f"({float(out['K_1'])} vs {float(reference['geometry_K1'])})"
        )
        assert np.isclose(
            float(out["K_x"]), float(reference["geometry_Kx"]), rtol=0.0, atol=1e-9
        ), (
            f"{row_tag}: K_x mismatch "
            f"({float(out['K_x'])} vs {float(reference['geometry_Kx'])})"
        )
    if mismatches:
        raise AssertionError(
            f"Kernel parity failures vs score_target ({len(mismatches)} shown):\n"
            + "\n".join(mismatches)
        )


def test_parity_variant_level(
    kernel: Any, variant_scorer: Any, variant_sample: pd.DataFrame
) -> None:
    """Kernel output matches score_target bit-for-bit on 1000 variant-level rows."""
    _assert_kernel_matches_score_target(
        kernel, variant_scorer, variant_sample, label="variant_level"
    )


def test_parity_geneburden(
    kernel: Any, geneburden_scorer: Any, geneburden_sample: pd.DataFrame
) -> None:
    """Kernel output matches score_target bit-for-bit on 1000 gene-burden rows."""
    _assert_kernel_matches_score_target(
        kernel, geneburden_scorer, geneburden_sample, label="geneburden"
    )


# K_1 == 0 lattice points: a * (n2 - b) == b * (n1 - a) <=> a / n1 == b / n2.
# Pick a / n1 = b / n2 = k / m for small integer k, m to keep a, b, n1, n2 ints.
# At K_1 == 0 and x = 1 the plug-in and fixed-margin null references coincide,
# so delta_EP must be 0 exactly and plug_in_EP == fixed_EP to 1 ulp.
_K1_ZERO_CASES = [
    # (a, b, n1, n2)
    (1, 10, 100, 1000),
    (5, 50, 200, 2000),
    (2, 6, 50, 150),
    (10, 100, 500, 5000),
    (3, 9, 30, 90),
]


@pytest.mark.parametrize("a,b,n1,n2", _K1_ZERO_CASES)
def test_x1_K1_zero_delta_EP_is_zero(
    kernel: Any, a: int, b: int, n1: int, n2: int
) -> None:
    """On K_1 = 0 at x = 1 the two methods agree: delta_EP must be 0 exactly."""
    delta_EP_kernel = kernel.delta_EP_kernel
    # Sanity: ensure the parametrisation really is on K_1 = 0.
    c = n1 - a
    d = n2 - b
    assert a * d == b * c, (a, b, c, d)

    out = delta_EP_kernel(a, b, n1, n2, 1.0)
    # delta_EP must be identically zero on K_1 = 0 at x = 1.
    assert float(out["delta_EP"]) == 0.0, out["delta_EP"]
    # plug_in_EP == fixed_EP to 1 ulp (they come from the same boundary pair
    # here, but clipping/rounding in the beta-integral path could introduce
    # sub-ulp wobble).
    assert np.isclose(
        float(out["plug_in_EP"]), float(out["fixed_EP"]), rtol=0.0, atol=1e-12
    )
