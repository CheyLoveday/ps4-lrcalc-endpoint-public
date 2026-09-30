from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_medrxiv_make_targets_use_separate_pdf_contract_and_strict_gate() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")

    assert "medrxiv-candidate: reproduce" in makefile
    assert "$(MAKE) stage9b-figure-package" in makefile
    assert "--target MEDRXIV" in makefile
    assert "--main-source manuscript/versions/medrxiv/main_manuscript.md" in makefile
    assert "--admin-source manuscript/versions/medrxiv/submission_metadata.md" in makefile
    assert "medrxiv-release-check: medrxiv-candidate" in makefile
    assert 'if [ -z "$(MEDRXIV_MAIN_PDF)" ]' in makefile
    assert "MEDRXIV_SUPPLEMENT_PDF" in makefile
    assert "scripts.validators.validate_medrxiv_pdf" in makefile
    assert "--target RELEASE" in makefile

    candidate = makefile.split("medrxiv-candidate:", 1)[1].split("medrxiv-release-check:", 1)[0]
    assert "reproduce-full" not in candidate
    assert "regenerate-sweep" not in candidate
    assert "rebuild-proofs" not in candidate
