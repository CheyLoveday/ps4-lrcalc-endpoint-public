"""Unit tests for the :func:`map_config` lattice wrapper.

Covers the amendment 2026-04-23 two-function kernel API: specifically that
:func:`map_config` evaluates :func:`delta_ep` on the integer meshgrid
correctly, derives ``tier_shift = tier_plug - tier_fixed`` element-wise, and
that the ``x1_cache`` hook gives bit-identical output to a fresh call without
the cache.

These tests are deliberately small-lattice so they run in well under a
second even when the full contour lattice builder is expensive.
"""

from __future__ import annotations

import sys

import pytest

pytest.importorskip("numpy")

from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline.delta_EP_kernel import (  # noqa: E402
    delta_ep,
    delta_EP_kernel,
    map_config,
    score_cell,
    tier_from_ep,
)
from scripts.pipeline.evidence_thresholds import (  # noqa: E402
    LR_AXIS_CUTPOINTS,
    PATHOGENIC_LR_CUTPOINTS,
    THRESHOLD_CONVENTION_ID,
    TIER_CONTRACT_ID,
    tier_from_lr,
)


def test_delta_ep_alias_is_canonical_kernel() -> None:
    """The public ``delta_ep`` alias is exactly ``delta_EP_kernel``."""
    assert delta_ep is delta_EP_kernel


def test_tier_from_ep_thresholds() -> None:
    """``tier_from_ep`` matches the AZ-row-scorer bucketing exactly."""
    eps = np.array(
        [
            np.nan,
            -9.0,
            -8.0,
            -4.5,
            -4.0,
            -2.5,
            -2.0,
            -1.5,
            -1.0,
            -0.5,
            0.0,
            0.5,
            1.0,
            1.5,
            2.0,
            2.5,
            4.0,
            4.5,
            8.0,
            9.0,
        ]
    )
    expected = np.array(
        [
            0,
            -4,
            -4,
            -3,
            -3,
            -2,
            -2,
            -1,
            -1,
            0,
            0,
            0,
            1,
            1,
            2,
            2,
            3,
            3,
            4,
            4,
        ],
        dtype=np.int8,
    )
    ranks = tier_from_ep(eps)
    assert ranks.dtype == np.int8
    np.testing.assert_array_equal(ranks, expected)


def test_lr_cutpoints_are_exact_ep_base_powers() -> None:
    expected = np.asarray([2.08**1, 2.08**2, 2.08**4, 2.08**8])
    np.testing.assert_allclose(PATHOGENIC_LR_CUTPOINTS, expected, rtol=0.0, atol=0.0)
    assert LR_AXIS_CUTPOINTS[4] == 1.0
    assert THRESHOLD_CONVENTION_ID == "tavtigian_ep_base_2p08_exact_powers_v1"
    assert TIER_CONTRACT_ID == "signed_tavtigian_ep_base_2p08_v1"


def test_tier_from_lr_uses_signed_inclusive_boundaries() -> None:
    boundaries = np.asarray(LR_AXIS_CUTPOINTS)
    expected = np.arange(-4, 5, dtype=np.int8)
    np.testing.assert_array_equal(tier_from_lr(boundaries), expected)

    below = np.nextafter(boundaries, 0.0)
    above = np.nextafter(boundaries, np.inf)
    np.testing.assert_array_equal(
        tier_from_lr(below),
        np.asarray([-4, -3, -2, -1, 0, 0, 1, 2, 3], dtype=np.int8),
    )
    np.testing.assert_array_equal(
        tier_from_lr(above),
        np.asarray([-3, -2, -1, 0, 0, 1, 2, 3, 4], dtype=np.int8),
    )
    assert int(tier_from_lr(np.asarray([1.0]))[0]) == 0


