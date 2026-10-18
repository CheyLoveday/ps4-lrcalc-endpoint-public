from __future__ import annotations

import re
from pathlib import Path


LEGACY_STABLE_ID_RE = re.compile(r"^(?:fig|figure)S?\d+", re.IGNORECASE)
POSITIONAL_RESULT_ID_RE = re.compile(
    r"(?:^|[._-])(?:figure|fig|section|sec|table|tbl|supp|supplement)S?\d+(?:$|[._-])",
    re.IGNORECASE,
)


def _registry_representation_index(result_registry: dict) -> dict[str, dict]:
    index: dict[str, dict] = {
        "sections": {},
        "figures": {},
        "figure_aliases": {},
        "notebooks": {},
        "visual_nodes": {},
    }
    for result_id, result in result_registry["results"].items():
        reps = result.get("representations", {})
        for kind in ("sections", "notebooks", "visual_nodes"):
            for identifier in reps.get(kind, []) or []:
                index[kind].setdefault(str(identifier), set()).add(result_id)
        for figure in reps.get("figures", []) or []:
            if isinstance(figure, dict):
                stem = figure["stem"]
                stable_id = figure["stable_id"]
            else:
                stem = str(figure)
                stable_id = stem
            index["figures"].setdefault(stable_id, set()).add(result_id)
            index["figure_aliases"][stem] = stable_id
    return index


def test_result_registry_loads_with_non_positional_ids(result_registry: dict) -> None:
    assert result_registry["schema_id"] == "result_registry_v1"
    assert result_registry["results"]
    for result_id, result in result_registry["results"].items():
        assert not POSITIONAL_RESULT_ID_RE.search(result_id), result_id
        assert result.get("title"), result_id
        assert result.get("evidence_class"), result_id


def test_registry_quantities_cover_baseline_quantities(
    result_registry: dict,
    quantities: dict,
) -> None:
    result_quantities = {
        key
        for result in result_registry["results"].values()
        for key in result.get("quantity_keys", [])
    }
    exempt = set(result_registry.get("quantity_exemptions", {}))
    missing = sorted(result_quantities - set(quantities))
    unowned = sorted(set(quantities) - result_quantities - exempt)
    assert missing == []
    assert unowned == []


def test_reporting_contract_figures_have_stable_result_identity(
    reporting_contract: dict,
    result_registry: dict,
) -> None:
    known = set(result_registry["results"])
    registry_reps = _registry_representation_index(result_registry)
    for stem, figure in reporting_contract["figures"].items():
        stable_id = figure.get("stable_id", "")
        result_ids = figure.get("result_ids", [])
        assert stable_id, stem
        assert stable_id != stem
        assert not LEGACY_STABLE_ID_RE.search(stable_id), stable_id
        assert registry_reps["figure_aliases"].get(stem) == stable_id
        assert sorted(result_ids) == sorted(registry_reps["figures"].get(stable_id, set()))
        assert set(result_ids) <= known


def test_reporting_contract_sections_have_registry_result_ids(
    reporting_contract: dict,
    result_registry: dict,
) -> None:
    known = set(result_registry["results"])
    registry_reps = _registry_representation_index(result_registry)
    for section_id, section in reporting_contract["sections"].items():
        stable_id = section.get("stable_id", "")
        result_ids = section.get("result_ids", [])
        assert stable_id == section_id
        assert not LEGACY_STABLE_ID_RE.search(stable_id), stable_id
        assert result_ids, section_id
        assert sorted(result_ids) == sorted(registry_reps["sections"].get(section_id, set()))
        assert set(result_ids) <= known


def test_notebook_constants_do_not_define_display_order_identity(repo_root: Path) -> None:
    source = (repo_root / "notebooks" / "_constants.py").read_text(encoding="utf-8")
    assert "SECTION_NUMBERS" not in source
    assert "FIGURE_NUMBERS" not in source
    assert "TABLE_NUMBERS" not in source
