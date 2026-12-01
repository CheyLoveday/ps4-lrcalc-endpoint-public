from __future__ import annotations

import hashlib
import os
import json
from datetime import datetime, timezone
from pathlib import Path

import yaml
from snakemake.utils import validate


configfile: "config/config.yaml"
validate(config, "config/config.schema.yaml")

if config.get("enable_ps4lr_profile_run", False):
    include: "workpacks/ps4lr_profile_run/Snakefile"


PROOF_REPO_ENVVAR = config.get("proof_repo_envvar", "PS4LR_PROOF_REPO")


def discover_workspace_proof_repo(start: Path) -> str | None:
    for candidate_root in (start, *start.parents):
        proof_repo = candidate_root / "formal" / "lean"
        if (proof_repo / "lean-toolchain").exists():
            return str(proof_repo)
    return None


config["resolved_proof_repo"] = (
    config.get("proof_repo")
    or os.environ.get(PROOF_REPO_ENVVAR)
    or discover_workspace_proof_repo(Path(".").resolve())
)
PROOFS_REBUILD = os.environ.get("PROOFS", "0") == "1"


LEAN_FINGERPRINT_PATH = config.get("artifacts", {}).get(
    "lean_fingerprint",
    "formal/migration435/source-fingerprint.json",
)
LEAN_OLEAN_FINGERPRINT_PATH = config.get("artifacts", {}).get(
    "lean_olean_fingerprint",
    "formal/lean_olean_fingerprint.json",
)


