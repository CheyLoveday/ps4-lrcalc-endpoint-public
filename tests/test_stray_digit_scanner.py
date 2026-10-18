from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from notebooks._helpers import scan_stray_digits


def test_scan_stray_digits_classifies_tracked_allowlisted_and_stray_tokens() -> None:
    text = (
        "Tier upgrades can reach 38% at n=13, x=11.3 and 0.381. "
        "Reference years include 2026. The design uses 1.5e+0 and 10,000 "
        "cells. A stray token is 88 and another is 1234."
    )
    report = scan_stray_digits(
        text,
        allowlist={"10,000", "28,416", "2026", "1.5", "13", "0.381"},
        tracked={"38%", "11.3"},
    )
    assert "38%" in report["tokens"]["tracked"]
    assert "11.3" in report["tokens"]["tracked"]
    assert "10,000" in report["tokens"]["allowlisted"]
    assert "2026" in report["tokens"]["allowlisted"]
    assert any(item["value"] == "88" for item in report["findings"])
    assert any(item["value"] == "1234" for item in report["findings"])
    assert report["counts"]["stray"] == 2


def test_scan_stray_digits_handles_percent_and_decimals() -> None:
    report = scan_stray_digits("99.9% then 100 and 2.08 and 4.3.")
    assert "99.9" in report["tokens"]["stray"]
    assert report["counts"]["stray"] == 2  # 2.08 and 4.3 pass through as allowlist defaults


def test_zero_and_assignment_digits_are_stray_unless_allowlisted() -> None:
    text = "The worked example sets alpha = 0, beta=0.25, and n=13."

    report = scan_stray_digits(text)
    stray_values = {item["value"] for item in report["findings"]}
    assert {"0", "0.25", "13"} <= stray_values
    assert report["counts"]["stray"] == 3

    allowed_report = scan_stray_digits(text, allowlist={"0", "0.25", "13"})
    assert allowed_report["counts"]["stray"] == 0
    assert {"0", "0.25", "13"} <= set(allowed_report["tokens"]["allowlisted"])


def test_identifier_subscript_digits_do_not_allowlist_standalone_zero() -> None:
    report = scan_stray_digits("The boundary is `p_0*`; standalone 0 remains prose.")
    assert "0" in {item["value"] for item in report["findings"]}
    assert report["counts"]["stray"] == 1


def test_scan_stray_digits_skips_known_tech_contexts() -> None:
    report = scan_stray_digits("theorems formalized in Lean 4 and checked in the same toolchain")
    assert report["counts"]["stray"] == 0
    assert report["tokens"]["stray"] == []


def test_scan_stray_digits_skips_stage_layer_labels_only() -> None:
    report = scan_stray_digits("Stage 6 atlas and Stage 8 overlay; untracked value 88 remains.")
    assert "6" not in report["tokens"]["stray"]
    assert "8" not in report["tokens"]["stray"]
    assert report["tokens"]["stray"] == ["88"]


def test_scan_stray_digits_does_not_allowlist_order_dependent_labels() -> None:
    report = scan_stray_digits(
        "Figure 1, Table 1, and Section 1 should not be masked, while p_plug(1) remains allowed."
    )
    findings = [item["value"] for item in report["findings"]]
    assert findings == ["1", "1", "1"]
    assert report["tokens"]["stray"] == ["1"]


def test_markdown_destinations_are_not_scientific_numbers_but_labels_and_titles_are() -> None:
    text = (
        '![value 88](../../figures/run_20260913%20plot.png "caption 97")\n'
        "[estimate 1234](<../case counts/45678.csv>)\n"
        "Unexplained result 56789."
    )
    report = scan_stray_digits(text, markdown=True)
    assert report["tokens"]["stray"] == ["1234", "56789", "88", "97"]
    assert "20260913" not in report["tokens"]["all"]
    assert "45678" not in report["tokens"]["all"]
    assert [(item["value"], item["line"]) for item in report["findings"]] == [
        ("88", 1), ("97", 1), ("1234", 2), ("56789", 3),
    ]
    assert report["passed"] is False


def test_literal_paths_and_link_syntax_in_code_are_still_scanned() -> None:
    report = scan_stray_digits(
        "Literal path ../run-20260913/plot.png; "
        "`literal [value](1234)` and ``[other](56789)``.",
        markdown=True,
    )
    assert report["tokens"]["stray"] == ["1234", "20260913", "56789"]


def test_plain_visible_text_does_not_suppress_markdown_like_literals() -> None:
    report = scan_stray_digits("[untracked](1234)")
    assert report["tokens"]["stray"] == ["1234"]
