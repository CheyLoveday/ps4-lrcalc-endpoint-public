from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from scripts.pipeline import build_stage7_review
from scripts.pipeline.build_stage7_review import parse_banned_terms, scan_language
from scripts.pipeline_common import sha256_file


REQUIRED_STAGE7_INPUTS = [
    ROOT / "runs/contract-check/audit/signoff.json",
    ROOT / "runs/contract-check/audit/validation.json",
    ROOT / "runs/contract-check/quantities/quantities.json",
    ROOT / "runs/contract-check/reporter/document_manifest.json",
    ROOT / "runs/stage6-failure-atlas/audit/failure_atlas_signoff.json",
    ROOT / "runs/stage6-failure-atlas/audit/full_atlas_summary.json",
    ROOT / "runs/stage6-failure-atlas/audit/full_modal_validation.json",
    ROOT / "runs/stage6-failure-atlas/exact/full_exact_modal.csv",
    ROOT / "runs/stage9-result-crosscheck/audit/signoff.json",
]

LOCKED_HASH_PATHS = [
    ROOT / "runs/contract-check/audit/signoff.json",
    ROOT / "runs/contract-check/audit/validation.json",
    ROOT / "runs/contract-check/quantities/quantities.json",
    ROOT / "runs/stage6-failure-atlas/audit/failure_atlas_signoff.json",
    ROOT / "runs/stage6-failure-atlas/audit/full_atlas_summary.json",
    ROOT / "runs/stage6-failure-atlas/exact/full_exact_modal.csv",
    ROOT / "runs/stage9-result-crosscheck/audit/signoff.json",
]


def run_cmd(args: list[str], *, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=False)


def require_stage7_inputs() -> None:
    missing = [path for path in REQUIRED_STAGE7_INPUTS if not path.exists()]
    if missing:
        pytest.skip("Stage 7 locked inputs are absent: " + ", ".join(path.as_posix() for path in missing))


@pytest.fixture
def public_clinical_inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    summary = json.loads((ROOT / build_stage7_review.PUBLIC_CLINICAL_SUMMARY).read_text(encoding="utf-8"))
    monkeypatch.chdir(tmp_path)
    summary_path = build_stage7_review.PUBLIC_CLINICAL_SUMMARY
    summary_path.parent.mkdir(parents=True)
    summary_path.write_text(json.dumps(summary), encoding="utf-8")
    build_stage7_review.PUBLIC_RELEASE_MANIFEST.write_text(
        json.dumps({
            "schema_id": "ps4_lrcalc_public_export_manifest_v1",
            "files": [{"path": summary_path.as_posix(), "sha256": sha256_file(summary_path)}],
        }),
        encoding="utf-8",
    )
    return {"files": [{
        "path": "runs/stage6-failure-atlas/audit/clinical_consequences.json",
        "sha256": summary["source_audit"]["sha256"],
    }]}


def test_stage7_public_clinical_summary_is_hash_bound_and_keeps_unavailable_fields(
    public_clinical_inputs: dict,
) -> None:
    failures: list[str] = []
    summary, source_path = build_stage7_review.load_clinical_summary(
        build_stage7_review.STAGE6_ROOT, public_clinical_inputs, failures
    )
    assert failures == []
    assert source_path == build_stage7_review.PUBLIC_CLINICAL_SUMMARY
    assert summary["tier_shift_count"] == 120
    assert "unique_row_id_any_shift_rate" not in summary
    assert not (build_stage7_review.STAGE6_ROOT / "audit/clinical_consequences.json").exists()


@pytest.mark.parametrize("mutation", ["missing", "tampered", "wrong_provenance", "missing_release"])
def test_stage7_public_clinical_summary_rejects_missing_or_tampered_inputs(
    public_clinical_inputs: dict, mutation: str,
) -> None:
    summary_path = build_stage7_review.PUBLIC_CLINICAL_SUMMARY
    if mutation == "missing":
        summary_path.unlink()
    elif mutation == "tampered":
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        summary["tier_shift_count"] = 121
        summary_path.write_text(json.dumps(summary), encoding="utf-8")
    elif mutation == "wrong_provenance":
        public_clinical_inputs["files"][0]["sha256"] = "0" * 64
    else:
        build_stage7_review.PUBLIC_RELEASE_MANIFEST.unlink()
    failures: list[str] = []
    build_stage7_review.load_clinical_summary(
        build_stage7_review.STAGE6_ROOT, public_clinical_inputs, failures
    )
    assert failures
    expected = "provenance" if mutation == "wrong_provenance" else "release manifest" if mutation == "missing_release" else "release hash"
    assert any(expected in failure for failure in failures)


