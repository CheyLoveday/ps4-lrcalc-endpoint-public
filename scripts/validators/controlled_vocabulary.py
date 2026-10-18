"""Lightweight shared vocabulary scanner: no numerical/build dependencies."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
from typing import Any
import yaml
from bisect import bisect_right
DEFAULT_VOCABULARY_POLICY = Path("manuscript/controlled_vocabulary_policy.yaml")
def load_yaml(path):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))

def markdown_visible_text(text: str, *, identifier_patterns: list[str] | None = None) -> str:
    """Inspect inline prose; exempt only whole, explicitly scoped identifiers."""
    visible_lines: list[str] = []
    fence: str | None = None
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        marker = next((item for item in ("```", "~~~") if stripped.startswith(item)), None)
        if marker:
            fence = None if fence == marker else marker
            visible_lines.append("\n" if line.endswith("\n") else "")
            continue
        if fence is not None:
            visible_lines.append("\n" if line.endswith("\n") else "")
            continue
        def inline(match):
            value = match.group(1)
            if any(re.fullmatch(pattern, value) for pattern in identifier_patterns or []):
                return " " * len(match.group(0))
            return match.group(0)  # backticks are not a prose exemption
        line = re.sub(r"`([^`\n]*)`", inline, line)
        line = re.sub(r"(?<!!)\]\([^)\n]+\)", "]", line)
        line = re.sub(r"!\[([^\]]*)\]\([^)\n]+\)", r"\1", line)
        visible_lines.append(line)
    return "".join(visible_lines)


def _visible_metadata_segments(payload: Any, fields: set[str], prefix: str = "") -> list[tuple[str, str]]:
    segments: list[tuple[str, str]] = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            location = f"{prefix}.{key}" if prefix else str(key)
            if key in fields and isinstance(value, str):
                segments.append((location, value))
            else:
                segments.extend(_visible_metadata_segments(value, fields, location))
    elif isinstance(payload, list):
        for index, value in enumerate(payload):
            segments.extend(_visible_metadata_segments(value, fields, f"{prefix}[{index}]"))
    return segments


def _compiled_policy_rules(policy: dict[str, Any], key: str) -> list[tuple[dict[str, Any], re.Pattern[str]]]:
    compiled: list[tuple[dict[str, Any], re.Pattern[str]]] = []
    for rule in policy.get(key, []):
        compiled.append((rule, re.compile(str(rule["pattern"]), re.IGNORECASE | re.MULTILINE)))
    return compiled


def scan_controlled_vocabulary(
    markdown_paths: list[Path],
    *,
    policy_path: Path = DEFAULT_VOCABULARY_POLICY,
    render_metadata_paths: list[Path] | None = None,
) -> dict[str, Any]:
    policy = load_yaml(policy_path)
    hard_rules = _compiled_policy_rules(policy, "hard_fail_rules")
    warning_rules = _compiled_policy_rules(policy, "warning_rules")
    hard_failures: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    exceptions: list[dict[str, Any]] = []

    def scan_segment(
        *,
        path: Path,
        text: str,
        location: str | None = None,
        line_numbers: bool = True,
    ) -> None:
        # PDF line wrapping must not hide a phrase. Preserve character offsets
        # and derive locations from the original extracted text.
        search_text = text
        offsets = [(0, 0)]
        if path.suffix == ".txt":
            chunks, length = [], 0
            for token in re.finditer(r"\S+|\s+", text):
                value = " " if token.group().isspace() else token.group()
                offsets.append((length, token.start() - length))
                chunks.append(value)
                length += len(value)
            search_text = "".join(chunks)

        def line_number(start):
            offset = offsets[bisect_right(offsets, (start, len(text))) - 1][1]
            return text.count("\n", 0, start + offset) + 1

        scoped_spans = []
        for item in policy.get("scoped_text_dispositions", []):
            if item.get("reason") and any(path.as_posix() == p or path.as_posix().endswith("/" + p) for p in item.get("paths", [])):
                for span in re.finditer(re.escape(item["exact_text"]), search_text):
                    scoped_spans.append((item, span.start(), span.end()))
        for severity, rules, sink in (
            ("hard_fail", hard_rules, hard_failures),
            ("warning", warning_rules, warnings),
        ):
            for rule, pattern in rules:
                for match in pattern.finditer(search_text):
                    disposition = next((e for e in policy.get("scoped_exceptions", []) if e.get("rule") == rule["id"] and any(path.as_posix() == p or path.as_posix().endswith("/" + p) for p in e.get("paths", [])) and re.fullmatch(e["pattern"], match.group(), re.I)), None)
                    if disposition is None:
                        disposition = next((item for item, start, end in scoped_spans if rule["id"] in item.get("rules", []) and start <= match.start() and match.end() <= end), None)
                    if disposition:
                        exceptions.append({"path": path.as_posix(), "line": line_number(match.start()), "rule": rule["id"], "value": match.group(), "reason": disposition["reason"]})
                        continue
                    finding = {
                        "check": "controlled_vocabulary",
                        "severity": severity,
                        "rule": str(rule["id"]),
                        "path": path.as_posix(),
                        "value": match.group(0).strip(),
                    }
                    if line_numbers:
                        finding["line"] = line_number(match.start())
                    if location:
                        finding["location"] = location
                    if rule.get("replacement"):
                        finding["replacement"] = str(rule["replacement"])
                    if rule.get("message"):
                        finding["message"] = str(rule["message"])
                    sink.append(finding)

    scanned = []
    for path in markdown_paths:
        raw = path.read_text(encoding="utf-8")
        scanned.append({"path": path.as_posix(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        # Historical examples are exempt only in the named controlling glossary.
        if path.as_posix().endswith(str(policy.get("source_glossary"))):
            for match in re.finditer(r"<!-- terminology:historical:start -->(.*?)<!-- terminology:historical:end -->", raw, re.S):
                exceptions.append({"path": path.as_posix(), "line": raw.count("\n", 0, match.start()) + 1, "reason": "explicitly historical glossary aliases/examples"})
            raw = re.sub(r"<!-- terminology:historical:start -->.*?<!-- terminology:historical:end -->", lambda m: "\n" * m.group().count("\n"), raw, flags=re.S)
        for match in re.finditer(r"`([^`\n]*)`", raw):
            if any(re.fullmatch(pattern, match.group(1)) for pattern in policy.get("identifier_patterns", [])):
                exceptions.append({"path": path.as_posix(), "line": raw.count("\n", 0, match.start())+1, "value": match.group(1), "reason": "exact computational identifier/path"})
        scan_segment(path=path, text=markdown_visible_text(raw, identifier_patterns=policy.get("identifier_patterns", [])))

    visible_fields = set(policy.get("scope", {}).get("visible_render_metadata_fields", []))
    for path in render_metadata_paths or []:
        scanned.append({"path": path.as_posix(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        payload = json.loads(path.read_text(encoding="utf-8"))
        for location, text in _visible_metadata_segments(payload, visible_fields):
            scan_segment(path=path, text=text, location=location, line_numbers=False)

    return {
        "schema_id": str(policy["schema_id"]),
        "policy": policy_path.as_posix(),
        "revision": policy.get("revision"),
        "scanned_files": scanned,
        "exceptions": exceptions,
        "hard_fail_count": len(hard_failures),
        "warning_count": len(warnings),
        "hard_failures": hard_failures,
        "warnings": warnings,
    }
