from __future__ import annotations

from pathlib import Path

from scripts.validators import validate_medrxiv_pdf as module


def _report(status: str, failures: int) -> dict[str, object]:
    return {
        "schema_id": "preprint_pdf_audit_v1",
        "status": status,
        "hard_fail_count": failures,
        "findings": [],
    }


def test_medrxiv_bundle_uses_separate_main_and_supplement_contracts(
    monkeypatch,
) -> None:
    calls: list[dict[str, object]] = []

    def fake_validate(path, **kwargs):
        calls.append({"path": Path(path).as_posix(), **kwargs})
        return _report("PASS", 0)

    monkeypatch.setattr(module, "validate_pdf", fake_validate)

    report = module.validate_bundle("main.pdf", "supplement.pdf")

    assert report["status"] == "PASS"
    assert calls[0]["required_headings"] == ("References",)
    assert calls[1]["required_headings"] == (
        "Supplementary Material",
        "References",
    )
    assert calls[1]["expected_title"] == "Supplementary Material"


def test_medrxiv_bundle_combines_hard_failures(monkeypatch) -> None:
    reports = iter((_report("FAIL", 2), _report("FAIL", 3)))
    monkeypatch.setattr(module, "validate_pdf", lambda *args, **kwargs: next(reports))

    report = module.validate_bundle("main.pdf", "supplement.pdf")

    assert report["status"] == "FAIL"
    assert report["hard_fail_count"] == 5
