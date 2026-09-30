#!/usr/bin/env python3
"""Numerically stable fixed-boundary solvers for the PS4-LR endpoint model.

The equation is evaluated at fixed ``(N1, N2, n, x)``.  The special case
``x == 1`` is algebraically exact: the solution is the pooled prevalence.
Keeping that branch exact matters because a tolerance-based shortcut changes
the mathematical estimand for nearby, but distinct, targets.
"""

from __future__ import annotations

import math

import numpy as np


def _as_float_array(value: float | np.ndarray) -> np.ndarray:
    return np.asarray(value, dtype=float)


def fixed_boundary_p_vector(
    x: float | np.ndarray,
    n1: float | np.ndarray,
    n2: float | np.ndarray,
    n: float | np.ndarray,
) -> np.ndarray:
    """Return the fixed carrier-case probability cutoff, p = P(case | carrier), elementwise.

    Invalid vector elements are returned as ``nan``.  This preserves the
    historical vector API used by the empirical pipeline while letting scalar
    callers receive a clear exception through :func:`fixed_boundary_x`.

    No new carrier-count restriction is imposed here: callers retain their
    established domain checks.  In particular, an ``n == 0`` element is only
    meaningful in the exact ``x == 1`` case.
    """

    x_arr, n1_arr, n2_arr, n_arr = np.broadcast_arrays(
        _as_float_array(x),
        _as_float_array(n1),
        _as_float_array(n2),
        _as_float_array(n),
    )
    out = np.full(x_arr.shape, np.nan, dtype=float)

    total = n1_arr + n2_arr
    base_valid = (
        np.isfinite(x_arr)
        & np.isfinite(n1_arr)
        & np.isfinite(n2_arr)
        & np.isfinite(n_arr)
        & (x_arr > 0.0)
        & (n1_arr >= 0.0)
        & (n2_arr >= 0.0)
        & (n_arr >= 0.0)
        & (total > 0.0)
    )
    pooled = np.divide(n1_arr, total, out=np.full_like(total, np.nan), where=total > 0.0)

    # This is deliberately exact, rather than ``isclose``: values immediately
    # adjacent to one must use the quadratic equation.
    exact_one = base_valid & (x_arr == 1.0)
    out[exact_one] = pooled[exact_one]

    active = base_valid & ~exact_one & (n_arr > 0.0)
    if not np.any(active):
        return out

    x_a = x_arr[active]
    n1_a = n1_arr[active]
    n2_a = n2_arr[active]
    n_a = n_arr[active]
    total_a = total[active]

    # ``a p^2 + b p + c = 0`` after rearranging the endpoint constraint.
    # The established endpoint equation is retained exactly; only the root
    # evaluation changes.  The usual direct quadratic formula loses the
    # physical root when x is close to one.
    a_coef = n_a * (x_a - 1.0)
    b_coef = -(x_a * (n1_a + n_a) + n2_a - n_a)
    c_coef = x_a * n1_a
    discriminant = b_coef * b_coef - 4.0 * a_coef * c_coef

    scale = np.maximum.reduce(
        [np.ones_like(discriminant), b_coef * b_coef, np.abs(4.0 * a_coef * c_coef)]
    )
    roundoff_only = (discriminant < 0.0) & (
        discriminant >= -64.0 * np.finfo(float).eps * scale
    )
    discriminant = np.where(roundoff_only, 0.0, discriminant)
    valid_discriminant = discriminant >= 0.0

    sqrt_d = np.sqrt(np.where(valid_discriminant, discriminant, np.nan))
    sign_b = np.where(b_coef >= 0.0, 1.0, -1.0)
    q = -0.5 * (b_coef + sign_b * sqrt_d)
    root_signed = np.divide(q, a_coef, out=np.full_like(q, np.nan), where=a_coef != 0.0)
    root_other = np.divide(c_coef, q, out=np.full_like(q, np.nan), where=q != 0.0)

    # Recover the historical root order without reintroducing its unstable
    # subtraction.  The old implementation selected the "minus" root first.
    root_minus = np.where(b_coef >= 0.0, root_signed, root_other)
    root_plus = np.where(b_coef >= 0.0, root_other, root_signed)

    # Tiny endpoint excursions are floating-point noise; substantive domain
    # failures stay as nan rather than being silently clipped into validity.
    endpoint_noise = 64.0 * np.finfo(float).eps
    minus_valid = (root_minus >= -endpoint_noise) & (root_minus <= 1.0 + endpoint_noise)
    plus_valid = (root_plus >= -endpoint_noise) & (root_plus <= 1.0 + endpoint_noise)
    root = np.where(minus_valid, root_minus, np.where(plus_valid, root_plus, np.nan))
    root = np.where(
        np.isfinite(root),
        np.clip(root, 0.0, 1.0),
        np.nan,
    )
    out[active] = root
    return out


def fixed_boundary_x(x: float, n1: float, n2: float, n: float) -> float:
    """Scalar fixed-boundary solver with an explicit domain failure."""

    result = fixed_boundary_p_vector(float(x), float(n1), float(n2), float(n))
    value = float(np.asarray(result))
    if not math.isfinite(value):
        raise ValueError(
            "No valid fixed-boundary solution for x, N1, N2, and n; "
            "check the established caller domain."
        )
    return value