def proof_repo_fingerprint(*, manifest_path: str = LEAN_FINGERPRINT_PATH) -> str:
    path = Path(manifest_path)
    if not path.exists():
        return f"missing:{path}"
    payload = json.loads(path.read_text(encoding="utf-8"))
    digest = hashlib.sha256()
    canonical = {
        "lean_toolchain": payload.get("lean_toolchain", ""),
        "lakefile_hash": payload.get("lakefile_hash", ""),
        "lean_files": {
            rel: {
                "bytes": data.get("bytes"),
                "sha256": data.get("sha256"),
            }
            for rel, data in sorted(payload.get("lean_files", {}).items())
        },
    }
    digest.update(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    return digest.hexdigest()


PROOF_REPO_FINGERPRINT = proof_repo_fingerprint()

RUN = config.get("run_id") or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
RUNS_DIR = config["workflow"].get("runs_dir", "runs")
RUN_ROOT = f"{RUNS_DIR}/{RUN}"
INPUTS_DIR = f"{RUN_ROOT}/inputs"
ANALYSIS_DIR = f"{RUN_ROOT}/analysis"
METRICS_DIR = f"{RUN_ROOT}/metrics"
QUANTITIES_DIR = f"{RUN_ROOT}/quantities"
REPORTER_DIR = f"{RUN_ROOT}/reporter"
FIGURES_DIR = f"{RUN_ROOT}/figures"
DOCUMENT_DIR = f"{RUN_ROOT}/document"
AUDIT_DIR = f"{RUN_ROOT}/audit"

STRUCTURE_CONFIG = "manuscript/walkthrough_config.yaml"
REPORTING_CONTRACT = "config/reporting_contract.yaml"
RESULT_REGISTRY = "config/result_registry.yaml"
SOURCE_SWEEP_DIR = config["artifacts"]["source_sweep_dir"]
FORMAL_MODULE_MAP = "formal/lean_module_map.md"
FORMAL_CARDS_DIR = "formal/theorem_cards"
SOURCE_SWEEP_GRID = f"{SOURCE_SWEEP_DIR}/sweep_grid.csv"
SOURCE_SWEEP_MANIFEST = f"{SOURCE_SWEEP_DIR}/sweep_manifest.json"
SWEEP_INTEGRITY_MANIFEST = config.get("artifacts", {}).get(
    "sweep_integrity",
    "artifacts/source/sweep_integrity.json",
)

STRUCTURE = yaml.safe_load(Path(STRUCTURE_CONFIG).read_text(encoding="utf-8"))
CONTRACT = yaml.safe_load(Path(REPORTING_CONTRACT).read_text(encoding="utf-8"))

SECTION_FILES = sorted(str(path) for path in Path("manuscript/sections").glob("*.md"))
SECTION_FILE_BY_ID = {section["id"]: section["file"] for section in STRUCTURE["sections"]}
SECTION_IDS = [section["id"] for section in STRUCTURE["sections"]]
FIGURE_STEMS = list(CONTRACT["figures"].keys())
CARD_FILES = sorted(str(path) for path in Path(FORMAL_CARDS_DIR).glob("*.md"))
NOTEBOOK_EXCLUDED = {
    "__init__.py",
    "__pycache__",
    "_helpers.py",
    "_constants.py",
    "_run_context.py",
    "_runner.py",
}
NOTEBOOK_SCRIPTS = sorted(
    str(path)
    for path in Path("notebooks").glob("*.py")
    if not path.name.startswith("_") and path.name not in NOTEBOOK_EXCLUDED
)
NOTEBOOK_STEMS = [Path(path).stem for path in NOTEBOOK_SCRIPTS]

STAGED_CONFIG = f"{INPUTS_DIR}/config/walkthrough_config.yaml"
STAGED_CONTRACT = f"{INPUTS_DIR}/config/reporting_contract.yaml"
STAGED_RESULT_REGISTRY = f"{INPUTS_DIR}/config/result_registry.yaml"
STAGED_SWEEP_CSV = f"{INPUTS_DIR}/sweep/sweep_grid.csv"
STAGED_SWEEP_MANIFEST = f"{INPUTS_DIR}/sweep/sweep_manifest.json"
STAGED_RUN_SWEEP = f"{INPUTS_DIR}/analysis_source/run_sweep.py"
STAGED_MODULE_MAP = f"{INPUTS_DIR}/formal_source/lean_module_map.md"
STAGED_SECTIONS = [f"{INPUTS_DIR}/manuscript/sections/{Path(path).name}" for path in SECTION_FILES]
STAGED_CARDS = [f"{INPUTS_DIR}/formal_source/theorem_cards/{Path(path).name}" for path in CARD_FILES]
STAGED_INPUTS_MANIFEST = f"{INPUTS_DIR}/staged.json"

FORMAL_SUMMARY_JSON = f"{INPUTS_DIR}/formal/proof_reference_summary.json"
FORMAL_SUMMARY_MD = f"{INPUTS_DIR}/formal/proof_reference_summary.md"
FORMAL_OK = f"{INPUTS_DIR}/formal/proof_reference_check.ok"
LAKE_OK = f"{INPUTS_DIR}/formal/lake_build.ok"
THEOREM_CROSSWALK_JSON = f"{INPUTS_DIR}/formal/theorem_crosswalk.json"
THEOREM_CROSSWALK_MD = f"{INPUTS_DIR}/formal/theorem_crosswalk.md"
SWEEP_INTEGRITY_OK = f"{INPUTS_DIR}/integrity/sweep_integrity.ok"
LEAN_FINGERPRINT_OK = f"{INPUTS_DIR}/formal/lean_fingerprint.ok"

DECISION_TABLE_CSV = f"{ANALYSIS_DIR}/decision_table.csv"
PARAMS_JSON = f"{METRICS_DIR}/params.json"
TIER_SUMMARY_JSON = f"{METRICS_DIR}/tier_distortion_summary.json"
NULL_SUMMARY_JSON = f"{METRICS_DIR}/null_side_summary.json"
LR_GEOMETRY_SUMMARY_JSON = f"{METRICS_DIR}/lr_geometry_summary.json"
NET_SUMMARY_JSON = f"{METRICS_DIR}/net_distortion_summary.json"
REPLICATE_SUMMARY_JSON = f"{METRICS_DIR}/replicate_divergence_summary.json"
LEAK_SUMMARY_JSON = f"{METRICS_DIR}/leak_residual_summary.json"
WORST_SUMMARY_JSON = f"{METRICS_DIR}/worst_regimes_summary.json"

QUANTITIES_JSON = f"{QUANTITIES_DIR}/quantities.json"
DOCUMENT_MANIFEST_JSON = f"{REPORTER_DIR}/document_manifest.json"
VISUAL_MANIFEST_JSON = f"{REPORTER_DIR}/visual_abstract_manifest.json"
VISUAL_JSON = f"{REPORTER_DIR}/visual_abstract.json"
FIGURE_MANIFESTS = [f"{REPORTER_DIR}/manifests/{stem}.json" for stem in FIGURE_STEMS]
SECTION_MANIFESTS = [f"{REPORTER_DIR}/section_manifests/{section_id}.json" for section_id in SECTION_IDS]
FIGURE_PNGS = [f"{FIGURES_DIR}/{stem}.png" for stem in FIGURE_STEMS]
FIGURE_METAS = [f"{FIGURES_DIR}/{stem}.render.json" for stem in FIGURE_STEMS]
LEGEND_JSONS = [f"{REPORTER_DIR}/legends/{stem}.json" for stem in FIGURE_STEMS]
SECTION_JSONS = [f"{REPORTER_DIR}/sections/{section_id}.json" for section_id in SECTION_IDS]
ASSERTIONS_JSONL = f"{REPORTER_DIR}/assertions.jsonl"
NOTEBOOK_OUTPUTS = [
    f"{REPORTER_DIR}/notebook_outputs/{stem}.out.ipynb" for stem in NOTEBOOK_STEMS
]
NOTEBOOK_REFS = [f"{REPORTER_DIR}/notebook_refs/{stem}.json" for stem in NOTEBOOK_STEMS]
WALKTHROUGH_HTML = f"{DOCUMENT_DIR}/walkthrough.html"
VALIDATION_JSON = f"{AUDIT_DIR}/validation.json"
SIGNOFF_JSON = f"{AUDIT_DIR}/signoff.json"
STRAY_DIGITS_REPORT_JSON = f"{AUDIT_DIR}/stray_digits_report.json"
DOCX_PANDOC_MD = f"{DOCUMENT_DIR}/{config['document']['pandoc_markdown']}"
DOCX_OUT = f"{DOCUMENT_DIR}/{config['document']['docx']}"
AZPHEWAS_REGIME_GENES = [
    "BRCA1",
    "BRCA2",
    "ATM",
    "PALB2",
    "CHEK2",
    "MLH1",
    "MSH2",
    "MSH6",
    "PMS2",
    "EPCAM",
    "CDH1",
    "RET",
    "RB1",
    "MYBPC3",
    "MYH7",
    "LMNA",
    "PKP2",
    "DSP",
    "TTN",
]
AZPHEWAS_COLLAPSING_DIR = "artifacts/source/azphewas_collapsing_csv"
AZPHEWAS_BONAFIDE_BEST_HIT_CSV = (
    "artifacts/source/azphewas_bonafide/azphewas_vcep_bonafide_best_hit.csv"
)
AZPHEWAS_CLINGEN_CURATIONS_CSV = (
    "artifacts/source/azphewas_bonafide/clingen_vcep_curations_genes.csv"
)
AZPHEWAS_REGIME_OUTPUT_DIR = "runs/manuscript_derivation"
AZPHEWAS_REGIME_BASELINE_CSV = (
    "artifacts/source/azphewas_boundary_comparison/geometry_bridge_relative_likelihood_full/"
    "metrics/summary_by_target_or_and_gene.csv"
)
AZPHEWAS_REGIME_BINARY_CSVS = [
    f"{AZPHEWAS_COLLAPSING_DIR}/{gene}_binary_500kWGS_AZPheWAS.csv"
    for gene in AZPHEWAS_REGIME_GENES
]
AZPHEWAS_REGIME_JSONS = [
    f"{AZPHEWAS_REGIME_OUTPUT_DIR}/{gene.lower()}_regime_decomposition.json"
    for gene in AZPHEWAS_REGIME_GENES
]
AZPHEWAS_REGIME_ROWWISE_CSV = (
    f"{AZPHEWAS_REGIME_OUTPUT_DIR}/all_genes_regime_rowwise.csv"
)
AZPHEWAS_GENE_TARGET_POPULATION_SUMMARY_JSON = (
    f"{AZPHEWAS_REGIME_OUTPUT_DIR}/gene_target_population_summary.json"
)
AZPHEWAS_CLINGEN_ANCHOR_PANEL_JSON = (
    f"{AZPHEWAS_REGIME_OUTPUT_DIR}/clingen_vcep_anchor_panel.json"
)
AZPHEWAS_VCEP_TIER_CONSEQUENCES_JSON = (
    f"{AZPHEWAS_REGIME_OUTPUT_DIR}/vcep_tier_consequences.json"
)

STAGE6_SIGNOFF_JSON = "runs/stage6-failure-atlas/audit/failure_atlas_signoff.json"
STAGE6_FULL_ATLAS_SUMMARY_JSON = "runs/stage6-failure-atlas/audit/full_atlas_summary.json"
STAGE6_CLINICAL_CONSEQUENCES_JSON = (
    "artifacts/source/manuscript_public_v1/clinical_consequences_summary.json"
)
STAGE9_EXACT_ATLAS_SUMMARY_JSON = "runs/stage9-exact-threshold-atlas/audit/summary.json"
STAGE8_INPUT_CONTRACT_JSON = "runs/stage8-panel32/audit/panel32_input_contract.json"
STAGE8_FULL_PANEL_SUMMARY_MANIFEST_JSON = (
    "runs/stage8-panel32/full_panel_stage8/summary/full_panel_summary_manifest.json"
)
STAGE8_S2_POLICY_JSON = "runs/stage8-panel32/full_panel_stage8/summary/s2_policy.json"
STAGE8_PUBLICATION_STATUS_JSON = "runs/stage8-panel32/audit/publication_status.json"


rule all:
    default_target: True
    input:
        WALKTHROUGH_HTML,
        SIGNOFF_JSON,
        STRAY_DIGITS_REPORT_JSON,
        DOCX_OUT,


rule companion_derivation:
    input:
        *AZPHEWAS_REGIME_JSONS,
        AZPHEWAS_REGIME_ROWWISE_CSV,
        AZPHEWAS_GENE_TARGET_POPULATION_SUMMARY_JSON,
        AZPHEWAS_CLINGEN_ANCHOR_PANEL_JSON,
        AZPHEWAS_VCEP_TIER_CONSEQUENCES_JSON,


rule decompose_azphewas_regimes:
    input:
        binary_csvs=AZPHEWAS_REGIME_BINARY_CSVS,
        bonafide_best_hit=AZPHEWAS_BONAFIDE_BEST_HIT_CSV,
        clingen_curations=AZPHEWAS_CLINGEN_CURATIONS_CSV,
        baseline=AZPHEWAS_REGIME_BASELINE_CSV,
    output:
        jsons=AZPHEWAS_REGIME_JSONS,
        rowwise=AZPHEWAS_REGIME_ROWWISE_CSV,
        population_summary=AZPHEWAS_GENE_TARGET_POPULATION_SUMMARY_JSON,
        anchor_panel=AZPHEWAS_CLINGEN_ANCHOR_PANEL_JSON,
        vcep_consequences=AZPHEWAS_VCEP_TIER_CONSEQUENCES_JSON,
    params:
        input_dir=AZPHEWAS_COLLAPSING_DIR,
        output_dir=AZPHEWAS_REGIME_OUTPUT_DIR,
        genes=" ".join(AZPHEWAS_REGIME_GENES),
    shell:
        "uv run python -m scripts.pipeline.decompose_azphewas_regimes "
        "--input-dir {params.input_dir} "
        "--bonafide-best-hit-csv {input.bonafide_best_hit} "
        "--clingen-curations-csv {input.clingen_curations} "
        "--baseline-csv {input.baseline} "
        "--output-dir {params.output_dir} "
        "--combined-csv {output.rowwise} "
        "--population-summary-json {output.population_summary} "
        "--anchor-panel-json {output.anchor_panel} "
        "--vcep-consequences-json {output.vcep_consequences} "
        "--genes {params.genes}"


rule verify_sweep_integrity:
    output:
        ok=SWEEP_INTEGRITY_OK,
    params:
        manifest=SWEEP_INTEGRITY_MANIFEST,
        source_root=SOURCE_SWEEP_DIR,
    shell:
        "uv run python -m scripts.validators.verify_sweep_integrity "
        "--manifest {params.manifest} "
        "--root {params.source_root} "
        "--strict "
        "--ok-out {output}"


rule stage_run_inputs:
    input:
        sweep_integrity=SWEEP_INTEGRITY_OK,
        structure_config=STRUCTURE_CONFIG,
        reporting_contract=REPORTING_CONTRACT,
        result_registry=RESULT_REGISTRY,
        sweep_csv=SOURCE_SWEEP_GRID,
        sweep_manifest=SOURCE_SWEEP_MANIFEST,
        run_sweep=f"{SOURCE_SWEEP_DIR}/run_sweep.py",
        module_map=FORMAL_MODULE_MAP,
        sections=SECTION_FILES,
        cards=CARD_FILES,
    output:
        STAGED_INPUTS_MANIFEST,
        STAGED_CONFIG,
        STAGED_CONTRACT,
        STAGED_RESULT_REGISTRY,
        STAGED_SWEEP_CSV,
        STAGED_SWEEP_MANIFEST,
        STAGED_RUN_SWEEP,
        STAGED_MODULE_MAP,
        *STAGED_SECTIONS,
        *STAGED_CARDS,
    shell:
        "uv run python -m scripts.pipeline.stage_run_inputs "
        "--run-id {RUN} "
        "--source-sweep-dir {SOURCE_SWEEP_DIR} "
        "--structure-config {input.structure_config} "
        "--reporting-contract {input.reporting_contract} "
        "--result-registry {input.result_registry} "
        "--section-dir manuscript/sections "
        "--module-map {input.module_map} "
        "--cards-dir {FORMAL_CARDS_DIR} "
        "--out-root {RUN_ROOT} "
        "--manifest-out {output[0]}"


rule proof_reference_summary:
    input:
        lean_fingerprint_ok=LEAN_FINGERPRINT_OK,
    output:
        summary_json=FORMAL_SUMMARY_JSON,
        summary_md=FORMAL_SUMMARY_MD,
        ok=FORMAL_OK,
        lake_ok=LAKE_OK,
    params:
        repo=lambda wildcards: config["resolved_proof_repo"] or "",
        env_var=PROOF_REPO_ENVVAR,
        repo_fingerprint=PROOF_REPO_FINGERPRINT,
        skip_build="--skip-build",
    shell:
        "uv run python -m scripts.validators.proof_reference_check "
        "--proof-home '{params.repo}' "
        "--env-var {params.env_var} "
        "--proof-fingerprint {params.repo_fingerprint} "
        "{params.skip_build} "
        "--json-out {output.summary_json} "
        "--md-out {output.summary_md} "
        "--ok-out {output.ok} "
        "--lake-ok-out {output.lake_ok}"


rule verify_lean_fingerprint:
    output:
        ok=LEAN_FINGERPRINT_OK,
    params:
        repo=lambda wildcards: config["resolved_proof_repo"] or "",
        manifest=LEAN_FINGERPRINT_PATH,
        maybe_olean=(
            f"--olean-manifest {LEAN_OLEAN_FINGERPRINT_PATH} --check-olean --strict"
            if PROOFS_REBUILD
            else ""
        ),
        maybe_rebuild="--rebuild" if PROOFS_REBUILD else "",
    shell:
        "uv run python -m scripts.validators.verify_lean_fingerprint "
        "--proof-home '{params.repo}' "
        "--manifest {params.manifest} "
        "{params.maybe_olean} "
        "{params.maybe_rebuild} "
        "--ok-out {output}"


rule theorem_crosswalk:
    input:
        staged=STAGED_INPUTS_MANIFEST,
        cards=STAGED_CARDS,
        module_map=STAGED_MODULE_MAP,
        lean_fingerprint_ok=LEAN_FINGERPRINT_OK,
    output:
        md=THEOREM_CROSSWALK_MD,
        json=THEOREM_CROSSWALK_JSON,
    params:
        repo=lambda wildcards: config["resolved_proof_repo"] or "",
        repo_fingerprint=PROOF_REPO_FINGERPRINT,
    shell:
        "uv run python -m scripts.pipeline.generate_theorem_crosswalk "
        "--proof-home '{params.repo}' "
        "--proof-fingerprint {params.repo_fingerprint} "
        "--module-map {input.module_map} "
        "--cards {INPUTS_DIR}/formal_source/theorem_cards "
        "--md-out {output.md} "
        "--json-out {output.json}"


rule compute_summaries:
    input:
        staged=STAGED_INPUTS_MANIFEST,
        sweep_csv=STAGED_SWEEP_CSV,
        sweep_manifest=STAGED_SWEEP_MANIFEST,
    output:
        DECISION_TABLE_CSV,
        PARAMS_JSON,
        TIER_SUMMARY_JSON,
        NULL_SUMMARY_JSON,
        LR_GEOMETRY_SUMMARY_JSON,
        NET_SUMMARY_JSON,
        REPLICATE_SUMMARY_JSON,
        LEAK_SUMMARY_JSON,
        WORST_SUMMARY_JSON,
    shell:
        "uv run python -m scripts.pipeline.compute_summaries "
        "--sweep-csv {input.sweep_csv} "
        "--sweep-manifest {input.sweep_manifest} "
        "--decision-out {output[0]} "
        "--metrics-dir {METRICS_DIR}"


rule build_quantities:
    input:
        params=PARAMS_JSON,
        tier=TIER_SUMMARY_JSON,
        null=NULL_SUMMARY_JSON,
        lr=LR_GEOMETRY_SUMMARY_JSON,
        net=NET_SUMMARY_JSON,
        replicate=REPLICATE_SUMMARY_JSON,
        leak=LEAK_SUMMARY_JSON,
        worst=WORST_SUMMARY_JSON,
        stage6_signoff=STAGE6_SIGNOFF_JSON,
        stage6_summary=STAGE6_FULL_ATLAS_SUMMARY_JSON,
        stage6_clinical=STAGE6_CLINICAL_CONSEQUENCES_JSON,
        stage9_exact_summary=STAGE9_EXACT_ATLAS_SUMMARY_JSON,
        stage8_input_contract=STAGE8_INPUT_CONTRACT_JSON,
        stage8_summary_manifest=STAGE8_FULL_PANEL_SUMMARY_MANIFEST_JSON,
        stage8_s2_policy=STAGE8_S2_POLICY_JSON,
        stage8_publication_status=STAGE8_PUBLICATION_STATUS_JSON,
    output:
        QUANTITIES_JSON,
    shell:
        "uv run python -m scripts.pipeline.build_quantities "
        "--run-id {RUN} "
        "--params {input.params} "
        "--tier-summary {input.tier} "
        "--null-summary {input.null} "
        "--lr-geometry-summary {input.lr} "
        "--net-summary {input.net} "
        "--replicate-summary {input.replicate} "
        "--leak-summary {input.leak} "
        "--worst-summary {input.worst} "
        "--stage6-signoff {input.stage6_signoff} "
        "--stage6-summary {input.stage6_summary} "
        "--stage6-clinical-consequences {input.stage6_clinical} "
        "--stage9-exact-summary {input.stage9_exact_summary} "
        "--stage8-input-contract {input.stage8_input_contract} "
        "--stage8-summary-manifest {input.stage8_summary_manifest} "
        "--stage8-s2-policy {input.stage8_s2_policy} "
        "--stage8-publication-status {input.stage8_publication_status} "
        "--out {output}"


rule build_manifests:
    input:
        structure=STAGED_CONFIG,
        contract=STAGED_CONTRACT,
        result_registry=STAGED_RESULT_REGISTRY,
        quantities=QUANTITIES_JSON,
    output:
        DOCUMENT_MANIFEST_JSON,
        VISUAL_MANIFEST_JSON,
        *FIGURE_MANIFESTS,
        *SECTION_MANIFESTS,
    shell:
        "uv run python -m scripts.pipeline.build_manifests "
        "--structure-config {input.structure} "
        "--reporting-contract {input.contract} "
        "--result-registry {input.result_registry} "
        "--quantities {input.quantities} "
        "--reporter-root {REPORTER_DIR}"


rule render_figure:
    input:
        manifest=f"{REPORTER_DIR}/manifests/{{stem}}.json",
        sweep_csv=STAGED_SWEEP_CSV,
        decision_csv=DECISION_TABLE_CSV,
        run_sweep=STAGED_RUN_SWEEP,
        replicate_summary=REPLICATE_SUMMARY_JSON,
    output:
        png=f"{FIGURES_DIR}/{{stem}}.png",
        meta=f"{FIGURES_DIR}/{{stem}}.render.json",
    shell:
        "uv run python -m scripts.pipeline.render_figure "
        "--manifest {input.manifest} "
        "--sweep-csv {input.sweep_csv} "
        "--decision-csv {input.decision_csv} "
        "--run-sweep {input.run_sweep} "
        "--replicate-summary {input.replicate_summary} "
        "--out-png {output.png} "
        "--out-meta {output.meta}"


rule emit_legend:
    input:
        manifest=f"{REPORTER_DIR}/manifests/{{stem}}.json",
        quantities=QUANTITIES_JSON,
    output:
        f"{REPORTER_DIR}/legends/{{stem}}.json",
    shell:
        "uv run python -m scripts.pipeline.emit_legends "
        "--manifest {input.manifest} "
        "--quantities {input.quantities} "
        "--out {output}"


rule emit_section:
    input:
        manifest=f"{REPORTER_DIR}/section_manifests/{{section_id}}.json",
        quantities=QUANTITIES_JSON,
    output:
        f"{REPORTER_DIR}/sections/{{section_id}}.json",
    shell:
        "uv run python -m scripts.pipeline.emit_sections "
        "--section-manifest {input.manifest} "
        "--quantities {input.quantities} "
        "--out {output}"


rule emit_visual_abstract:
    input:
        manifest=VISUAL_MANIFEST_JSON,
        quantities=QUANTITIES_JSON,
    output:
        VISUAL_JSON,
    shell:
        "uv run python -m scripts.pipeline.emit_visual_abstract "
        "--visual-manifest {input.manifest} "
        "--quantities {input.quantities} "
        "--out {output}"


rule emit_assertions:
    input:
        quantities=QUANTITIES_JSON,
        document_manifest=DOCUMENT_MANIFEST_JSON,
        visual=VISUAL_JSON,
        figure_manifests=FIGURE_MANIFESTS,
        figure_metas=FIGURE_METAS,
        legends=LEGEND_JSONS,
        sections=SECTION_JSONS,
    output:
        ASSERTIONS_JSONL,
    shell:
        "uv run python -m scripts.pipeline.emit_assertions "
        "--run-id {RUN} "
        "--quantities {input.quantities} "
        "--document-manifest {input.document_manifest} "
        "--visual-abstract {input.visual} "
        "--figure-manifests {input.figure_manifests} "
        "--figure-metas {input.figure_metas} "
        "--legends {input.legends} "
        "--sections {input.sections} "
        "--out {output}"


rule render_document:
    input:
        document_manifest=DOCUMENT_MANIFEST_JSON,
        visual=VISUAL_JSON,
        proof_summary=FORMAL_SUMMARY_JSON,
        crosswalk=THEOREM_CROSSWALK_JSON,
        sections=SECTION_JSONS,
        figure_manifests=FIGURE_MANIFESTS,
        figure_metas=FIGURE_METAS,
        legends=LEGEND_JSONS,
    output:
        WALKTHROUGH_HTML,
    shell:
        "uv run python -m scripts.pipeline.render_document "
        "--document-manifest {input.document_manifest} "
        "--visual-abstract {input.visual} "
        "--proof-summary {input.proof_summary} "
        "--crosswalk {input.crosswalk} "
        "--section-jsons {input.sections} "
        "--figure-manifests {input.figure_manifests} "
        "--figure-metas {input.figure_metas} "
        "--legends {input.legends} "
        "--out {output}"


rule compose_docx:
    input:
        document_manifest=DOCUMENT_MANIFEST_JSON,
        visual_manifest=VISUAL_MANIFEST_JSON,
        visual=VISUAL_JSON,
        proof_summary=FORMAL_SUMMARY_JSON,
        proof_summary_md=FORMAL_SUMMARY_MD,
        crosswalk_json=THEOREM_CROSSWALK_JSON,
        crosswalk_md=THEOREM_CROSSWALK_MD,
        sections=SECTION_JSONS,
        figure_manifests=FIGURE_MANIFESTS,
        figure_metas=FIGURE_METAS,
        legends=LEGEND_JSONS,
    output:
        DOCX_PANDOC_MD,
        DOCX_OUT,
    params:
        reference_docx=config["document"]["reference_docx"],
        out_md=DOCX_PANDOC_MD,
        out_docx=DOCX_OUT,
    shell:
        "uv run python -m scripts.pipeline.compose_docx "
        "--run-root {RUN_ROOT} "
        "--document-manifest {input.document_manifest} "
        "--visual-manifest {input.visual_manifest} "
        "--visual-abstract {input.visual} "
        "--proof-summary-json {input.proof_summary} "
        "--proof-summary-md {input.proof_summary_md} "
        "--crosswalk-json {input.crosswalk_json} "
        "--crosswalk-md {input.crosswalk_md} "
        "--sections {input.sections} "
        "--figure-manifests {input.figure_manifests} "
        "--figure-metas {input.figure_metas} "
        "--legends {input.legends} "
        "--out-markdown {params.out_md} "
        "--out-docx {params.out_docx} "
        "--reference-docx {params.reference_docx}"


rule validate_document:
    input:
        html=WALKTHROUGH_HTML,
        assertions=ASSERTIONS_JSONL,
        quantities=QUANTITIES_JSON,
        document_manifest=DOCUMENT_MANIFEST_JSON,
        visual_manifest=VISUAL_MANIFEST_JSON,
        visual=VISUAL_JSON,
        sections=SECTION_JSONS,
        section_manifests=SECTION_MANIFESTS,
        figure_metas=FIGURE_METAS,
        figure_manifests=FIGURE_MANIFESTS,
        legends=LEGEND_JSONS,
        crosswalk=THEOREM_CROSSWALK_JSON,
    output:
        VALIDATION_JSON,
    shell:
        "uv run python -m scripts.validators.validate_document "
        "--html {input.html} "
        "--assertions {input.assertions} "
        "--quantities {input.quantities} "
        "--document-manifest {input.document_manifest} "
        "--visual-manifest {input.visual_manifest} "
        "--visual-abstract {input.visual} "
        "--sections {input.sections} "
        "--section-manifests {input.section_manifests} "
        "--figure-metas {input.figure_metas} "
        "--figure-manifests {input.figure_manifests} "
        "--legends {input.legends} "
        "--crosswalk {input.crosswalk} "
        "--out {output}"


rule signoff:
    input:
        validation=VALIDATION_JSON,
        stray_digits=STRAY_DIGITS_REPORT_JSON,
    output:
        SIGNOFF_JSON,
    shell:
        "uv run python -m scripts.validators.signoff_run "
        "--validation {input.validation} "
        "--stray-digits {input.stray_digits} "
        "--out {output}"


rule validate_notebook_refs:
    input:
        html=WALKTHROUGH_HTML,
        validation=VALIDATION_JSON,
        notebook_outputs=NOTEBOOK_OUTPUTS,
        notebook_refs=NOTEBOOK_REFS,
    output:
        STRAY_DIGITS_REPORT_JSON,
    shell:
        "uv run python -m scripts.validators.validate_notebook_refs "
        "--run-root {RUN_ROOT} "
        "--html {input.html} "
        "--strict "
        "--out {output}"


rule run_notebooks:
    input:
        quantities=QUANTITIES_JSON,
        sections=SECTION_JSONS,
        figures=FIGURE_PNGS,
        notebooks=NOTEBOOK_SCRIPTS,
    output:
        notebook_outputs=NOTEBOOK_OUTPUTS,
        notebook_refs=NOTEBOOK_REFS,
    shell:
        "uv run python -m scripts.run_notebooks --run-id {RUN}"
