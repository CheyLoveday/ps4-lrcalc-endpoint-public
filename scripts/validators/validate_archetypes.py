#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

REQUIRED_VARIANTS = (
    "V1_CHEK2_F475I_like",
    "V2_ATM_Y1961C_like",
    "V3_BRCA2_FS_like",
    "V4_CHEK2_R180H_like",
    "V5_BRCA2_L3101R_like",
    "V6_CHEK2_1100delC_like",
    "V7_PTV_S13_like",
)

RAW_COUNT_KEY_RE = re.compile(r"(^|_)(a|b|c|d)_?(ambry|raw|direct|count|counts)($|_)", re.IGNORECASE)
AMBIGUOUS_COUNT_TUPLE_RE = re.compile(r"\b\d+\s*[,/]\s*\d+\s*[,/]\s*\d+\s*[,/]\s*\d+\b")
ALLOWED_AMBRY_FIELD = "ambry_direct_counts"


@dataclass
class ValidationResult:
    status: str
    mode: str
    variant_count: int
    placeholder_count: int
    launch_ready: bool
    errors: list[str]
    warnings: list[str]
    variants: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "mode": self.mode,
            "variant_count": self.variant_count,
            "placeholder_count": self.placeholder_count,
            "launch_ready": self.launch_ready,
            "errors": self.errors,
            "warnings": self.warnings,
            "variants": self.variants,
        }


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle)
    if not isinstance(payload, dict):
        raise ValueError(f"{path}: YAML root must be a mapping")
    return payload


def _walk_values(value: Any, prefix: str = "") -> list[tuple[str, Any]]:
    out: list[tuple[str, Any]] = []
    if isinstance(value, dict):
        for key, item in value.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            out.extend(_walk_values(item, path))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            out.extend(_walk_values(item, f"{prefix}[{index}]"))
    else:
        out.append((prefix, value))
    return out


def _check_no_forbidden_ambry(payload: dict[str, Any], variant_id: str) -> list[str]:
    errors: list[str] = []
    for path, value in _walk_values(payload):
        top_key = path.split(".", 1)[0].split("[", 1)[0]
        if top_key == ALLOWED_AMBRY_FIELD:
            continue
        leaf = path.rsplit(".", 1)[-1]
        if RAW_COUNT_KEY_RE.search(leaf):
            errors.append(f"{variant_id}: forbidden raw-count-like key {path}")
        if isinstance(value, str):
            low = value.lower()
            if "ambry" in low and "placeholder" not in low:
                errors.append(f"{variant_id}: forbidden Ambry reference outside {ALLOWED_AMBRY_FIELD}: {path}")
            if AMBIGUOUS_COUNT_TUPLE_RE.search(value):
                errors.append(f"{variant_id}: forbidden 2x2-looking tuple in {path}")
    return errors


def _require_mapping(payload: dict[str, Any], key: str, variant_id: str, errors: list[str]) -> dict[str, Any]:
    value = payload.get(key)
    if not isinstance(value, dict):
        errors.append(f"{variant_id}: missing mapping {key}")
        return {}
    return value


