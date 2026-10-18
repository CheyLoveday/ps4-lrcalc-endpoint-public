"""Canonical PS4-LR plug-in vs fixed-margin evidence-point kernel.

This module provides a single vectorised function, :func:`delta_EP_kernel`,
that every consumer of the contour-lattice layer imports. Its outputs are
bit-for-bit identical to the established row scorer in
``scripts/pipeline/analyze_azphewas_boundary_comparison.py`` / the stored
``plug_in_EP``, ``fixed_margin_EP``, ``delta_EP`` columns produced by
``scripts/score_full_variantlevel_gene_anchor.py``.

Design notes:

* Inputs are integer (``a``, ``b``) carrier counts plus scalar cohort totals
  (``n1``, ``n2``) and target odds ratio ``x``. ``c = n1 - a`` and
  ``d = n2 - b`` are derived internally and never accepted as inputs.
* ``EP_LOG_BASE`` is the natural log of ``2.08`` (NOT ``log2``).
* No I/O, no config coupling, no CLI (an optional ``__main__`` sanity-print is
  included for eyeball debugging).
* The ``with_null=True`` branch computes the ``x = 1`` slice via a recursive
  self-call on ``(a, b, n1, n2)`` so the null-only formula is never
  duplicated.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from scripts.pipeline.beta_tails import EPS, beta_log_lr
from scripts.pipeline.evidence_thresholds import EP_BASE, tier_from_ep
from scripts.pipeline.fixed_boundary import fixed_boundary_p_vector as _canonical_fixed_boundary_p_vector

EP_LOG_BASE: float = math.log(EP_BASE)


def _fixed_boundary_p_vector(
    x: float,
    n1: float,
    n2: float,
    n: np.ndarray,
) -> np.ndarray:
    """Compatibility alias for the shared stable fixed-boundary solver."""

    return _canonical_fixed_boundary_p_vector(x, n1, n2, n)


def _beta_lr_ep(
    a: np.ndarray,
    b: np.ndarray,
    p_assoc: np.ndarray,
    p_non: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Stable beta-integral log-LR and EP with a compatibility diagnostic.

    The third return value is retained under the historical name
    ``saturated`` by callers.  It is now true when a finite-binomial-tail
    recovery was required or a genuine two-sided zero makes the ratio
    undefined.  Underflow recovery does *not* mask a resolvable score.
    """
    alpha = a + 1.0
    beta_ = b + 1.0
    tails = beta_log_lr(alpha, beta_, p_assoc, p_non)
    log_lr = tails["log_lr"]
    ep = log_lr / EP_LOG_BASE
    saturated = tails["underflow_recovered"] | tails["genuine_double_zero"]
    return log_lr, ep, saturated


