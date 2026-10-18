#!/usr/bin/env python3
"""Stable beta-tail calculations used by endpoint scoring and atlas work.

For integer beta parameters, regularized incomplete-beta tails are finite
binomial tails.  SciPy is used on its well-resolved domain; recurrence in log
space takes over near underflow.  A genuine mathematical zero remains
``-inf`` and is never confused with a floating-point underflow.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.special import betainc, betaincc, gammaln, logsumexp


EPS = np.finfo(float).tiny


def log_binom_cdf_left(k: int, n: int, p: float) -> float:
    """log P[Binomial(n,p) <= k], including exact endpoint behaviour."""

    if k < 0:
        return -math.inf
    if k >= n:
        return 0.0
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return -math.inf
    indices = np.arange(k + 1, dtype=float)
    terms = (
        gammaln(n + 1)
        - gammaln(indices + 1)
        - gammaln(n - indices + 1)
        + indices * math.log(p)
        + (n - indices) * math.log1p(-p)
    )
    return float(logsumexp(terms))


def log_binom_sf_right(k: int, n: int, p: float) -> float:
    """log P[Binomial(n,p) >= k], including exact endpoint behaviour."""

    if k <= 0:
        return 0.0
    if k > n:
        return -math.inf
    if p <= 0.0:
        return -math.inf
    if p >= 1.0:
        return 0.0
    indices = np.arange(k, n + 1, dtype=float)
    terms = (
        gammaln(n + 1)
        - gammaln(indices + 1)
        - gammaln(n - indices + 1)
        + indices * math.log(p)
        + (n - indices) * math.log1p(-p)
    )
    return float(logsumexp(terms))


def _integer_parameter(value: float) -> int | None:
    if not math.isfinite(value) or value < 1.0:
        return None
    rounded = int(round(value))
    if abs(value - rounded) > 1e-10:
        return None
    return rounded


def _recover_log_tail(
    raw: np.ndarray,
    alpha: np.ndarray,
    beta: np.ndarray,
    p: np.ndarray,
    *,
    upper: bool,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return log tail, fallback marker, and unresolved marker."""

    raw = np.asarray(raw, dtype=float)
    alpha, beta, p = np.broadcast_arrays(alpha, beta, p)
    log_tail = np.full(raw.shape, np.nan, dtype=float)
    finite_direct = np.isfinite(raw) & (raw > EPS)
    log_tail[finite_direct] = np.log(raw[finite_direct])

    fallback = ~finite_direct & np.isfinite(raw) & (raw >= 0.0)
    unresolved = np.zeros(raw.shape, dtype=bool)
    # Most values are well resolved by SciPy.  Iterate only the truly
    # underflow-adjacent positions, rather than every support point in a
    # vectorised score, and keep their finite-binomial reconstruction exact.
    fallback_indices = np.flatnonzero(fallback.ravel())
    flat_alpha = alpha.ravel()
    flat_beta = beta.ravel()
    flat_p = p.ravel()
    flat_log_tail = log_tail.ravel()
    flat_unresolved = unresolved.ravel()
    for flat_index in fallback_indices:
        a = _integer_parameter(float(flat_alpha[flat_index]))
        b = _integer_parameter(float(flat_beta[flat_index]))
        probability = float(flat_p[flat_index])
        if a is None or b is None or not 0.0 <= probability <= 1.0:
            flat_unresolved[flat_index] = True
            continue
        total = a + b - 1
        # I_p(a,b) = P[Y >= a]; 1-I_p(a,b) = P[Y <= a-1].
        flat_log_tail[flat_index] = (
            log_binom_cdf_left(a - 1, total, probability)
            if upper
            else log_binom_sf_right(a, total, probability)
        )
    unresolved |= ~np.isfinite(log_tail) & ~np.isneginf(log_tail)
    return log_tail, fallback, unresolved


def beta_tail_logs(
    alpha: float | np.ndarray,
    beta: float | np.ndarray,
    p_assoc: float | np.ndarray,
    p_non: float | np.ndarray,
) -> dict[str, np.ndarray]:
    """Stable log beta tails for the endpoint likelihood-ratio expression."""

    alpha_a, beta_a, assoc_a, non_a = np.broadcast_arrays(
        np.asarray(alpha, dtype=float),
        np.asarray(beta, dtype=float),
        np.asarray(p_assoc, dtype=float),
        np.asarray(p_non, dtype=float),
    )
    upper_raw = betaincc(alpha_a, beta_a, assoc_a)
    lower_raw = betainc(alpha_a, beta_a, non_a)
    log_upper, upper_fallback, upper_unresolved = _recover_log_tail(
        upper_raw, alpha_a, beta_a, assoc_a, upper=True
    )
    log_lower, lower_fallback, lower_unresolved = _recover_log_tail(
        lower_raw, alpha_a, beta_a, non_a, upper=False
    )
    return {
        "log_upper": log_upper,
        "log_lower": log_lower,
        "upper_fallback": upper_fallback,
        "lower_fallback": lower_fallback,
        "unresolved": upper_unresolved | lower_unresolved,
    }


def beta_log_lr(
    alpha: float | np.ndarray,
    beta: float | np.ndarray,
    p_assoc: float | np.ndarray,
    p_non: float | np.ndarray,
) -> dict[str, np.ndarray]:
    """Return stable log-LR and beta-tail diagnostic flags.

    A two-sided genuine zero is undefined rather than a numerical saturation;
    it is represented by ``nan`` and marked in ``genuine_double_zero``.
    """

    tails = beta_tail_logs(alpha, beta, p_assoc, p_non)
    log_upper = tails["log_upper"]
    log_lower = tails["log_lower"]
    genuine_double_zero = np.isneginf(log_upper) & np.isneginf(log_lower)
    with np.errstate(invalid="ignore"):
        log_lr = log_upper - log_lower
    log_lr = np.where(genuine_double_zero | tails["unresolved"], np.nan, log_lr)
    return {
        **tails,
        "log_lr": log_lr,
        "genuine_double_zero": genuine_double_zero,
        "underflow_recovered": tails["upper_fallback"] | tails["lower_fallback"],
    }


def exp_log_lr(log_lr: float | np.ndarray) -> np.ndarray:
    """Exponentiate log-LR without converting overflow into a false finite value."""

    values = np.asarray(log_lr, dtype=float)
    with np.errstate(over="ignore", invalid="ignore"):
        return np.exp(values)
