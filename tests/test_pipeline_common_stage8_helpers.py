"""Unit tests for the Stage 8 helpers added to scripts/pipeline_common.py.

Covers:

- `clopper_pearson_proportion_ci` boundary behaviour at zero / full counts.
- `conservative_cp_or_bounds` point estimate, interval ordering, log10-LR width.
- `clip_ep` NaN preservation and bound enforcement.
- `disagreement_masks` exactly reproduces the locked predicate on the
  boundary cases from the strategy memo: (8, 7), (7, 9), (8, 9), (-9, 9).
"""
# ruff: noqa: E402
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline_common import (
    clip_ep,
    clopper_pearson_or_ci,
    clopper_pearson_proportion_ci,
    conservative_cp_or_bounds,
    disagreement_masks,
    load_json,
    write_json,
)

# ---------------------------------------------------------------------------
# Clopper-Pearson proportion CI
# ---------------------------------------------------------------------------


def test_proportion_ci_zero_successes_lower_is_zero() -> None:
    lo, up = clopper_pearson_proportion_ci(0, 100)
    assert float(lo) == 0.0
    assert 0.0 < float(up) < 1.0


def test_proportion_ci_full_successes_upper_is_one() -> None:
    lo, up = clopper_pearson_proportion_ci(100, 100)
    assert float(up) == 1.0
    assert 0.0 < float(lo) < 1.0


def test_proportion_ci_zero_trials_returns_nan() -> None:
    lo, up = clopper_pearson_proportion_ci(0, 0)
    assert np.isnan(float(lo))
    assert np.isnan(float(up))


def test_proportion_ci_brackets_point_estimate() -> None:
    lo, up = clopper_pearson_proportion_ci(7, 30)
    p_hat = 7 / 30
    assert float(lo) <= p_hat <= float(up)


def test_proportion_ci_rejects_successes_gt_trials() -> None:
    with pytest.raises(ValueError):
        clopper_pearson_proportion_ci(11, 10)


# ---------------------------------------------------------------------------
# Conservative CP-derived OR bounds
# ---------------------------------------------------------------------------


def test_or_ci_point_estimate_matches_2x2_formula() -> None:
    res = conservative_cp_or_bounds(3, 1, 100, 1000)
    or_hat = (3 * 1000) / (1 * 100)
    assert float(res["or_hat"]) == pytest.approx(or_hat, rel=1e-9)


def test_or_ci_orders_lower_below_hat_below_upper() -> None:
    res = conservative_cp_or_bounds(5, 5, 1000, 10000)
    assert float(res["or_lower"]) <= float(res["or_hat"]) <= float(res["or_upper"])


def test_or_ci_widens_at_lower_counts() -> None:
    wide = conservative_cp_or_bounds(1, 1, 1000, 10000)
    narrow = conservative_cp_or_bounds(50, 50, 1000, 10000)
    assert float(wide["log10_lr_ci_width"]) > float(narrow["log10_lr_ci_width"])


def test_or_ci_labels_conservative_cp_endpoint_method() -> None:
    res = conservative_cp_or_bounds(5, 5, 1000, 10000)

    assert res["or_interval_method"] == "conservative_cp_endpoint_combination"
    assert res["or_interval_label"] == "conservative CP_endpoint_lower/CP_endpoint_upper OR bounds; not a 95% OR confidence interval"
    assert res["or_interval_is_conditional_exact"] is False
    assert res["or_interval_alpha"] == pytest.approx(0.05)


def test_or_ci_handles_zero_a_returns_or_hat_zero() -> None:
    res = conservative_cp_or_bounds(0, 1, 100, 1000)
    assert float(res["or_hat"]) == 0.0


def test_or_ci_vectorised_shapes_match_inputs() -> None:
    a = np.array([1, 5, 50])
    b = np.array([1, 5, 50])
    c = np.array([1000, 1000, 1000])
    d = np.array([10000, 10000, 10000])
    res = conservative_cp_or_bounds(a, b, c, d)
    for key in ("or_hat", "or_lower", "or_upper", "log10_lr_ci_width"):
        assert res[key].shape == (3,)


def test_legacy_or_ci_name_matches_conservative_bounds() -> None:
    legacy = clopper_pearson_or_ci(3, 1, 100, 1000)
    current = conservative_cp_or_bounds(3, 1, 100, 1000)

    assert float(legacy["or_hat"]) == pytest.approx(float(current["or_hat"]))
    assert legacy["or_interval_method"] == current["or_interval_method"]