def test_stage7_does_not_substitute_public_summary_for_custom_stage6_inputs(
    public_clinical_inputs: dict,
) -> None:
    failures: list[str] = []
    _, source_path = build_stage7_review.load_clinical_summary(
        Path("runs/custom-stage6"), public_clinical_inputs, failures
    )
    assert source_path == Path("runs/custom-stage6/audit/clinical_consequences.json")
    assert any("missing required JSON" in failure for failure in failures)


def test_historical_stage7_review_is_deterministic_nonmutating_and_language_blocked(tmp_path: Path) -> None:
    """Retained historical controls are not qualified current publication prose."""
    require_stage7_inputs()
    before = {path: sha256_file(path) for path in LOCKED_HASH_PATHS}
    out_root = tmp_path / "stage7-review"

    first = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.pipeline.build_stage7_review",
            "--out-root",
            str(out_root),
        ]
    )
    assert first.returncode != 0
    html_path = out_root / "document" / "walkthrough.html"
    signoff_path = out_root / "audit" / "signoff.json"
    section_status_path = out_root / "audit" / "section_status.json"
    language_path = out_root / "audit" / "language_gate.json"
    content_findings_path = out_root / "audit" / "content_findings.json"
    source_hashes_path = out_root / "audit" / "source_hashes.json"
    assert html_path.exists()
    html_hash = sha256_file(html_path)

    second = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.pipeline.build_stage7_review",
            "--out-root",
            str(out_root),
        ]
    )
    assert second.returncode != 0
    assert sha256_file(html_path) == html_hash

    signoff = json.loads(signoff_path.read_text(encoding="utf-8"))
    section_status = json.loads(section_status_path.read_text(encoding="utf-8"))
    language = json.loads(language_path.read_text(encoding="utf-8"))
    content_findings = json.loads(content_findings_path.read_text(encoding="utf-8"))
    source_hashes = json.loads(source_hashes_path.read_text(encoding="utf-8"))
    document_manifest = json.loads(
        (ROOT / "runs/contract-check/reporter/document_manifest.json").read_text(encoding="utf-8")
    )
    html = html_path.read_text(encoding="utf-8")

    expected_section_count = len(document_manifest["sections"])
    assert signoff["status"] == "BLOCKED"
    assert signoff["automated_status"] == "FAIL"
    assert signoff["stage7a_signed_off"] is False
    assert signoff["document_ready_for_review"] is False
    assert signoff["review_scope"] == "historical_stage5_stage6_control"
    assert signoff["current_publication_qualification"] is False
    assert signoff["hard_failures"] == [
        "controlled vocabulary language gate failed",
        "rendered Stage 7 walkthrough language gate failed",
    ]
    assert signoff["hard_fail_count"] == 2
    assert signoff["manual_review_status"] == "PASS"
    assert signoff["stage5"]["signoff_status"] == "PASS"
    assert signoff["stage6"]["signoff_status"] == "PASS"
    assert signoff["stage9a"]["signoff_status"] == "PASS"
    assert signoff["stage9a"]["hard_fail_count"] == 0
    assert signoff["stage6"]["rows"] == 2100
    assert section_status["section_count"] == expected_section_count
    assert section_status["mapped_section_count"] == expected_section_count
    assert section_status["needs_review_count"] == 0
    assert signoff["source_hashes"]["sha256"] == sha256_file(source_hashes_path)
    assert signoff["content_findings"]["sha256"] == sha256_file(content_findings_path)
    assert signoff["content_findings"]["bytes"] == content_findings_path.stat().st_size
    assert signoff["content_findings"]["finding_ids"] == sorted(item["id"] for item in content_findings["findings"])
    assert "formal/lean_module_map.md" in source_hashes
    assert "formal/migration435/source-fingerprint.json" in source_hashes
    assert "formal/lean_fingerprint.json" in source_hashes
    assert "formal/lean_olean_fingerprint.json" in source_hashes
    assert "manuscript/walkthrough_config.yaml" in source_hashes
    assert "manuscript/stage7_review_status.yaml" in source_hashes
    assert "manuscript/stage7_review_rubric.md" in source_hashes
    assert "manuscript/controlled_vocabulary_policy.yaml" in source_hashes
    assert "config/reporting_contract.yaml" in source_hashes
    assert "config/result_registry.yaml" in source_hashes
    assert "runs/stage9-result-crosscheck/audit/signoff.json" in source_hashes
    assert "runs/stage9-result-crosscheck/audit/representation_result_links.json" in source_hashes
    assert any(path.startswith("formal/theorem_cards/") for path in source_hashes)
    assert content_findings["status"] == "NEEDS_STAGE7B_INTEGRATION"
    assert any(item["id"] == "stage6_top_cells_two_regimes" for item in content_findings["findings"])
    assert language["status"] == "FAIL"
    assert language["violation_count"] > 0
    assert language["vocabulary_mode"] == "contextual_policy"
    assert "retired_leak" in {item["rule"] for item in language["violations"]}
    rendered = json.loads((out_root / "audit/rendered_language_gate.json").read_text())
    assert rendered["status"] == "FAIL"
    assert rendered["violation_count"] > 0
    assert "failure_space" in {item["rule"] for item in rendered["violations"]}
    assert "Stage 6 Exact Failure-Space Atlas" in html
    assert "Content Findings For Post-Review Integration" in html
    assert "large carrier counts with near-neutral target OR thresholds" in html
    assert "Analytical Unit Review Panels" in html
    assert "Review Protocol" in html
    assert "Stage 9A Result Crosscheck" in html
    assert "Essay Alignment" in html
    assert "manuscript/essay_overview_v1.md" in html
    assert "Monte Carlo appears only as a parity audit" in html
    assert "theorem-backed algebra" in html
    assert "clinical-overlay summaries" in html

    after = {path: sha256_file(path) for path in LOCKED_HASH_PATHS}
    assert after == before


