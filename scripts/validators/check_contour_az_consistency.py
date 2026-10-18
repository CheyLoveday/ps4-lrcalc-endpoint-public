from __future__ import annotations

"""Check 4 — AZ overlay consistency against the contour-lattice kernel.

Standalone parity check for the contour-lattice layer:

* For every predeclared handle in ``config/contour_bounds/``, select the AZ
  PheWAS rows that match the handle (gene, ancestry, related phenotype,
  multiplier in {0.5, 1.0, 2.0}, comparison_scoreable, and — for
  gene-burden rows — collapsing_model).
* Split the selection into in-bounds rows (``a <= a_max`` and
  ``b <= b_max``) and out-of-bounds rows. Log every out-of-bounds row in
  ``<lattice_root>/<handle>/out_of_bounds_rows.json``.
* For each in-bounds row, call :func:`delta_EP_kernel` and — independently
  — re-score the row through the current ``score_target`` (from
  ``scripts/score_full_variantlevel_gene_anchor.py`` for variant rows and
  ``scripts/score_geneburden_missing_three.py`` for gene-burden rows).
  Assert the kernel matches the live re-score bit-for-bit on
  ``plug_in_EP``, ``fixed_margin_EP`` / ``fixed_EP``, and ``delta_EP``.
* Separately capture the stored CSV columns to compute
  ``max_abs_staleness_plug_in_EP``.  Missing source files and stale stored
  scores are release failures; the detailed empirical provenance gate covers
  the complete manuscript-used dataset.

Writes / merges a ``check_4_az_overlay_consistency`` stanza into
``<lattice_root>/validation_log.json`` (creating a partial log if the
lattice builder has not yet produced one).

``status`` is ``"PASS"`` iff required inputs are present and
``rows_mismatched_kernel_vs_live_score == 0`` for every handle.  A failing
status exits non-zero after writing the validation log.

What this check does NOT audit
------------------------------
The row-selection filter includes ``comparison_scoreable == True``, which
excludes rows with NaN ``plug_in_EP`` / ``fixed_margin_EP`` / ``delta_EP``.
Since the 2026-04-23 clamp fix, those NaN rows are exactly the
double-underflow saturation regime flagged by the kernel's
``saturated_plug_in`` / ``saturated_fixed`` boolean outputs. As a
consequence, Check 4 is a **finite in-bounds parity check**, not a
complete audit of the saturation path. Saturation-regime behaviour is
audited at the lattice level via the ``saturated_*_cell_count`` fields
written into each handle's ``manifest.json::mask_stats``, and at the
kernel level via ``scripts/delta_EP_kernel.py::_beta_lr_ep`` unit
tests. A "PASS" status here does not imply saturation correctness; it
implies the finite-in-bounds rows are kernel-equivalent to a live
``score_target`` recompute.
"""

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# Allow invocation as either ``python -m scripts.check_contour_az_consistency``
# or ``python scripts/check_contour_az_consistency.py`` by ensuring the repo
# root is on ``sys.path`` for the ``from scripts.pipeline....`` imports below.
_REPO_ROOT_BOOTSTRAP = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT_BOOTSTRAP) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT_BOOTSTRAP))

from scripts.pipeline.contour_bounds_loader import ContourBoundsCfg, load_all_bounds
from scripts.pipeline.filter_related_phenotypes_and_tally import is_related


REPO_ROOT: Path = Path(__file__).resolve().parents[2]
CONTOUR_BOUNDS_DIR: Path = REPO_ROOT / "config" / "contour_bounds"
VARIANT_SCORER_PATH: Path = REPO_ROOT / "scripts" / "pipeline" / "score_full_variantlevel_gene_anchor.py"
GENEBURDEN_SCORER_PATH: Path = REPO_ROOT / "scripts" / "pipeline" / "score_geneburden_missing_three.py"
KERNEL_PATH: Path = REPO_ROOT / "scripts" / "pipeline" / "delta_EP_kernel.py"

ALLOWED_MULTIPLIERS: tuple[float, ...] = (0.5, 1.0, 2.0)

PROVENANCE_NOTE: str = (
    "Check 4 uses the shared live scorer and requires its scored CSV inputs. "
    "The complete empirical-provenance gate separately verifies stored scores, "
    "masks, summaries, and manuscript tables against their frozen inputs."
)