def test_map_config_shapes_and_tier_shift_identity() -> None:
    """``map_config`` returns the right shapes and preserves the tier-shift identity."""
    out = map_config(n1=1000, n2=10000, x=5.0, a_bounds=(0, 10), b_bounds=(0, 20))

    # Shape assertions: (len(a_axis), len(b_axis)) = (11, 21).
    expected_shape = (11, 21)
    for key in (
        "plug_ep",
        "fixed_ep",
        "delta_ep",
        "abs_delta_ep",
        "delta_null",
        "delta_target",
        "k1",
        "kx",
        "or_hat",
        "tier_plug",
        "tier_fixed",
        "tier_shift",
        "mask_strict",
        "mask_cross",
    ):
        arr = out[key]
        assert arr.shape == expected_shape, (key, arr.shape)

    assert out["a_axis"].shape == (11,)
    assert out["b_axis"].shape == (21,)
    assert out["a_axis"].dtype == np.int64
    assert out["b_axis"].dtype == np.int64
    assert out["tier_plug"].dtype == np.int8
    assert out["tier_fixed"].dtype == np.int8
    assert out["tier_shift"].dtype == np.int8
    assert out["mask_strict"].dtype == np.bool_
    assert out["mask_cross"].dtype == np.bool_

    # Element-wise tier-shift identity.
    expected_tier_shift = (
        out["tier_plug"].astype(np.int16) - out["tier_fixed"].astype(np.int16)
    ).astype(np.int8)
    np.testing.assert_array_equal(out["tier_shift"], expected_tier_shift)


def test_map_config_mask_definitions_elementwise() -> None:
    """Masks match their elementwise definitions and ``mask_strict <= mask_cross``.

    Both masks carry an ``(a + b) >= 1`` corner guard that excludes only the
    degenerate ``(0, 0)`` origin cell (where the fixed-margin quadratic is
    ill-posed). Every other cell in the lattice is admitted purely by the
    in-band / disagreement predicates.
    """
    out = map_config(n1=1000, n2=10000, x=5.0, a_bounds=(0, 10), b_bounds=(0, 20))

    plug_ep = out["plug_ep"]
    fixed_ep = out["fixed_ep"]
    abs_delta_ep = out["abs_delta_ep"]

    # ``abs_delta_ep`` equals ``|delta_ep|`` exactly (NaN preserved).
    np.testing.assert_array_equal(
        np.isnan(abs_delta_ep), np.isnan(out["delta_ep"])
    )
    finite = np.isfinite(out["delta_ep"])
    np.testing.assert_array_equal(
        abs_delta_ep[finite], np.abs(out["delta_ep"][finite])
    )

    a_axis = out["a_axis"]
    b_axis = out["b_axis"]
    A, B = np.meshgrid(a_axis, b_axis, indexing="ij")

    actionable_plug = (plug_ep >= -8.0) & (plug_ep <= 8.0)
    actionable_fixed = (fixed_ep >= -8.0) & (fixed_ep <= 8.0)
    disagree = abs_delta_ep >= 1.0
    observed = (A + B) >= 1

    expected_strict = actionable_plug & actionable_fixed & disagree & observed
    expected_cross = (
        (actionable_plug | actionable_fixed) & disagree & observed
    )

    np.testing.assert_array_equal(out["mask_strict"], expected_strict)
    np.testing.assert_array_equal(out["mask_cross"], expected_cross)

    # Subset relation: strict implies cross on every cell. Both masks share
    # the same ``disagree & observed`` guard, and ``mask_strict`` additionally
    # requires both sides in ``[-8, 8]`` while ``mask_cross`` only requires
    # one side in band -- so strict <= cross elementwise.
    assert np.all(out["mask_strict"] <= out["mask_cross"])


def test_map_config_mask_cross_includes_out_of_band_one_side() -> None:
    """A cell with one-side-only in band is excluded from strict but in cross.

    The MYH7-anchor-scale configuration at ``(a=7, b=500)`` with
    ``n1=475, n2=120430, x=14.537`` produces ``plug_ep = -8.021`` (just outside
    the actionable band on the benign side) and ``fixed_ep = -6.965`` (inside
    the band), with ``|delta_ep| = 1.056 >= 1``. This is exactly the
    one-side-out-of-band disagreement that ``mask_cross`` is designed to
    capture and ``mask_strict`` is designed to exclude.
    """
    out = map_config(
        n1=475, n2=120430, x=14.537, a_bounds=(7, 7), b_bounds=(500, 500)
    )
    plug_ep_val = float(out["plug_ep"][0, 0])
    fixed_ep_val = float(out["fixed_ep"][0, 0])
    abs_d = float(out["abs_delta_ep"][0, 0])

    # Verify the scenario: plug outside [-8, 8], fixed inside, |delta| >= 1.
    assert plug_ep_val < -8.0, plug_ep_val
    assert -8.0 <= fixed_ep_val <= 8.0, fixed_ep_val
    assert abs_d >= 1.0, abs_d

    # Therefore strict must be False, cross must be True.
    assert not bool(out["mask_strict"][0, 0])
    assert bool(out["mask_cross"][0, 0])


