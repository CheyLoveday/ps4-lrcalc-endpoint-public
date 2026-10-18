from __future__ import annotations

from pathlib import Path

# ruff: noqa: E402
import sys

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.clinical_analysis.normalize_row_universe import main as normalize_row_universe_main
from scripts.heavy.stage8.build_dyad_code_presence import match_quality
from scripts.heavy.stage8.panel32_pipeline import parse_phenotype_name, phenotype_block


def test_parse_phenotype_name_three_field_az_label() -> None:
    prefix, code, label = parse_phenotype_name("41202#C50#Malignant neoplasm of breast")
    assert prefix == "41202"
    assert code == "C50"
    assert label == "Malignant neoplasm of breast"
    assert phenotype_block(code) == "C50"


def test_parse_phenotype_name_two_field_source_report_label() -> None:
    prefix, code, label = parse_phenotype_name("130019#Source of report of A09")
    assert prefix == "130019"
    assert code == "A09"
    assert label == "Source of report of A09"
    assert phenotype_block(code) == "A09"


def test_phenotype_block_handles_block_labels() -> None:
    assert phenotype_block("Block I30-I52") == "I30-I52"


def test_dyad_presence_match_quality_uses_source_qualified_self_report() -> None:
    record = {
        "icd_patterns": [],
        "exclude_icd_patterns": [],
        "self_report_codes": ["20002#1074"],
    }
    assert match_quality("20002", "1074", record) == ("20002#1074", "self_report_exact")
    assert match_quality("20001", "1074", record) == ("", "unknown")


def test_dyad_presence_match_quality_respects_exclusions() -> None:
    record = {
        "icd_patterns": ["I25"],
        "exclude_icd_patterns": ["I252"],
        "self_report_codes": [],
    }
    assert match_quality("Union", "I251", record) == ("I25", "icd_leaf")
    assert match_quality("Union", "I252", record) == ("", "excluded")


def test_row_universe_normalization_can_keep_all_ancestries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    selection_config = REPO_ROOT / "artifacts/source/clinical_analysis_v1/selection_config.yaml"
    raw = tmp_path / "az_gene_level.csv"
    raw.write_text(
        "\n".join(
            [
                "gene,traits_type,phenotype_id,phenotype_name,category_name,category_short_name,ancestry,collapsing_model,p_value,samples,cases,controls,case_frequency,control_frequency,odds_ratio,odds_ratio_lci,odds_ratio_uci,n_cases_with_qv,n_controls_with_qv",
                "BRCA1,binary,p1,Union#C509#Breast cancer,Cancer,Cancer,European,ptv,0.001,1100,100,1000,0.12,0.005,5.0,2.0,8.0,12,5",
                "BRCA1,binary,p1,Union#C509#Breast cancer,Cancer,Cancer,African,ptv,0.010,1100,100,1000,0.10,0.005,4.0,1.5,7.0,10,6",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    out_csv = tmp_path / "az_row_universe_frozen.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "normalize_row_universe.py",
            "--source-csv",
            str(raw),
            "--selection-config",
            str(selection_config),
            "--out-csv",
            str(out_csv),
            "--manifest-out",
            str(tmp_path / "az_row_universe_frozen.manifest.json"),
            "--primary-ancestry",
            "all",
        ],
    )
    normalize_row_universe_main()
    rows = pd.read_csv(out_csv)
    assert set(rows["ancestry"]) == {"African", "European"}
