from __future__ import annotations

import json
import re
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote

try:
    from scripts.pipeline_common import load_json
except ModuleNotFoundError:
    from scripts.pipeline_common import load_json

from ._constants import LITERAL_ALLOWLIST, STRAY_DIGIT_ALLOWLIST
from ._run_context import resolve_run_root


REPO_ROOT = Path(__file__).resolve().parents[1]
SCAN_PAT = re.compile(
    r"""(?<![A-Za-z0-9])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?(?:[eE][+-]?\d+)?(?![A-Za-z0-9])"""
)
SCINOTATION_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)$")
MARKDOWN_SCAN_RE = re.compile(
    r"(?P<code>(?P<ticks>`+)(?!`)(?:(?!(?P=ticks)(?!`)).)*(?P=ticks)(?!`))"
    r"|!?\[(?:\\.|[^\]\\\n])*\]\([ \t]*"
    r"(?P<destination><[^<>\n]*>|(?:\\.|[^\s()\\]|\([^()\s]*\))+)"
    r"(?:[ \t]+(?:\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|\([^()\n]*\)))?"
    r"[ \t]*\)",
    re.DOTALL,
)


def _portable_run_root(run_root: Path) -> str:
    try:
        return run_root.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return run_root.as_posix()


class TrackedQuantities:
    """Proxy for quantities.json payload with access tracking."""

    __slots__ = ("_payload", "_prefix", "_access_log")

    _PUBLIC_ATTRS = {
        "__getitem__",
        "__contains__",
        "__iter__",
        "keys",
        "items",
        "values",
        "get",
        "access_log",
    }

    def __init__(self, payload: dict[str, Any], *, prefix: str = "", log: set[str] | None = None):
        if not isinstance(payload, dict):
            raise TypeError("TrackedQuantities payload must be a dict")
        object.__setattr__(self, "_payload", payload)
        object.__setattr__(self, "_prefix", prefix)
        object.__setattr__(self, "_access_log", log or set())

    def __getattribute__(self, name: str) -> Any:
        if name == "__dict__":
            raise TypeError("TrackedQuantities exposes only dictionary access helpers; use __getitem__ or get")
        if name in {"__slots__", "__class__", "__getattribute__", "__repr__", "__str__"}:
            return object.__getattribute__(self, name)
        if name in {"_payload", "_prefix", "_access_log", "_PUBLIC_ATTRS"}:
            raise TypeError("TrackedQuantities exposes only dictionary access helpers; use __getitem__ or get")
        if name.startswith("__"):
            return object.__getattribute__(self, name)
        if name.startswith("_"):
            raise TypeError("TrackedQuantities exposes only dictionary access helpers; use __getitem__ or get")
        if name in type(self)._PUBLIC_ATTRS:
            return object.__getattribute__(self, name)
        raise TypeError("TrackedQuantities exposes only dictionary access helpers; use __getitem__ or get")

    def __repr__(self) -> str:
        return "<TrackedQuantities redacted>"

    def __str__(self) -> str:
        return repr(self)

    def __reduce_ex__(self, protocol: int) -> Any:
        raise TypeError("TrackedQuantities cannot be copied, pickled, or introspected")

    def __reduce__(self) -> Any:
        raise TypeError("TrackedQuantities cannot be copied, pickled, or introspected")

    def __copy__(self) -> Any:
        raise TypeError("TrackedQuantities cannot be copied, pickled, or introspected")

    def __deepcopy__(self, memo: dict[int, Any]) -> Any:
        raise TypeError("TrackedQuantities cannot be copied, pickled, or introspected")

    def __getstate__(self) -> Any:
        raise TypeError("TrackedQuantities cannot be copied, pickled, or introspected")

    def __getitem__(self, key: str | int) -> Any:
        payload = object.__getattribute__(self, "_payload")
        prefix = object.__getattribute__(self, "_prefix")
        access_log = object.__getattribute__(self, "_access_log")

        child_key = str(key)
        if isinstance(payload, dict):
            if child_key not in payload:
                raise KeyError(child_key)
            value = payload[child_key]
        elif isinstance(payload, list):
            idx = int(child_key) if child_key.isdigit() else None
            if idx is None or idx >= len(payload):
                raise KeyError(child_key)
            value = payload[idx]
        else:
            raise TypeError("TrackedQuantities leaf node is not indexable")

        if prefix:
            path = f"{prefix}.{child_key}"
        else:
            path = child_key
        access_log.add(path)

        if isinstance(value, dict):
            return TrackedQuantities(value, prefix=path, log=access_log)
        if isinstance(value, list):
            return [
                TrackedQuantities(item, prefix=f"{path}[{idx}]", log=access_log)
                if isinstance(item, dict)
                else item
                for idx, item in enumerate(value)
            ]
        return value

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self[key]
        except KeyError:
            return default

    def __contains__(self, key: str) -> bool:
        payload = object.__getattribute__(self, "_payload")
        if not isinstance(payload, dict):
            raise TypeError("TrackedQuantities leaf node is not a mapping")
        return key in payload

    def __iter__(self) -> Iterator[str]:
        payload = object.__getattribute__(self, "_payload")
        if not isinstance(payload, dict):
            raise TypeError("TrackedQuantities leaf node is not a mapping")
        return iter(payload)

    def keys(self):
        payload = object.__getattribute__(self, "_payload")
        if not isinstance(payload, dict):
            raise TypeError("TrackedQuantities leaf node is not a mapping")
        return payload.keys()  # type: ignore[union-attr]

    def items(self):
        payload = object.__getattribute__(self, "_payload")
        if not isinstance(payload, dict):
            raise TypeError("TrackedQuantities leaf node is not a mapping")
        return ((key, self[key]) for key in payload)

    def values(self):
        payload = object.__getattribute__(self, "_payload")
        if not isinstance(payload, dict):
            raise TypeError("TrackedQuantities leaf node is not a mapping")
        return (self[key] for key in payload)

    @property
    def access_log(self) -> list[str]:
        prefix = object.__getattribute__(self, "_prefix")
        log = object.__getattribute__(self, "_access_log")
        if not prefix:
            return sorted(log)
        return sorted(path for path in log if path == prefix or path.startswith(f"{prefix}."))


