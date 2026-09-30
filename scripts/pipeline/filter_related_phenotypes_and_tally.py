from __future__ import annotations

"""Restrict the scored variant-level and gene-burden outputs to each gene's related
disease phenotypes, then tally tier flips in European ancestry.

Disease family per gene, with inclusion and exclusion regexes. Case-insensitive.
"""

import re
import json
from pathlib import Path

import pandas as pd

PATH_VAR = Path("runs/manuscript_derivation/full_variantlevel_scored_0p5_1_2x_gene_anchor.csv")
PATH_GB = Path("runs/manuscript_derivation/geneburden_scored_0p5_1_2x_msh6_pms2_ttn.csv")

GENE_DISEASE_FAMILY = {
    "ATM": "breast", "BRCA1": "breast", "BRCA2": "breast", "CHEK2": "breast", "PALB2": "breast",
    "MLH1": "colorectal", "MSH2": "colorectal", "PMS2": "colorectal",
    "MSH6": "endometrial",
    "DSP": "cardiomyopathy", "LMNA": "cardiomyopathy", "MYBPC3": "cardiomyopathy",
    "MYH7": "cardiomyopathy", "PKP2": "cardiomyopathy", "TTN": "cardiomyopathy",
}

# Inclusion patterns per disease family. Case-insensitive.
INCLUDE = {
    "breast": re.compile(
        r"(C50|D05|N60|N61|N62|N63|N64|Z80\.?3|breast|mammary|lobular carcinoma|"
        r"infiltrating duct|paget disease.*mammary)",
        re.IGNORECASE,
    ),
    "colorectal": re.compile(
        r"(C18|C19|C20|C21|colon|rectum|rectal|colorectal|sigmoid cancer|sigmoid colon|"
        r"malignant neoplasm of colon|malignant neoplasm of rectum)",
        re.IGNORECASE,
    ),
    "endometrial": re.compile(
        r"(C54|C55|corpus uteri|endometri|uterus|uterine|endometrial)",
        re.IGNORECASE,
    ),
    "cardiomyopathy": re.compile(
        r"(cardiomyopathy|dilated cardio|hypertrophic cardio|obstructive hypertrophic|"
        r"heart failure|ventricular (tachycardia|fibrillation|flutter|arrhythm|premature)|"
        r"atrioventricular.*block|bundle.?branch block|conduction disorder|"
        r"re-entry ventricular|bifascicular block|trifascicular block|"
        r"left ventricular failure|congestive heart failure|\bI42\b|\bI43\b|\bI44\b|"
        r"\bI45\b|\bI46\b|\bI47\b|\bI48\b|\bI49\b|\bI50\b)",
        re.IGNORECASE,
    ),
}

# Exclusion patterns per disease family (things that superficially match but are off-target).
EXCLUDE = {
    "breast": re.compile(r"^$", re.IGNORECASE),
    "colorectal": re.compile(r"^$", re.IGNORECASE),
    "endometrial": re.compile(r"(endometritis|endometriosis)", re.IGNORECASE),
    "cardiomyopathy": re.compile(
        r"(disorders of skin|hypertrophic scar|hypertrophic disorders of skin|"
        r"intracerebral haemorrhage intraventricular|intraventricular haemorrhage)",
        re.IGNORECASE,
    ),
}


def phen_tail(p: str) -> str:
    if not isinstance(p, str):
        return ""
    m = re.match(r"^(?:\d+|Union)#[^#]+#(.*)$", p)
    if m:
        return m.group(1).strip()
    return p.strip()


def is_related(gene: str, phenotype_name: str) -> bool:
    fam = GENE_DISEASE_FAMILY.get(gene)
    if not fam:
        return False
    if not isinstance(phenotype_name, str):
        return False
    inc = INCLUDE[fam].search(phenotype_name)
    exc = EXCLUDE[fam].search(phenotype_name)
    return bool(inc) and not bool(exc)


def filter_related(df: pd.DataFrame) -> pd.DataFrame:
    mask = [is_related(g, p) for g, p in zip(df["gene"], df["phenotype_name"])]
    return df[mask].copy()


