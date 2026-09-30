from __future__ import annotations

import numpy as np

from scripts.heavy.failure_atlas_exact import fixed_boundary_x


def scaled_quadratic_residual(*, p: float, n: int, x: float, n1: int, n2: int) -> float:
    terms = (
        n * (x - 1.0) * p**2,
        -(x * (n1 + n) + n2 - n) * p,
        x * n1,
    )
    return abs(sum(terms)) / max(sum(abs(term) for term in terms), 1.0)


def test_fixed_boundary_root_is_unique_admissible_and_smaller() -> None:
    rng = np.random.default_rng(20260725)
    cases = [
        (50, 2.0, 5000, 5000),
        (200, 2.0, 5000, 5000),
        (15, 2.0, 30, 300005),
    ]
    for _ in range(100):
        n1 = int(rng.integers(10, 100_000))
        n2 = int(rng.integers(10, 100_000))
        n = int(rng.integers(1, min(n1, n2) + 1))
        x = float(np.exp(rng.uniform(np.log(1.001), np.log(100.0))))
        cases.append((n, x, n1, n2))

    for n, x, n1, n2 in cases:
        p = fixed_boundary_x(x, n1, n2, n)
        leading = n * (x - 1.0)
        constant = x * n1
        other = constant / (leading * p)

        assert 0.0 < p < 1.0
        assert other > 1.0
        assert p < other
        assert scaled_quadratic_residual(p=p, n=n, x=x, n1=n1, n2=n2) < 1e-8
        assert scaled_quadratic_residual(p=other, n=n, x=x, n1=n1, n2=n2) < 1e-8
