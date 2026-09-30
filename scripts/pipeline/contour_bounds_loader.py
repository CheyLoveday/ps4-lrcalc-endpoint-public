from __future__ import annotations

"""Loader and validator for predeclared contour-lattice bounds.

Each YAML file under ``config/contour_bounds/`` predeclares the feasible
(a, b) integer lattice for one disease-gene anchor, together with the
cohort sizing (n1, n2), the canonical anchor OR, the AZ PheWAS
phenotype/collapsing-model used, and a mandatory non-empty
``bounds_rationale`` sentence.

The loader enforces the immutability contract from the Codex handoff:
bounds cannot be tightened or relaxed after seeing delta_EP values, and
every shipped config must carry a specific rationale string. Any
violation raises :class:`SystemExit` with a specific message.

The public spec is captured by the checked-in ``config/contour_bounds/``
YAML files and their validation tests.
"""

from pathlib import Path
from typing import TypedDict

import yaml

from scripts.pipeline.filter_related_phenotypes_and_tally import GENE_DISEASE_FAMILY

ALLOWED_ANCESTRIES = {
    "European",
    "African",
    "East Asian",
    "South Asian",
    "Admixed American",
    "All",
}

REQUIRED_KEYS: tuple[str, ...] = (
    "handle",
    "gene",
    "vcep_family",
    "disease_family",
    "ancestry",
    "n1",
    "n2",
    "anchor_OR",
    "anchor_phenotype",
    "collapsing_model",
    "x_targets",
    "a_max",
    "b_max",
    "bounds_rationale",
)

MIN_RATIONALE_LEN = 30


class ContourBoundsCfg(TypedDict):
    handle: str
    gene: str
    vcep_family: str
    disease_family: str
    ancestry: str
    n1: int
    n2: int
    anchor_OR: float
    anchor_phenotype: str
    collapsing_model: str
    x_targets: list[float]
    a_max: int
    b_max: int
    bounds_rationale: str


def load_bounds(path: Path) -> ContourBoundsCfg:
    """Load one ``config/contour_bounds/*.yaml`` file into a typed dict.

    The single top-level YAML key becomes the ``handle`` of the returned
    :class:`ContourBoundsCfg`. The file is validated via
    :func:`validate_bounds` before return.
    """

    if not path.exists():
        raise SystemExit(f"contour bounds config not found: {path}")

    try:
        raw = yaml.safe_load(path.read_text())
    except yaml.YAMLError as exc:
        raise SystemExit(f"failed to parse YAML {path}: {exc}") from exc

    if not isinstance(raw, dict) or len(raw) != 1:
        raise SystemExit(
            f"contour bounds config {path} must have exactly one top-level key "
            f"(got {len(raw) if isinstance(raw, dict) else 'non-dict'})"
        )

    handle, payload = next(iter(raw.items()))
    if not isinstance(payload, dict):
        raise SystemExit(
            f"contour bounds config {path} top-level value must be a mapping"
        )

    cfg: ContourBoundsCfg = {  # type: ignore[typeddict-item]
        "handle": str(handle),
        "gene": payload.get("gene"),
        "vcep_family": payload.get("vcep_family"),
        "disease_family": payload.get("disease_family"),
        "ancestry": payload.get("ancestry"),
        "n1": payload.get("n1"),
        "n2": payload.get("n2"),
        "anchor_OR": payload.get("anchor_OR"),
        "anchor_phenotype": payload.get("anchor_phenotype"),
        "collapsing_model": payload.get("collapsing_model"),
        "x_targets": payload.get("x_targets"),
        "a_max": payload.get("a_max"),
        "b_max": payload.get("b_max"),
        "bounds_rationale": payload.get("bounds_rationale"),
    }

    validate_bounds(cfg)
    return cfg


def load_all_bounds(directory: Path) -> dict[str, ContourBoundsCfg]:
    """Load every ``*.yaml`` in ``directory`` into a handle-keyed dict."""

    if not directory.exists() or not directory.is_dir():
        raise SystemExit(f"contour bounds directory not found: {directory}")

    out: dict[str, ContourBoundsCfg] = {}
    for path in sorted(directory.glob("*.yaml")):
        cfg = load_bounds(path)
        handle = cfg["handle"]
        if handle in out:
            raise SystemExit(
                f"duplicate contour bounds handle {handle!r} "
                f"(second occurrence in {path})"
            )
        out[handle] = cfg
    return out


def _require(cfg: ContourBoundsCfg, key: str) -> object:
    if key not in cfg or cfg[key] is None:  # type: ignore[literal-required]
        raise SystemExit(
            f"contour bounds config {cfg.get('handle', '<unknown>')!r} "
            f"missing required key {key!r}"
        )
    return cfg[key]  # type: ignore[literal-required]