def summarise(df: pd.DataFrame, label: str) -> None:
    sc = df[df["comparison_scoreable"] == True]
    eur = sc[sc["ancestry"] == "European"]
    flip_all = int(sc["tier_flip"].sum())
    flip_eur = int(eur["tier_flip"].sum())
    in18 = eur[(eur["plug_in_EP"].between(1, 8)) & (eur["fixed_margin_EP"].between(1, 8))]
    flip_18 = int(in18["tier_flip"].sum())
    print(f"\n===== {label} =====")
    print(f"Rows (all ancestries): {len(df):,}  scoreable: {len(sc):,}  tier_flips: {flip_all:,}")
    print(f"European scoreable: {len(eur):,}  tier_flips: {flip_eur:,}")
    print(f"European rows with both EPs in [1,8]: {len(in18):,}  tier_flips: {flip_18:,}")

    if flip_eur == 0:
        return
    eur_flip = eur[eur["tier_flip"] == True]
    print(f"\nEUR tier flips by gene × multiplier:")
    pivot = eur_flip.pivot_table(index="gene", columns="multiplier", values="tier_flip", aggfunc="sum", fill_value=0).astype(int)
    print(pivot.to_string())

    print(f"\ncase_carriers distribution among EUR tier flips: median={int(eur_flip['case_carriers'].median())}, p75={int(eur_flip['case_carriers'].quantile(0.75))}, p90={int(eur_flip['case_carriers'].quantile(0.9))}, max={int(eur_flip['case_carriers'].max())}")
    for t in (5, 10, 20, 50):
        n = int((eur_flip['case_carriers'] >= t).sum())
        print(f"  >= {t} case_carriers: {n} ({n/len(eur_flip)*100:.1f}%)")


def main() -> None:
    var = pd.read_csv(PATH_VAR, low_memory=False)
    gb = pd.read_csv(PATH_GB, low_memory=False)

    var_r = filter_related(var)
    gb_r = filter_related(gb)

    summarise(var_r, "PER-VARIANT file, related phenotypes")
    summarise(gb_r, "GENE-BURDEN file, related phenotypes")

    combined = pd.concat([var_r, gb_r], ignore_index=True, sort=False)
    summarise(combined, "COMBINED (15 genes), related phenotypes")

    # Top EUR tier-flip rows on related phenotype, sorted by case_carriers
    eur_flips = combined[(combined["ancestry"] == "European") & (combined["comparison_scoreable"] == True) & (combined["tier_flip"] == True)]
    eur_flips_18 = eur_flips[(eur_flips["plug_in_EP"].between(1, 8)) & (eur_flips["fixed_margin_EP"].between(1, 8))]

    out_path = Path("runs/manuscript_derivation/related_phenotype_tier_flips_european.csv")
    keep_cols = [
        "gene", "phenotype_name", "ancestry", "consequence_type", "collapsing_model",
        "case_carriers", "control_carriers", "no_cases", "no_controls", "odds_ratio",
        "multiplier", "anchor_OR", "score_target_OR",
        "plug_in_EP", "fixed_margin_EP", "delta_EP",
        "tier_plug_in", "tier_fixed_margin", "tier_upgrade", "tier_downgrade",
    ]
    keep_cols = [c for c in keep_cols if c in eur_flips.columns]
    out_df = eur_flips[keep_cols].sort_values(["gene", "case_carriers"], ascending=[True, False])
    out_df.to_csv(out_path, index=False)
    print(f"\nWrote {out_path} ({len(out_df):,} rows)")

    top_path = Path("runs/manuscript_derivation/related_phenotype_tier_flips_european_in_1to8_top.csv")
    top = eur_flips_18[keep_cols].sort_values("case_carriers", ascending=False)
    top.to_csv(top_path, index=False)
    print(f"Wrote {top_path} ({len(top):,} rows)")

    print("\nTop 20 European tier-flip rows on related phenotype, both EPs in [1,8], by case_carriers:")
    with pd.option_context("display.width", 260, "display.max_colwidth", 50):
        print(top.head(20).to_string(index=False))


if __name__ == "__main__":
    main()
