from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import pytest
from scripts.pipeline import build_stage7_manuscript as package
from scripts.pipeline import build_stage7_review as review
from scripts.pipeline.check_stage7a_signoff import EXPECTED_CONTENT_FINDING_IDS
from scripts.pipeline_common import load_json, load_yaml, sha256_file, write_json

ROOT = Path(__file__).resolve().parents[1]
SOURCE_RUN = Path("runs/contract-check")
REVIEW_ROOT = Path("runs/test-review")
FINDINGS = REVIEW_ROOT / "audit/content_findings.json"
QUANTITIES = SOURCE_RUN / "quantities/quantities.json"
SECTIONS = SOURCE_RUN / "reporter/sections"


@pytest.fixture
def current_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Use released summaries, never private empirical rows or heavy outputs."""
    paths = [
        package.RESULT_REGISTRY,
        package.SIGNED_ATLAS_SUMMARY,
        package.STAGE8_PUBLICATION_STATUS,
        QUANTITIES,
        SECTIONS / "tier_distortion.json",
        SECTIONS / "clinical_overlap.json",
    ]
    for path in paths:
        destination = tmp_path / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, destination)
    monkeypatch.chdir(tmp_path)
    findings = review.build_content_findings(
        top_atlas_rows=[{"n": 10, "x": 4}, {"n": 1000, "x": 1.1}],
        clinical={
            "tier_shift_count": 120,
            "comparison_scoreable_rows": 10836,
            "tier_shift_by_gene": {"MYH7": {"tier_shift_count": 64, "comparison_scoreable_rows": 5588}},
        },
        stage6_signoff={"summary": {"mc_rows": 200, "mc_reps": 5000}},
        stage6_summary={"rows": 2100, "direction_summary": {"max_tier_discordance": 0.25}},
    )
    write_json(FINDINGS, findings)


def resolve() -> tuple[dict, list[str]]:
    return package.resolve_content_findings(review_root=REVIEW_ROOT, source_run=SOURCE_RUN)


def sign_current_fixture() -> dict:
    paths = [package.RESULT_REGISTRY, package.SIGNED_ATLAS_SUMMARY, package.STAGE8_PUBLICATION_STATUS]
    for directory in (SOURCE_RUN / "quantities", SECTIONS):
        paths.extend(path for path in directory.rglob("*") if path.is_file())
    hash_path = REVIEW_ROOT / "audit/source_hashes.json"
    write_json(hash_path, review.build_source_hashes(paths))
    findings = load_json(FINDINGS)
    signoff = {
        "status": "PASS",
        "stage7a_signed_off": True,
        "stage5": {"root": str(SOURCE_RUN)},
        "source_hashes": review.file_record(hash_path),
        "content_findings": {
            **review.file_record(FINDINGS),
            "finding_count": findings["finding_count"],
            "finding_ids": sorted(item["id"] for item in findings["findings"]),
        },
    }
    write_json(REVIEW_ROOT / "audit/signoff.json", signoff)
    return signoff


def resolution_for(payload: dict, finding_id: str) -> dict:
    return next(item for item in payload["resolutions"] if item["id"] == finding_id)


def test_current_estimands_supersede_but_do_not_erase_historical_findings(current_package: None) -> None:
    original = load_json(FINDINGS)
    payload, failures = resolve()
    assert failures == []
    assert payload["status"] == "PASS"
    for finding_id, scope in package.HISTORICAL_FINDING_SCOPES.items():
        resolution = resolution_for(payload, finding_id)
        assert resolution["status"] == "superseded_by_current_estimand"
        assert "not resolved by reporting" in resolution["reason"]
        assert resolution["original_finding"] == next(item for item in original["findings"] if item["id"] == finding_id)
        evidence = resolution["current_estimand_evidence"]
        assert evidence["applicability"] == scope
        assert evidence["result_id"] == scope["superseding_result_id"]
        assert evidence["quantity_refs"]
        assert {record["path"] for record in evidence["artifacts"]} >= {str(QUANTITIES), str(package.RESULT_REGISTRY)}
        assert all(record["sha256"] == sha256_file(Path(record["path"])) for record in evidence["artifacts"])
    assert resolution_for(payload, "mc_parity_sampling_rule")["status"] == "resolved"
    assert resolution_for(payload, "stage7b_numeric_registry")["status"] == "resolved"


@pytest.mark.parametrize(
    "path", [package.SIGNED_ATLAS_SUMMARY, package.STAGE8_PUBLICATION_STATUS, package.RESULT_REGISTRY]
)
def test_supersession_rejects_missing_current_contracts(current_package: None, path: Path) -> None:
    path.unlink()
    payload, failures = resolve()
    assert failures
    assert payload["status"] == "FAIL"


@pytest.mark.parametrize(
    "mutation",
    [
        "scope",
        "section_id",
        "result_id",
        "block_refs",
        "section_refs",
        "registry_class",
        "registry_link",
        "registry_quantities",
        "registry_source",
        "value",
        "source_file",
        "threshold",
        "source_status",
    ],
)
@pytest.mark.parametrize("finding_id", list(package.HISTORICAL_FINDING_SCOPES))
def test_supersession_rejects_broken_identity_or_provenance(
    current_package: None, finding_id: str, mutation: str
) -> None:
    scope = package.HISTORICAL_FINDING_SCOPES[finding_id]
    section_path = SECTIONS / f"{scope['section_id']}.json"
    section = load_json(section_path)
    is_atlas = finding_id == "stage6_top_cells_two_regimes"
    quantity_key = "stage9_exact_signed_atlas_rows" if is_atlas else "stage8_variant_mle_denominator"
    if mutation == "scope":
        findings = load_json(FINDINGS)
        next(item for item in findings["findings"] if item["id"] == finding_id).pop("applicability")
        write_json(FINDINGS, findings)
    elif mutation in {"section_id", "result_id", "block_refs", "section_refs"}:
        if mutation == "section_id":
            section["stable_id"] = "wrong"
        elif mutation == "result_id":
            section["result_ids"] = []
        elif mutation == "block_refs":
            for block in section["blocks"]:
                block["quantity_refs"] = [ref for ref in block["quantity_refs"] if ref != quantity_key]
        else:
            section["quantity_refs"] = []
        write_json(section_path, section)
    elif mutation.startswith("registry_"):
        registry = load_yaml(package.RESULT_REGISTRY)
        result = registry["results"][scope["superseding_result_id"]]
        target, key, value = {
            "registry_class": (result, "evidence_class", "historical"),
            "registry_link": (result["representations"], "sections", []),
            "registry_quantities": (result, "quantity_keys", []),
            "registry_source": (result, "source_artifacts", []),
        }[mutation]
        target[key] = value
        # JSON is valid YAML and avoids adding a fixture serializer dependency.
        write_json(package.RESULT_REGISTRY, registry)
    elif mutation in {"value", "source_file"}:
        quantities = load_json(QUANTITIES)
        quantities[quantity_key][mutation] = -1 if mutation == "value" else "wrong/source.json"
        write_json(QUANTITIES, quantities)
    else:
        contract_path = package.SIGNED_ATLAS_SUMMARY if is_atlas else package.STAGE8_PUBLICATION_STATUS
        contract = load_json(contract_path)
        if mutation == "source_status":
            contract["status"] = "FAIL"
        elif is_atlas:
            contract["tier_contract_id"] = "historical_positive_tiers"
        else:
            contract["empirical_estimand"]["counting_unit"] = "probe_row"
        write_json(contract_path, contract)
    payload, failures = resolve()
    assert failures
    resolution = resolution_for(payload, finding_id)
    assert resolution["status"] == "unresolved"
    assert resolution["applicability_failures"]


@pytest.mark.parametrize("kind", ["prose", "quantity", "other_section"])
@pytest.mark.parametrize("finding_id", list(package.HISTORICAL_FINDING_SCOPES))
def test_promoted_historical_claim_is_not_falsely_superseded(current_package: None, finding_id: str, kind: str) -> None:
    scope = package.HISTORICAL_FINDING_SCOPES[finding_id]
    path = SECTIONS / f"{scope['section_id']}.json"
    section = load_json(path)
    is_atlas = finding_id == "stage6_top_cells_two_regimes"
    block = section["blocks"][0]
    if kind == "quantity":
        ref = "stage6_historical_parity_max_tier_discordance" if is_atlas else "stage6_myh7_tier_shift_count"
        block["quantity_refs"].append(ref)
        section["quantity_refs"].append(ref)
    else:
        block["markdown"] += (
            "\nStage 6 top-discordance rows concentrate at sparse counts."
            if is_atlas
            else "\nMYH7 accounts for most probe-row shifts."
        )
        if kind == "other_section":
            path = SECTIONS / "additional_historical_claim.json"
    write_json(path, section)
    payload, failures = resolve()
    assert failures
    assert resolution_for(payload, finding_id)["status"] == "unresolved"


@pytest.mark.parametrize(
    ("finding_id", "wording"),
    [
        ("stage6_top_cells_two_regimes", "Both sparse and near-neutral regimes are reported."),
        ("clinical_shift_gene_concentration", "MYH7 shifts are reported with row-denominator context."),
    ],
)
def test_historical_reporting_route_remains_available(current_package: None, finding_id: str, wording: str) -> None:
    scope = package.HISTORICAL_FINDING_SCOPES[finding_id]
    path = SECTIONS / f"{scope['section_id']}.json"
    section = load_json(path)
    section["blocks"][0]["markdown"] += "\n" + wording
    write_json(path, section)
    payload, failures = resolve()
    assert failures == []
    resolution = resolution_for(payload, finding_id)
    assert resolution["status"] == "resolved"
    assert resolution["current_estimand_evidence"] == {}


def test_unknown_findings_fail_closed(current_package: None) -> None:
    findings = load_json(FINDINGS)
    findings["findings"].append({"id": "new_scientific_objection", "finding": "Requires an explicit new rule."})
    write_json(FINDINGS, findings)
    payload, failures = resolve()
    assert failures
    assert resolution_for(payload, "new_scientific_objection")["status"] == "unresolved"


@pytest.mark.parametrize("missing", [False, True])
def test_missing_or_empty_findings_cannot_imply_a_completed_review(current_package: None, missing: bool) -> None:
    if missing:
        FINDINGS.unlink()
    else:
        write_json(FINDINGS, {"findings": []})
    payload, failures = resolve()
    assert failures
    assert payload["status"] == "FAIL"


def test_signed_atlas_quantities_must_carry_the_current_tier_contract(current_package: None) -> None:
    quantities = load_json(QUANTITIES)
    quantities["stage9_exact_signed_max_tier_change_probability"]["tier_contract_id"] = "old_positive_tiers"
    write_json(QUANTITIES, quantities)
    payload, failures = resolve()
    assert failures
    assert resolution_for(payload, "stage6_top_cells_two_regimes")["status"] == "unresolved"


def test_unused_quantity_registry_words_do_not_resolve_historical_prose(current_package: None) -> None:
    quantities = load_json(QUANTITIES)
    quantities["unused_internal_note"] = {"display": "MYH7 row-denominator sparse near-neutral"}
    write_json(QUANTITIES, quantities)
    package.RESULT_REGISTRY.unlink()
    payload, failures = resolve()
    assert failures
    assert all(
        resolution_for(payload, finding_id)["status"] == "unresolved"
        for finding_id in package.HISTORICAL_FINDING_SCOPES
    )


def test_stage7a_source_hash_inventory_includes_current_estimand_contracts(current_package: None) -> None:
    paths = review.source_hash_paths(
        stage5_root=SOURCE_RUN,
        stage6_root=Path("runs/stage6-failure-atlas"),
        stage9_root=Path("runs/stage9-result-crosscheck"),
        controlled_vocab_path=Path("manuscript/controlled_vocabulary.md"),
        document_manifest={},
        clinical_source_path=review.PUBLIC_CLINICAL_SUMMARY,
    )
    assert set(paths) >= {
        package.RESULT_REGISTRY,
        package.SIGNED_ATLAS_SUMMARY,
        package.STAGE8_PUBLICATION_STATUS,
        SECTIONS / "tier_distortion.json",
        SECTIONS / "clinical_overlap.json",
    }


@pytest.mark.parametrize(
    "path", [package.SIGNED_ATLAS_SUMMARY, package.STAGE8_PUBLICATION_STATUS, SECTIONS / "clinical_overlap.json"]
)
def test_signed_review_rejects_even_semantically_equivalent_current_contract_drift(
    current_package: None, path: Path
) -> None:
    sign_current_fixture()
    package.require_stage7a_signed(REVIEW_ROOT)
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="source inputs changed"):
        package.require_stage7a_signed(REVIEW_ROOT)


@pytest.mark.parametrize("mutation", ["partial_removal", "replacement", "duplicate", "wrong_count"])
def test_findings_inventory_rejects_incomplete_or_replaced_review_even_if_rehashed(
    current_package: None, mutation: str
) -> None:
    signoff = sign_current_fixture()
    findings = load_json(FINDINGS)
    if mutation == "partial_removal":
        findings["findings"] = [
            item for item in findings["findings"] if item["id"] not in package.HISTORICAL_FINDING_SCOPES
        ]
    elif mutation == "replacement":
        findings["findings"][0]["id"] = "substitute_objection"
    elif mutation == "duplicate":
        findings["findings"][0] = findings["findings"][1]
    else:
        findings["finding_count"] = 3
    write_json(FINDINGS, findings)
    payload, failures = resolve()
    assert failures
    assert payload["status"] == "FAIL"
    # The signed digest detects file drift first.
    with pytest.raises(SystemExit, match="content findings changed"):
        package.require_stage7a_signed(REVIEW_ROOT)
    # A matching file hash does not substitute for the expected finding inventory.
    signoff["content_findings"].update(review.file_record(FINDINGS))
    write_json(REVIEW_ROOT / "audit/signoff.json", signoff)
    with pytest.raises(SystemExit, match="expected unique finding IDs/count"):
        package.require_stage7a_signed(REVIEW_ROOT)


def test_signed_findings_reject_same_ids_but_changed_evidence(current_package: None) -> None:
    sign_current_fixture()
    findings = load_json(FINDINGS)
    findings["findings"][0]["evidence"]["max_tier_discordance"] = 0
    write_json(FINDINGS, findings)
    with pytest.raises(SystemExit, match="content findings changed"):
        package.require_stage7a_signed(REVIEW_ROOT)


@pytest.mark.parametrize("record_key", ["source_hashes", "content_findings"])
@pytest.mark.parametrize("digest", [None, "", "not-a-digest"])
def test_signed_review_requires_valid_manifest_and_findings_digests(
    current_package: None, record_key: str, digest: str | None
) -> None:
    signoff = sign_current_fixture()
    if digest is None:
        del signoff[record_key]["sha256"]
    else:
        signoff[record_key]["sha256"] = digest
    write_json(REVIEW_ROOT / "audit/signoff.json", signoff)
    with pytest.raises(SystemExit, match="valid signed digest"):
        package.require_stage7a_signed(REVIEW_ROOT)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("finding_count", 2),
        ("finding_ids", []),
        ("finding_ids", [*sorted(EXPECTED_CONTENT_FINDING_IDS), "mc_parity_sampling_rule"]),
    ],
)
def test_signed_findings_record_requires_exact_inventory(current_package: None, key: str, value: object) -> None:
    signoff = sign_current_fixture()
    signoff["content_findings"][key] = value
    write_json(REVIEW_ROOT / "audit/signoff.json", signoff)
    with pytest.raises(SystemExit, match="signed Stage 7A finding inventory"):
        package.require_stage7a_signed(REVIEW_ROOT)


def test_source_run_must_match_signed_root_before_validation(
    current_package: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    sign_current_fixture()
    alternate = Path("runs/unreviewed-copy")
    shutil.copytree(SOURCE_RUN, alternate)
    monkeypatch.setattr(package, "validate_final_run", lambda _: pytest.fail("unreviewed source reached validation"))
    with pytest.raises(SystemExit, match="source run differs"):
        package.build(
            argparse.Namespace(
                review_root=str(REVIEW_ROOT), source_run_root=str(alternate), out_root="runs/test-package"
            )
        )


@pytest.mark.parametrize("absolute", [False, True])
def test_equivalent_relative_and_absolute_source_roots_are_accepted(current_package: None, absolute: bool) -> None:
    sign_current_fixture()
    source = SOURCE_RUN.resolve() if absolute else SOURCE_RUN
    assert package.require_stage7a_signed(REVIEW_ROOT, source_run=source)["status"] == "PASS"


@pytest.mark.parametrize(
    "path", [SECTIONS / "new_unreviewed_section.json", SOURCE_RUN / "quantities/new_unreviewed_values.csv"]
)
def test_added_consumed_source_file_requires_new_signed_review(current_package: None, path: Path) -> None:
    sign_current_fixture()
    path.write_text("{}\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="consumed source paths absent"):
        package.require_stage7a_signed(REVIEW_ROOT, source_run=SOURCE_RUN)


@pytest.mark.parametrize(
    "path",
    [
        QUANTITIES,
        SECTIONS / "clinical_overlap.json",
        package.RESULT_REGISTRY,
        package.SIGNED_ATLAS_SUMMARY,
        package.STAGE8_PUBLICATION_STATUS,
    ],
)
def test_consumed_current_contracts_must_be_in_signed_source_inventory(current_package: None, path: Path) -> None:
    signoff = sign_current_fixture()
    hash_path = REVIEW_ROOT / "audit/source_hashes.json"
    inventory = load_json(hash_path)
    del inventory[str(path)]
    write_json(hash_path, inventory)
    signoff["source_hashes"] = review.file_record(hash_path)
    write_json(REVIEW_ROOT / "audit/signoff.json", signoff)
    with pytest.raises(SystemExit, match="consumed source paths absent"):
        package.require_stage7a_signed(REVIEW_ROOT, source_run=SOURCE_RUN)
