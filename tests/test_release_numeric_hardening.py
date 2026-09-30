from __future__ import annotations

import math
from pathlib import Path

import mpmath
import numpy as np
import pytest

from scripts.heavy.failure_atlas_exact import OUTPUT_COLUMNS, build_manifest, write_rows
from scripts.pipeline.beta_tails import beta_log_lr
from scripts.pipeline.evidence_thresholds import EP_BASE, tier_from_log_lr
from scripts.pipeline.fixed_boundary import fixed_boundary_p_vector, fixed_boundary_x


def _endpoint_residual(x: float, n1: int, n2: int, n: int, p: float) -> float:
    return n * (x - 1.0) * p * p - (x * (n1 + n) + n2 - n) * p + x * n1


def test_fixed_boundary_is_exact_only_at_one_and_stable_near_one() -> None:
    n1, n2, n = 100, 200, 5
    pooled = n1 / (n1 + n2)
    targets = [
        1.0,
        float(np.nextafter(1.0, math.inf)),
        1.0 + 1e-12,
        1.0 + 1e-8,
    ]
    values = [fixed_boundary_x(x, n1, n2, n) for x in targets]

    assert values[0] == pooled
    assert values[1] != pooled
    assert values[2] != pooled
    assert values[3] != pooled
    for x, value in zip(targets[1:], values[1:], strict=True):
        assert 0.0 <= value <= 1.0
        assert abs(_endpoint_residual(x, n1, n2, n, value)) < 1e-10


def test_fixed_boundary_scalar_vector_agreement_at_edge_cases() -> None:
    cases = [
        (1.0 + 1e-12, 100, 200, 5),
        (18.7, 1_000, 50_000, 20),
        (0.5, 50_000, 1_000, 200),
        (350.0, 100_000, 10_000, 1),
    ]
    vector = fixed_boundary_p_vector(
        np.array([item[0] for item in cases]),
        np.array([item[1] for item in cases]),
        np.array([item[2] for item in cases]),
        np.array([item[3] for item in cases]),
    )
    expected = np.array([fixed_boundary_x(*item) for item in cases])
    assert np.allclose(vector, expected, rtol=0.0, atol=1e-14)


def test_beta_tail_log_lr_agrees_with_independent_high_precision_calculation() -> None:
    alpha, beta = 17, 29
    p_assoc, p_non = 0.81, 0.23
    observed = beta_log_lr(alpha, beta, p_assoc, p_non)

    mpmath.mp.dps = 80
    upper = mpmath.betainc(alpha, beta, p_assoc, 1, regularized=True)
    lower = mpmath.betainc(alpha, beta, 0, p_non, regularized=True)
    expected = float(mpmath.log(upper) - mpmath.log(lower))

    assert float(observed["log_lr"]) == pytest.approx(expected, abs=1e-12)
    assert not bool(observed["underflow_recovered"])


def test_beta_tail_distinguishes_recoverable_and_genuine_zero_tails() -> None:
    recovered = beta_log_lr(5573, 48062, 0.7797190286810883, 19882 / (19882 + 152698))
    assert bool(recovered["underflow_recovered"])
    assert math.isfinite(float(recovered["log_lr"]))

    zero = beta_log_lr(2, 2, 1.0, 0.0)
    assert bool(zero["genuine_double_zero"])
    assert math.isnan(float(zero["log_lr"]))


def test_tier_from_log_lr_preserves_signed_boundaries_and_limits() -> None:
    log_base = math.log(EP_BASE)
    values = np.array(
        [-math.inf, -8 * log_base, -log_base, 0.0, log_base, 8 * log_base, math.inf, math.nan]
    )
    assert tier_from_log_lr(values).tolist() == [-4, -4, -1, 0, 1, 4, 4, 0]


def test_exact_atlas_writer_uses_lf_and_manifest_hashes_committed_bytes(tmp_path: Path) -> None:
    plan = tmp_path / "plan.csv"
    plan.write_text("cell_id\nexample\n", encoding="utf-8", newline="\n")
    output = tmp_path / "exact.csv"
    row = {column: "" for column in OUTPUT_COLUMNS}
    row.update({"cell_id": "example", "status": "ok"})
    write_rows(output, [row])

    assert b"\r\n" not in output.read_bytes()
    manifest = build_manifest(plan, output, [row])
    assert manifest["out_sha256"]
    assert len(manifest["out_sha256"]) == 64