def test_map_config_excludes_origin_corner_from_masks() -> None:
    """The ``(a, b) = (0, 0)`` origin cell is rejected by both masks.

    At ``(0, 0)`` the fixed-margin boundary quadratic degenerates
    (``a_coef = n * (x - 1) = 0`` when ``n = a + b = 0``), and on any
    non-unity ``x`` ``ep_fixed`` saturates near the Beta-integral clamp
    floor. This produces a spurious ``|delta_ep|`` with no observational
    support (zero carriers in both cases and controls), which the
    ``(a + b) >= 1`` observation guard excludes from both masks.
    """
    out = map_config(
        n1=15146, n2=144526, x=4.417, a_bounds=(0, 10), b_bounds=(0, 10)
    )

    # (0, 0) must be False in both masks regardless of EP values.
    assert not bool(out["mask_strict"][0, 0])
    assert not bool(out["mask_cross"][0, 0])


def test_map_config_admits_extreme_but_observed_disagreement() -> None:
    """A cell deep in the plug-in saturation wing but observed stays in ``mask_cross``.

    The MSH6-anchor-scale configuration at ``(a=156, b=807)`` with
    ``n1=2865, n2=143431, x=53.9116`` sits in the saturation wing where
    plug-in EP drops past ``-50`` while fixed-margin EP is inside the
    actionable band ``[-8, +8]``. The surgical ``(a + b) >= 1`` guard
    replaces the earlier ``|EP| <= 50`` sanity bound precisely so this kind
    of scientifically legitimate disagreement is retained in ``mask_cross``.
    """
    out = map_config(
        n1=2865, n2=143431, x=53.9116,
        a_bounds=(156, 156), b_bounds=(807, 807),
    )
    plug_ep_val = float(out["plug_ep"][0, 0])
    fixed_ep_val = float(out["fixed_ep"][0, 0])
    abs_d = float(out["abs_delta_ep"][0, 0])

    # Scenario: plug-in out of actionable band (in saturation wing) but
    # finite; fixed-margin in the actionable band; large |delta_ep|; cell
    # has observed carriers.
    assert np.isfinite(plug_ep_val)
    assert plug_ep_val < -8.0, plug_ep_val
    assert -8.0 <= fixed_ep_val <= 8.0, fixed_ep_val
    assert abs_d >= 1.0, abs_d

    # mask_strict is False (plug outside [-8, 8]); mask_cross is True
    # because fixed_ep is in band, methods disagree, and a + b >= 1.
    assert not bool(out["mask_strict"][0, 0])
    assert bool(out["mask_cross"][0, 0])


def test_map_config_nan_plug_ep_excluded_from_both_masks() -> None:
    """A NaN ``plug_ep`` cell (unscoreable: a == n1 and b == n2) is False in both masks."""
    n1, n2 = 50, 30
    # c = n1 - a = 0 and d = n2 - b = 0 => leaky_scoreable = False => plug_ep = NaN.
    out = map_config(n1=n1, n2=n2, x=2.0, a_bounds=(n1, n1), b_bounds=(n2, n2))
    assert np.isnan(float(out["plug_ep"][0, 0]))
    assert np.isnan(float(out["abs_delta_ep"][0, 0]))
    assert not bool(out["mask_strict"][0, 0])
    assert not bool(out["mask_cross"][0, 0])


def test_score_cell_scalar_wrapper_returns_expected_fields() -> None:
    """``score_cell`` returns pure Python scalars with the specified keys."""
    result = score_cell(3, 12, 12345, 461234, 17.9)

    expected_keys = {
        "ep_plug",
        "ep_fixed",
        "delta_ep",
        "abs_delta_ep",
        "k1",
        "kx",
        "or_hat",
        "mask_strict",
        "mask_cross",
        # Added 2026-04-23 clamp-fix: per-cell saturation flags exposed
        # alongside the existing masks. Allows callers to distinguish
        # "NaN because saturated" from "NaN because unscoreable".
        "saturated_plug",
        "saturated_fixed",
    }
    assert set(result.keys()) == expected_keys

    # Scalar types: floats for the numeric fields, bools for the masks.
    for key in ("ep_plug", "ep_fixed", "delta_ep", "abs_delta_ep", "k1", "kx", "or_hat"):
        assert isinstance(result[key], float), (key, type(result[key]))
    for key in ("mask_strict", "mask_cross", "saturated_plug", "saturated_fixed"):
        assert isinstance(result[key], bool), (key, type(result[key]))

    # Cross-check against the lattice wrapper at the same cell.
    lattice = map_config(
        n1=12345, n2=461234, x=17.9, a_bounds=(3, 3), b_bounds=(12, 12)
    )
    assert np.isclose(result["ep_plug"], float(lattice["plug_ep"][0, 0]))
    assert np.isclose(result["ep_fixed"], float(lattice["fixed_ep"][0, 0]))
    assert np.isclose(result["delta_ep"], float(lattice["delta_ep"][0, 0]))
    assert np.isclose(result["abs_delta_ep"], float(lattice["abs_delta_ep"][0, 0]))
    assert result["mask_strict"] == bool(lattice["mask_strict"][0, 0])
    assert result["mask_cross"] == bool(lattice["mask_cross"][0, 0])


