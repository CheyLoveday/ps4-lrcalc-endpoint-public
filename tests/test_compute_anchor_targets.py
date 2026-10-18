"""Unit tests for scripts/heavy/stage8/compute_anchor_targets.py.

Covers:

- `assign_dyad` matches BRCA1 / MYH7 phenotypes correctly.
- `pool_burden_rows` sums carriers and computes c, d from N1, N2.
- `compute_per_phenotype_anchors` chains source priorities under the
  data-availability rule.
- Priority 1 falls through when n_clinvar_plp_carriers < K_clinvar_anchor.
- Priority 2 falls through when canonical class is empty.
- Data-unavailable-only rule: a source with x_g <= 1 is NOT a fallback trigger.
"""
# ruff: noqa: E402
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.heavy.stage8.compute_anchor_targets import (
    assign_dyad,
    compute_per_phenotype_anchors,
    load_clinvar_carrier_lookup,
    mask_union_method_for_classes,
    pool_burden_rows,
    safe_or,
)

# ---------------------------------------------------------------------------
# safe_or / assign_dyad / pool_burden_rows
# ---------------------------------------------------------------------------


def test_safe_or_handles_zero_denominators() -> None:
    assert np.isnan(safe_or(5, 0, 100, 1000))
    assert np.isnan(safe_or(5, 1, 0, 1000))


def test_safe_or_computes_2x2_or() -> None:
    # OR = (a*d) / (b*c)
    assert safe_or(3, 1, 100, 1000) == 30.0


def test_assign_dyad_brca1_breast_matches() -> None:
    assert assign_dyad("BRCA1", "Union#C50#Malignant neoplasm of breast") == "BRCA1_HBOC_breast"
    assert assign_dyad("BRCA1", "20001#1002#breast cancer") == "BRCA1_HBOC_breast"


def test_assign_dyad_brca1_ovarian_matches() -> None:
    assert assign_dyad("BRCA1", "Union#C56#Malignant neoplasm of ovary") == "BRCA1_HBOC_ovarian"


def test_assign_dyad_myh7_cardiomyopathy_matches() -> None:
    assert assign_dyad("MYH7", "41202#I42#Cardiomyopathy") == "MYH7_cardiomyopathy"
    assert assign_dyad("MYH7", "Union#Block I30-I52#Other heart disease") == "MYH7_cardiomyopathy"


def test_assign_dyad_returns_none_for_unmatched() -> None:
    assert assign_dyad("BRCA1", "41202#K76#Liver disease") is None
    assert assign_dyad("MYH7", "Union#C50#Breast") is None
    assert assign_dyad("UNKNOWN_GENE", "Union#C50#Breast") is None
    assert assign_dyad("BRCA1", None) is None


def test_pool_burden_rows_sums_carriers() -> None:
    df = pd.DataFrame([
        {"a": 5, "b": 10, "N1": 1000, "N2": 10000},
        {"a": 7, "b": 20, "N1": 1000, "N2": 10000},
    ])
    pooled = pool_burden_rows(df)
    assert pooled["a"] == 12.0
    assert pooled["b"] == 30.0
    assert pooled["c"] == 988.0  # N1 - a_pooled
    assert pooled["d"] == 9970.0  # N2 - b_pooled


def test_pool_burden_rows_handles_empty_input() -> None:
    pooled = pool_burden_rows(pd.DataFrame(columns=["a", "b", "N1", "N2"]))
    assert pooled["a"] == 0.0
    assert pooled["b"] == 0.0
    assert np.isnan(pooled["c"])


