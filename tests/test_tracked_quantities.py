from __future__ import annotations

import copy
import json
import pickle
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from notebooks._helpers import TrackedQuantities, emit_refs
from notebooks._run_context import resolve_run_root


def test_tracked_quantities_logs_nested_access() -> None:
    payload = {
        "outer": {"inner": {"value": 11}},
        "leaf": 7,
    }
    quantities = TrackedQuantities(payload)
    assert quantities["outer"]["inner"]["value"] == 11
    assert quantities.access_log == ["outer", "outer.inner", "outer.inner.value"]


def test_get_does_not_expose_raw_payload() -> None:
    payload = {"a": 1}
    quantities = TrackedQuantities(payload)
    assert quantities.get("a") == 1
    assert quantities.get("missing", 99) == 99
    assert quantities.access_log == ["a"]


def test_iteration_and_mapping_views() -> None:
    payload = {"a": 1, "b": {"c": 2}}
    quantities = TrackedQuantities(payload)
    assert set(quantities) == {"a", "b"}
    assert list(quantities.keys()) == ["a", "b"]
    items = list(quantities.items())
    assert items[0] == ("a", 1)
    assert items[1][0] == "b"
    assert isinstance(items[1][1], TrackedQuantities)
    assert "a" in quantities
    assert quantities["b"]["c"] == 2


def test_items_and_values_log_and_wrap_values() -> None:
    payload = {"a": 1, "b": {"c": 2}}

    item_quantities = TrackedQuantities(payload)
    items = list(item_quantities.items())
    assert items[0] == ("a", 1)
    assert items[1][0] == "b"
    assert isinstance(items[1][1], TrackedQuantities)
    assert items[1][1]["c"] == 2
    assert item_quantities.access_log == ["a", "b", "b.c"]

    value_quantities = TrackedQuantities(payload)
    values = list(value_quantities.values())
    assert values[0] == 1
    assert isinstance(values[1], TrackedQuantities)
    assert values[1]["c"] == 2
    assert value_quantities.access_log == ["a", "b", "b.c"]


def test_introspection_copy_pickle_and_reduce_bypasses_raise() -> None:
    quantities = TrackedQuantities({"a": {"b": 12}})

    with pytest.raises(TypeError, match="exposes only"):
        vars(quantities)
    with pytest.raises(TypeError, match="cannot be copied"):
        copy.copy(quantities)
    with pytest.raises(TypeError, match="cannot be copied"):
        copy.deepcopy(quantities)
    with pytest.raises(TypeError, match="cannot be copied"):
        pickle.dumps(quantities)
    with pytest.raises(TypeError, match="cannot be copied"):
        quantities.__reduce__()
    with pytest.raises(TypeError, match="cannot be copied"):
        quantities.__reduce_ex__(pickle.HIGHEST_PROTOCOL)
    with pytest.raises(TypeError, match="cannot be copied"):
        quantities.__getstate__()


def test_repr_does_not_expose_numeric_payload_or_identity() -> None:
    rendered = repr(TrackedQuantities({"answer": 42}))
    assert rendered == "<TrackedQuantities redacted>"
    assert not any(char.isdigit() for char in rendered)


def test_raw_attribute_access_raises() -> None:
    quantities = TrackedQuantities({"a": 1})
    with pytest.raises(TypeError, match="exposes only"):
        _ = quantities._payload
    with pytest.raises(TypeError, match="exposes only"):
        _ = quantities.__dict__
    with pytest.raises(TypeError, match="exposes only"):
        _ = quantities._tracked_value
    with pytest.raises(TypeError, match="exposes only"):
        _ = quantities.payload


def test_resolve_run_root_resolves_default_if_available(baseline_run: Path) -> None:
    assert resolve_run_root().exists()


def test_emit_refs_stores_repo_relative_run_root() -> None:
    run_root = ROOT / "runs" / "portable-test"
    quantities = TrackedQuantities({"value": 1})

    try:
        target = emit_refs(
            run_root=run_root,
            notebook_name="portable.py",
            section_id="portable",
            tracked_quantities=quantities,
            stray_report={"tokens": {"tracked": [], "allowlisted": [], "stray": []}, "findings": []},
        )

        payload = json.loads(target.read_text(encoding="utf-8"))
        assert payload["run_root"] == "runs/portable-test"
    finally:
        shutil.rmtree(run_root, ignore_errors=True)