def test_map_config_no_carriers_cell_is_neutral_at_x1() -> None:
    """At (a=0, b=0) with x = 1: plug_ep == fixed_ep and tier_shift == 0.

    The task spec asks that "at (a=0, b=0), both methods see no carriers ->
    EP approximately 0 and tier_shift == 0". That holds by construction only
    at x = 1, where ``p_leaky_non == p_fixed_non == n1 / (n1 + n2)`` and
    ``p_leaky_assoc == p_fixed_assoc`` coincide on K_1 = 0 (the origin cell
    trivially satisfies a / n1 == b / n2 == 0). At x != 1 the fixed-margin
    quadratic degenerates at n = 0 (``a_coef = n * (x - 1) = 0``), producing
    a divergent p_fixed_assoc and large negative fixed_EP. That divergent
    value is what the row scorer returns too, and the parity test has
    already pinned it; here we test the coherent x = 1 corner only.
    """
    out = map_config(n1=1000, n2=10000, x=1.0, a_bounds=(0, 10), b_bounds=(0, 20))
    assert np.isclose(
        out["plug_ep"][0, 0], out["fixed_ep"][0, 0], rtol=0.0, atol=1e-12
    )
    assert int(out["tier_shift"][0, 0]) == 0


def test_map_config_delta_target_zero_at_x_equals_one() -> None:
    """``delta_target`` is identically zero when the target x equals 1.0."""
    out = map_config(n1=1000, n2=10000, x=1.0, a_bounds=(0, 10), b_bounds=(0, 20))
    # When x = 1 the target-slice and the null-slice coincide so delta_target
    # must be exactly zero everywhere on the lattice.
    np.testing.assert_array_equal(
        out["delta_target"], np.zeros_like(out["delta_target"])
    )


def test_map_config_x1_cache_roundtrip_is_bit_identical() -> None:
    """Passing ``x1_cache`` from a prior call gives bit-identical output."""
    fresh = map_config(n1=1000, n2=10000, x=5.0, a_bounds=(0, 10), b_bounds=(0, 20))

    # Rebuild the x1 cache separately (as a lattice builder loop would).
    x1 = delta_EP_kernel(
        *np.meshgrid(
            np.arange(0, 11, dtype=np.int64),
            np.arange(0, 21, dtype=np.int64),
            indexing="ij",
        ),
        1000,
        10000,
        1.0,
        with_null=False,
    )

    cached = map_config(
        n1=1000, n2=10000, x=5.0, a_bounds=(0, 10), b_bounds=(0, 20), x1_cache=x1
    )

    # Every 2D array must be bit-for-bit equal (allowing NaN == NaN).
    for key in (
        "plug_ep",
        "fixed_ep",
        "delta_ep",
        "abs_delta_ep",
        "delta_null",
        "delta_target",
        "k1",
        "kx",
        "or_hat",
        "tier_plug",
        "tier_fixed",
        "tier_shift",
        "mask_strict",
        "mask_cross",
    ):
        fresh_arr = fresh[key]
        cached_arr = cached[key]
        assert fresh_arr.dtype == cached_arr.dtype, (key, fresh_arr.dtype, cached_arr.dtype)
        if np.issubdtype(fresh_arr.dtype, np.floating):
            # Mask matching NaNs, require bit-equal on the rest.
            mask_f = np.isnan(fresh_arr)
            mask_c = np.isnan(cached_arr)
            np.testing.assert_array_equal(mask_f, mask_c, err_msg=f"{key} NaN mask")
            np.testing.assert_array_equal(
                fresh_arr[~mask_f], cached_arr[~mask_c], err_msg=f"{key} finite"
            )
        else:
            np.testing.assert_array_equal(fresh_arr, cached_arr, err_msg=key)
