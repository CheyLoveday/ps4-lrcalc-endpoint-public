#!/usr/bin/env python3
from __future__ import annotations

import random
from fractions import Fraction


def p_plug_x(x: Fraction, N1: int, N2: int, n: int, a: int) -> Fraction:
    return Fraction(x * (N1 - a), x * (N1 - a) + N2 - n + a)


def run_random_checks(samples: int = 500, seed: int = 20260410) -> None:
    rng = random.Random(seed)
    for _ in range(samples):
        N1 = rng.randint(10, 500)
        N2 = rng.randint(10, 2000)
        n = rng.randint(1, min(50, N1 + N2 - 1))
        x = Fraction(rng.randint(1, 8), 1)
        upper = min(n, N1)
        if upper < 1:
            continue
        a1 = rng.randint(0, upper - 1)
        a2 = rng.randint(a1 + 1, upper)
        den1 = x * (N1 - a1) + N2 - n + a1
        den2 = x * (N1 - a2) + N2 - n + a2
        if den1 <= 0 or den2 <= 0:
            continue
        assert p_plug_x(x, N1, N2, n, a2) < p_plug_x(x, N1, N2, n, a1)


def run_hypothesis_if_available() -> bool:
    try:
        from hypothesis import given, settings
        from hypothesis import strategies as st
    except ModuleNotFoundError:
        return False

    @settings(max_examples=300)
    @given(
        N1=st.integers(min_value=10, max_value=500),
        N2=st.integers(min_value=10, max_value=2000),
        n=st.integers(min_value=1, max_value=50),
        x=st.integers(min_value=1, max_value=8),
        a1=st.integers(min_value=0, max_value=49),
        delta=st.integers(min_value=1, max_value=5),
    )
    def _check(N1: int, N2: int, n: int, x: int, a1: int, delta: int) -> None:
        if n >= N1 + N2:
            return
        a1 = min(a1, n, N1 - 1)
        a2 = min(a1 + delta, n, N1)
        if not a1 < a2:
            return
        xf = Fraction(x, 1)
        den1 = xf * (N1 - a1) + N2 - n + a1
        den2 = xf * (N1 - a2) + N2 - n + a2
        if den1 <= 0 or den2 <= 0:
            return
        assert p_plug_x(xf, N1, N2, n, a2) < p_plug_x(xf, N1, N2, n, a1)

    _check()
    return True


def main() -> None:
    used_hypothesis = run_hypothesis_if_available()
    if used_hypothesis:
        print("hypothesis checks: OK")
    else:
        run_random_checks()
        print("hypothesis checks: SKIPPED (hypothesis not installed)")
        print("random fallback checks: OK")


if __name__ == "__main__":
    main()