def load_tracked_quantities(*, run_root: str | Path | None = None) -> TrackedQuantities:
    run_root_path = Path(run_root) if run_root else resolve_run_root()
    payload = load_json(run_root_path / "quantities" / "quantities.json")
    return TrackedQuantities(payload)


def _normalise_scan_token(token: str) -> str:
    return token.replace(",", "").rstrip("%").strip()


def collect_scalar_quantity_tokens(value: object, output: set[str]) -> None:
    if isinstance(value, TrackedQuantities):
        value = object.__getattribute__(value, "_payload")

    if isinstance(value, bool):
        return
    if isinstance(value, dict):
        for child in value.values():
            collect_scalar_quantity_tokens(child, output)
        return
    if isinstance(value, list):
        for child in value:
            collect_scalar_quantity_tokens(child, output)
        return
    if isinstance(value, (int, float)):
        normalized = _normalise_scan_token(repr(value))
        output.add(normalized)
        if float(value).is_integer():
            output.add(str(int(value)))
            output.add(f"{int(value):,}")
    elif isinstance(value, str):
        output.add(_normalise_scan_token(value))
        if "," in value:
            output.add(_normalise_scan_token(value.replace(",", "")))

        for match in SCAN_PAT.finditer(value):
            token = match.group(0)
            normalized = _normalise_scan_token(token)
            output.add(normalized)
            if "," in token:
                output.add(_normalise_scan_token(token.replace(",", "")))

            if normalized.startswith(".") or normalized.endswith("."):
                continue
            try:
                as_float = float(normalized)
            except ValueError:
                continue
            if as_float.is_integer():
                output.add(str(int(as_float)))
                output.add(f"{int(as_float):,}")


def collect_quantity_tokens(value: object, output: set[str] | None = None) -> set[str]:
    tokens: set[str] = set() if output is None else output
    collect_scalar_quantity_tokens(value, tokens)
    return tokens


def _is_legacy_context_match(text: str, start: int) -> bool:
    """Return True for benign numeric tokens in known historical/tech contexts."""
    before = text[max(0, start - 8) : start]
    return bool(re.search(r"\blean\s*$", before, flags=re.IGNORECASE))


def _is_identifier_subscript_match(text: str, start: int) -> bool:
    if start < 2 or text[start - 1] != "_":
        return False
    return bool(re.match(r"[A-Za-z)\]}]", text[start - 2]))


def _is_order_dependent_label_match(text: str, start: int) -> bool:
    prefix = text[max(start - 30, 0) : start]
    return bool(
        re.search(
            r"\b(?:Fig\.|Figures?|Tables?|Sections?)\s+(?:S?\d+\s*(?:,|and)\s*)*$",
            prefix,
            flags=re.IGNORECASE,
        )
    )


def _should_skip_numeric_token(token: str, text: str, start: int) -> bool:
    if SCINOTATION_RE.match(token):
        return True
    if token in {"5", "6", "7", "8"}:
        prefix = text[max(start - 8, 0) : start]
        if re.search(r"\bStage\s+$", prefix):
            return True
    if _is_legacy_context_match(text, start):
        return True
    if _is_identifier_subscript_match(text, start):
        return True
    return False


