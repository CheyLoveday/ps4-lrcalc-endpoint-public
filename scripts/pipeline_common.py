#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any

import numpy as np
from scipy import stats
import yaml

BLOCK_LABELS = {"problem", "method", "result", "discussion"}
BLOCK_DISPLAY = {
    "problem": ("Problem", "problem-label", ""),
    "method": ("Method", "method-label", "method-block"),
    "result": ("Result", "result-label", "result-block"),
    "discussion": ("Discussion", "discussion-label", "discussion-block"),
}
REQUIRED_MAIN_BLOCKS = ("problem", "method", "result", "discussion")

PLACEHOLDER_RE = re.compile(r"\{([^{}]+)\}")


def ensure_parent(path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def sha256_file(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _json_safe(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str | bool | int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if hasattr(value, "item"):
        try:
            return _json_safe(value.item())
        except Exception:
            return str(value)
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(item) for item in value]
    return str(value)


def write_json(path: str | Path, payload: Any) -> None:
    target = ensure_parent(path)
    target.write_text(
        json.dumps(_json_safe(payload), indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def write_json_strict(path: str | Path, payload: Any) -> None:
    target = ensure_parent(path)
    target.write_text(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def load_yaml(path: str | Path) -> Any:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def write_text(path: str | Path, text: str) -> None:
    target = ensure_parent(path)
    target.write_text(text, encoding="utf-8")


def parse_section_md(text: str) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    current_label: str | None = None
    current_lines: list[str] = []
    awaiting_header_close = False

    for line in text.split("\n"):
        if line.strip() == "---":
            if awaiting_header_close:
                awaiting_header_close = False
                continue
            if current_label is not None:
                blocks.append((current_label, "\n".join(current_lines).strip()))
                current_lines = []
                current_label = None
            continue

        match = re.match(r"^label:\s*(\w+)", line.strip())
        if match:
            current_label = match.group(1)
            awaiting_header_close = True
            continue

        if current_label is not None:
            current_lines.append(line)

    if current_label is not None and current_lines:
        blocks.append((current_label, "\n".join(current_lines).strip()))

    return blocks


def md_to_html(text: str) -> str:  # noqa: C901
    lines = text.split("\n")
    out: list[str] = []
    in_code = False
    in_ul = False
    in_ol = False
    in_table = False
    table_rows: list[list[str]] = []

    def inline(value: str) -> str:
        value = re.sub(r"`([^`]+)`", r"<code>\1</code>", value)
        value = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", value)
        return value

    def close_list() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def close_table() -> None:
        nonlocal in_table, table_rows
        if not in_table:
            return
        in_table = False
        if not table_rows:
            return
        out.append("<table>")
        for idx, row in enumerate(table_rows):
            tag = "th" if idx == 0 else "td"
            out.append("<tr>" + "".join(f"<{tag}>{inline(cell)}</{tag}>" for cell in row) + "</tr>")
        out.append("</table>")
        table_rows = []

    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if stripped.startswith("```"):
            if in_code:
                out.append("</pre>")
                in_code = False
            else:
                close_list()
                close_table()
                out.append("<pre>")
                in_code = True
            index += 1
            continue

        if in_code:
            out.append(line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
            index += 1
            continue

        if not stripped:
            close_list()
            close_table()
            index += 1
            continue

        if "|" in stripped and stripped.startswith("|"):
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            if all(re.match(r"^[-:]+$", cell) for cell in cells):
                index += 1
                continue
            if not in_table:
                close_list()
                in_table = True
                table_rows = []
            table_rows.append(cells)
            index += 1
            continue
        close_table()

        heading = re.match(r"^(#{1,4})\s+(.*)", stripped)
        if heading:
            close_list()
            level = len(heading.group(1))
            out.append(f"<h{level + 2}>{inline(heading.group(2))}</h{level + 2}>")
            index += 1
            continue

        if stripped.startswith("- "):
            if not in_ul:
                close_list()
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{inline(stripped[2:])}</li>")
            index += 1
            continue

        ordered = re.match(r"^(\d+)\.\s+(.*)", stripped)
        if ordered:
            if not in_ol:
                close_list()
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{inline(ordered.group(2))}</li>")
            index += 1
            continue

        close_list()
        paragraph = [inline(stripped)]
        index += 1
        while index < len(lines):
            next_line = lines[index].strip()
            if not next_line or next_line.startswith(("-", "|", "#", "```")):
                break
            paragraph.append(inline(next_line))
            index += 1
        out.append(f"<p>{'<br>'.join(paragraph)}</p>")

    close_list()
    close_table()
    if in_code:
        out.append("</pre>")
    return "\n".join(out)


def deep_get(payload: Any, dotted_path: str) -> Any:
    current = payload
    for part in dotted_path.split("."):
        if isinstance(current, dict):
            if part not in current:
                raise KeyError(dotted_path)
            current = current[part]
            continue
        if isinstance(current, list):
            current = current[int(part)]
            continue
        raise KeyError(dotted_path)
    return current


def resolve_placeholders(template: str, context: dict[str, Any], *, strict: bool = False) -> str:
    missing: list[str] = []

    def replace(match: re.Match[str]) -> str:
        key = match.group(1).strip()
        try:
            value = deep_get(context, key)
        except (KeyError, IndexError, ValueError):
            missing.append(key)
            return match.group(0)
        if isinstance(value, dict | list):
            return json.dumps(value, sort_keys=True)
        return str(value)

    resolved = PLACEHOLDER_RE.sub(replace, template)
    if strict and missing:
        raise KeyError("unresolved placeholders: " + ", ".join(sorted(set(missing))))
    return resolved


def extract_placeholder_paths(template: str) -> list[str]:
    return [match.group(1).strip() for match in PLACEHOLDER_RE.finditer(template or "")]


def placeholder_quantity_roots(template: str, *, excluded: set[str] | None = None) -> list[str]:
    excluded_roots = {"render"}
    if excluded is not None:
        excluded_roots |= excluded
    roots: list[str] = []
    for path in extract_placeholder_paths(template):
        root = path.split(".", 1)[0].strip()
        if root and root not in excluded_roots:
            roots.append(root)
    return sorted(set(roots))


def resolve_structure(payload: Any, context: dict[str, Any]) -> Any:
    if isinstance(payload, str):
        return resolve_placeholders(payload, context)
    if isinstance(payload, list):
        return [resolve_structure(item, context) for item in payload]
    if isinstance(payload, dict):
        return {key: resolve_structure(value, context) for key, value in payload.items()}
    return payload


def quantities_context(quantities: dict[str, Any]) -> dict[str, Any]:
    return quantities


def markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    parts = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        parts.append("| " + " | ".join(row) + " |")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Stage 8 amendment 2026-04-29: binomial interval helpers.
#
# Used by the Stage 8 clinical-empirical scorer to gate row inclusion via
# `mask_meaningful_lr` and to compute the upper-bound stress-test target
# for `P_MLE_CI_upper`. Implementation follows the standard exact binomial
# inversion via incomplete-beta quantiles for the two marginal proportions.
# The derived OR bounds combine those marginal endpoints conservatively; they
# are not conditional/profile exact OR confidence intervals.
# ---------------------------------------------------------------------------

LN10 = math.log(10.0)
OR_INTERVAL_METHOD = "conservative_cp_endpoint_combination"
OR_INTERVAL_LABEL = (
    "conservative CP_endpoint_lower/CP_endpoint_upper OR bounds; not a 95% OR confidence interval"
)
OR_INTERVAL_WIDTH_LABEL = (
    "width of conservative CP_endpoint_lower/CP_endpoint_upper OR bounds on log10(OR) scale"
)


def clopper_pearson_proportion_ci(
    successes: np.ndarray | int,
    trials: np.ndarray | int,
    alpha: float = 0.05,
) -> tuple[np.ndarray, np.ndarray]:
    """Clopper-Pearson exact (lower, upper) CI for a binomial proportion.

    Vectorised. NaN-safe at trials==0 and successes==trials boundaries.

    Parameters
    ----------
    successes
        Observed successes (integer).
    trials
        Number of trials (integer, >= successes).
    alpha
        Two-sided significance level. Default 0.05 = 95% CI.

    Returns
    -------
    lower, upper : np.ndarray
        Same broadcast shape as inputs. NaN where trials == 0.
    """
    s = np.asarray(successes, dtype=np.float64)
    n = np.asarray(trials, dtype=np.float64)
    if np.any(n < s):
        raise ValueError("trials must be >= successes")
    half = alpha / 2.0
    # Lower bound: Beta(s, n-s+1) quantile at half. Zero when s == 0.
    lower = np.where(
        s > 0,
        stats.beta.ppf(half, s, n - s + 1.0),
        np.zeros_like(s),
    )
    # Upper bound: Beta(s+1, n-s) quantile at 1-half. One when s == n.
    upper = np.where(
        s < n,
        stats.beta.ppf(1.0 - half, s + 1.0, n - s),
        np.ones_like(s),
    )
    # NaN where trials == 0
    nan_mask = n == 0
    if np.any(nan_mask):
        lower = np.where(nan_mask, np.nan, lower)
        upper = np.where(nan_mask, np.nan, upper)
    return lower, upper


def conservative_cp_or_bounds(
    a: np.ndarray | int,
    b: np.ndarray | int,
    c: np.ndarray | int,
    d: np.ndarray | int,
    alpha: float = 0.05,
) -> dict[str, np.ndarray | str | bool | float]:
    """Conservative CP-endpoint-combined 2x2 OR / log10-LR bounds.

    Conservative independent-CI construction: build CP CIs separately on the
    case-carrier rate (p_case = a / (a+c) = a / N1) and the control-carrier
    rate (p_control = b / (b+d) = b / N2), then bound the OR via worst-case
    combinations of the endpoints. This is not a conditional exact or profile
    likelihood OR interval, and in particular does not produce a 95% OR
    confidence interval. It is a conservative endpoint-combined bound built
    from exact marginal binomial intervals.

    OR_lower = (p_case_lower / (1 - p_case_lower)) /
               (p_control_upper / (1 - p_control_upper))
    OR_upper = (p_case_upper / (1 - p_case_upper)) /
               (p_control_lower / (1 - p_control_lower))

    Returns dict with keys:
        or_hat, or_lower, or_upper,
        log10_lr_hat, log10_lr_lower, log10_lr_upper, log10_lr_ci_width,
        p_case_hat, p_case_lower, p_case_upper,
        p_control_hat, p_control_lower, p_control_upper,
        or_interval_method, or_interval_label, or_interval_is_conditional_exact,
        or_interval_alpha.

    "log10_lr" here is the asymmetric log10(OR) - used as a dimensional
    proxy for "magnitude of association" in the meaningful-LR gate
    (`gate_stable`). It is *not* the kernel's evidential log-LR; the
    evidential LR is computed inside `delta_EP_kernel.py` by Beta-integral
    integration.
    """
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    c = np.asarray(c, dtype=np.float64)
    d = np.asarray(d, dtype=np.float64)

    n1 = a + c
    n2 = b + d

    # Suppress division-by-zero warnings; output is NaN-aware below.
    with np.errstate(divide="ignore", invalid="ignore"):
        p_case_hat = np.where(n1 > 0, a / n1, np.nan)
        p_control_hat = np.where(n2 > 0, b / n2, np.nan)

    p_case_lo, p_case_up = clopper_pearson_proportion_ci(a, n1, alpha=alpha)
    p_ctl_lo, p_ctl_up = clopper_pearson_proportion_ci(b, n2, alpha=alpha)

    def _odds(p: np.ndarray) -> np.ndarray:
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where((p > 0) & (p < 1), p / (1.0 - p), np.where(p == 0, 0.0, np.inf))

    odds_case_hat = _odds(p_case_hat)
    odds_ctl_hat = _odds(p_control_hat)
    with np.errstate(divide="ignore", invalid="ignore"):
        or_hat = np.where(odds_ctl_hat > 0, odds_case_hat / odds_ctl_hat, np.nan)
        or_lower = np.where(
            (p_ctl_up < 1) & (p_ctl_up > 0),
            _odds(p_case_lo) / _odds(p_ctl_up),
            np.nan,
        )
        or_upper = np.where(
            (p_ctl_lo > 0) & (p_ctl_lo < 1),
            _odds(p_case_up) / _odds(p_ctl_lo),
            np.where(p_ctl_lo == 0, np.inf, np.nan),
        )

    with np.errstate(divide="ignore", invalid="ignore"):
        log10_lr_hat = np.where(or_hat > 0, np.log10(or_hat), np.nan)
        log10_lr_lo = np.where(or_lower > 0, np.log10(or_lower), np.nan)
        log10_lr_up = np.where(np.isfinite(or_upper) & (or_upper > 0), np.log10(or_upper), np.nan)
    log10_lr_ci_width = log10_lr_up - log10_lr_lo

    return {
        "or_hat": or_hat,
        "or_lower": or_lower,
        "or_upper": or_upper,
        "log10_lr_hat": log10_lr_hat,
        "log10_lr_lower": log10_lr_lo,
        "log10_lr_upper": log10_lr_up,
        "log10_lr_ci_width": log10_lr_ci_width,
        "p_case_hat": p_case_hat,
        "p_case_lower": p_case_lo,
        "p_case_upper": p_case_up,
        "p_control_hat": p_control_hat,
        "p_control_lower": p_ctl_lo,
        "p_control_upper": p_ctl_up,
        "or_interval_method": OR_INTERVAL_METHOD,
        "or_interval_label": OR_INTERVAL_LABEL,
        "or_interval_is_conditional_exact": False,
        "or_interval_alpha": float(alpha),
    }


def clopper_pearson_or_ci(
    a: np.ndarray | int,
    b: np.ndarray | int,
    c: np.ndarray | int,
    d: np.ndarray | int,
    alpha: float = 0.05,
) -> dict[str, np.ndarray | str | bool | float]:
    """Compatibility wrapper for conservative CP-derived OR bounds.

    Prefer `conservative_cp_or_bounds` in new code. This legacy name is kept so
    older Stage 8 scripts and tests do not silently lose import compatibility.
    """
    return conservative_cp_or_bounds(a, b, c, d, alpha=alpha)


def clip_ep(ep: np.ndarray, cap: float = 8.0) -> np.ndarray:
    """Clip EP to [-cap, cap]. NaN-preserving."""
    arr = np.asarray(ep, dtype=np.float64)
    return np.where(np.isnan(arr), arr, np.clip(arr, -cap, cap))


def disagreement_masks(
    ep_p: np.ndarray,
    ep_f: np.ndarray,
    tier_p: np.ndarray,
    tier_f: np.ndarray,
    a_plus_b: np.ndarray | None = None,
    cap: float = 8.0,
    threshold: float = 1.0,
) -> dict[str, np.ndarray]:
    """Compute the three Stage 8 disagreement masks.

    `mask_raw_disagree`     = |EP_p - EP_f| >= threshold AND scoreable
    `mask_clipped_disagree` = |clip(EP_p, +/-cap) - clip(EP_f, +/-cap)| >= threshold AND scoreable
    `mask_tier_flip`        = tier(EP_p) != tier(EP_f) AND scoreable

    `scoreable` = both EPs finite AND (if a_plus_b given) a_plus_b >= 1.

    Returns dict with 5 keys: ep_p_clipped, ep_f_clipped,
    delta_ep_clipped, delta_tier (= tier_p - tier_f), and the three masks.
    """
    ep_p = np.asarray(ep_p, dtype=np.float64)
    ep_f = np.asarray(ep_f, dtype=np.float64)
    tier_p_a = np.asarray(tier_p, dtype=np.int16)
    tier_f_a = np.asarray(tier_f, dtype=np.int16)

    finite = np.isfinite(ep_p) & np.isfinite(ep_f)
    if a_plus_b is not None:
        observed = np.asarray(a_plus_b) >= 1
        scoreable = finite & observed
    else:
        scoreable = finite

    delta_ep_raw = ep_p - ep_f
    ep_p_c = clip_ep(ep_p, cap)
    ep_f_c = clip_ep(ep_f, cap)
    delta_ep_c = ep_p_c - ep_f_c
    delta_tier = (tier_p_a - tier_f_a).astype(np.int8)

    mask_raw = scoreable & (np.abs(delta_ep_raw) >= threshold)
    mask_clipped = scoreable & (np.abs(delta_ep_c) >= threshold)
    mask_tier = scoreable & (delta_tier != 0)

    return {
        "ep_p_clipped": ep_p_c,
        "ep_f_clipped": ep_f_c,
        "delta_ep_clipped": delta_ep_c,
        "delta_tier": delta_tier,
        "mask_raw_disagree": mask_raw,
        "mask_clipped_disagree": mask_clipped,
        "mask_tier_flip": mask_tier,
    }