def _validate_one(path: Path, mode: str) -> tuple[dict[str, Any], list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    payload = _load_yaml(path)
    variant_id = str(payload.get("variant_id") or path.stem)

    for key in (
        "gene",
        "consequence",
        "placeholder",
        "representative",
        "bespoke_association_or",
        "nonassociation_boundary_or_default",
        "ci_dampening_default",
        "ambry_direct_counts",
    ):
        if key not in payload:
            errors.append(f"{variant_id}: missing required field {key}")

    placeholder = payload.get("placeholder")
    if not isinstance(placeholder, bool):
        errors.append(f"{variant_id}: placeholder must be boolean")
    if placeholder is True:
        if not payload.get("placeholder_until"):
            errors.append(f"{variant_id}: placeholder=true requires placeholder_until")
        if not payload.get("placeholder_reason"):
            errors.append(f"{variant_id}: placeholder=true requires placeholder_reason")
        if mode == "strict":
            errors.append(f"{variant_id}: strict mode forbids placeholder=true")

    if payload.get("ambry_direct_counts") != "forbidden":
        errors.append(f"{variant_id}: ambry_direct_counts must equal 'forbidden'")

    representative = _require_mapping(payload, "representative", variant_id, errors)
    source = representative.get("source") if isinstance(representative, dict) else None
    inputs = representative.get("inputs") if isinstance(representative, dict) else None
    derived = representative.get("derived") if isinstance(representative, dict) else None
    if not isinstance(source, dict):
        errors.append(f"{variant_id}: missing representative.source mapping")
        source = {}
    if not isinstance(inputs, dict):
        errors.append(f"{variant_id}: missing representative.inputs mapping")
        inputs = {}
    if not isinstance(derived, dict):
        errors.append(f"{variant_id}: missing representative.derived mapping")
        derived = {}

    for key in ("study_size_band_citation", "af_band_gnomad_v4", "or_citation"):
        if not source.get(key):
            errors.append(f"{variant_id}: missing representative.source.{key}")

    for key in ("N1", "N2", "f", "or_bespoke"):
        if key not in inputs:
            errors.append(f"{variant_id}: missing representative.inputs.{key}")

    if set(inputs) - {"N1", "N2", "f", "or_bespoke"}:
        extra = sorted(set(inputs) - {"N1", "N2", "f", "or_bespoke"})
        errors.append(f"{variant_id}: representative.inputs has forbidden extra keys {extra}")

    errors.extend(_check_no_forbidden_ambry(payload, variant_id))

    try:
        N1 = int(inputs["N1"])
        N2 = int(inputs["N2"])
        f = float(inputs["f"])
        or_bespoke = float(inputs["or_bespoke"])
        expected_b = max(1, round(f * N2))
        expected_a = max(1, round(expected_b * or_bespoke * N1 / N2))
        expected_c = N1 - expected_a
        expected_d = N2 - expected_b
        expected_n = expected_a + expected_b
        expected_r = N1 / (N1 + N2)
        expected = {
            "a": expected_a,
            "b": expected_b,
            "c": expected_c,
            "d": expected_d,
            "n": expected_n,
        }
        for key, value in expected.items():
            if int(derived.get(key, -1)) != value:
                errors.append(f"{variant_id}: derived.{key}={derived.get(key)!r}, expected {value}")
        if not math.isclose(float(derived.get("r", float("nan"))), expected_r, rel_tol=0.0, abs_tol=1e-12):
            errors.append(f"{variant_id}: derived.r={derived.get('r')!r}, expected {expected_r}")
    except Exception as exc:
        errors.append(f"{variant_id}: could not validate derived counts: {exc}")

    summary = {
        "variant_id": variant_id,
        "path": path.as_posix(),
        "placeholder": bool(placeholder),
        "gene": payload.get("gene"),
        "consequence": payload.get("consequence"),
        "N1": inputs.get("N1"),
        "N2": inputs.get("N2"),
        "f": inputs.get("f"),
        "or_bespoke": inputs.get("or_bespoke"),
        "a": derived.get("a"),
        "b": derived.get("b"),
        "c": derived.get("c"),
        "d": derived.get("d"),
        "n": derived.get("n"),
    }
    return summary, errors, warnings


def validate_variant_dir(directory: Path, mode: str = "loose") -> ValidationResult:
    if mode not in {"loose", "strict"}:
        raise ValueError("mode must be 'loose' or 'strict'")
    errors: list[str] = []
    warnings: list[str] = []
    variants: list[dict[str, Any]] = []
    paths = sorted(directory.glob("*.yaml"))
    if not paths:
        errors.append(f"no YAML archetypes found in {directory}")
    seen: set[str] = set()
    for path in paths:
        try:
            summary, item_errors, item_warnings = _validate_one(path, mode)
        except Exception as exc:
            summary = {"variant_id": path.stem, "path": path.as_posix(), "placeholder": None}
            item_errors = [f"{path.stem}: {exc}"]
            item_warnings = []
        variants.append(summary)
        seen.add(str(summary.get("variant_id")))
        errors.extend(item_errors)
        warnings.extend(item_warnings)

    missing = sorted(set(REQUIRED_VARIANTS) - seen)
    extra = sorted(seen - set(REQUIRED_VARIANTS))
    for variant_id in missing:
        errors.append(f"missing required archetype {variant_id}")
    for variant_id in extra:
        warnings.append(f"extra archetype present: {variant_id}")

    placeholder_count = sum(1 for item in variants if item.get("placeholder") is True)
    launch_ready = not errors and placeholder_count == 0
    status = "PASS" if not errors else "FAIL"
    return ValidationResult(
        status=status,
        mode=mode,
        variant_count=len(variants),
        placeholder_count=placeholder_count,
        launch_ready=launch_ready,
        errors=errors,
        warnings=warnings,
        variants=variants,
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate representative PS4-LR archetype YAMLs.")
    parser.add_argument("--mode", choices=("strict", "loose"), default="loose")
    parser.add_argument("--dir", "--variant-dir", dest="directory", type=Path, default=Path("artifacts/source/variants"))
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument(
        "--strict-launch-ready",
        action="store_true",
        help="Backward-compatible alias for --mode strict.",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    mode = "strict" if args.strict_launch_ready else args.mode
    result = validate_variant_dir(args.directory, mode=mode)
    payload = result.to_dict()
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 0 if result.status == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
