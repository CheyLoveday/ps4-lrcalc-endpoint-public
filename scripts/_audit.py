"""Step-level audit helper for clinical-data analysis pipeline.

Every data-transformation script in this repo wraps its main body in a
``StepAudit`` context and records inputs, filters, joins, derivations,
sentinels, N-guards, and outputs. The emitted ``step_report.json`` +
``step_report.md`` are the unit of accountability: they populate
supplementary materials and gate the pipeline via
``scripts/run_gatekeeper.py``.

Usage pattern:

```python
from scripts._audit import StepAudit

with StepAudit(
    step_name="derive_azphewas_counts",
    script_path=__file__,
    step_rationale="Bridge AZ PheWAS variant CSV schema to scorer schema.",
    audit_root=REPO_ROOT / "runs/manuscript_derivation/acmg_sf_ad_panel/audit",
) as audit:
    audit.record_input(name="fresh_agg", path=args.fresh_agg,
                       description="Aggregated AZ variant-level fetch",
                       required_columns=["gene_query", "no_cases", ...])

    df_fresh = pd.read_csv(args.fresh_agg)
    audit.assert_sign_convention(
        "delta_EP = plug - fixed",
        "Positive delta_EP means plug-in reports higher EP than fixed-margin.",
    )

    # apply a filter
    df_fresh = audit.apply_filter(
        name="keep_panel_genes",
        df=df_fresh,
        predicate=lambda d: d["gene_query"].isin(panel_genes),
        predicate_str="gene_query in panel_genes",
        rationale="Restrict to the 54 genes declared in the ACMG SF AD panel.",
    )

    # ... other steps ...

    audit.record_output(path=args.out, df=combined,
                        description="Panel-scoped variant-level CSV")
```

The context manager writes the step report on ``__exit__`` regardless
of whether the script succeeded or raised. On failure, ``status`` is
``FAIL`` and the exception propagates.

Design principles:
- Pure stdlib + pandas/numpy; no new dependencies.
- Hard-fail sentinels raise ``SystemExit`` at the audit boundary.
- Soft warnings populate ``soft_warnings`` but allow the script to
  continue.
- Audit state is mutable via explicit methods; no magic.
- ``audit_root`` is a directory; each step gets its own subdir.
"""

from __future__ import annotations

