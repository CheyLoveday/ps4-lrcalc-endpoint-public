from __future__ import annotations

from math import exp, log, sqrt

import numpy as np
from scipy.optimize import brentq
from scipy.special import betainc, betaincc, betaln
from scipy.stats import norm


def fixed_boundary_p(x: float, N1: int, N2: int, n: int) -> float:
    if x <= 0:
        raise ValueError("OR boundary x must be positive")
    if n <= 0:
        raise ValueError("carrier count n must be positive")
    if N1 < 0 or N2 < 0:
        raise ValueError("N1 and N2 must be non-negative")
    if n > N1 + N2:
        raise ValueError("n exceeds total cohort size")

    lo = max(0.0, n - N2)
    hi = min(float(n), float(N1))

    if lo > hi:
        raise ValueError("infeasible carrier count for fixed margins")

    if x == 1:
        return N1 / (N1 + N2)

    def f(a: float) -> float:
        return a * (N2 - n + a) - x * (n - a) * (N1 - a)

    return brentq(f, lo, hi) / n


def z_for_ci(ci_percent: float | None) -> float | None:
    if ci_percent is None:
        return None
    ci = ci_percent / 100.0
    return float(norm.ppf((1.0 + ci) / 2.0))


def expected_variant_counts_at_or(
    a: float, b: float, c: float, d: float, target_or: float,
) -> tuple[float, float]:
    n = a + b
    denom = target_or * c + d
    if n <= 0 or denom <= 0:
        raise ValueError("invalid counts or target OR")
    return target_or * c * n / denom, d * n / denom


def ci_dampened_or_boundary(
    a: float, b: float, c: float, d: float,
    target_or: float,
    ci_percent: float | None,
    side: str,
) -> float:
    if ci_percent is None:
        return target_or
    a_prime, b_prime = expected_variant_counts_at_or(a, b, c, d, target_or)
    if min(a_prime, b_prime, c, d) <= 0:
        raise ValueError("CI dampening undefined with nonpositive expected cells")
    log_or = log((a_prime / c) / (b_prime / d))
    se = sqrt(1.0 / a_prime + 1.0 / b_prime + 1.0 / c + 1.0 / d)
    z = z_for_ci(ci_percent)
    if side == "assoc":
        return exp(log_or - z * se)
    if side == "nonassoc":
        return exp(log_or + z * se)
    raise ValueError("side must be 'assoc' or 'nonassoc'")


def rowlands_p_boundary(c: float, d: float, or_boundary: float) -> float:
    denom = or_boundary * c + d
    if denom <= 0:
        raise ValueError("invalid denominator")
    return or_boundary * c / denom


def _regularized_beta_interval(alpha: float, beta: float, p_l: float, p_u: float) -> float:
    if p_u <= p_l:
        return 0.0
    if p_l <= 0.0 and p_u >= 1.0:
        return 1.0
    if p_l <= 0.0:
        return float(betainc(alpha, beta, p_u))
    if p_u >= 1.0:
        return float(betaincc(alpha, beta, p_l))
    lower = float(betainc(alpha, beta, p_u) - betainc(alpha, beta, p_l))
    upper = float(betaincc(alpha, beta, p_l) - betaincc(alpha, beta, p_u))
    if p_l > 0.5 and upper > 0.0:
        return upper
    if lower > 0.0:
        return lower
    return upper


def log_partial_beta(k: float, m: float, p_l: float, p_u: float) -> float:
    """log integral of p^k * (1-p)^m from p_l to p_u."""
    if p_u <= p_l:
        return float("-inf")
    log_norm = betaln(k + 1.0, m + 1.0)
    mass = _regularized_beta_interval(k + 1.0, m + 1.0, p_l, p_u)
    if mass <= 0.0:
        return float("-inf")
    return log_norm + log(mass)


def ps4_llr(log_lr: float) -> float:
    return log_lr / log(2.08)


def tier_from_ps4_llr(v: float) -> str:
    cuts = [
        (8.0, "very_strong_path"),
        (4.0, "strong_path"),
        (2.0, "moderate_path"),
        (1.0, "supporting_path"),
    ]
    for threshold, label in cuts:
        if v >= threshold:
            return label
    if v <= -8.0:
        return "very_strong_benign"
    if v <= -4.0:
        return "strong_benign"
    if v <= -2.0:
        return "moderate_benign"
    if v <= -1.0:
        return "supporting_benign"
    return "vus"