SCORER_INPUT_COLUMNS: tuple[str, ...] = (
    "no_cases",
    "no_controls",
    "case_carriers",
    "control_carriers",
    "case_noncarriers",
    "control_noncarriers",
)


def _load_module(script_path: Path, module_name: str) -> Any:
    """Dynamically load ``script_path`` as ``module_name``."""

    if not script_path.exists():
        raise SystemExit(f"required module not found: {script_path}")
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"failed to build import spec for {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _bitwise_equal_or_nan(actual: float, expected: float) -> bool:
    """Return True iff ``actual`` and ``expected`` are bit-for-bit equal or both NaN.

    Scalar helper retained for tests / debugging; the hot path uses
    :func:`_eq_nan_vec`. Strict ``rtol=0``, ``atol=0`` on finite values;
    NaN-to-NaN allowed.
    """

    a = float(actual)
    e = float(expected)
    if np.isnan(a) and np.isnan(e):
        return True
    return a == e


def _abs_diff_allow_nan(actual: float, expected: float) -> float:
    """Absolute difference, treating NaN == NaN as 0.0 and NaN vs finite as inf.

    Scalar helper retained for tests / debugging; the hot path uses
    :func:`_abs_diff_nan_vec`.
    """

    a = float(actual)
    e = float(expected)
    a_nan = np.isnan(a)
    e_nan = np.isnan(e)
    if a_nan and e_nan:
        return 0.0
    if a_nan != e_nan:
        return float("inf")
    return abs(a - e)


def _eq_nan_vec(actual: np.ndarray, expected: np.ndarray) -> np.ndarray:
    """Elementwise bit-for-bit equality treating NaN == NaN (vectorised)."""

    a = np.asarray(actual, dtype=np.float64)
    e = np.asarray(expected, dtype=np.float64)
    return (a == e) | (np.isnan(a) & np.isnan(e))


def _abs_diff_nan_vec(actual: np.ndarray, expected: np.ndarray) -> np.ndarray:
    """Absolute difference (vectorised), both-NaN -> 0, one-NaN -> inf."""

    a = np.asarray(actual, dtype=np.float64)
    e = np.asarray(expected, dtype=np.float64)
    a_nan = np.isnan(a)
    e_nan = np.isnan(e)
    both_nan = a_nan & e_nan
    xor_nan = a_nan ^ e_nan
    diff = np.where(both_nan, 0.0, np.abs(a - e))
    diff = np.where(xor_nan, np.inf, diff)
    return diff


def _load_csv(path: Path, *, label: str) -> pd.DataFrame:
    """Load a required scored CSV; absence is a release-blocking failure."""

    if not path.is_file():
        raise FileNotFoundError(f"required {label} CSV is missing: {path}")
    df = pd.read_csv(path, low_memory=False)
    print(f"[load] {label}: {len(df):,} rows from {path}")
    return df


def _select_rows_for_handle(
    cfg: ContourBoundsCfg,
    variant_df: pd.DataFrame | None,
    geneburden_df: pd.DataFrame | None,
) -> pd.DataFrame:
    """Return the AZ rows that match ``cfg`` across both CSV sources.

    Applies the predeclared contour-lattice filter predicates:
    gene, ancestry, comparison_scoreable, related phenotype, multiplier in
    {0.5, 1.0, 2.0}, and (gene-burden only) collapsing_model. Returns a
    single concatenated frame with a ``source`` column distinguishing
    ``variant`` vs ``gene_burden`` rows.
    """

    gene = cfg["gene"]
    ancestry = cfg["ancestry"]
    collapsing_model = cfg["collapsing_model"]

    parts: list[pd.DataFrame] = []

    if variant_df is not None:
        sub = variant_df[
            (variant_df["gene"] == gene)
            & (variant_df["ancestry"] == ancestry)
            & (variant_df["comparison_scoreable"] == True)  # noqa: E712
            & (variant_df["multiplier"].isin(ALLOWED_MULTIPLIERS))
        ].copy()
        if not sub.empty:
            mask = [
                is_related(g, p) for g, p in zip(sub["gene"], sub["phenotype_name"])
            ]
            sub = sub[mask].copy()
        if not sub.empty:
            sub["source"] = "variant"
            parts.append(sub)

    if geneburden_df is not None and gene in set(geneburden_df["gene"].unique()):
        sub = geneburden_df[
            (geneburden_df["gene"] == gene)
            & (geneburden_df["ancestry"] == ancestry)
            & (geneburden_df["collapsing_model"] == collapsing_model)
            & (geneburden_df["comparison_scoreable"] == True)  # noqa: E712
            & (geneburden_df["multiplier"].isin(ALLOWED_MULTIPLIERS))
        ].copy()
        if not sub.empty:
            mask = [
                is_related(g, p) for g, p in zip(sub["gene"], sub["phenotype_name"])
            ]
            sub = sub[mask].copy()
        if not sub.empty:
            sub["source"] = "gene_burden"
            parts.append(sub)

    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True, sort=False)