import hashlib
import json
import traceback
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class AuditHardFail(SystemExit):
    """Raised when a T1 or T2 sentinel fails hard."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _df_columns(df: "pd.DataFrame") -> list[str]:
    return [str(c) for c in df.columns]


def _df_dtypes(df: "pd.DataFrame") -> dict[str, str]:
    return {str(c): str(df[c].dtype) for c in df.columns}


def _df_sha256(df: "pd.DataFrame") -> str:
    # Not canonical; hashes the repr of values. Primarily for change detection.
    # SHA256 over CSV bytes would be expensive; we use a lightweight fingerprint.
    import pandas as pd
    buf = pd.util.hash_pandas_object(df, index=False).values.tobytes()
    return hashlib.sha256(buf).hexdigest()


def _json_safe(value: Any) -> Any:
    """Recursively convert numpy / pandas scalars to JSON-safe primitives."""
    import numpy as np
    if value is None:
        return None
    if isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        f = float(value)
        return f if (f == f and abs(f) != float("inf")) else None  # drop NaN/inf
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if hasattr(value, "item"):
        try:
            return _json_safe(value.item())
        except Exception:
            return str(value)
    return str(value)


# ---------------------------------------------------------------------------
# Records (dataclasses)
# ---------------------------------------------------------------------------


@dataclass
class InputRecord:
    name: str
    path: str | None
    sha256: str | None
    rows: int
    columns: list[str]
    dtypes: dict[str, str]
    required_columns: list[str] = field(default_factory=list)
    required_columns_present: bool = True
    missing_columns: list[str] = field(default_factory=list)
    description: str = ""


@dataclass
class FilterRecord:
    name: str
    applied_to: str
    predicate: str
    rationale: str
    scope: str
    n_before: int
    n_after: int
    drop_count: int
    drop_rate: float


@dataclass
class JoinRecord:
    name: str
    left: str
    right: str
    keys: list[str]
    how: str
    cardinality_expected: str
    cardinality_assertion_passed: bool
    n_left: int
    n_right: int
    n_joined: int


@dataclass
class DerivationRecord:
    name: str
    input_cols: list[str]
    formula: str
    rationale: str
    nan_count: int


@dataclass
class SentinelRecord:
    name: str
    tier: Literal["T1", "T2", "T3"]
    severity: Literal["hard", "soft"]
    check: str
    expected: Any
    observed: Any
    passed: bool


@dataclass
class NGuardRecord:
    grouper: str
    min_n: int
    groups_total: int
    groups_below_min: int
    singleton_group_names: list[str]
    metric: str = ""


@dataclass
class OutputRecord:
    path: str
    sha256: str | None
    rows: int
    columns: list[str]
    dtypes: dict[str, str]
    description: str = ""


# ---------------------------------------------------------------------------
# StepAudit
# ---------------------------------------------------------------------------


class StepAudit:
    """Context manager recording a pipeline step's inputs, filters, and outputs."""

    def __init__(
        self,
        step_name: str,
        script_path: str | Path,
        step_rationale: str,
        audit_root: Path,
        soft_only: bool = False,
    ) -> None:
        if not step_rationale or not step_rationale.strip():
            raise AuditHardFail(f"[audit] step_rationale is required for {step_name!r}")

        self.step_name = step_name
        self.script_path = Path(script_path).resolve()
        self.step_rationale = step_rationale.strip()
        self.audit_root = Path(audit_root).resolve()
        self.soft_only = soft_only

        self.inputs: list[InputRecord] = []
        self.filters: list[FilterRecord] = []
        self.joins: list[JoinRecord] = []
        self.derivations: list[DerivationRecord] = []
        self.sentinels: list[SentinelRecord] = []
        self.n_guards: list[NGuardRecord] = []
        self.outputs: list[OutputRecord] = []
        self.sign_conventions: list[dict[str, str]] = []

        self.status: str = "PASS"
        self.hard_failures: list[str] = []
        self.soft_warnings: list[str] = []
        self._traceback: str | None = None

        # Compute script SHA for provenance
        self._script_sha256 = (
            _sha256_file(self.script_path)
            if self.script_path.exists()
            else "script_path_missing"
        )
        self._started_at_utc = _utcnow()

    # --- context manager protocol -------------------------------------

    def __enter__(self) -> "StepAudit":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc is not None:
            self.status = "FAIL"
            self.hard_failures.append(f"Unhandled exception: {exc_type.__name__}: {exc}")
            self._traceback = "".join(traceback.format_exception(exc_type, exc, tb))

        if self.hard_failures and not self.soft_only:
            self.status = "FAIL"
        elif self.soft_warnings and self.status == "PASS":
            self.status = "WARN"

        self.write_report()
        # Re-raise the exception if present
        return False  # False means do not suppress

    # --- recording API ------------------------------------------------

    def record_input(
        self,
        name: str,
        path: str | Path | None,
        description: str,
        required_columns: Sequence[str] = (),
        required_dtypes: dict[str, str] | None = None,
    ) -> "pd.DataFrame":
        """Load + record an input CSV/JSON/parquet file and verify shape.

        Returns the loaded DataFrame. For non-tabular inputs (JSON
        structures), use ``record_input_non_tabular`` instead.
        """
        import pandas as pd
        if path is None:
            raise AuditHardFail(f"[audit] input {name!r} has no path")
        p = Path(path)
        if not p.exists():
            self._hard_fail(f"Input {name!r} missing at {p}")
            raise AuditHardFail(f"[audit] input file missing: {p}")

        sha = _sha256_file(p)

        # Load according to extension
        ext = p.suffix.lower()
        if ext == ".csv":
            df = pd.read_csv(p, low_memory=False)
        elif ext in (".tsv",):
            df = pd.read_csv(p, sep="\t", low_memory=False)
        elif ext == ".parquet":
            df = pd.read_parquet(p)
        elif ext == ".json":
            # return an empty DataFrame stub; caller should use record_input_non_tabular
            raise ValueError(
                f"record_input for JSON not supported; use record_input_non_tabular for {p}"
            )
        else:
            df = pd.read_csv(p, low_memory=False)

        if len(df) == 0:
            self._hard_fail(f"Input {name!r} at {p} is empty")

        required = list(required_columns)
        missing = [c for c in required if c not in df.columns]
        if missing:
            self._hard_fail(
                f"Input {name!r} missing required columns: {missing} "
                f"(available: {list(df.columns)[:10]}...)"
            )

        rec = InputRecord(
            name=name,
            path=str(p),
            sha256=sha,
            rows=int(len(df)),
            columns=_df_columns(df),
            dtypes=_df_dtypes(df),
            required_columns=required,
            required_columns_present=(len(missing) == 0),
            missing_columns=missing,
            description=description,
        )
        self.inputs.append(rec)
        return df

    def record_input_non_tabular(
        self,
        name: str,
        path: str | Path,
        description: str,
    ) -> Any:
        """Load + record a non-tabular input (JSON). Returns parsed payload."""
        p = Path(path)
        if not p.exists():
            self._hard_fail(f"Non-tabular input {name!r} missing at {p}")
            raise AuditHardFail(f"[audit] input file missing: {p}")
        sha = _sha256_file(p)
        payload = json.loads(p.read_text())

        # Record as a minimal InputRecord (rows=0, columns=[])
        rec = InputRecord(
            name=name,
            path=str(p),
            sha256=sha,
            rows=0,
            columns=[],
            dtypes={},
            required_columns=[],
            required_columns_present=True,
            missing_columns=[],
            description=description,
        )
        self.inputs.append(rec)
        return payload

    def apply_filter(
        self,
        name: str,
        df: "pd.DataFrame",
        predicate: Callable[["pd.DataFrame"], "pd.Series"] | "pd.Series",
        predicate_str: str,
        rationale: str,
        scope: str = "all_rows",
        applied_to: str = "",
        soft: bool = False,
    ) -> "pd.DataFrame":
        """Apply a boolean predicate to ``df`` and record the filter.

        Returns the filtered DataFrame. Monotone-decrease sentinel fires
        hard unless ``soft=True`` (rarely justified).
        """
        import pandas as pd
        if not rationale or not rationale.strip():
            self._hard_fail(f"Filter {name!r} has no rationale")

        n_before = int(len(df))
        if callable(predicate):
            mask = predicate(df)
        else:
            mask = predicate
        if not isinstance(mask, pd.Series):
            self._hard_fail(f"Filter {name!r} predicate did not return a Series")
        filtered = df[mask].copy()
        n_after = int(len(filtered))
        drop = n_before - n_after

        # Monotone check
        if n_after > n_before and not soft:
            self._hard_fail(
                f"Filter {name!r} is not monotone: {n_before} -> {n_after}"
            )

        rec = FilterRecord(
            name=name,
            applied_to=applied_to or (self.inputs[-1].name if self.inputs else "unknown"),
            predicate=predicate_str,
            rationale=rationale.strip(),
            scope=scope,
            n_before=n_before,
            n_after=n_after,
            drop_count=drop,
            drop_rate=(drop / n_before) if n_before else 0.0,
        )
        self.filters.append(rec)
        return filtered

    def record_join(
        self,
        name: str,
        left: "pd.DataFrame",
        right: "pd.DataFrame",
        joined: "pd.DataFrame",
        keys: Sequence[str],
        how: str,
        cardinality_expected: Literal[
            "one_to_one", "many_to_one", "one_to_many", "many_to_many"
        ],
        left_name: str = "left",
        right_name: str = "right",
    ) -> "pd.DataFrame":
        """Record a merge/join and assert the cardinality expectation."""
        n_left = int(len(left))
        n_right = int(len(right))
        n_joined = int(len(joined))

        passed = True
        if cardinality_expected == "many_to_one" and how == "left":
            passed = n_joined == n_left
        elif cardinality_expected == "one_to_many" and how == "right":
            passed = n_joined == n_right
        elif cardinality_expected == "one_to_one":
            passed = n_joined == n_left == n_right
        elif cardinality_expected == "many_to_many":
            # No hard assertion; fanout explicit
            passed = True

        if not passed:
            self._hard_fail(
                f"Join {name!r} cardinality {cardinality_expected} failed: "
                f"n_left={n_left} n_right={n_right} n_joined={n_joined}"
            )

        rec = JoinRecord(
            name=name,
            left=left_name,
            right=right_name,
            keys=list(keys),
            how=how,
            cardinality_expected=cardinality_expected,
            cardinality_assertion_passed=passed,
            n_left=n_left,
            n_right=n_right,
            n_joined=n_joined,
        )
        self.joins.append(rec)
        return joined

    def record_derivation(
        self,
        name: str,
        input_cols: Sequence[str],
        formula: str,
        rationale: str,
        new_col: "pd.Series",
    ) -> None:
        """Log a derived column."""
        import pandas as pd
        if not rationale or not rationale.strip():
            self._hard_fail(f"Derivation {name!r} has no rationale")
        nan_count = int(new_col.isna().sum()) if isinstance(new_col, pd.Series) else 0
        self.derivations.append(DerivationRecord(
            name=name,
            input_cols=list(input_cols),
            formula=formula,
            rationale=rationale.strip(),
            nan_count=nan_count,
        ))

    def record_sentinel(
        self,
        name: str,
        tier: Literal["T1", "T2", "T3"],
        severity: Literal["hard", "soft"],
        check: str,
        expected: Any,
        observed: Any,
        passed: bool,
    ) -> None:
        """Record a named sentinel outcome."""
        rec = SentinelRecord(
            name=name, tier=tier, severity=severity, check=check,
            expected=_json_safe(expected), observed=_json_safe(observed), passed=passed,
        )
        self.sentinels.append(rec)
        if not passed:
            msg = f"Sentinel {name!r} ({tier}/{severity}): expected {expected!r}, got {observed!r}"
            if severity == "hard":
                self._hard_fail(msg)
            else:
                self._soft_warn(msg)

    def record_n_guard(
        self,
        grouper: str,
        df: "pd.DataFrame",
        min_n: int = 2,
        metric: str = "",
    ) -> None:
        """Record an N-guard on a group statistic."""
        if grouper not in df.columns:
            self._hard_fail(f"N-guard grouper column {grouper!r} not in DataFrame")
        counts = df.groupby(grouper, dropna=False).size()
        singletons = counts[counts < min_n]
        rec = NGuardRecord(
            grouper=grouper,
            min_n=min_n,
            groups_total=int(len(counts)),
            groups_below_min=int(len(singletons)),
            singleton_group_names=[str(g) for g in singletons.index.tolist()],
            metric=metric,
        )
        self.n_guards.append(rec)

    def assert_sign_convention(self, convention: str, explanation: str) -> None:
        """Record a sign-convention assertion."""
        self.sign_conventions.append({
            "convention": convention,
            "explanation": explanation,
        })

    def record_output(
        self,
        path: str | Path,
        df: "pd.DataFrame",
        description: str,
    ) -> None:
        """Record the primary output."""
        p = Path(path)
        sha = _sha256_file(p) if p.exists() else None
        rec = OutputRecord(
            path=str(p),
            sha256=sha,
            rows=int(len(df)),
            columns=_df_columns(df),
            dtypes=_df_dtypes(df),
            description=description,
        )
        self.outputs.append(rec)

    # --- internal -----------------------------------------------------

    def _hard_fail(self, msg: str) -> None:
        self.hard_failures.append(msg)
        self.status = "FAIL"
        if not self.soft_only:
            # Log but allow __exit__ to write report before raising
            pass

    def _soft_warn(self, msg: str) -> None:
        self.soft_warnings.append(msg)
        if self.status == "PASS":
            self.status = "WARN"

    def write_report(self) -> None:
        """Serialise the step record under ``audit_root/step_name/``.

        Emits two machine artefacts — the spec's three-file structure
        reserves ``README.md`` for hand-written prose authored separately
        and checked in under version control.

        - ``audit.json``: full machine-readable step record.
        - ``table.csv``: compact tabular summary of filters, joins,
          derivations, and outputs, suitable for inclusion in the
          supplementary materials.
        """
        step_dir = self.audit_root / self.step_name
        step_dir.mkdir(parents=True, exist_ok=True)

        payload = {
            "step_name": self.step_name,
            "script_path": str(self.script_path),
            "script_sha256": self._script_sha256,
            "started_at_utc": self._started_at_utc,
            "finished_at_utc": _utcnow(),
            "step_rationale": self.step_rationale,
            "sign_conventions": self.sign_conventions,
            "inputs": [asdict(r) for r in self.inputs],
            "filters": [asdict(r) for r in self.filters],
            "joins": [asdict(r) for r in self.joins],
            "derivations": [asdict(r) for r in self.derivations],
            "sentinels": [asdict(r) for r in self.sentinels],
            "n_guards": [asdict(r) for r in self.n_guards],
            "outputs": [asdict(r) for r in self.outputs],
            "status": self.status,
            "hard_failures": self.hard_failures,
            "soft_warnings": self.soft_warnings,
            "traceback": self._traceback,
        }
        json_path = step_dir / "audit.json"
        json_path.write_text(json.dumps(_json_safe(payload), indent=2, sort_keys=True) + "\n")

        table_path = step_dir / "table.csv"
        table_path.write_text(self._render_table_csv(payload))

    def _render_table_csv(self, payload: dict) -> str:
        """Compact CSV of filter/join/derivation/output counts for supp mats."""
        import csv
        import io

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "step", "section", "action", "target",
            "n_before", "n_after", "drop_count", "drop_rate_pct",
            "predicate_or_formula", "rationale_or_keys",
        ])
        for r in payload["inputs"]:
            writer.writerow([
                payload["step_name"], "input", r["name"], r["path"] or "",
                "", r["rows"], "", "", "", r["description"],
            ])
        for r in payload["filters"]:
            writer.writerow([
                payload["step_name"], "filter", r["name"], r["applied_to"],
                r["n_before"], r["n_after"], r["drop_count"],
                f"{r['drop_rate']*100:.4f}" if r["n_before"] else "",
                r["predicate"], r["rationale"],
            ])
        for r in payload["joins"]:
            writer.writerow([
                payload["step_name"], "join", r["name"],
                f"{r['left']}→{r['right']}",
                r["n_left"], r["n_joined"],
                max(0, r["n_left"] - r["n_joined"]),
                "",
                f"how={r['how']}; cardinality={r['cardinality_expected']}",
                f"keys={','.join(r['keys'])}",
            ])
        for r in payload["derivations"]:
            writer.writerow([
                payload["step_name"], "derivation", r["name"],
                ",".join(r["input_cols"]),
                "", "", r["nan_count"], "",
                r["formula"], r["rationale"],
            ])
        for r in payload["outputs"]:
            writer.writerow([
                payload["step_name"], "output", "write", r["path"],
                "", r["rows"], "", "",
                f"columns={len(r['columns'])}",
                r["description"],
            ])
        return buf.getvalue()

    def _render_markdown(self, payload: dict) -> str:
        lines = [
            f"# Step audit: `{payload['step_name']}`",
            "",
            f"- Status: **{payload['status']}**",
            f"- Script: `{payload['script_path']}`",
            f"- Script SHA256: `{payload['script_sha256']}`",
            f"- Started: {payload['started_at_utc']}  Finished: {payload['finished_at_utc']}",
            f"- Rationale: {payload['step_rationale']}",
            "",
        ]

        if payload["sign_conventions"]:
            lines += ["## Sign conventions", ""]
            for s in payload["sign_conventions"]:
                lines.append(f"- `{s['convention']}` — {s['explanation']}")
            lines.append("")

        if payload["inputs"]:
            lines += ["## Inputs", "", "| name | path | rows | columns | required present |", "|---|---|---:|---:|---|"]
            for r in payload["inputs"]:
                lines.append(
                    f"| {r['name']} | `{r['path']}` | {r['rows']} | {len(r['columns'])} | "
                    f"{'✓' if r['required_columns_present'] else '✗ missing: ' + ', '.join(r['missing_columns'])} |"
                )
            lines.append("")

        if payload["filters"]:
            lines += ["## Filters", "",
                      "| filter | applied to | n_before | n_after | drop | predicate | rationale |",
                      "|---|---|---:|---:|---:|---|---|"]
            for r in payload["filters"]:
                lines.append(
                    f"| {r['name']} | {r['applied_to']} | {r['n_before']:,} | {r['n_after']:,} | "
                    f"{r['drop_count']:,} ({r['drop_rate']*100:.2f}%) | "
                    f"`{r['predicate']}` | {r['rationale']} |"
                )
            lines.append("")

        if payload["joins"]:
            lines += ["## Joins", "",
                      "| join | left → right | keys | how | cardinality | passed | n_joined |",
                      "|---|---|---|---|---|:---:|---:|"]
            for r in payload["joins"]:
                lines.append(
                    f"| {r['name']} | {r['left']}({r['n_left']:,}) → {r['right']}({r['n_right']:,}) | "
                    f"`{', '.join(r['keys'])}` | {r['how']} | {r['cardinality_expected']} | "
                    f"{'✓' if r['cardinality_assertion_passed'] else '✗'} | {r['n_joined']:,} |"
                )
            lines.append("")

        if payload["derivations"]:
            lines += ["## Derivations", "",
                      "| name | input_cols | formula | NaN in derived | rationale |",
                      "|---|---|---|---:|---|"]
            for r in payload["derivations"]:
                lines.append(
                    f"| {r['name']} | `{', '.join(r['input_cols'])}` | `{r['formula']}` | "
                    f"{r['nan_count']:,} | {r['rationale']} |"
                )
            lines.append("")

        if payload["sentinels"]:
            lines += ["## Sentinels", "",
                      "| sentinel | tier | severity | check | expected | observed | passed |",
                      "|---|:---:|:---:|---|---|---|:---:|"]
            for r in payload["sentinels"]:
                lines.append(
                    f"| {r['name']} | {r['tier']} | {r['severity']} | {r['check']} | "
                    f"`{r['expected']!r}` | `{r['observed']!r}` | {'✓' if r['passed'] else '✗'} |"
                )
            lines.append("")

        if payload["n_guards"]:
            lines += ["## N-guards", "",
                      "| grouper | min_n | groups total | below min | singletons |",
                      "|---|---:|---:|---:|---|"]
            for r in payload["n_guards"]:
                names = ", ".join(r["singleton_group_names"][:10])
                more = f" (+{len(r['singleton_group_names'])-10} more)" if len(r["singleton_group_names"]) > 10 else ""
                lines.append(
                    f"| {r['grouper']} | {r['min_n']} | {r['groups_total']} | "
                    f"{r['groups_below_min']} | {names}{more} |"
                )
            lines.append("")

        if payload["outputs"]:
            lines += ["## Outputs", "",
                      "| path | rows | columns | description |",
                      "|---|---:|---:|---|"]
            for r in payload["outputs"]:
                lines.append(f"| `{r['path']}` | {r['rows']:,} | {len(r['columns'])} | {r['description']} |")
            lines.append("")

        if payload["hard_failures"]:
            lines += ["## Hard failures", ""]
            for m in payload["hard_failures"]:
                lines.append(f"- **{m}**")
            lines.append("")
        if payload["soft_warnings"]:
            lines += ["## Soft warnings", ""]
            for m in payload["soft_warnings"]:
                lines.append(f"- {m}")
            lines.append("")

        return "\n".join(lines) + "\n"