def validate_bounds(cfg: ContourBoundsCfg) -> None:
    """Raise :class:`SystemExit` if ``cfg`` violates any loader contract.

    See ``02_config_and_bounds.md`` for the full validation list.
    """

    handle = cfg.get("handle", "<unknown>")

    for key in REQUIRED_KEYS:
        if key not in cfg or cfg[key] is None:  # type: ignore[literal-required]
            raise SystemExit(
                f"contour bounds config {handle!r} missing required key {key!r}"
            )

    gene = _require(cfg, "gene")
    if not isinstance(gene, str) or not gene.strip():
        raise SystemExit(
            f"contour bounds config {handle!r} has empty or non-string gene"
        )

    vcep_family = _require(cfg, "vcep_family")
    if not isinstance(vcep_family, str) or not vcep_family.strip():
        raise SystemExit(
            f"contour bounds config {handle!r} has empty or non-string vcep_family"
        )

    disease_family = _require(cfg, "disease_family")
    if not isinstance(disease_family, str) or not disease_family.strip():
        raise SystemExit(
            f"contour bounds config {handle!r} has empty or non-string "
            "disease_family"
        )

    expected_family = GENE_DISEASE_FAMILY.get(gene)
    if expected_family is None:
        raise SystemExit(
            f"contour bounds config {handle!r} gene {gene!r} is not in "
            "scripts.filter_related_phenotypes_and_tally.GENE_DISEASE_FAMILY"
        )
    if disease_family != expected_family:
        raise SystemExit(
            f"contour bounds config {handle!r} disease_family "
            f"{disease_family!r} does not match GENE_DISEASE_FAMILY[{gene!r}] "
            f"= {expected_family!r}"
        )

    ancestry = _require(cfg, "ancestry")
    if ancestry not in ALLOWED_ANCESTRIES:
        raise SystemExit(
            f"contour bounds config {handle!r} ancestry {ancestry!r} is not "
            f"one of {sorted(ALLOWED_ANCESTRIES)}"
        )

    for int_key in ("n1", "n2", "a_max", "b_max"):
        value = cfg[int_key]  # type: ignore[literal-required]
        if not isinstance(value, int) or isinstance(value, bool):
            raise SystemExit(
                f"contour bounds config {handle!r} field {int_key!r} must be "
                f"an int (got {type(value).__name__}={value!r})"
            )
        if value <= 0:
            raise SystemExit(
                f"contour bounds config {handle!r} field {int_key!r} must be "
                f"positive (got {value})"
            )

    if cfg["a_max"] > cfg["n1"]:
        raise SystemExit(
            f"contour bounds config {handle!r} a_max={cfg['a_max']} exceeds "
            f"n1={cfg['n1']}"
        )
    if cfg["b_max"] > cfg["n2"]:
        raise SystemExit(
            f"contour bounds config {handle!r} b_max={cfg['b_max']} exceeds "
            f"n2={cfg['n2']}"
        )

    anchor_or = cfg["anchor_OR"]
    if not isinstance(anchor_or, (int, float)) or isinstance(anchor_or, bool):
        raise SystemExit(
            f"contour bounds config {handle!r} anchor_OR must be a number "
            f"(got {type(anchor_or).__name__}={anchor_or!r})"
        )
    if anchor_or <= 0:
        raise SystemExit(
            f"contour bounds config {handle!r} anchor_OR must be > 0 "
            f"(got {anchor_or})"
        )

    anchor_phen = cfg["anchor_phenotype"]
    if not isinstance(anchor_phen, str) or not anchor_phen.strip():
        raise SystemExit(
            f"contour bounds config {handle!r} anchor_phenotype must be a "
            "non-empty string"
        )

    collapsing_model = cfg["collapsing_model"]
    if not isinstance(collapsing_model, str) or not collapsing_model.strip():
        raise SystemExit(
            f"contour bounds config {handle!r} collapsing_model must be a "
            "non-empty string"
        )

    x_targets = cfg["x_targets"]
    if not isinstance(x_targets, list) or len(x_targets) == 0:
        raise SystemExit(
            f"contour bounds config {handle!r} x_targets must be a non-empty "
            "list"
        )
    for xv in x_targets:
        if not isinstance(xv, (int, float)) or isinstance(xv, bool):
            raise SystemExit(
                f"contour bounds config {handle!r} x_targets contains "
                f"non-numeric entry {xv!r}"
            )
        if xv <= 0:
            raise SystemExit(
                f"contour bounds config {handle!r} x_targets entry {xv!r} "
                "must be > 0"
            )
    if not any(float(xv) == 1.0 for xv in x_targets):
        raise SystemExit(
            f"contour bounds config {handle!r} x_targets must include 1.0 "
            "(map 1 is required)"
        )

    rationale = cfg["bounds_rationale"]
    if not isinstance(rationale, str):
        raise SystemExit(
            f"contour bounds config {handle!r} bounds_rationale must be a "
            "string"
        )
    if len(rationale.strip()) < MIN_RATIONALE_LEN:
        raise SystemExit(
            f"contour bounds config {handle!r} bounds_rationale must be at "
            f"least {MIN_RATIONALE_LEN} characters of specific text "
            f"(got {len(rationale.strip())})"
        )