def test_controlled_vocabulary_scanner_uses_real_glossary_and_catches_terms(tmp_path: Path) -> None:
    terms = parse_banned_terms(ROOT / "manuscript/controlled_vocabulary.md")
    assert "effect size" in terms
    assert "alt-side" in terms
    assert "plug-in null-boundary" in terms
    assert "fully expected null" in terms
    assert "null-generated" in terms
    assert "boundary" not in terms
    assert "--------" not in terms

    bad = tmp_path / "bad.md"
    bad.write_text("This sentence calls the construction leaky.\n", encoding="utf-8")
    report = scan_language([bad], terms)
    assert report["status"] == "FAIL"
    assert report["violation_count"] == 1
    assert report["violations"][0]["term"] == "leaky"
    assert report["violations"][0]["rule"] == "leaky"
    assert report["vocabulary_mode"] == "contextual_policy"


@pytest.mark.parametrize("heading", ["Banned terms", "Context-specific wording controls", "Renamed audit heading"])
def test_glossary_candidate_parser_uses_table_header_not_retired_section_name(
    tmp_path: Path, heading: str,
) -> None:
    glossary = tmp_path / "glossary.md"
    glossary.write_text(
        f"## {heading}\n\n<!-- terminology:historical:start -->\n"
        "| Banned | Replace with |\n|--------|--------------|\n"
        "| effect size | target OR threshold, depending on context |\n"
        "| plug-in null (generic) | plug-in comparator |\n"
        "| boundary | endpoint in the stated context |\n"
        "<!-- terminology:historical:end -->\n\n## Other terms\n"
        "| Term | Meaning |\n|------|---------|\n| not a ban | retained |\n",
        encoding="utf-8",
    )
    assert parse_banned_terms(glossary) == ["effect size", "plug-in null"]


def test_stage7_contextual_language_accepts_qualified_standard_statistical_terms(tmp_path: Path) -> None:
    prose = tmp_path / "qualified.md"
    prose.write_text(
        "A confidence interval describes uncertainty in an estimated biological effect size.\n"
        "The neutral boundary is OR = 1; fixed margins are conditioning assumptions.\n",
        encoding="utf-8",
    )
    report = scan_language([prose], parse_banned_terms(ROOT / "manuscript/controlled_vocabulary.md"))
    assert report["status"] == "PASS"
    assert report["violations"] == []
    assert report["policy"]["sha256"] == sha256_file(ROOT / "manuscript/controlled_vocabulary_policy.yaml")


