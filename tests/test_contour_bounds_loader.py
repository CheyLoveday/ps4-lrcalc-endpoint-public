from __future__ import annotations

"""Unit tests for ``scripts.pipeline.contour_bounds_loader``.

Covers:

- Positive path: every checked-in YAML under ``config/contour_bounds/``
  round-trips through :func:`load_bounds` and :func:`validate_bounds`.
- Negative paths: in-memory bad configs trigger :class:`SystemExit` with
  specific messages, exercising the rationale, ``x_targets``, and
  bound-capping validators.

This test file follows the same bootstrap pattern as
``tests/test_tracked_quantities.py`` and
``tests/test_stray_digit_scanner.py``: the repo root is appended to
``sys.path`` so the ``scripts`` namespace package resolves under pytest.
"""

import pytest

pytest.importorskip("pandas")

import sys
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline.contour_bounds_loader import (  # noqa: E402
    ContourBoundsCfg,
    load_all_bounds,
    load_bounds,
    validate_bounds,
)

CONFIG_DIR = REPO_ROOT / "config" / "contour_bounds"


EXPECTED_HANDLES: tuple[str, ...] = (
    "BRCA1_breast_European",
    "CHEK2_breast_European",
    "MLH1_colorectal_European",
    "MSH2_colorectal_European",
    "MSH6_endometrial_European",
    "MYBPC3_cardiomyopathy_European",
    "MYH7_cardiomyopathy_European",
)


def _good_cfg() -> ContourBoundsCfg:
    return ContourBoundsCfg(
        handle="BRCA1_breast_European",
        gene="BRCA1",
        vcep_family="ENIGMA",
        disease_family="breast",
        ancestry="European",
        n1=15146,
        n2=144526,
        anchor_OR=8.8345,
        anchor_phenotype="Malignant neoplasm: Breast unspecified",
        collapsing_model="ptv",
        x_targets=[0.5, 1.0, 2.0],
        a_max=6300,
        b_max=1446,
        bounds_rationale=(
            "a_max=6300 covers 3x max observed case carriers for BRCA1 "
            "European related phenotypes; b_max is 1% of controls."
        ),
    )


class TestCheckedInConfigs:
    def test_all_handles_present(self) -> None:
        cfgs = load_all_bounds(CONFIG_DIR)
        assert set(cfgs.keys()) == set(EXPECTED_HANDLES)

    @pytest.mark.parametrize("handle", EXPECTED_HANDLES)
    def test_round_trip_and_validate(self, handle: str) -> None:
        cfgs = load_all_bounds(CONFIG_DIR)
        cfg = cfgs[handle]
        validate_bounds(cfg)  # must not raise

        assert cfg["handle"] == handle
        assert cfg["ancestry"] == "European"
        assert 1.0 in cfg["x_targets"]
        assert cfg["a_max"] <= cfg["n1"]
        assert cfg["b_max"] <= cfg["n2"]
        assert len(cfg["bounds_rationale"].strip()) >= 30

    def test_load_single_file(self) -> None:
        path = CONFIG_DIR / "brca1_breast_european.yaml"
        cfg = load_bounds(path)
        assert cfg["handle"] == "BRCA1_breast_European"
        assert cfg["gene"] == "BRCA1"
        assert cfg["disease_family"] == "breast"
        assert cfg["collapsing_model"] == "ptv"


class TestNegativeCases:
    def test_empty_rationale_rejected(self) -> None:
        cfg = _good_cfg()
        cfg["bounds_rationale"] = ""
        with pytest.raises(SystemExit) as exc:
            validate_bounds(cfg)
        assert "bounds_rationale" in str(exc.value)

    def test_short_rationale_rejected(self) -> None:
        cfg = _good_cfg()
        cfg["bounds_rationale"] = "too short"
        with pytest.raises(SystemExit) as exc:
            validate_bounds(cfg)
        assert "bounds_rationale" in str(exc.value)

    def test_x_targets_missing_one_rejected(self) -> None:
        cfg = _good_cfg()
        cfg["x_targets"] = [0.5, 2.0]
        with pytest.raises(SystemExit) as exc:
            validate_bounds(cfg)
        assert "x_targets" in str(exc.value)
        assert "1.0" in str(exc.value)

    def test_a_max_exceeds_n1_rejected(self) -> None:
        cfg = _good_cfg()
        cfg["a_max"] = cfg["n1"] + 1
        with pytest.raises(SystemExit) as exc:
            validate_bounds(cfg)
        assert "a_max" in str(exc.value)

    def test_b_max_exceeds_n2_rejected(self) -> None:
        cfg = _good_cfg()
        cfg["b_max"] = cfg["n2"] + 1
        with pytest.raises(SystemExit) as exc:
            validate_bounds(cfg)
        assert "b_max" in str(exc.value)

    def test_disease_family_mismatch_rejected(self) -> None:
        cfg = _good_cfg()
        cfg["disease_family"] = "colorectal"
        with pytest.raises(SystemExit) as exc:
            validate_bounds(cfg)
        assert "disease_family" in str(exc.value)

    def test_negative_anchor_or_rejected(self) -> None:
        cfg = _good_cfg()
        cfg["anchor_OR"] = -1.0
        with pytest.raises(SystemExit) as exc:
            validate_bounds(cfg)
        assert "anchor_OR" in str(exc.value)

    def test_unknown_ancestry_rejected(self) -> None:
        cfg = _good_cfg()
        cfg["ancestry"] = "Martian"
        with pytest.raises(SystemExit) as exc:
            validate_bounds(cfg)
        assert "ancestry" in str(exc.value)

    def test_missing_key_rejected(self) -> None:
        cfg = _good_cfg()
        bad = deepcopy(dict(cfg))
        del bad["n1"]
        with pytest.raises(SystemExit) as exc:
            validate_bounds(bad)  # type: ignore[arg-type]
        assert "n1" in str(exc.value)


class TestLoadBoundsFileErrors:
    def test_missing_file(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit) as exc:
            load_bounds(tmp_path / "nope.yaml")
        assert "not found" in str(exc.value)

    def test_multiple_top_level_keys(self, tmp_path: Path) -> None:
        payload = {
            "A": _good_cfg(),
            "B": _good_cfg(),
        }
        for entry in payload.values():
            entry.pop("handle", None)  # type: ignore[misc]
        path = tmp_path / "bad.yaml"
        path.write_text(yaml.safe_dump(payload, sort_keys=True))
        with pytest.raises(SystemExit) as exc:
            load_bounds(path)
        assert "top-level" in str(exc.value)

    def test_empty_rationale_via_file(self, tmp_path: Path) -> None:
        cfg_dict = dict(_good_cfg())
        cfg_dict.pop("handle", None)
        cfg_dict["bounds_rationale"] = ""
        path = tmp_path / "brca1_breast_european.yaml"
        path.write_text(
            yaml.safe_dump({"BRCA1_breast_European": cfg_dict}, sort_keys=True)
        )
        with pytest.raises(SystemExit) as exc:
            load_bounds(path)
        assert "bounds_rationale" in str(exc.value)
