#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import sqrt


@dataclass(frozen=True)
class Scenario:
    name: str
    N1: int
    N2: int
    n: int
    x: float


def pi_anchor(N1: int, N2: int) -> float:
    return N1 / (N1 + N2)


def p_plug_null(N1: int, N2: int, n: int, a: int) -> float:
    return (N1 - a) / (N1 + N2 - n)


def fixed_boundary_root(N1: int, N2: int, n: int, x: float) -> float:
    if x == 1:
        return pi_anchor(N1, N2)
    qa = n * (x - 1)
    qb = -(x * (N1 + n) + N2 - n)
    qc = x * N1
    disc = qb * qb - 4 * qa * qc
    roots = [(-qb - sqrt(disc)) / (2 * qa), (-qb + sqrt(disc)) / (2 * qa)]
    admissible = [r for r in roots if 0 <= r <= 1]
    return min(admissible)


def expected_table_or_is_one(N1: int, N2: int, n: int) -> bool:
    # Exact-rational check of `expected_null_or_one`: the fully expected
    # table anchored at a = n * pi has odds ratio exactly 1.
    pi = Fraction(N1, N1 + N2)
    a0 = n * pi
    b0 = n * (1 - pi)
    c0 = N1 - a0
    d0 = N2 - b0
    return (a0 * d0) / (b0 * c0) == 1


def p_plug_x(x: float, N1: int, N2: int, n: int, a: float) -> float:
    return x * (N1 - a) / (x * (N1 - a) + N2 - n + a)


def main() -> None:
    print("Expected-null OR = 1 (exact rational)")
    for N1, N2, n in [(30, 300_005, 15), (5000, 5000, 50), (12, 40, 7)]:
        assert expected_table_or_is_one(N1, N2, n), (N1, N2, n)
        print(f"N1={N1} N2={N2} n={n}: OR == 1 exactly")

    print("\nAnchor recovery and displacement (float spot check)")
    for N1, N2, n, x in [(5000, 5000, 50, 2.0), (30, 300_005, 15, 2.0)]:
        q = fixed_boundary_root(N1, N2, n, x)
        recovered = p_plug_x(x, N1, N2, n, n * q)
        assert abs(recovered - q) < 1e-9, (N1, N2, n, x, recovered, q)
        a_obs = n * q + 5
        lhs = p_plug_x(x, N1, N2, n, a_obs) - q
        den_a = x * (N1 - a_obs) + N2 - n + a_obs
        den_q = x * (N1 - n * q) + N2 - n + n * q
        rhs = x * (N1 + N2 - n) * (n * q - a_obs) / (den_a * den_q)
        assert abs(lhs - rhs) < 1e-9, (N1, N2, n, x, lhs, rhs)
        print(f"N1={N1} N2={N2} n={n} x={x:g}: p_impl(n*q)==q, displacement identity OK")

    print("\nClare example")
    N1, N2, a, b = 30, 300_005, 10, 5
    n = a + b
    pi = pi_anchor(N1, N2)
    p0 = p_plug_null(N1, N2, n, a)
    leak = p0 - pi
    predicted = -(a - n * pi) / (N1 + N2 - n)
    print(f"pi={pi:.12g}")
    print(f"p_plug(1)={p0:.12g}")
    print(f"observed leak={leak:.12g}")
    print(f"predicted leak={predicted:.12g}")

    scenarios = [
        Scenario("balanced_5000_5000_n50", 5000, 5000, 50, 2.0),
        Scenario("balanced_5000_5000_n200", 5000, 5000, 200, 2.0),
        Scenario("rare_disease_30_300005_n15", 30, 300_005, 15, 2.0),
    ]
    print("\nFixed-boundary roots")
    for s in scenarios:
        print(
            f"{s.name}: x={s.x:g} pi={pi_anchor(s.N1, s.N2):.12g} "
            f"p_fixed={fixed_boundary_root(s.N1, s.N2, s.n, s.x):.12g}"
        )


if __name__ == "__main__":
    main()