def test_load_clinvar_carrier_lookup_groups_by_anchor_key(tmp_path: Path) -> None:
    path = tmp_path / "clinvar_carriers.csv"
    pd.DataFrame([
        {
            "gene": "BRCA1",
            "ancestry": "European",
            "phenotype_id": "p1",
            "dyad": "BRCA1_HBOC_breast",
            "a": 6,
            "b": 14,
            "N1": 1000,
            "N2": 10000,
        },
        {
            "gene": "BRCA1",
            "ancestry": "European",
            "phenotype_id": "p1",
            "dyad": "BRCA1_HBOC_breast",
            "a": 4,
            "b": 6,
            "N1": 1000,
            "N2": 10000,
        },
    ]).to_csv(path, index=False)
    lookup = load_clinvar_carrier_lookup(path)
    key = ("BRCA1", "European", "p1", "BRCA1_HBOC_breast")
    assert key in lookup
    assert len(lookup[key]) == 2


# ---------------------------------------------------------------------------
# compute_per_phenotype_anchors - chained fallback under data-availability rule
# ---------------------------------------------------------------------------


def _make_burden_rows(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def test_anchor_uses_canonical_when_clinvar_unavailable() -> None:
    burden = _make_burden_rows([
        {"scored_variant_class": "ptv", "a": 6, "b": 14, "N1": 1000, "N2": 10000},
        {"scored_variant_class": "raredmg", "a": 7, "b": 39, "N1": 1000, "N2": 10000},
    ])
    out = compute_per_phenotype_anchors(
        burden_rows=burden,
        canonical_classes=["ptv"],
        pool_classes=["ptv", "raredmg"],
        excluded_pool_classes=["syn"],
        k_clinvar=10, k_canonical=10, k_gene_pooled=10,
        clinvar_carriers=None,
    )
    assert out["anchor_priority_used"] == "canonical"
    assert out["x_g_canonical"] is not None
    # Priority 1 unavailable
    assert out["n_clinvar_plp_carriers"] == 0
    assert np.isnan(out["x_g_clinvar"])


def test_anchor_falls_through_to_gene_pooled_when_canonical_empty() -> None:
    burden = _make_burden_rows([
        {"scored_variant_class": "raredmg", "a": 12, "b": 50, "N1": 1000, "N2": 10000},
    ])
    out = compute_per_phenotype_anchors(
        burden_rows=burden,
        canonical_classes=["ptv"],   # No PTV rows
        pool_classes=["ptv", "raredmg"],
        excluded_pool_classes=["syn"],
        k_clinvar=10, k_canonical=10, k_gene_pooled=10,
        clinvar_carriers=None,
    )
    assert out["anchor_priority_used"] == "gene_pooled"
    assert np.isnan(out["x_g_canonical"])
    assert not np.isnan(out["x_g_gene_pooled"])


def test_anchor_priority_none_when_all_below_thresholds() -> None:
    burden = _make_burden_rows([
        {"scored_variant_class": "ptv", "a": 1, "b": 2, "N1": 100, "N2": 1000},  # n_carriers=3 < 10
    ])
    out = compute_per_phenotype_anchors(
        burden_rows=burden,
        canonical_classes=["ptv"],
        pool_classes=["ptv", "raredmg"],
        excluded_pool_classes=["syn"],
        k_clinvar=10, k_canonical=10, k_gene_pooled=10,
        clinvar_carriers=None,
    )
    assert out["anchor_priority_used"] == "none"
    assert np.isnan(out["target_or_anchor"])


def test_anchor_gene_pooled_excludes_synonymous() -> None:
    """Pool excludes syn rows; only ptv + raredmg counted."""
    burden = _make_burden_rows([
        {"scored_variant_class": "ptv", "a": 5, "b": 10, "N1": 1000, "N2": 10000},
        {"scored_variant_class": "raredmg", "a": 7, "b": 20, "N1": 1000, "N2": 10000},
        # Synonymous row should NOT be pooled into gene_pooled anchor
        {"scored_variant_class": "syn", "a": 50, "b": 100, "N1": 1000, "N2": 10000},
    ])
    out = compute_per_phenotype_anchors(
        burden_rows=burden,
        canonical_classes=["ptv"],
        pool_classes=["ptv", "raredmg"],
        excluded_pool_classes=["syn"],
        k_clinvar=10, k_canonical=10, k_gene_pooled=10,
        clinvar_carriers=None,
    )
    # Pool a = ptv.a + raredmg.a = 12; b = 10 + 20 = 30. NOT including syn.
    assert out["n_gene_pooled_carriers"] == 42  # 12 + 30
    # If syn had been included, n_gene_pooled would have been 42 + 150 = 192
    assert out["gene_pooled_mask_union_method"] == "mutually_exclusive_sum"


def test_anchor_gene_pooled_refuses_overlapping_masks_without_union() -> None:
    burden = _make_burden_rows([
        {"scored_variant_class": "UR", "a": 8, "b": 30, "N1": 1000, "N2": 10000},
        {"scored_variant_class": "raredmg", "a": 7, "b": 20, "N1": 1000, "N2": 10000},
    ])
    out = compute_per_phenotype_anchors(
        burden_rows=burden,
        canonical_classes=["missing_class"],
        pool_classes=["UR", "raredmg"],
        excluded_pool_classes=["syn"],
        k_clinvar=10,
        k_canonical=10,
        k_gene_pooled=10,
        clinvar_carriers=None,
    )

    assert out["gene_pooled_mask_union_method"] == "not_estimable_overlapping_masks"
    assert out["anchor_priority_used"] == "none"
    assert np.isnan(out["x_g_gene_pooled"])


def test_mask_union_method_documents_safe_and_unsafe_pools() -> None:
    assert mask_union_method_for_classes(["ptv"]) == "single_mask"
    assert mask_union_method_for_classes(["ptv", "raredmg"]) == "mutually_exclusive_sum"
    assert mask_union_method_for_classes(["UR", "raredmg"]) == "not_estimable_overlapping_masks"


def test_anchor_data_unavailable_rule_does_not_fallthrough_on_low_or() -> None:
    """Per the locked spec: if priority 2 (canonical) yields x_g <= 1 but is
    data-available (>= K carriers, all cells finite), the chained anchor
    must use priority 2's value, NOT fall through to priority 3.
    """
    # Canonical class with OR < 1 but enough data.
    # OR = (a*d) / (b*c). With N1=1000, N2=10000:
    # a=2, b=50, c=998, d=9950 -> OR = (2*9950)/(50*998) ~= 0.40
    burden = _make_burden_rows([
        {"scored_variant_class": "ptv", "a": 2, "b": 50, "N1": 1000, "N2": 10000},
        # raredmg with high OR (would dominate gene-pooled if fallback fired)
        {"scored_variant_class": "raredmg", "a": 50, "b": 30, "N1": 1000, "N2": 10000},
    ])
    out = compute_per_phenotype_anchors(
        burden_rows=burden,
        canonical_classes=["ptv"],
        pool_classes=["ptv", "raredmg"],
        excluded_pool_classes=["syn"],
        k_clinvar=10, k_canonical=10, k_gene_pooled=10,
        clinvar_carriers=None,
    )
    # Priority 2 (canonical) is data-available (n=52 >= 10). Even though
    # x_g_canonical < 1, the chained anchor must use it (data-unavailable-only
    # rule). Should NOT fall through to gene_pooled.
    assert out["anchor_priority_used"] == "canonical"
    assert out["target_or_anchor"] < 1.0


def test_anchor_clinvar_used_when_data_available() -> None:
    """When ClinVar P/LP carriers >= K_clinvar, priority 1 wins."""
    burden = _make_burden_rows([
        {"scored_variant_class": "ptv", "a": 6, "b": 14, "N1": 1000, "N2": 10000},
    ])
    clinvar = pd.DataFrame([
        {"a": 10, "b": 5, "N1": 1000, "N2": 10000},
    ])
    out = compute_per_phenotype_anchors(
        burden_rows=burden,
        canonical_classes=["ptv"],
        pool_classes=["ptv", "raredmg"],
        excluded_pool_classes=["syn"],
        k_clinvar=10, k_canonical=10, k_gene_pooled=10,
        clinvar_carriers=clinvar,
    )
    assert out["anchor_priority_used"] == "clinvar"
    assert not np.isnan(out["x_g_clinvar"])


def test_cli_build_then_compute_exercises_populated_clinvar_success_path(
    tmp_path: Path,
) -> None:
    variant_level = tmp_path / "variant_level.csv"
    row_universe = tmp_path / "row_universe.csv"
    dyads = tmp_path / "dyads.yaml"
    anchor_policy = tmp_path / "anchor_policy.yaml"
    clinvar_status = tmp_path / "clinvar_status.tsv"
    clinvar_carriers = tmp_path / "clinvar_anchor_carriers.csv"
    clinvar_manifest = tmp_path / "clinvar_anchor_carriers.manifest.json"
    anchor_out = tmp_path / "anchor_targets.csv"
    anchor_manifest = tmp_path / "anchor_targets.manifest.json"

    pd.DataFrame([
        {
            "gene": "BRCA1",
            "ancestry": "European",
            "phenotype_id": "p1",
            "phenotype_name": "Union#C50#Breast cancer",
            "variant_id": "v1",
            "variant_name": "17-100-A-G",
            "no_ab_cases": 10,
            "no_bb_cases": 0,
            "no_ab_controls": 5,
            "no_bb_controls": 0,
            "no_cases": 1000,
            "no_controls": 10000,
        }
    ]).to_csv(variant_level, index=False)

    pd.DataFrame([
        {
            "gene": "BRCA1",
            "ancestry": "European",
            "phenotype_id": "p1",
            "phenotype_name": "Union#C50#Breast cancer",
            "scored_variant_class": "ptv",
            "a": 6,
            "b": 14,
            "N1": 1000,
            "N2": 10000,
        }
    ]).to_csv(row_universe, index=False)

    dyads.write_text(
        yaml.safe_dump(
            {
                "BRCA1": {
                    "HBOC_breast": {
                        "icd_patterns": ["C50"],
                        "self_report_codes": [],
                    }
                }
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    anchor_policy.write_text(
        yaml.safe_dump(
            {
                "anchor_key": ["gene", "ancestry", "phenotype_id", "dyad"],
                "K_clinvar_anchor": 10,
                "K_canonical_anchor": 10,
                "K_gene_pooled_anchor": 10,
                "fallback_rule": "data_unavailable_only",
                "fallback_order": ["clinvar", "canonical", "gene_pooled"],
                "canonical_anchor_classes": {"BRCA1": {"HBOC_breast": ["ptv"]}},
                "anchor_pool_classes": {"BRCA1": ["ptv", "raredmg"]},
                "exclude_from_anchor_pool": {
                    "variant_class": ["syn"],
                    "clinvar_status": ["B", "LB"],
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    clinvar_status.write_text("variant_id\tclinvar_status\nv1\tP/LP\n", encoding="utf-8")

    subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts/heavy/stage8/build_clinvar_anchor_carriers.py"),
            "--variant-level",
            str(variant_level),
            "--dyads",
            str(dyads),
            "--clinvar-status-tsv",
            str(clinvar_status),
            "--output",
            str(clinvar_carriers),
            "--manifest",
            str(clinvar_manifest),
        ],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts/heavy/stage8/compute_anchor_targets.py"),
            "--row-universe",
            str(row_universe),
            "--variant-level",
            str(variant_level),
            "--anchor-policy",
            str(anchor_policy),
            "--dyads",
            str(dyads),
            "--clinvar-carriers",
            str(clinvar_carriers),
            "--output",
            str(anchor_out),
            "--manifest",
            str(anchor_manifest),
        ],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    out = pd.read_csv(anchor_out)
    assert len(out) == 1
    row = out.iloc[0]
    assert row["anchor_priority_used"] == "clinvar"
    assert row["clinvar_anchor_status"] == "estimable"
    assert row["clinvar_carrier_union_method"] == "variant_row_sum_approx"
    assert not np.isnan(float(row["x_g_clinvar"]))