def delta_EP_kernel(
    a: np.ndarray | int,
    b: np.ndarray | int,
    n1: int,
    n2: int,
    x: float,
    *,
    with_null: bool = False,
) -> dict[str, np.ndarray]:
    """Compute plug-in vs fixed-margin EP and delta_EP on an (a, b) lattice.

    Parameters
    ----------
    a, b
        Integer case-carrier and control-carrier counts. May be Python ints,
        NumPy scalars, 1D arrays, or 2D meshgrids. Broadcast via numpy rules.
    n1, n2
        Cohort case and control totals (scalars).
    x
        Target odds ratio. Must be positive.
    with_null
        If True, also return ``delta_EP_null`` (the x = 1 slice via recursive
        self-call), ``delta_EP_target`` (``delta_EP - delta_EP_null``), and
        ``R_x`` (``plug_in_logLR - fixed_logLR``, provided for Lean crosswalk
        readers).

    Returns
    -------
    dict
        Keys ``plug_in_EP``, ``fixed_EP``, ``delta_EP``, ``plug_in_logLR``,
        ``fixed_logLR``, ``K_1``, ``K_x``, ``OR_hat``,
        ``comparison_scoreable``, ``p_plug_in_assoc``, ``p_plug_in_non``,
        ``p_fixed_assoc``, ``p_fixed_non``, ``saturated_plug_in``,
        ``saturated_fixed``. All arrays share the broadcast shape of
        ``(a, b)``. When ``with_null`` is True, also ``delta_EP_null``,
        ``delta_EP_target``, ``R_x``.

    Notes
    -----
    * ``plug_in_EP`` and ``plug_in_logLR`` are NaN where ``(c + d) == 0``
      (``leaky_scoreable`` is False). This matches the semantics stored in
      the scored CSVs via
      ``scripts/score_full_variantlevel_gene_anchor.py``.
    * Stable finite-binomial-tail identities replace clipping when an
      incomplete-beta tail approaches underflow.  A genuine two-sided zero
      remains NaN; one-sided limiting evidence remains ``+/-inf``.
      ``saturated_*`` remains a compatibility diagnostic and marks tail
      recovery or a genuine two-sided zero, not a forced finite score.
    * ``OR_hat`` is NaN where ``b * c == 0``.
    """
    if x <= 0.0:
        raise ValueError("target OR must be positive")

    # Float64 copies of the integer counts for the float math. K_1 / K_x /
    # OR_hat remain integer-arithmetic quantities (cast to float for numerics
    # but exact for integer inputs).
    a_arr = np.asarray(a)
    b_arr = np.asarray(b)
    broadcast_shape = np.broadcast_shapes(a_arr.shape, b_arr.shape)
    a_f = np.broadcast_to(a_arr.astype(np.float64), broadcast_shape).astype(np.float64, copy=True)
    b_f = np.broadcast_to(b_arr.astype(np.float64), broadcast_shape).astype(np.float64, copy=True)

    n1_f = float(n1)
    n2_f = float(n2)

    c_f = n1_f - a_f
    d_f = n2_f - b_f
    n_f = a_f + b_f

    # Plug-in (leaky) boundaries.
    leaky_scoreable = (c_f + d_f) > 0.0
    p_leaky_assoc = np.full(broadcast_shape, np.nan, dtype=np.float64)
    p_leaky_non = np.full(broadcast_shape, np.nan, dtype=np.float64)
    np.divide(x * c_f, x * c_f + d_f, out=p_leaky_assoc, where=leaky_scoreable)
    np.divide(c_f, c_f + d_f, out=p_leaky_non, where=leaky_scoreable)
    p_leaky_assoc = np.clip(p_leaky_assoc, 0.0, 1.0)
    p_leaky_non = np.clip(p_leaky_non, 0.0, 1.0)

    # Fixed-margin boundaries.
    p_fixed_assoc = _fixed_boundary_p_vector(x, n1_f, n2_f, n_f)
    p_fixed_assoc = np.broadcast_to(p_fixed_assoc, broadcast_shape).astype(np.float64, copy=True)
    p_fixed_non = np.full(broadcast_shape, n1_f / (n1_f + n2_f), dtype=np.float64)

    # Beta-integral log-LR / EP. The third return element flags cells where
    # BOTH betaincc and betainc underflow at-or-below EPS; those cells are
    # already NaN in log_lr / ep (see _beta_lr_ep) but we surface the
    # boolean separately for provenance and downstream counting.
    log_lr_leaky, ep_leaky, saturated_leaky = _beta_lr_ep(
        a_f, b_f, p_leaky_assoc, p_leaky_non
    )
    log_lr_fixed, ep_fixed, saturated_fixed = _beta_lr_ep(
        a_f, b_f, p_fixed_assoc, p_fixed_non
    )

    # Match score_full_variantlevel_gene_anchor.py: NaN-mask the plug-in side
    # where leaky_scoreable is False so the stored CSV semantics hold.
    ep_leaky = np.where(leaky_scoreable, ep_leaky, np.nan)
    log_lr_leaky = np.where(leaky_scoreable, log_lr_leaky, np.nan)
    saturated_leaky = saturated_leaky & leaky_scoreable  # only meaningful where scoreable

    delta_ep = ep_leaky - ep_fixed
    comparison_scoreable = leaky_scoreable & np.isfinite(delta_ep)

    # Geometry quantities. Cast to float64 so outputs are consistently shaped
    # even if a/b were ints; integer-exact for integer inputs.
    k_1 = a_f * d_f - b_f * c_f
    k_x = a_f * d_f - float(x) * b_f * c_f
    bc = b_f * c_f
    or_hat = np.full(broadcast_shape, np.nan, dtype=np.float64)
    np.divide(a_f * d_f, bc, out=or_hat, where=bc > 0.0)

    # Wrap every output as a numpy ndarray so the returned dict's values are
    # uniformly typed regardless of whether the (a, b) inputs were Python
    # scalars, 0-d numpy scalars, or higher-rank arrays.
    result: dict[str, np.ndarray] = {
        "plug_in_EP": np.asarray(ep_leaky),
        "fixed_EP": np.asarray(ep_fixed),
        "delta_EP": np.asarray(delta_ep),
        "plug_in_logLR": np.asarray(log_lr_leaky),
        "fixed_logLR": np.asarray(log_lr_fixed),
        "K_1": np.asarray(k_1),
        "K_x": np.asarray(k_x),
        "OR_hat": np.asarray(or_hat),
        "comparison_scoreable": np.asarray(comparison_scoreable),
        "p_plug_in_assoc": np.asarray(p_leaky_assoc),
        "p_plug_in_non": np.asarray(p_leaky_non),
        "p_fixed_assoc": np.asarray(p_fixed_assoc),
        "p_fixed_non": np.asarray(p_fixed_non),
        "saturated_plug_in": np.asarray(saturated_leaky),
        "saturated_fixed": np.asarray(saturated_fixed),
    }

    if with_null:
        # Recursive self-call at x = 1 on the same (a, b, n1, n2). Never
        # inline the x=1 algebra -- the whole point of the self-call rule is
        # to keep the null-only slice semantically tied to the target slice.
        null_result = delta_EP_kernel(a, b, n1, n2, 1.0)
        delta_ep_null = null_result["delta_EP"]
        result["delta_EP_null"] = np.asarray(delta_ep_null)
        result["delta_EP_target"] = np.asarray(delta_ep - delta_ep_null)
        result["R_x"] = np.asarray(log_lr_leaky - log_lr_fixed)

    return result


