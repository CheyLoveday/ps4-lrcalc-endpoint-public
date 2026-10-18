from __future__ import annotations

# Keep this module limited to numeric validation constants. Result, section,
# figure, and table identity must come from config/result_registry.yaml plus
# generated manifests, not from notebook-local display-order mappings.

TAVTIGIAN_CUTPOINTS = {
    "supporting": 2.08,
    "moderate": 4.3,
    "strong": 18.7,
    "very_strong": 350.0,
}

STRAY_DIGIT_ALLOWLIST = {
    "n",
    "N1",
    "N2",
    "N",
    "x",
    "OR",
    "a",
    "b",
    "c",
    "d",
    "pi",
    "LR",
    "U_alt",
    "U_null",
    "D1",
    "D_lambda",
    "CI",
    "p",
    "A",
    "B",
}

LITERAL_ALLOWLIST_NUMBERS = {
    "2.08",
    "4.3",
    "18.7",
    "350",
    "1",
    "10,000",
    "28,416",
    "2026-04-18",
    "2026",
    "204",  # typo-guard token from existing prose snapshots
}

LITERAL_ALLOWLIST = LITERAL_ALLOWLIST_NUMBERS