# ---------------------------------------------------------------------------
# clip_ep
# ---------------------------------------------------------------------------


def test_clip_preserves_nan() -> None:
    arr = np.array([1.0, np.nan, -2.0])
    out = clip_ep(arr, cap=8.0)
    assert np.isnan(out[1])
    assert out[0] == 1.0
    assert out[2] == -2.0


def test_clip_caps_above_and_below() -> None:
    arr = np.array([10.0, -10.0, 0.5])
    out = clip_ep(arr, cap=8.0)
    assert out[0] == 8.0
    assert out[1] == -8.0
    assert out[2] == 0.5


# ---------------------------------------------------------------------------
# disagreement_masks: locked predicate boundary cases
# ---------------------------------------------------------------------------


def _masks_for_ep_pair(ep_p: float, ep_f: float, *, observed: bool = True) -> dict:
    """Run disagreement_masks for a single (ep_p, ep_f) cell."""
    ep_p_arr = np.array([ep_p])
    ep_f_arr = np.array([ep_f])
    tier_zero = np.zeros(1, dtype=int)
    a_plus_b = np.array([1 if observed else 0])
    return disagreement_masks(ep_p_arr, ep_f_arr, tier_zero, tier_zero, a_plus_b=a_plus_b)


def test_clipped_predicate_8_to_7_counts() -> None:
    """8 → 7 has |Δ_clipped| = 1, both in band; counts as disagreement."""
    out = _masks_for_ep_pair(8.0, 7.0)
    assert bool(out["mask_clipped_disagree"][0]) is True
    assert bool(out["mask_raw_disagree"][0]) is True


def test_clipped_predicate_7_to_9_counts() -> None:
    """7 → 9 has |Δ_clipped| = 1 (clip 9→8); counts as disagreement."""
    out = _masks_for_ep_pair(7.0, 9.0)
    assert bool(out["mask_clipped_disagree"][0]) is True


def test_clipped_predicate_8_to_9_does_not_count() -> None:
    """8 → 9 has |Δ_clipped| = 0 (both clip to 8); does NOT count."""
    out = _masks_for_ep_pair(8.0, 9.0)
    assert bool(out["mask_clipped_disagree"][0]) is False
    # Raw predicate still counts (|Δ_raw| = 1)
    assert bool(out["mask_raw_disagree"][0]) is True


def test_clipped_predicate_neg9_to_pos9_counts_at_16() -> None:
    """-9 → 9 has clipped (-8, 8); |Δ_clipped| = 16 ≥ 1; counts."""
    out = _masks_for_ep_pair(-9.0, 9.0)
    assert bool(out["mask_clipped_disagree"][0]) is True
    assert float(out["delta_ep_clipped"][0]) == -16.0


def test_disagreement_masks_skip_unscoreable_when_a_plus_b_zero() -> None:
    out = _masks_for_ep_pair(8.0, 7.0, observed=False)
    assert bool(out["mask_clipped_disagree"][0]) is False


def test_disagreement_masks_skip_unscoreable_when_nan() -> None:
    out = _masks_for_ep_pair(np.nan, 7.0)
    assert bool(out["mask_clipped_disagree"][0]) is False
    assert bool(out["mask_raw_disagree"][0]) is False


def test_tier_flip_independent_of_ep_magnitude() -> None:
    """Tier flip fires when tier_p ≠ tier_f even if EPs are similar."""
    # tier 1 vs tier 2 with ep_p ≈ ep_f
    ep_p = np.array([1.5])
    ep_f = np.array([2.0])
    tier_p = np.array([1], dtype=int)
    tier_f = np.array([2], dtype=int)
    a_plus_b = np.array([1])
    out = disagreement_masks(ep_p, ep_f, tier_p, tier_f, a_plus_b=a_plus_b)
    assert bool(out["mask_tier_flip"][0]) is True
    assert int(out["delta_tier"][0]) == -1


def test_write_json_serializes_nonfinite_values_as_null(tmp_path: Path) -> None:
    out = tmp_path / "payload.json"
    write_json(out, {"nan": np.nan, "posinf": np.inf, "nested": [1.0, -np.inf]})

    text = out.read_text(encoding="utf-8")
    assert "NaN" not in text
    assert "Infinity" not in text
    assert load_json(out) == {"nan": None, "nested": [1.0, None], "posinf": None}