# ---------------------------------------------------------------------------
# Amendment 2026-04-23: public canonical alias + lattice wrapper + tier helper.
#
# The contour-lattice tier-shift amendment promotes ``tier_shift`` to the
# primary clinical map and specifies that the
# canonical public kernel name is ``delta_ep``. The richer dict returned by
# ``delta_EP_kernel`` is a superset of the amendment's contract, so
# ``delta_ep`` is exposed as a thin alias (Option A in the amendment) rather
# than renaming the existing keys (which would break the Task 2 parity test
# and the Lean crosswalk).
# ---------------------------------------------------------------------------


#: Canonical public name going forward (amendment 2026-04-23). Interchangeable
#: with :func:`delta_EP_kernel`; the latter is kept for the parity test and
#: Lean crosswalk.
delta_ep = delta_EP_kernel


def map_config(
    n1: int,
    n2: int,
    x: float,
    a_bounds: tuple[int, int],
    b_bounds: tuple[int, int],
    *,
    x1_cache: dict[str, np.ndarray] | None = None,
) -> dict[str, np.ndarray]:
    """Evaluate the canonical kernel on a full integer (a, b) meshgrid.

    This is the lattice-wrapper half of the two-function API described in
    ``AMENDMENT_tier_shift_primary.md``. Its behaviour is defined to be the
    per-cell evaluation of :func:`delta_ep` over the integer meshgrid
    ``a in [a_bounds[0], a_bounds[1]]`` x ``b in [b_bounds[0], b_bounds[1]]``
    (both inclusive), plus derived fields ``delta_null``, ``delta_target``,
    ``tier_plug``, ``tier_fixed``, and ``tier_shift``.

    Parameters
    ----------
    n1, n2
        Cohort totals (scalars).
    x
        Target odds ratio; must be positive.
    a_bounds, b_bounds
        Inclusive (a_min, a_max) / (b_min, b_max) integer bounds. Typically
        ``a_min == 0`` and ``b_min == 0``.
    x1_cache
        Optional: the raw return dict of :func:`delta_ep` evaluated at
        ``x = 1.0`` on the same ``(a_bounds, b_bounds, n1, n2)``. When
        supplied, reused to skip the redundant null-slice evaluation (which
        dominates runtime for the BRCA1 lattice). Must contain key
        ``delta_EP``. The mismatch case (different shape / different n1, n2)
        is *not* validated here; callers are responsible for ensuring the
        cache corresponds to the same lattice.

    Returns
    -------
    dict
        Keyed outputs, with 2D arrays shaped ``(len(a_axis), len(b_axis))``
        under ``indexing="ij"``:

        * ``plug_ep``, ``fixed_ep``, ``delta_ep`` (float64): EP quantities.
        * ``delta_null`` (float64): ``delta_ep`` at x = 1 on the same lattice.
        * ``delta_target`` (float64): ``delta_ep - delta_null``.
        * ``k1``, ``kx`` (float64): mechanism-boundary geometry.
        * ``or_hat`` (float64): empirical OR, NaN where b*c == 0.
        * ``tier_plug``, ``tier_fixed`` (int8): ACMG tier ranks per cell.
        * ``tier_shift`` (int8): ``tier_plug - tier_fixed``, the primary
          clinical map.
        * ``mask_strict`` (bool): ``actionable_plug & actionable_fixed &
          disagree & observed`` where the ``actionable`` predicates require
          each EP in the curator-actionable band ``[-8, +8]``, ``disagree``
          requires ``|delta_ep| >= 1``, and ``observed`` requires
          ``a + b >= 1``.
        * ``mask_cross`` (bool): ``(actionable_plug | actionable_fixed) &
          disagree & observed``. The ``observed`` guard is a surgical
          exclusion of the degenerate ``(a, b) = (0, 0)`` corner where the
          fixed-margin boundary quadratic becomes ill-posed (``n = a + b = 0``
          makes ``a_coef = 0``) and ``ep_fixed`` saturates near the
          Beta-integral clamp floor; see
          ``AMENDMENT_II_actionable_disagreement_mask.md``.
        * ``saturated_plug``, ``saturated_fixed`` (bool): per-cell flags
          marking cells where both the upper-tail ``betaincc`` and the
          lower-tail ``betainc`` underflow at-or-below :data:`EPS`. The
          kernel NaN-masks ``plug_ep`` / ``fixed_ep`` on those cells (see
          :func:`_beta_lr_ep` docstring); the boolean flags are exposed
          here for downstream provenance / counting.
        * ``a_axis``, ``b_axis`` (int64): the 1D lattice axes.
        * ``x1_result`` (dict): the raw kernel dict at x = 1. Pass this back
          as ``x1_cache`` on the next ``map_config`` call for the same
          lattice to avoid recomputing the null slice.

    Notes
    -----
    Internal kernel keys (``plug_in_EP``, ``fixed_EP``, ``delta_EP``,
    ``K_1``, ``K_x``, ``OR_hat``) are not renamed; this wrapper bridges the
    naming to the lowercase-underscore surface the amendment specifies.
    """
    if x <= 0.0:
        raise ValueError("target OR must be positive")

    a_min, a_max = a_bounds
    b_min, b_max = b_bounds
    if a_min < 0 or b_min < 0:
        raise ValueError(
            f"a_bounds/b_bounds must be non-negative (got {a_bounds}, {b_bounds})"
        )
    if a_max < a_min or b_max < b_min:
        raise ValueError(
            f"a_bounds/b_bounds must be non-decreasing (got {a_bounds}, {b_bounds})"
        )

    a_axis = np.arange(a_min, a_max + 1, dtype=np.int64)
    b_axis = np.arange(b_min, b_max + 1, dtype=np.int64)
    A, B = np.meshgrid(a_axis, b_axis, indexing="ij")

    target_result = delta_EP_kernel(A, B, n1, n2, float(x), with_null=False)

    if x1_cache is None:
        x1_result = delta_EP_kernel(A, B, n1, n2, 1.0, with_null=False)
    else:
        x1_result = x1_cache

    delta_null = np.asarray(x1_result["delta_EP"], dtype=np.float64)
    delta_ep_at_x = np.asarray(target_result["delta_EP"], dtype=np.float64)
    delta_target = delta_ep_at_x - delta_null

    plug_ep = np.asarray(target_result["plug_in_EP"], dtype=np.float64)
    fixed_ep = np.asarray(target_result["fixed_EP"], dtype=np.float64)
    tier_plug = tier_from_ep(plug_ep)
    tier_fixed = tier_from_ep(fixed_ep)
    tier_shift = (tier_plug.astype(np.int16) - tier_fixed.astype(np.int16)).astype(
        np.int8
    )

    # ---------------------------------------------------------------
    # Amendment II 2026-04-23: actionable-disagreement masks.
    #
    # The predicate definitions are from the contour-lattice AMENDMENT II
    # planning contract. Fully vectorised. NaN EPs (from
    # ``plug_ep`` on unscoreable cells) evaluate to False in both the
    # ``in [-8, 8]`` band test and the ``>= 1`` magnitude test, so they
    # automatically contribute False to both masks.
    #
    # Surgical ``(a + b) >= 1`` corner guard (2026-04-23 revision): both
    # masks require at least one observed carrier so the degenerate
    # ``(a, b) = (0, 0)`` cell is excluded unconditionally. At ``(0, 0)``
    # the fixed-margin quadratic has ``a_coef = n * (x - 1) = 0`` for every
    # non-unity ``x`` and ``ep_fixed`` saturates near the Beta-integral
    # clamp floor, producing a spurious ``|delta_ep|`` with no observational
    # support. This is the only lattice corner where the disagreement is an
    # artefact; every other ``(a, b)`` with ``a + b >= 1`` represents a
    # real (possibly saturation-wing) disagreement and must remain in the
    # mask.
    # ---------------------------------------------------------------
    abs_delta_ep = np.abs(delta_ep_at_x)
    actionable_plug = (plug_ep >= -8.0) & (plug_ep <= 8.0)
    actionable_fixed = (fixed_ep >= -8.0) & (fixed_ep <= 8.0)
    disagree = abs_delta_ep >= 1.0
    observed = (A + B) >= 1
    mask_strict = actionable_plug & actionable_fixed & disagree & observed
    mask_cross = (actionable_plug | actionable_fixed) & disagree & observed

    saturated_plug = np.asarray(target_result["saturated_plug_in"], dtype=bool)
    saturated_fixed = np.asarray(target_result["saturated_fixed"], dtype=bool)

    return {
        "plug_ep": plug_ep,
        "fixed_ep": fixed_ep,
        "delta_ep": delta_ep_at_x,
        "abs_delta_ep": abs_delta_ep,
        "delta_null": delta_null,
        "delta_target": delta_target,
        "k1": np.asarray(target_result["K_1"], dtype=np.float64),
        "kx": np.asarray(target_result["K_x"], dtype=np.float64),
        "or_hat": np.asarray(target_result["OR_hat"], dtype=np.float64),
        "tier_plug": tier_plug,
        "tier_fixed": tier_fixed,
        "tier_shift": tier_shift,
        "mask_strict": mask_strict,
        "mask_cross": mask_cross,
        "saturated_plug": saturated_plug,
        "saturated_fixed": saturated_fixed,
        "a_axis": a_axis,
        "b_axis": b_axis,
        "x1_result": x1_result,
    }


