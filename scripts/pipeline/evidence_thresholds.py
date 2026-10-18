"""Canonical Tavtigian evidence-point and likelihood-ratio thresholds.

Computations use exact powers of the 2.08 evidence-point base. Rounded
likelihood-ratio strings are presentation labels only.
"""

from __future__ import annotations

import math

import numpy as np

EP_BASE = 2.08
PATHOGENIC_EP_CUTPOINTS = (1.0, 2.0, 4.0, 8.0)
PATHOGENIC_LR_CUTPOINTS = tuple(EP_BASE**ep for ep in PATHOGENIC_EP_CUTPOINTS)
RECIPROCAL_LR_CUTPOINTS = tuple(1.0 / value for value in reversed(PATHOGENIC_LR_CUTPOINTS))
SIGNED_TAVTIGIAN_LR_CUTPOINTS = (
    *RECIPROCAL_LR_CUTPOINTS,
    *PATHOGENIC_LR_CUTPOINTS,
)
LR_AXIS_CUTPOINTS = (*RECIPROCAL_LR_CUTPOINTS, 1.0, *PATHOGENIC_LR_CUTPOINTS)
TIER_RANKS = tuple(range(-4, 5))

PATHOGENIC_LR_DISPLAY_LABELS = ("2.08", "4.3", "18.7", "350")
RECIPROCAL_LR_DISPLAY_LABELS = ("1/350", "1/18.7", "1/4.3", "1/2.08")
LR_AXIS_DISPLAY_LABELS = (
    *RECIPROCAL_LR_DISPLAY_LABELS,
    "1",
    *PATHOGENIC_LR_DISPLAY_LABELS,
)

THRESHOLD_CONVENTION_ID = "tavtigian_ep_base_2p08_exact_powers_v1"
TIER_CONTRACT_ID = "signed_tavtigian_ep_base_2p08_v1"
TIER_BOUNDARY_CONVENTION = (
    "signed ranks -4 through +4; EP >= positive cutpoint and EP <= negative cutpoint are inclusive; LR=1 maps to rank 0"
)


def ep_from_lr(lr: float) -> float:
    """Convert a positive LR to evidence points under the canonical base."""
    if lr <= 0.0:
        raise ValueError("likelihood ratio must be positive")
    return math.log(lr) / math.log(EP_BASE)


def tier_from_ep(ep: np.ndarray | float) -> np.ndarray:
    """Map evidence points to signed Tavtigian ranks under the tier contract.

    Values use inclusive boundaries at ``+/-1``, ``+/-2``, ``+/-4``, and
    ``+/-8`` evidence points. ``+/-inf`` are valid one-sided limiting scores
    and map to the extreme signed tiers; only ``nan`` is non-scoreable and
    retains rank zero.
    """
    values = np.asarray(ep, dtype=float)
    ranks = np.zeros(values.shape, dtype=np.int8)
    finite = ~np.isnan(values)
    for rank, threshold in enumerate(PATHOGENIC_EP_CUTPOINTS, start=1):
        ranks[finite & (values >= threshold)] = rank
        ranks[finite & (values <= -threshold)] = -rank
    return ranks


def tier_from_lr(lr: np.ndarray | float) -> np.ndarray:
    """Map positive likelihood ratios to signed Tavtigian ranks.

    Exact powers of :data:`EP_BASE` define the boundaries; rounded LR strings
    remain presentation labels only. Non-finite or nonpositive values are
    treated as non-scoreable and retain rank zero.
    """
    values = np.asarray(lr, dtype=float)
    ranks = np.zeros(values.shape, dtype=np.int8)
    scoreable = np.isfinite(values) & (values > 0.0)
    for rank, threshold in enumerate(PATHOGENIC_LR_CUTPOINTS, start=1):
        ranks[scoreable & (values >= threshold)] = rank
        ranks[scoreable & (values <= 1.0 / threshold)] = -rank
    return ranks


def tier_from_log_lr(log_lr: np.ndarray | float) -> np.ndarray:
    """Map log likelihood ratios to signed Tavtigian ranks.

    This is the canonical route for numerically extreme endpoint tails.  It
    avoids exponentiating a resolved log-ratio merely to underflow or overflow
    before assigning a tier.  ``+/-inf`` are legitimate one-sided limiting
    evidence values and map to the corresponding extreme tier; ``nan`` stays
    non-scoreable at zero.
    """

    values = np.asarray(log_lr, dtype=float)
    ranks = np.zeros(values.shape, dtype=np.int8)
    scoreable = ~np.isnan(values)
    log_base = math.log(EP_BASE)
    for rank, ep_threshold in enumerate(PATHOGENIC_EP_CUTPOINTS, start=1):
        threshold = ep_threshold * log_base
        ranks[scoreable & (values >= threshold)] = rank
        ranks[scoreable & (values <= -threshold)] = -rank
    return ranks
