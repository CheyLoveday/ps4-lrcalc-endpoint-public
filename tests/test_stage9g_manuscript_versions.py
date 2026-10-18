from __future__ import annotations

from pathlib import Path

import pytest

from scripts.pipeline.build_manuscript_versions import version_metrics
from scripts.pipeline_common import load_yaml

ROOT = Path(__file__).resolve().parents[1]
VERSIONS_PATH = ROOT / "manuscript" / "manuscript_versions.yaml"


def test_stage9g_version_contract_has_three_publication_variants() -> None:
    payload = load_yaml(VERSIONS_PATH)
    versions = payload["versions"]

    assert [item["id"] for item in versions] == [
        "full_technical",
        "medrxiv",
        "jce",
    ]
    assert payload["shared_supplement"] == (
        "manuscript/supplementary/supplementary_material.md"
    )
    assert all((ROOT / item["main_source"]).is_file() for item in versions)
    assert all(
        (ROOT / source).is_file()
        for item in versions
        for source in item.get("admin_sources", [])
    )


def test_stage9g_publication_sources_share_locked_author_identity() -> None:
    payload = load_yaml(VERSIONS_PATH)
    required = (
        "**Author:** Dr Chey Loveday",
        "**Affiliation:** Overdog.AI LTD",
        "0000-0002-2291-372X",
    )

    for source in {item["main_source"] for item in payload["versions"]}:
        text = (ROOT / source).read_text(encoding="utf-8")
        assert all(value in text for value in required), source


def test_stage9g_version_lengths_follow_editorial_contracts() -> None:
    payload = load_yaml(VERSIONS_PATH)
    metrics = {
        item["id"]: version_metrics(ROOT / item["main_source"])
        for item in payload["versions"]
    }

    assert metrics["full_technical"]["body_words"] > metrics["medrxiv"]["body_words"]
    assert metrics["medrxiv"]["body_words"] > metrics["jce"]["body_words"]
    assert metrics["jce"]["body_words"] <= 3000
    assert metrics["jce"]["abstract_words"] <= 350
    assert all(item["abstract_words"] <= 350 for item in metrics.values())


@pytest.mark.parametrize("title_words", [0, 20, 500])
def test_version_metrics_keep_title_page_separate_from_abstract_and_body(
    tmp_path: Path, title_words: int,
) -> None:
    source = tmp_path / "main.md"
    source.write_text("# Paper\n\n" + "metadata " * title_words + "\n\n## Abstract\n\nTwo words.\n\n## Introduction\n\nThe body has words.\n")
    metrics = version_metrics(source)
    assert metrics["abstract_words"] == 2
    assert metrics["body_words"] == 4
    assert metrics["total_words"] == 6 + title_words


def test_stage9g_jce_highlights_meet_length_contract() -> None:
    highlights = ROOT / "manuscript" / "versions" / "jce" / "highlights.md"
    bullets = [
        line.removeprefix("- ").strip()
        for line in highlights.read_text(encoding="utf-8").splitlines()
        if line.startswith("- ")
    ]

    assert 3 <= len(bullets) <= 5
    assert all(len(item) <= 85 for item in bullets)


def test_stage9g_jce_figure_legends_match_canonical_caption_source() -> None:
    canonical = (ROOT / "manuscript" / "figure_captions.md").read_text(encoding="utf-8")
    jce = (
        ROOT / "manuscript" / "versions" / "jce" / "figure_captions.md"
    ).read_text(encoding="utf-8")

    assert canonical.replace("# Main Figure Captions", "# Figure Legends", 1) == jce
