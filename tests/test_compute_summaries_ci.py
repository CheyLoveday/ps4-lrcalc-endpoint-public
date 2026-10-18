from __future__ import annotations

import pytest

from scripts.pipeline.compute_summaries import ci_bounds, ci_text, wilson_bounds


def test_wilson_zero_successes_has_nonzero_upper_bound() -> None:
    lo, hi = wilson_bounds(0, 10000)

    assert lo == pytest.approx(0.0)
    assert hi > 0.0
    assert ci_text(0.0, 10000) != "[0.000, 0.000]"


def test_wilson_all_successes_has_lower_bound_below_one() -> None:
    lo, hi = wilson_bounds(10000, 10000)

    assert lo < 1.0
    assert hi == pytest.approx(1.0)


def test_current_top_sweep_cell_uses_wilson_not_wald() -> None:
    lo, hi = ci_bounds(0.381, 10000)

    assert lo == pytest.approx(0.371529, abs=1e-6)
    assert hi == pytest.approx(0.390562, abs=1e-6)