def _split_in_out_of_bounds(
    rows: pd.DataFrame, cfg: ContourBoundsCfg
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Partition ``rows`` into (in_bounds, out_of_bounds) by ``a_max``/``b_max``."""

    a_max = cfg["a_max"]
    b_max = cfg["b_max"]
    if rows.empty:
        return rows, rows
    a_vals = rows["case_carriers"].to_numpy(dtype=float)
    b_vals = rows["control_carriers"].to_numpy(dtype=float)
    in_mask = (a_vals <= a_max) & (b_vals <= b_max)
    in_rows = rows[in_mask].copy()
    out_rows = rows[~in_mask].copy()
    return in_rows, out_rows


def _row_input_frame(row: pd.Series) -> pd.DataFrame:
    """Build a single-row DataFrame matching ``score_target``'s expected columns.

    Only used from tests / debugging; the main Check 4 path is vectorised and
    never calls this.
    """

    payload = {col: [row[col]] for col in SCORER_INPUT_COLUMNS}
    return pd.DataFrame(payload)


def _live_score_single(
    scorer_module: Any, row: pd.Series
) -> tuple[float, float, float]:
    """Return live (plug_in_EP, fixed_margin_EP, delta_EP) via ``score_target``.

    Only used from tests / debugging; the main Check 4 path is vectorised.
    """

    frame = _row_input_frame(row)
    scored = scorer_module.score_target(frame, float(row["score_target_OR"])).iloc[0]
    return (
        float(scored["plug_in_EP"]),
        float(scored["fixed_margin_EP"]),
        float(scored["delta_EP"]),
    )


def _kernel_single(
    kernel_module: Any, row: pd.Series
) -> tuple[float, float, float]:
    """Return kernel (plug_in_EP, fixed_EP, delta_EP) for ``row`` (scalar).

    Only used from tests / debugging; the main Check 4 path is vectorised.
    """

    out = kernel_module.delta_EP_kernel(
        a=int(row["case_carriers"]),
        b=int(row["control_carriers"]),
        n1=int(row["no_cases"]),
        n2=int(row["no_controls"]),
        x=float(row["score_target_OR"]),
    )
    return (
        float(np.asarray(out["plug_in_EP"]).item()),
        float(np.asarray(out["fixed_EP"]).item()),
        float(np.asarray(out["delta_EP"]).item()),
    )


def _row_variant_name(row: pd.Series) -> str | None:
    """Return ``variant_name`` if present on the row, else ``None``."""

    value = row.get("variant_name", None)
    if value is None:
        return None
    if isinstance(value, float) and np.isnan(value):
        return None
    return str(value)


def _out_of_bounds_record(row: pd.Series, cfg: ContourBoundsCfg) -> dict[str, Any]:
    """Serialise an out-of-bounds row with all provenance columns.

    Scalar helper retained for tests / debugging; the main Check 4 path
    vectorises OOB record construction via :func:`_build_oob_records`.
    """

    a = int(row["case_carriers"])
    b = int(row["control_carriers"])
    a_max = int(cfg["a_max"])
    b_max = int(cfg["b_max"])
    reasons: list[str] = []
    if a > a_max:
        reasons.append(f"a={a} > a_max={a_max}")
    if b > b_max:
        reasons.append(f"b={b} > b_max={b_max}")
    return {
        "gene": str(row["gene"]),
        "variant_name": _row_variant_name(row),
        "phenotype_name": str(row.get("phenotype_name", "")),
        "source": str(row.get("source", "")),
        "multiplier": float(row["multiplier"]),
        "a": a,
        "b": b,
        "no_cases": int(row["no_cases"]),
        "no_controls": int(row["no_controls"]),
        "score_target_OR": float(row["score_target_OR"]),
        "odds_ratio": (
            float(row["odds_ratio"])
            if "odds_ratio" in row and not pd.isna(row["odds_ratio"])
            else None
        ),
        "plug_in_EP": (
            float(row["plug_in_EP"])
            if "plug_in_EP" in row and not pd.isna(row["plug_in_EP"])
            else None
        ),
        "fixed_margin_EP": (
            float(row["fixed_margin_EP"])
            if "fixed_margin_EP" in row and not pd.isna(row["fixed_margin_EP"])
            else None
        ),
        "delta_EP": (
            float(row["delta_EP"])
            if "delta_EP" in row and not pd.isna(row["delta_EP"])
            else None
        ),
        "why": "; ".join(reasons) if reasons else "unknown",
    }


def _nullable_float_list(series: pd.Series | None) -> list[float | None]:
    """Convert ``series`` to a list, mapping NaN -> None. Returns all-None
    when the column is missing."""

    if series is None:
        return []
    arr = series.to_numpy(dtype=np.float64)
    return [None if np.isnan(v) else float(v) for v in arr]


def _build_oob_records(
    out_rows: pd.DataFrame, cfg: ContourBoundsCfg
) -> list[dict[str, Any]]:
    """Vectorised construction of out-of-bounds records.

    Avoids ``.iterrows()`` by materialising each column as a numpy/pandas
    array, then zipping into dicts in a single pass. The per-row zip is
    Python-level but index-free (it iterates tuples, not pandas Series).
    """

    if out_rows.empty:
        return []

    a_max = int(cfg["a_max"])
    b_max = int(cfg["b_max"])

    a_arr = out_rows["case_carriers"].to_numpy(dtype=np.int64)
    b_arr = out_rows["control_carriers"].to_numpy(dtype=np.int64)
    n1_arr = out_rows["no_cases"].to_numpy(dtype=np.int64)
    n2_arr = out_rows["no_controls"].to_numpy(dtype=np.int64)
    mult_arr = out_rows["multiplier"].to_numpy(dtype=np.float64)
    score_target_arr = out_rows["score_target_OR"].to_numpy(dtype=np.float64)

    gene_arr = out_rows["gene"].astype(str).to_numpy()
    source_arr = out_rows["source"].astype(str).to_numpy() if "source" in out_rows.columns else np.full(len(out_rows), "")
    pheno_arr = (
        out_rows["phenotype_name"].astype(str).to_numpy()
        if "phenotype_name" in out_rows.columns
        else np.full(len(out_rows), "")
    )

    variant_values = (
        out_rows["variant_name"].where(~out_rows["variant_name"].isna(), None).tolist()
        if "variant_name" in out_rows.columns
        else [None] * len(out_rows)
    )
    variant_arr = [None if v is None else str(v) for v in variant_values]

    odds_arr = (
        _nullable_float_list(out_rows["odds_ratio"])
        if "odds_ratio" in out_rows.columns
        else [None] * len(out_rows)
    )
    plug_arr = (
        _nullable_float_list(out_rows["plug_in_EP"])
        if "plug_in_EP" in out_rows.columns
        else [None] * len(out_rows)
    )
    fixed_arr = (
        _nullable_float_list(out_rows["fixed_margin_EP"])
        if "fixed_margin_EP" in out_rows.columns
        else [None] * len(out_rows)
    )
    delta_arr = (
        _nullable_float_list(out_rows["delta_EP"])
        if "delta_EP" in out_rows.columns
        else [None] * len(out_rows)
    )

    # Vectorise "why" explanation.
    over_a = a_arr > a_max
    over_b = b_arr > b_max
    why_list: list[str] = []
    for ai, bi, oa, ob in zip(a_arr, b_arr, over_a, over_b):
        parts: list[str] = []
        if oa:
            parts.append(f"a={int(ai)} > a_max={a_max}")
        if ob:
            parts.append(f"b={int(bi)} > b_max={b_max}")
        why_list.append("; ".join(parts) if parts else "unknown")

    records: list[dict[str, Any]] = []
    for idx in range(len(out_rows)):
        records.append(
            {
                "gene": str(gene_arr[idx]),
                "variant_name": variant_arr[idx],
                "phenotype_name": str(pheno_arr[idx]),
                "source": str(source_arr[idx]),
                "multiplier": float(mult_arr[idx]),
                "a": int(a_arr[idx]),
                "b": int(b_arr[idx]),
                "no_cases": int(n1_arr[idx]),
                "no_controls": int(n2_arr[idx]),
                "score_target_OR": float(score_target_arr[idx]),
                "odds_ratio": odds_arr[idx],
                "plug_in_EP": plug_arr[idx],
                "fixed_margin_EP": fixed_arr[idx],
                "delta_EP": delta_arr[idx],
                "why": why_list[idx],
            }
        )
    return records


def _mismatch_example(
    row: pd.Series,
    kernel_vals: tuple[float, float, float],
    live_vals: tuple[float, float, float],
) -> dict[str, Any]:
    """Serialise a kernel-vs-live mismatch into a readable dict."""

    return {
        "gene": str(row["gene"]),
        "variant_name": _row_variant_name(row),
        "phenotype_name": str(row.get("phenotype_name", "")),
        "source": str(row.get("source", "")),
        "multiplier": float(row["multiplier"]),
        "case_carriers": int(row["case_carriers"]),
        "control_carriers": int(row["control_carriers"]),
        "no_cases": int(row["no_cases"]),
        "no_controls": int(row["no_controls"]),
        "score_target_OR": float(row["score_target_OR"]),
        "kernel_plug_in_EP": kernel_vals[0],
        "kernel_fixed_EP": kernel_vals[1],
        "kernel_delta_EP": kernel_vals[2],
        "live_plug_in_EP": live_vals[0],
        "live_fixed_margin_EP": live_vals[1],
        "live_delta_EP": live_vals[2],
    }


def _score_bucket(
    bucket: pd.DataFrame,
    kernel_module: Any,
    scorer_module: Any,
    x: float,
    n1: int,
    n2: int,
) -> dict[str, np.ndarray]:
    """Vectorised kernel + live re-score for one ``(source, x, n1, n2)`` bucket.

    Returns a dict with numpy arrays for kernel / live / stored triples of
    ``(plug, fixed, delta)``. The caller reduces these into handle-level
    counters and mismatch examples.
    """

    a = bucket["case_carriers"].to_numpy(dtype=np.int64)
    b = bucket["control_carriers"].to_numpy(dtype=np.int64)

    kernel_out = kernel_module.delta_EP_kernel(a, b, int(n1), int(n2), float(x))
    kernel_plug = np.asarray(kernel_out["plug_in_EP"], dtype=np.float64)
    kernel_fixed = np.asarray(kernel_out["fixed_EP"], dtype=np.float64)
    kernel_delta = np.asarray(kernel_out["delta_EP"], dtype=np.float64)

    live_frame = scorer_module.score_target(bucket, float(x))
    live_plug = live_frame["plug_in_EP"].to_numpy(dtype=np.float64)
    live_fixed = live_frame["fixed_margin_EP"].to_numpy(dtype=np.float64)
    live_delta = live_frame["delta_EP"].to_numpy(dtype=np.float64)

    stored_plug = (
        bucket["plug_in_EP"].to_numpy(dtype=np.float64)
        if "plug_in_EP" in bucket.columns
        else np.full(len(bucket), np.nan, dtype=np.float64)
    )
    stored_fixed = (
        bucket["fixed_margin_EP"].to_numpy(dtype=np.float64)
        if "fixed_margin_EP" in bucket.columns
        else np.full(len(bucket), np.nan, dtype=np.float64)
    )
    stored_delta = (
        bucket["delta_EP"].to_numpy(dtype=np.float64)
        if "delta_EP" in bucket.columns
        else np.full(len(bucket), np.nan, dtype=np.float64)
    )

    return {
        "kernel_plug": kernel_plug,
        "kernel_fixed": kernel_fixed,
        "kernel_delta": kernel_delta,
        "live_plug": live_plug,
        "live_fixed": live_fixed,
        "live_delta": live_delta,
        "stored_plug": stored_plug,
        "stored_fixed": stored_fixed,
        "stored_delta": stored_delta,
    }


def _check_one_handle(
    cfg: ContourBoundsCfg,
    variant_df: pd.DataFrame | None,
    geneburden_df: pd.DataFrame | None,
    kernel_module: Any,
    variant_scorer: Any,
    geneburden_scorer: Any,
    lattice_root: Path,
) -> dict[str, Any]:
    """Run Check 4 for one handle and return its per-handle log entry."""

    handle = cfg["handle"]
    print(f"\n[handle] {handle}")

    rows = _select_rows_for_handle(cfg, variant_df, geneburden_df)
    in_rows, out_rows = _split_in_out_of_bounds(rows, cfg)
    print(
        f"  selected: {len(rows)} rows; in_bounds={len(in_rows)}; "
        f"out_of_bounds={len(out_rows)}"
    )

    out_of_bounds_payload = _build_oob_records(out_rows, cfg)
    handle_dir = lattice_root / handle
    handle_dir.mkdir(parents=True, exist_ok=True)
    oob_path = handle_dir / "out_of_bounds_rows.json"
    oob_path.write_text(
        json.dumps(
            {
                "handle": handle,
                "gene": cfg["gene"],
                "ancestry": cfg["ancestry"],
                "a_max": int(cfg["a_max"]),
                "b_max": int(cfg["b_max"]),
                "n1": int(cfg["n1"]),
                "n2": int(cfg["n2"]),
                "rows": out_of_bounds_payload,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(f"  wrote {oob_path} ({len(out_of_bounds_payload)} rows)")

    rows_mismatched = 0
    rows_n1_n2_mismatch = 0
    rows_stale_vs_stored = 0
    max_abs_staleness_plug = 0.0
    max_abs_staleness_fixed = 0.0
    max_abs_staleness_delta = 0.0
    mismatch_examples: list[dict[str, Any]] = []

    cfg_n1 = int(cfg["n1"])
    cfg_n2 = int(cfg["n2"])

    if not in_rows.empty:
        # n1/n2 mismatch vs config is a per-row flag; compute vectorised.
        n1_arr = in_rows["no_cases"].to_numpy(dtype=np.int64)
        n2_arr = in_rows["no_controls"].to_numpy(dtype=np.int64)
        rows_n1_n2_mismatch = int(
            np.count_nonzero((n1_arr != cfg_n1) | (n2_arr != cfg_n2))
        )

        # Two-level groupby: (source) -> (score_target_OR, no_cases, no_controls).
        # No per-row iteration; each bucket is evaluated in one vectorised pass.
        for source, source_df in in_rows.groupby("source", sort=False):
            scorer = variant_scorer if source == "variant" else geneburden_scorer
            for (x, n1, n2), bucket in source_df.groupby(
                ["score_target_OR", "no_cases", "no_controls"], sort=False
            ):
                results = _score_bucket(
                    bucket, kernel_module, scorer, float(x), int(n1), int(n2)
                )

                # Kernel vs live re-score: pass/fail correctness criterion.
                kernel_vs_live_ok = (
                    _eq_nan_vec(results["kernel_plug"], results["live_plug"])
                    & _eq_nan_vec(results["kernel_fixed"], results["live_fixed"])
                    & _eq_nan_vec(results["kernel_delta"], results["live_delta"])
                )
                bucket_mismatches = int(np.count_nonzero(~kernel_vs_live_ok))
                rows_mismatched += bucket_mismatches

                if bucket_mismatches and len(mismatch_examples) < 5:
                    mismatch_idx = np.flatnonzero(~kernel_vs_live_ok)
                    remaining = 5 - len(mismatch_examples)
                    for local_i in mismatch_idx[:remaining]:
                        row = bucket.iloc[int(local_i)]
                        mismatch_examples.append(
                            _mismatch_example(
                                row,
                                (
                                    float(results["kernel_plug"][local_i]),
                                    float(results["kernel_fixed"][local_i]),
                                    float(results["kernel_delta"][local_i]),
                                ),
                                (
                                    float(results["live_plug"][local_i]),
                                    float(results["live_fixed"][local_i]),
                                    float(results["live_delta"][local_i]),
                                ),
                            )
                        )

                # Staleness versus the committed CSV is a provenance failure:
                # a live scorer/kernel agreement cannot validate a stale
                # stored empirical result.
                kernel_vs_stored_ok = (
                    _eq_nan_vec(results["kernel_plug"], results["stored_plug"])
                    & _eq_nan_vec(results["kernel_fixed"], results["stored_fixed"])
                    & _eq_nan_vec(results["kernel_delta"], results["stored_delta"])
                )
                rows_stale_vs_stored += int(np.count_nonzero(~kernel_vs_stored_ok))

                for stale_slot, diff_arr in (
                    (
                        "plug",
                        _abs_diff_nan_vec(results["kernel_plug"], results["stored_plug"]),
                    ),
                    (
                        "fixed",
                        _abs_diff_nan_vec(
                            results["kernel_fixed"], results["stored_fixed"]
                        ),
                    ),
                    (
                        "delta",
                        _abs_diff_nan_vec(
                            results["kernel_delta"], results["stored_delta"]
                        ),
                    ),
                ):
                    finite = np.isfinite(diff_arr)
                    if not finite.any():
                        continue
                    bucket_max = float(diff_arr[finite].max())
                    if stale_slot == "plug" and bucket_max > max_abs_staleness_plug:
                        max_abs_staleness_plug = bucket_max
                    elif stale_slot == "fixed" and bucket_max > max_abs_staleness_fixed:
                        max_abs_staleness_fixed = bucket_max
                    elif stale_slot == "delta" and bucket_max > max_abs_staleness_delta:
                        max_abs_staleness_delta = bucket_max

    out_of_bounds_examples = [
        {
            "gene": rec["gene"],
            "variant_name": rec["variant_name"],
            "phenotype_name": rec["phenotype_name"],
            "multiplier": rec["multiplier"],
            "case_carriers": rec["a"],
            "control_carriers": rec["b"],
            "why": rec["why"],
        }
        for rec in out_of_bounds_payload[:5]
    ]

    per_handle_entry: dict[str, Any] = {
        "rows_checked_in_bounds": int(len(in_rows)),
        "rows_out_of_bounds": int(len(out_rows)),
        "rows_mismatched_kernel_vs_live_score": int(rows_mismatched),
        "rows_with_n1_n2_mismatch_vs_config": int(rows_n1_n2_mismatch),
        "rows_stale_vs_committed_csv": int(rows_stale_vs_stored),
        "max_abs_staleness_plug_in_EP": float(max_abs_staleness_plug),
        "max_abs_staleness_fixed_margin_EP": float(max_abs_staleness_fixed),
        "max_abs_staleness_delta_EP": float(max_abs_staleness_delta),
        "out_of_bounds_examples": out_of_bounds_examples,
        "out_of_bounds_rows_path": str(oob_path.relative_to(REPO_ROOT)),
    }
    if mismatch_examples:
        per_handle_entry["sample_mismatches"] = mismatch_examples

    print(
        f"  rows_checked_in_bounds={len(in_rows)} "
        f"rows_mismatched_kernel_vs_live_score={rows_mismatched} "
        f"rows_stale_vs_committed_csv={rows_stale_vs_stored} "
        f"rows_with_n1_n2_mismatch_vs_config={rows_n1_n2_mismatch} "
        f"max_abs_staleness_plug_in_EP={max_abs_staleness_plug:.6g}"
    )
    return per_handle_entry


def _load_existing_log(log_path: Path) -> dict[str, Any]:
    """Load existing validation log, or return the partial-log skeleton."""

    if log_path.exists():
        try:
            return json.loads(log_path.read_text())
        except json.JSONDecodeError as exc:
            raise SystemExit(
                f"existing validation log at {log_path} is not valid JSON: {exc}"
            )
    return {
        "check_1_kernel_parity": {
            "status": "pending",
            "note": "not yet validated in this run",
        },
        "check_2_x1_null_slice": {"status": "pending"},
        "check_3_decomposition_identity": {"status": "pending"},
    }


def _merge_provenance(log: dict[str, Any], note: str) -> None:
    """Ensure ``note`` appears exactly once in the ``provenance_notes`` list."""

    notes = log.get("provenance_notes")
    if not isinstance(notes, list):
        notes = []
    if note not in notes:
        notes.append(note)
    log["provenance_notes"] = notes


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check 4: AZ overlay consistency vs the delta_EP kernel."
    )
    parser.add_argument(
        "--lattice-root",
        type=Path,
        default=REPO_ROOT / "runs" / "manuscript_derivation" / "contour_lattice",
        help="Root directory for contour-lattice outputs (validation log lives here).",
    )
    parser.add_argument(
        "--variant-csv",
        type=Path,
        default=REPO_ROOT
        / "runs"
        / "manuscript_derivation"
        / "full_variantlevel_scored_0p5_1_2x_gene_anchor.csv",
        help="Path to the variant-level scored CSV.",
    )
    parser.add_argument(
        "--gene-burden-csv",
        type=Path,
        default=REPO_ROOT
        / "runs"
        / "manuscript_derivation"
        / "geneburden_scored_0p5_1_2x_msh6_pms2_ttn.csv",
        help="Path to the gene-burden scored CSV.",
    )
    parser.add_argument(
        "--handle",
        type=str,
        default=None,
        help="If given, check only this handle (otherwise iterate over all).",
    )
    parser.add_argument(
        "--contour-bounds-dir",
        type=Path,
        default=CONTOUR_BOUNDS_DIR,
        help="Directory of predeclared contour bounds YAML files.",
    )
    args = parser.parse_args()

    # Resolve ``--lattice-root`` to an absolute path up-front so every
    # downstream ``.relative_to(REPO_ROOT)`` call succeeds when the caller
    # passes a relative path (fix 2026-04-23).
    args.lattice_root = args.lattice_root.resolve()

    lattice_root: Path = args.lattice_root
    lattice_root.mkdir(parents=True, exist_ok=True)

    all_bounds = load_all_bounds(args.contour_bounds_dir)
    if args.handle is not None:
        if args.handle not in all_bounds:
            raise SystemExit(
                f"handle {args.handle!r} not found in {args.contour_bounds_dir}; "
                f"available: {sorted(all_bounds)}"
            )
        bounds_to_check = {args.handle: all_bounds[args.handle]}
    else:
        bounds_to_check = all_bounds

    print(f"[config] {len(bounds_to_check)} handle(s) to check: {sorted(bounds_to_check)}")

    kernel_module = _load_module(KERNEL_PATH, "delta_EP_kernel_check4")
    variant_scorer = _load_module(VARIANT_SCORER_PATH, "score_variantlevel_check4")
    geneburden_scorer = _load_module(
        GENEBURDEN_SCORER_PATH, "score_geneburden_check4"
    )

    try:
        variant_df = _load_csv(args.variant_csv, label="variant-level")
        geneburden_df = _load_csv(args.gene_burden_csv, label="gene-burden")
    except FileNotFoundError as exc:
        log_path = lattice_root / "validation_log.json"
        log = _load_existing_log(log_path)
        log["check_4_az_overlay_consistency"] = {
            "status": "FAIL",
            "method": "live re-score via score_target with exact stored-score provenance",
            "hard_failure": str(exc),
        }
        _merge_provenance(log, PROVENANCE_NOTE)
        log_path.write_text(json.dumps(log, indent=2, sort_keys=True) + "\n")
        print(f"[check_4] status=FAIL: {exc}")
        raise SystemExit(1) from exc

    per_handle: dict[str, dict[str, Any]] = {}
    any_mismatch = False
    any_stale = False
    for handle in sorted(bounds_to_check):
        cfg = bounds_to_check[handle]
        entry = _check_one_handle(
            cfg=cfg,
            variant_df=variant_df,
            geneburden_df=geneburden_df,
            kernel_module=kernel_module,
            variant_scorer=variant_scorer,
            geneburden_scorer=geneburden_scorer,
            lattice_root=lattice_root,
        )
        per_handle[handle] = entry
        if entry["rows_mismatched_kernel_vs_live_score"] > 0:
            any_mismatch = True
        if entry["rows_stale_vs_committed_csv"] > 0:
            any_stale = True

    status = "FAIL" if any_mismatch or any_stale else "PASS"
    check4_stanza: dict[str, Any] = {
        "status": status,
        "method": "live re-score via score_target with exact stored-score provenance",
        "per_handle": per_handle,
    }

    log_path = lattice_root / "validation_log.json"
    log = _load_existing_log(log_path)
    log["check_4_az_overlay_consistency"] = check4_stanza
    _merge_provenance(log, PROVENANCE_NOTE)

    log_path.write_text(json.dumps(log, indent=2, sort_keys=True) + "\n")
    print(f"\n[write] {log_path}")
    print(f"[check_4] status={status}")
    print(
        "[summary] "
        + ", ".join(
            f"{h}: checked={v['rows_checked_in_bounds']} oob={v['rows_out_of_bounds']} "
            f"mismatch={v['rows_mismatched_kernel_vs_live_score']} "
            f"stale={v['rows_stale_vs_committed_csv']}"
            for h, v in sorted(per_handle.items())
        )
    )
    if status != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
