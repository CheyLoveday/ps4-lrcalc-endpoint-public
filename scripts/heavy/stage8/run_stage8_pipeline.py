#!/usr/bin/env python3
# ruff: noqa: E402,T201
"""Config-driven Stage 8 panel pipeline runner.

This runner keeps the reviewed clinical dyad frame, the locked scoring dyads,
and candidate scoring runs as separate config objects. It deliberately writes
generated candidate configs under `runs/{run_id}/generated_configs/` so review
experiments do not mutate `config/stage8/dyads.yaml`.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Mapping
from pathlib import Path
import subprocess
import sys
from typing import Any

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from scripts.pipeline_common import sha256_file, write_json

ALL_STEPS = ("prepare", "audit", "score", "compare")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/stage8/pipeline.yaml"),
        help="Stage 8 pipeline YAML config.",
    )
    parser.add_argument(
        "--steps",
        default="all",
        help="Comma-separated subset of prepare,audit,score,compare; default all.",
    )
    parser.add_argument(
        "--run",
        action="append",
        default=[],
        help="Named scoring run to execute. Repeatable. Defaults to enabled runs.",
    )
    parser.add_argument(
        "--list-runs",
        action="store_true",
        help="Print configured scoring runs and exit.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print commands and generated config targets without executing.",
    )
    return parser.parse_args()


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def write_yaml(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(dict(payload), sort_keys=True, allow_unicode=False),
        encoding="utf-8",
    )


def repo_path(value: str | Path) -> Path:
    path = Path(str(value))
    return path if path.is_absolute() else REPO_ROOT / path


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def cli_path(value: str | Path) -> str:
    return display_path(repo_path(value))


def render_value(value: Any, context: Mapping[str, str]) -> Any:
    if isinstance(value, str):
        return value.format(**context)
    if isinstance(value, list):
        return [render_value(item, context) for item in value]
    if isinstance(value, dict):
        return {key: render_value(item, context) for key, item in value.items()}
    return value


def configured_steps(raw: str) -> set[str]:
    if raw == "all":
        return set(ALL_STEPS)
    steps = {part.strip() for part in raw.split(",") if part.strip()}
    unknown = steps.difference(ALL_STEPS)
    if unknown:
        raise SystemExit(f"unknown Stage 8 step(s): {sorted(unknown)}")
    return steps


def run_command(command: list[str], *, dry_run: bool) -> None:
    display = " ".join(command)
    if dry_run:
        print(f"[dry-run] {display}")
        return
    print(f"[stage8] {display}")
    subprocess.run(command, cwd=REPO_ROOT, check=True)


def script_command(script: str, *args: str | Path) -> list[str]:
    return [sys.executable, str(REPO_ROOT / script), *[str(arg) for arg in args]]


def optional_existing_path(paths: Mapping[str, Any], key: str) -> Path | None:
    raw = paths.get(key)
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    path = repo_path(text)
    return path if path.exists() else None


def csv_row_count(path: Path) -> int:
    with path.open("r", encoding="utf-8") as handle:
        return max(sum(1 for _ in handle) - 1, 0)


def file_metadata(path: Path) -> dict[str, str | int]:
    return {
        "path": display_path(path),
        "rows": csv_row_count(path),
        "sha256": sha256_file(path),
    }


def split_csv_list(value: object) -> list[str]:
    if value is None or pd.isna(value):
        return []
    text = str(value).strip()
    if not text:
        return []
    return [part.strip() for part in text.split(",") if part.strip()]


def filter_review_rows(review: pd.DataFrame, selector: Mapping[str, Any]) -> pd.DataFrame:
    rows = review.copy()
    priorities = [str(x) for x in selector.get("priorities", [])]
    if priorities:
        rows = rows[rows["review_priority"].astype(str).isin(priorities)]
    classes = [str(x) for x in selector.get("review_classes", [])]
    if classes:
        rows = rows[rows["review_class"].astype(str).isin(classes)]
    genes = [str(x) for x in selector.get("genes", [])]
    if genes:
        rows = rows[rows["gene"].astype(str).isin(genes)]
    exclude_genes = [str(x) for x in selector.get("exclude_genes", [])]
    if exclude_genes:
        rows = rows[~rows["gene"].astype(str).isin(exclude_genes)]
    dyads = [str(x) for x in selector.get("dyads", [])]
    if dyads:
        rows = rows[rows["dyad"].astype(str).isin(dyads)]
    return rows.reset_index(drop=True)


def build_dyads_from_review(
    review_csv: Path,
    selector: Mapping[str, Any],
) -> dict[str, dict[str, dict[str, list[str]]]]:
    review = pd.read_csv(review_csv)
    rows = filter_review_rows(review, selector)
    dyads: dict[str, dict[str, dict[str, list[str]]]] = {}
    for row in rows.itertuples(index=False):
        cfg = {
            "icd_patterns": split_csv_list(row.icd_patterns),
            "self_report_codes": split_csv_list(row.self_report_codes),
        }
        exclude = split_csv_list(getattr(row, "exclude_icd_patterns", ""))
        if exclude:
            cfg["exclude_icd_patterns"] = exclude
        dyads.setdefault(str(row.gene), {})[str(row.dyad)] = cfg
    return dyads


def resolve_anchor_classes(
    classes: Iterable[object],
    aliases: Mapping[str, str],
) -> list[str]:
    resolved: list[str] = []
    for value in classes:
        text = str(value)
        mapped = aliases.get(text, text)
        if mapped and mapped not in resolved:
            resolved.append(mapped)
    return resolved


def build_anchor_policy_from_panel_masks(
    base_policy_path: Path,
    panel_analysis_path: Path,
    dyads: Mapping[str, Mapping[str, Any]],
    options: Mapping[str, Any],
) -> dict[str, Any]:
    policy = load_yaml(base_policy_path)
    panel_cfg = load_yaml(panel_analysis_path)
    aliases = {str(k): str(v) for k, v in options.get("class_aliases", {}).items()}
    defaults = [str(x) for x in options.get("default_anchor_classes", [])]
    audit_masks = panel_cfg.get("canonical_audit_masks", {})

    canonical: dict[str, dict[str, list[str]]] = {}
    pools: dict[str, list[str]] = {}
    for gene, gene_dyads in sorted(dyads.items()):
        raw_classes = audit_masks.get(gene, defaults)
        classes = resolve_anchor_classes(raw_classes, aliases)
        if not classes:
            raise SystemExit(
                f"no anchor classes for {gene}; update canonical_audit_masks "
                "or default_anchor_classes"
            )
        canonical[str(gene)] = {
            str(dyad): classes for dyad in sorted(gene_dyads)
        }
        pool_overrides = options.get("anchor_pool_classes", {})
        pool_raw = pool_overrides.get(gene, classes) if isinstance(pool_overrides, dict) else classes
        pools[str(gene)] = resolve_anchor_classes(pool_raw, aliases)

    policy["canonical_anchor_classes"] = canonical
    policy["anchor_pool_classes"] = pools
    policy["generated_from"] = {
        "base_policy": display_path(base_policy_path),
        "panel_analysis": display_path(panel_analysis_path),
        "class_aliases": aliases,
        "note": (
            "Generated candidate policy for rerunnable Stage 8 scoring; "
            "review before promoting to a manuscript lock."
        ),
    }
    return policy


def materialize_scoring_configs(
    run_name: str,
    run_cfg: Mapping[str, Any],
    output_root: Path,
    *,
    dry_run: bool,
) -> tuple[Path, Path, dict[str, Any]]:
    generated_dir = output_root / "generated_configs" / run_name
    manifest: dict[str, Any] = {"generated_config_dir": display_path(generated_dir)}

    dyad_spec = run_cfg["dyads"]
    if isinstance(dyad_spec, str):
        dyads_path = repo_path(dyad_spec)
        dyads = load_yaml(dyads_path)
        manifest["dyads_source"] = display_path(dyads_path)
    elif "from_review" in dyad_spec:
        selector = dyad_spec["from_review"]
        review_csv = repo_path(selector["review_csv"])
        dyads = build_dyads_from_review(review_csv, selector)
        dyads_path = generated_dir / "dyads.yaml"
        if not dry_run:
            write_yaml(dyads_path, dyads)
        manifest["dyads_source"] = display_path(review_csv)
        manifest["dyads_selector"] = {
            key: selector.get(key)
            for key in [
                "priorities",
                "review_classes",
                "genes",
                "exclude_genes",
                "dyads",
            ]
            if key in selector
        }
    else:
        raise SystemExit(f"{run_name}: dyads must be a path or from_review spec")

    anchor_spec = run_cfg["anchor_policy"]
    if isinstance(anchor_spec, str):
        anchor_path = repo_path(anchor_spec)
        manifest["anchor_policy_source"] = display_path(anchor_path)
    elif "from_panel_masks" in anchor_spec:
        options = anchor_spec["from_panel_masks"]
        base_policy = repo_path(options["base_policy"])
        panel_analysis = repo_path(options["panel_analysis"])
        anchor_policy = build_anchor_policy_from_panel_masks(
            base_policy,
            panel_analysis,
            dyads,
            options,
        )
        anchor_path = generated_dir / "anchor_policy.yaml"
        if not dry_run:
            write_yaml(anchor_path, anchor_policy)
        manifest["anchor_policy_source"] = display_path(base_policy)
        manifest["anchor_policy_generator"] = "from_panel_masks"
    else:
        raise SystemExit(f"{run_name}: anchor_policy must be a path or from_panel_masks spec")

    manifest["n_genes"] = len(dyads)
    manifest["n_dyads"] = sum(len(gene_dyads) for gene_dyads in dyads.values())
    return dyads_path, anchor_path, manifest


def run_prepare(cfg: Mapping[str, Any], paths: Mapping[str, str], *, dry_run: bool) -> None:
    prepare = cfg.get("prepare", {})
    if not prepare.get("enabled", True):
        print("[stage8] prepare disabled")
        return
    run_command(
        script_command(
            "scripts/heavy/stage8/panel32_pipeline.py",
            "--config",
            cli_path(prepare.get("config", "config/stage8/panel32_analysis.yaml")),
            "--output-root",
            cli_path(paths["output_root"]),
        ),
        dry_run=dry_run,
    )


def run_audit(cfg: Mapping[str, Any], paths: Mapping[str, str], *, dry_run: bool) -> None:
    audit = cfg.get("audit", {})
    if not audit.get("enabled", True):
        print("[stage8] audit disabled")
        return
    output_dir = repo_path(paths["phenotype_audit_dir"])
    run_command(
        script_command(
            "scripts/heavy/stage8/build_dyad_code_presence.py",
            "--dyad-frame",
            cli_path(audit.get("dyad_frame", "config/stage8/panel32_clinical_dyad_frame.yaml")),
            "--row-universe",
            cli_path(paths["row_universe"]),
            "--variant-level",
            cli_path(paths["variant_level"]),
            "--input-contract",
            cli_path(paths["input_contract"]),
            "--output-dir",
            cli_path(output_dir),
        ),
        dry_run=dry_run,
    )
    run_command(
        script_command(
            "scripts/heavy/stage8/summarize_dyad_review.py",
            "--presence-summary",
            cli_path(output_dir / "clinical_dyad_presence_summary.csv"),
            "--output-csv",
            cli_path(output_dir / "clinical_dyad_decision_review.csv"),
            "--output-md",
            cli_path(output_dir / "clinical_dyad_decision_review.md"),
            "--output-json",
            cli_path(output_dir / "clinical_dyad_decision_review.json"),
        ),
        dry_run=dry_run,
    )


def enabled_run_names(scoring_runs: Mapping[str, Any], requested: list[str]) -> list[str]:
    if requested:
        missing = sorted(set(requested).difference(scoring_runs))
        if missing:
            raise SystemExit(f"unknown scoring run(s): {missing}")
        return requested
    return [
        name for name, cfg in scoring_runs.items()
        if bool(cfg.get("enabled", True))
    ]


def run_scoring(
    cfg: Mapping[str, Any],
    paths: Mapping[str, str],
    requested_runs: list[str],
    *,
    dry_run: bool,
) -> None:
    scoring_runs = cfg.get("scoring_runs", {})
    output_root = repo_path(paths["output_root"])
    clinvar_status_tsv = optional_existing_path(paths, "clinvar_status_tsv")
    if paths.get("clinvar_status_tsv") and clinvar_status_tsv is None:
        print(
            "[stage8] ClinVar status TSV configured but missing; "
            "continuing without ClinVar overlay/anchor input."
        )
    for run_name in enabled_run_names(scoring_runs, requested_runs):
        run_cfg = scoring_runs[run_name]
        run_dir = output_root / str(run_cfg.get("output_subdir", run_name))
        dyads_path, anchor_policy_path, config_manifest = materialize_scoring_configs(
            run_name,
            run_cfg,
            output_root,
            dry_run=dry_run,
        )
        if dry_run:
            print(f"[dry-run] generated configs for {run_name}: {config_manifest}")
        else:
            write_json(run_dir / "generated_config_manifest.json", config_manifest)

        clinvar_carriers_path: Path | None = None
        if clinvar_status_tsv is not None:
            clinvar_carriers_path = run_dir / "clinvar_anchor_carriers.csv"
            run_command(
                script_command(
                    "scripts/heavy/stage8/build_clinvar_anchor_carriers.py",
                    "--variant-level",
                    cli_path(paths["variant_level"]),
                    "--dyads",
                    cli_path(dyads_path),
                    "--clinvar-status-tsv",
                    cli_path(clinvar_status_tsv),
                    "--output",
                    cli_path(clinvar_carriers_path),
                    "--manifest",
                    cli_path(run_dir / "clinvar_anchor_carriers.manifest.json"),
                ),
                dry_run=dry_run,
            )

        anchor_cmd: list[str] = script_command(
            "scripts/heavy/stage8/compute_anchor_targets.py",
            "--row-universe",
            cli_path(paths["row_universe"]),
            "--variant-level",
            cli_path(paths["variant_level"]),
            "--anchor-policy",
            cli_path(anchor_policy_path),
            "--dyads",
            cli_path(dyads_path),
            "--output",
            cli_path(run_dir / "anchor_targets.csv"),
            "--manifest",
            cli_path(run_dir / "anchor_targets.manifest.json"),
        )
        if clinvar_carriers_path is not None:
            anchor_cmd.extend(["--clinvar-carriers", cli_path(clinvar_carriers_path)])
        run_command(
            anchor_cmd,
            dry_run=dry_run,
        )

        variant_cmd: list[str] = script_command(
            "scripts/heavy/stage8/score_stage8.py",
            "--source",
            cli_path(paths["variant_level"]),
            "--anchor-targets",
            cli_path(run_dir / "anchor_targets.csv"),
            "--dyads",
            cli_path(dyads_path),
            "--policies",
            cli_path(paths["scoring_policies"]),
            "--granularity",
            "variant",
            "--output",
            cli_path(run_dir / "scored_variant_wide.csv"),
        )
        if clinvar_status_tsv is not None:
            variant_cmd.extend(["--clinvar-status-tsv", cli_path(clinvar_status_tsv)])
        run_command(
            variant_cmd,
            dry_run=dry_run,
        )
        run_command(
            script_command(
            "scripts/heavy/stage8/score_stage8.py",
            "--source",
            cli_path(paths["row_universe"]),
            "--anchor-targets",
            cli_path(run_dir / "anchor_targets.csv"),
            "--dyads",
            cli_path(dyads_path),
            "--policies",
            cli_path(paths["scoring_policies"]),
            "--granularity",
            "burden",
            "--variant-level-for-phenotype-map",
            cli_path(paths["variant_level"]),
            "--output",
            cli_path(run_dir / "scored_burden_wide.csv"),
        ),
        dry_run=dry_run,
    )
        run_command(
            script_command(
            "scripts/heavy/stage8/summarize_stage8.py",
            "--variant-wide",
            cli_path(run_dir / "scored_variant_wide.csv"),
            "--burden-wide",
            cli_path(run_dir / "scored_burden_wide.csv"),
            "--output-dir",
            cli_path(run_dir / "summary"),
        ),
        dry_run=dry_run,
    )
        panel_summary = run_dir / "summary" / "full_panel_summary_table.csv"
        panel_domain_rollup = run_dir / "summary" / "full_panel_domain_rollup.csv"
        panel_summary_manifest = run_dir / "summary" / "full_panel_summary_manifest.json"
        run_command(
            script_command(
                "scripts/heavy/stage8/build_full_panel_summary.py",
                "--variant-wide",
                cli_path(run_dir / "scored_variant_wide.csv"),
                "--burden-wide",
                cli_path(run_dir / "scored_burden_wide.csv"),
                "--review-csv",
                cli_path(repo_path(paths["phenotype_audit_dir"]) / "clinical_dyad_decision_review.csv"),
                "--output-csv",
                cli_path(panel_summary),
                "--domain-rollup-csv",
                cli_path(panel_domain_rollup),
                "--manifest",
                cli_path(panel_summary_manifest),
            ),
            dry_run=dry_run,
        )
        assay_output_dir = run_dir / "summary" / "clinical_assay_tables"
        run_command(
            script_command(
                "scripts/heavy/stage8/build_clinical_assay_tables.py",
                "--variant-wide",
                cli_path(run_dir / "scored_variant_wide.csv"),
                "--burden-wide",
                cli_path(run_dir / "scored_burden_wide.csv"),
                "--output-dir",
                cli_path(assay_output_dir),
            ),
            dry_run=dry_run,
        )
        if not dry_run:
            row_universe = repo_path(paths["row_universe"])
            variant_level = repo_path(paths["variant_level"])
            write_json(
                run_dir / "stage8_scoring_run.json",
                {
                    "run_name": run_name,
                    "analysis_status": run_cfg.get("analysis_status", "unspecified"),
                    "allowed_use": run_cfg.get("allowed_use", "unspecified"),
                    "panel_scope": run_cfg.get("panel_scope", "unspecified"),
                    "parent_run": run_cfg.get("parent_run"),
                    "output_dir": display_path(run_dir),
                    "dyads": display_path(dyads_path),
                    "anchor_policy": display_path(anchor_policy_path),
                    "inputs": {
                        "row_universe": file_metadata(row_universe),
                        "variant_level": file_metadata(variant_level),
                        "clinvar_status_tsv": (
                            file_metadata(clinvar_status_tsv)
                            if clinvar_status_tsv is not None
                            else None
                        ),
                        "clinvar_anchor_carriers": (
                            file_metadata(clinvar_carriers_path)
                            if clinvar_carriers_path is not None and clinvar_carriers_path.exists()
                            else None
                        ),
                        "scoring_policies": {
                            "path": paths["scoring_policies"],
                            "sha256": sha256_file(repo_path(paths["scoring_policies"])),
                        },
                    },
                    "row_universe": paths["row_universe"],
                    "variant_level": paths["variant_level"],
                    "clinvar_status_tsv": paths.get("clinvar_status_tsv"),
                    "scoring_policies": paths["scoring_policies"],
                    "generated_config_manifest": str(
                        display_path(run_dir / "generated_config_manifest.json")
                    ),
                    "panel_summary": {
                        "summary_table": display_path(panel_summary),
                        "domain_rollup": display_path(panel_domain_rollup),
                        "manifest": display_path(panel_summary_manifest),
                    },
                    "clinical_assay_tables": display_path(assay_output_dir),
                },
            )
            if run_name == "full_panel_stage8":
                run_command(
                    script_command(
                        "scripts/validators/stage8_target_policy_invariant.py",
                        "--stage8-root",
                        cli_path(output_root),
                        "--out",
                        cli_path(output_root / "audit" / "target_policy_invariant.json"),
                    ),
                    dry_run=dry_run,
                )
                run_command(
                    script_command(
                        "scripts/validators/stage8_endpoint_decomposition.py",
                        "--stage8-root",
                        cli_path(output_root),
                        "--out",
                        cli_path(output_root / "audit" / "endpoint_decomposition.json"),
                        "--rows-out",
                        cli_path(output_root / "audit" / "endpoint_decomposition_rows.csv"),
                    ),
                    dry_run=dry_run,
                )
                run_command(
                    script_command(
                        "scripts/heavy/stage8/build_publication_status.py",
                        "--run-root",
                        cli_path(output_root),
                        "--out",
                        cli_path(output_root / "audit" / "publication_status.json"),
                    ),
                    dry_run=dry_run,
                )


def run_comparisons(cfg: Mapping[str, Any], *, dry_run: bool) -> None:
    for name, compare_cfg in cfg.get("comparisons", {}).items():
        if not compare_cfg.get("enabled", True):
            continue
        output_base = repo_path(compare_cfg["output_base"])
        run_command(
            script_command(
                "scripts/heavy/stage8/compare_stage8_runs.py",
                "--left",
                cli_path(compare_cfg["left"]),
                "--right",
                cli_path(compare_cfg["right"]),
                "--left-label",
                str(compare_cfg.get("left_label", "left")),
                "--right-label",
                str(compare_cfg.get("right_label", "right")),
                "--output-csv",
                cli_path(output_base.with_suffix(".csv")),
                "--output-json",
                cli_path(output_base.with_suffix(".json")),
            ),
            dry_run=dry_run,
        )
        if not dry_run:
            print(f"[stage8] wrote comparison {name} to {display_path(output_base)}.*")


def main() -> None:
    args = parse_args()
    raw_cfg = load_yaml(args.config)
    run_id = str(raw_cfg["run_id"])
    output_root = str(raw_cfg.get("output_root", f"runs/{run_id}")).format(run_id=run_id)
    context = {
        "run_id": run_id,
        "output_root": output_root,
    }
    cfg = render_value(raw_cfg, context)
    paths = cfg["paths"]
    paths["output_root"] = str(output_root)

    if args.list_runs:
        for name, run_cfg in cfg.get("scoring_runs", {}).items():
            state = "enabled" if run_cfg.get("enabled", True) else "disabled"
            print(f"{name}\t{state}\t{run_cfg.get('description', '')}")
        return

    steps = configured_steps(args.steps)
    if "prepare" in steps:
        run_prepare(cfg, paths, dry_run=args.dry_run)
    if "audit" in steps:
        run_audit(cfg, paths, dry_run=args.dry_run)
    if "score" in steps:
        run_scoring(cfg, paths, args.run, dry_run=args.dry_run)
    if "compare" in steps:
        run_comparisons(cfg, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
