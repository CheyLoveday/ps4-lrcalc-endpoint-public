from __future__ import annotations


def compact(value: str) -> str:
    return " ".join(value.split())


def test_intro_contract_contains_tavtigian_evidence_element(reporting_contract: dict) -> None:
    intro = compact(reporting_contract["sections"]["intro"]["problem_template"])

    assert "likelihood-ratio evidence element" in intro
    assert "hypotheses must have fixed meanings" in intro
    assert "no longer represents the intended evidence element" in intro


def test_clinical_overlap_contract_uses_target_rule_framing(reporting_contract: dict) -> None:
    clinical = reporting_contract["sections"]["clinical_overlap"]
    joined = compact(
        "\n".join(
            [
                clinical["method_template"],
                clinical["result_template"],
                clinical["discussion_template"],
            ]
        )
    )

    assert "target-OR selection-rule sensitivity analysis" in joined
    assert "held identical between the implemented outcome-dependent and fixed-region" in joined
    assert "single universal disagreement rate" in joined
    assert "analysis level" in joined
    assert "variant-level evaluations" in joined
    assert "variant-level MLE\n      headline" not in joined