@pytest.mark.parametrize(
    ("text", "rule"),
    [
        ("We summarize a policy matrix.", "policy_matrix"),
        ("OR ≤ 1 means no association.", "neutral_region_conflation"),
        ("Screening bounds are an OR confidence interval.", "screening_ci_conflation"),
        ("Fixed cutoffs alone guarantee clinical validity.", "fixed_cutoff_calibration"),
    ],
)
def test_stage7_contextual_language_rejects_actual_scientific_misuse(
    tmp_path: Path, text: str, rule: str,
) -> None:
    prose = tmp_path / "misuse.md"
    prose.write_text(text + "\n", encoding="utf-8")
    report = scan_language([prose], parse_banned_terms(ROOT / "manuscript/controlled_vocabulary.md"))
    assert report["status"] == "FAIL"
    assert report["violation_count"] == 1
    assert report["violations"][0]["rule"] == rule


def test_stage7_contextual_language_scans_visible_metadata_without_banning_identifiers(tmp_path: Path) -> None:
    metadata = tmp_path / "render.json"
    metadata.write_text(json.dumps({"source": "scripts/pipeline/leaky.py", "caption_title": "Clinical comparison"}))
    terms = parse_banned_terms(ROOT / "manuscript/controlled_vocabulary.md")
    assert scan_language([metadata], terms)["status"] == "PASS"
    metadata.write_text(json.dumps({"source": "scripts/pipeline/leaky.py", "caption_title": "A leaky comparison"}))
    report = scan_language([metadata], terms)
    assert report["status"] == "FAIL"
    assert report["violation_count"] == 1
    assert report["violations"][0]["location"] == "caption_title"


def test_stage7b_gate_refuses_without_manual_review_signoff(tmp_path: Path) -> None:
    review_root = tmp_path / "review"
    audit = review_root / "audit"
    audit.mkdir(parents=True)
    (audit / "signoff.json").write_text(
        json.dumps(
            {
                "status": "READY_FOR_REVIEW",
                "stage7a_signed_off": False,
            }
        ),
        encoding="utf-8",
    )
    result = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.pipeline.check_stage7a_signoff",
            "--review-root",
            str(review_root),
        ]
    )
    assert result.returncode != 0
    assert "Refusing Stage 7B package build" in result.stderr


def test_stage7b_gate_refuses_historical_language_failures_despite_manual_review(tmp_path: Path) -> None:
    require_stage7_inputs()
    review_root = tmp_path / "review"
    result = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.pipeline.build_stage7_review",
            "--out-root",
            str(review_root),
        ]
    )
    assert result.returncode != 0
    signoff_path = review_root / "audit" / "signoff.json"
    signoff = json.loads(signoff_path.read_text(encoding="utf-8"))
    assert signoff["status"] == "BLOCKED"
    assert signoff["hard_failures"] == [
        "controlled vocabulary language gate failed",
        "rendered Stage 7 walkthrough language gate failed",
    ]
    signoff["stage7a_signed_off"] = True
    signoff_path.write_text(json.dumps(signoff, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    gate = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.pipeline.check_stage7a_signoff",
            "--review-root",
            str(review_root),
        ]
    )
    assert gate.returncode != 0
    assert "Refusing Stage 7B package build" in gate.stderr
    assert "status=BLOCKED" in gate.stderr


def test_stage7b_gate_rejects_source_drift_after_signoff(tmp_path: Path) -> None:
    review_root = tmp_path / "review"
    audit = review_root / "audit"
    audit.mkdir(parents=True)
    source = tmp_path / "source.txt"
    source.write_text("before\n", encoding="utf-8")
    source_hashes = {
        source.as_posix(): {
            "path": source.as_posix(),
            "exists": True,
            "bytes": source.stat().st_size,
            "sha256": sha256_file(source),
        }
    }
    source_hashes_path = audit / "source_hashes.json"
    source_hashes_path.write_text(
        json.dumps(source_hashes, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (audit / "signoff.json").write_text(
        json.dumps(
            {
                "status": "READY_FOR_REVIEW",
                "stage7a_signed_off": True,
                "source_hashes": {
                    "path": source_hashes_path.as_posix(),
                    "sha256": sha256_file(source_hashes_path),
                },
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    source.write_text("after\n", encoding="utf-8")
    result = run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.pipeline.check_stage7a_signoff",
            "--review-root",
            str(review_root),
        ]
    )
    assert result.returncode != 0
    assert "source inputs changed" in result.stderr
