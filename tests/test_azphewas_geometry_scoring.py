from __future__ import annotations

import importlib.util
import math
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("numpy")
pytest.importorskip("pandas")

import numpy as np
import pandas as pd


REPO_ROOT = Path(__file__).resolve().parents[1]
AZ_SCRIPT = REPO_ROOT / "scripts" / "pipeline" / "analyze_azphewas_boundary_comparison.py"


def load_az_module() -> Any:
    spec = importlib.util.spec_from_file_location("az_boundary_test", AZ_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def source_row(a: int, b: int, c: int, d: int, index: int) -> dict[str, Any]:
    n1 = a + c
    n2 = b + d
    odds_ratio = (a * d) / (b * c) if b * c else math.inf
    return {
        "source_row": index,
        "row_id": f"GENE:variant:{index}:afr",
        "gene": "GENE",
        "variant_name": f"variant_{index}",
        "consequence_type": "missense_variant",
        "consequence_scope": "missense",
        "cdna_change": "c.1A>G",
        "aa_change": "p.X1Y",
        "phenotype_id": f"phe_{index}",
        "phenotype_name": f"phenotype {index}",
        "category_short_name": "test",
        "ancestry": "afr",
        "pvalue": 0.01,
        "odds_ratio": odds_ratio,
        "odds_ratio_lci": odds_ratio / 2 if math.isfinite(odds_ratio) else math.inf,
        "odds_ratio_uci": odds_ratio * 2 if math.isfinite(odds_ratio) else math.inf,
        "no_cases": n1,
        "no_controls": n2,
        "case_carriers": a,
        "control_carriers": b,
        "case_noncarriers": c,
        "control_noncarriers": d,
        "n_total_carriers": a + b,
        "case_carrier_bin": "test",
        "control_carrier_bin": "test",
        "total_carrier_bin": "test",
        "lr_landscape_zone": "test",
        "case_carrier_fraction": a / n1,
        "control_carrier_fraction": b / n2,
        "case_fraction_bucket": "test",
        "strict_sparse_control_acute": False,
        "case_fraction_ge_1pct": True,
        "case_fraction_ge_3pct": True,
        "case_fraction_ge_10pct": False,
    }


def synthetic_source() -> pd.DataFrame:
    rows = [
        source_row(20, 266, 20, 802, 0),
        source_row(3, 15, 80, 400, 1),
        source_row(8, 1, 100, 1000, 2),
    ]
    return pd.DataFrame(rows)


def test_geometry_columns_and_ep_scaling_are_emitted() -> None:
    az = load_az_module()
    scored = az.score_target(synthetic_source(), 5.0)
    required = {
        "q_observed",
        "geometry_K1",
        "geometry_Kx",
        "carrier_mass_n",
        "geometry_null_regime",
        "geometry_target_regime",
        "delta_logLR_leaky_minus_fixed",
        "abs_delta_logLR",
        "delta_EP_from_logLR",
        "abs_delta_EP_from_logLR",
        "kl_to_method_c_assoc_interval",
        "kl_to_method_c_nonassoc_interval",
        "kl_to_method_d_assoc_interval",
        "kl_to_method_d_nonassoc_interval",
        "kl_proxy_delta_logLR_leaky_minus_fixed",
        "kl_proxy_delta_EP_leaky_minus_fixed",
    }
    assert required <= set(scored.columns)
    assert len(scored) == 3

    scoreable = scored["comparison_scoreable"].astype(bool)
    np.testing.assert_allclose(
        scored.loc[scoreable, "delta_EP_leaky_minus_fixed"],
        scored.loc[scoreable, "delta_EP_from_logLR"],
        rtol=0.0,
        atol=1e-12,
    )
    np.testing.assert_allclose(
        scored.loc[scoreable, "abs_delta_EP"],
        scored.loc[scoreable, "abs_delta_EP_from_logLR"],
        rtol=0.0,
        atol=1e-12,
    )


def test_hand_checked_regimes_for_atm_like_row() -> None:
    az = load_az_module()
    scored = az.score_target(pd.DataFrame([source_row(20, 266, 20, 802, 0)]), 5.0).iloc[0]

    assert scored["geometry_K1"] == 20 * 802 - 266 * 20
    assert scored["geometry_Kx"] == 20 * 802 - 5 * 266 * 20
    assert scored["geometry_K1"] > 0
    assert scored["geometry_Kx"] < 0
    assert scored["geometry_null_regime"] == "K1_positive_q_above_null"
    assert scored["geometry_target_regime"] == "Kx_negative_q_below_target"
    assert bool(scored["observed_above_method_c_null"])
    assert bool(scored["observed_above_method_d_null"])
    assert not bool(scored["observed_above_method_c_target"])
    assert not bool(scored["observed_above_method_d_target"])


def test_target_scoring_preserves_row_counts() -> None:
    az = load_az_module()
    source = synthetic_source()
    for target_or in [2.0, 5.0, 20.0]:
        scored = az.score_target(source, target_or)
        assert len(scored) == len(source)
        assert scored["target_or"].eq(target_or).all()
        assert scored["comparison_scoreable"].astype(bool).all()