def scan_stray_digits(
    text: str,
    *,
    allowlist: set[str] | list[str] | tuple[str, ...] = (),
    tracked: set[str] | list[str] | tuple[str, ...] | None = None,
    markdown: bool = False,
) -> dict[str, Any]:
    # Link destinations are metadata, whereas labels, image alt text and titles
    # can contain scientific claims. Mask only the destination, retaining source
    # offsets and line numbers. Code spans remain literal, fully scanned text.
    scan_text = list(text)
    for link in MARKDOWN_SCAN_RE.finditer(text) if markdown else ():
        if link.group("destination") is not None:
            start, end = link.span("destination")
            scan_text[start:end] = " " * (end - start)
    numeric_text = "".join(scan_text)

    allow_set = set(STRAY_DIGIT_ALLOWLIST) | set(allowlist)
    tracked_set = set(tracked or ())

    tracked_hits: list[str] = []
    allowlist_hits: list[str] = []
    stray_hits: list[dict[str, Any]] = []

    for match in SCAN_PAT.finditer(numeric_text):
        token = match.group(0)
        normalized = _normalise_scan_token(token)
        context = text[max(match.start() - 35, 0) : match.end() + 35]
        item = {
            "value": token,
            "line": text[: match.start()].count("\n") + 1,
            "context": context.strip(),
        }
        if _is_order_dependent_label_match(text, match.start()):
            item["value"] = normalized
            stray_hits.append(item)
            continue
        if token in LITERAL_ALLOWLIST or normalized in LITERAL_ALLOWLIST:
            allowlist_hits.append(token if token in LITERAL_ALLOWLIST else normalized)
            continue
        if token in allow_set:
            allowlist_hits.append(token)
        elif normalized in allow_set:
            allowlist_hits.append(normalized)
        elif normalized.replace("0", "") in allow_set:
            allowlist_hits.append(normalized)
        elif token in tracked_set:
            tracked_hits.append(token)
        elif normalized in tracked_set:
            tracked_hits.append(normalized)
        elif _should_skip_numeric_token(token, text=text, start=match.start()):
            allowlist_hits.append(normalized)
        else:
            item["value"] = normalized
            stray_hits.append(item)

    return {
        "scan_time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tokens": {
            "all": [match.group(0) for match in SCAN_PAT.finditer(numeric_text)],
            "tracked": sorted(set(tracked_hits)),
            "allowlisted": sorted(set(allowlist_hits)),
            "stray": sorted(set(item["value"] for item in stray_hits)),
        },
        "findings": stray_hits,
        "counts": {
            "tracked": len(set(tracked_hits)),
            "allowlisted": len(set(allowlist_hits)),
            "stray": len(set(item["value"] for item in stray_hits)),
        },
        "passed": len(stray_hits) == 0,
    }


def load_section_json(run_root: Path, section_id: str) -> dict[str, Any]:
    path = run_root / "reporter" / "sections" / f"{section_id}.json"
    if not path.exists():
        raise SystemExit(f"missing section JSON: {path}")
    return load_json(path)


def load_section_manifest(run_root: Path, section_id: str) -> dict[str, Any]:
    path = run_root / "reporter" / "section_manifests" / f"{section_id}.json"
    if not path.exists():
        raise SystemExit(f"missing section manifest: {path}")
    return load_json(path)


def render_section(*, run_root: Path, section_id: str) -> dict[str, Any]:
    section = load_section_json(run_root, section_id)
    if "blocks" not in section or not isinstance(section["blocks"], list):
        raise SystemExit(f"invalid section payload in {section_id}: missing block list")
    return section


def inline_figure(*, run_root: Path, stem: str, alt: str | None = None) -> str:
    """Reference a figure relative to the persisted reporter/notebook_outputs notebook."""
    path = run_root / "figures" / f"{stem}.png"
    if not path.exists():
        raise SystemExit(f"figure image missing: {path}")
    destination = quote((Path("../..") / "figures" / f"{stem}.png").as_posix(), safe="/")
    label = (alt or stem).replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
    return f"![{label}]({destination})"


def emit_refs(
    *,
    run_root: Path,
    notebook_name: str,
    section_id: str,
    tracked_quantities: TrackedQuantities,
    stray_report: dict[str, Any],
    result_ids: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> Path:
    target = (
        run_root / "reporter" / "notebook_refs" / f"{Path(notebook_name).with_suffix('').name}.json"
    )
    target.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "notebook_name": Path(notebook_name).with_suffix("").name,
        "section_id": section_id,
        "result_ids": result_ids or [],
        "run_root": _portable_run_root(run_root),
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "quantities": sorted(tracked_quantities.access_log),
        "stray_digits": stray_report,
        "metadata": metadata or {},
    }
    target.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return target