def score_cell(
    a: int,
    b: int,
    n1: int,
    n2: int,
    x: float,
) -> dict[str, float | bool]:
    """Per-cell scalar wrapper for the canonical kernel.

    Convenience helper specified by Amendment II 2026-04-23. Internally calls
    :func:`map_config` on the degenerate 1x1 lattice ``(a, a) x (b, b)`` and
    extracts the scalar elements. Not on the hot path; use :func:`map_config`
    directly for lattice evaluation.

    Parameters
    ----------
    a, b
        Case- and control-carrier counts at the cell of interest.
    n1, n2
        Cohort totals.
    x
        Target odds ratio.

    Returns
    -------
    dict[str, float | bool]
        Keys ``ep_plug``, ``ep_fixed``, ``delta_ep``, ``abs_delta_ep``, ``k1``,
        ``kx``, ``or_hat``, ``mask_strict``, ``mask_cross``, ``saturated_plug``,
        ``saturated_fixed``. Float or bool Python scalars (not numpy arrays).
    """
    res = map_config(
        n1=int(n1),
        n2=int(n2),
        x=float(x),
        a_bounds=(int(a), int(a)),
        b_bounds=(int(b), int(b)),
    )
    return {
        "ep_plug": float(res["plug_ep"][0, 0]),
        "ep_fixed": float(res["fixed_ep"][0, 0]),
        "delta_ep": float(res["delta_ep"][0, 0]),
        "abs_delta_ep": float(res["abs_delta_ep"][0, 0]),
        "k1": float(res["k1"][0, 0]),
        "kx": float(res["kx"][0, 0]),
        "or_hat": float(res["or_hat"][0, 0]),
        "mask_strict": bool(res["mask_strict"][0, 0]),
        "mask_cross": bool(res["mask_cross"][0, 0]),
        "saturated_plug": bool(res["saturated_plug"][0, 0]),
        "saturated_fixed": bool(res["saturated_fixed"][0, 0]),
    }


def _demo() -> dict[str, Any]:
    """Run the worked example from the spec and return the scalar outputs."""
    out = delta_EP_kernel(3, 12, 12345, 461234, 17.9, with_null=True)
    scalars: dict[str, Any] = {}
    for key, value in out.items():
        arr = np.asarray(value)
        if arr.ndim == 0:
            scalars[key] = value.item() if hasattr(value, "item") else value
    return scalars


def main() -> None:
    scalars = _demo()
    for key in sorted(scalars):
        print(f"{key} = {scalars[key]!r}")


if __name__ == "__main__":
    main()
