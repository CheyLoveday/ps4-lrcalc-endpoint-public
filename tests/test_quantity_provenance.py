"""
Tests for quantity provenance.

The cardinal rule: no rendered number may exist unless traceable to a
current-run quantity object. These tests verify that chain hasn't broken.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest


class TestQuantityProvenance:
    def test_legend_quantities_exist_in_registry(self, baseline_run: Path, quantities: dict):
        """Every numeric value referenced in a figure legend must trace to a quantity key."""
        manifest_dir = baseline_run / "reporter" / "manifests"
        for mf in manifest_dir.glob("*.json"):
            data = json.loads(mf.read_text())
            legend = data.get("legend", data)
            # Check quantity_refs if present
            refs = legend.get("quantity_refs", [])
            for ref in refs:
                key = ref if isinstance(ref, str) else ref.get("key", "")
                assert key in quantities, (
                    f"Figure manifest {mf.name} references unknown quantity: {key}"
                )

    def test_section_quantities_exist_in_registry(self, baseline_run: Path, quantities: dict):
        """Every quantity ref in a section manifest must exist in the registry."""
        manifest_dir = baseline_run / "reporter" / "section_manifests"
        for mf in manifest_dir.glob("*.json"):
            data = json.loads(mf.read_text())
            refs = data.get("quantity_refs", [])
            for ref in refs:
                key = ref if isinstance(ref, str) else ref.get("key", "")
                if key:  # skip empty refs
                    assert key in quantities, (
                        f"Section manifest {mf.name} references unknown quantity: {key}"
                    )

    def test_html_numbers_not_hardcoded(self, baseline_run: Path, quantities: dict):
        """
        Spot check: key scientific numbers in the HTML should match quantity values.

        This catches the case where a number was hardcoded in a template and the
        quantity registry was updated but the HTML was not re-rendered from it.
        """
        html = (baseline_run / "document" / "walkthrough.html").read_text()

        # Check a few key quantities that should appear in the HTML
        for key in ["gridA_N1", "gridA_N2", "gridB_N1", "gridB_N2"]:
            if key in quantities:
                val = quantities[key]
                if isinstance(val, (int, float)):
                    # The value should appear somewhere in the HTML
                    # (possibly formatted with commas)
                    str_val = str(int(val)) if isinstance(val, float) and val == int(val) else str(val)
                    formatted_val = f"{int(val):,}" if isinstance(val, (int, float)) and val == int(val) else str_val
                    assert str_val in html or formatted_val in html, (
                        f"Quantity {key}={val} not found in rendered HTML. "
                        f"Possible hardcoded value or missing render."
                    )


class TestAssertionProvenance:
    def test_assertions_reference_valid_quantities(self, baseline_run: Path, quantities: dict):
        """Every assertion that references a quantity key should reference a valid one."""
        path = baseline_run / "reporter" / "assertions.jsonl"
        for i, line in enumerate(path.read_text().splitlines()):
            if not line.strip():
                continue
            obj = json.loads(line)
            refs = obj.get("quantity_refs", obj.get("refs", []))
            for ref in refs:
                key = ref if isinstance(ref, str) else ref.get("key", "")
                if key:
                    assert key in quantities, (
                        f"Assertion {i} ({obj.get('check', 'unknown')}) "
                        f"references unknown quantity: {key}"
                    )
