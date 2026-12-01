RUN_ID ?= contract-check
FORCE ?= 0
PROMOTE ?= 0
CLINICAL_DRY_RUN ?= 0
SNAKEMAKE_FLAGS ?= --cores 1 --config run_id=$(RUN_ID) --forceall
SNK = uv run --extra dev snakemake $(SNAKEMAKE_FLAGS)
CLINICAL_SNAKEMAKE_FLAGS := --cores 1 --config run_id=$(RUN_ID)
ifeq ($(CLINICAL_DRY_RUN),1)
CLINICAL_SNAKEMAKE_FLAGS += --dry-run
endif

SWEEP_MANIFEST ?= artifacts/source/sweep_integrity.json
SWEEP_ROOT ?= artifacts/source/sweeps/clare_refute_sweep_v1
LEAN_MANIFEST ?= formal/migration435/source-fingerprint.json
LEAN_OLEAN_MANIFEST ?= formal/lean_olean_fingerprint.json

RUN_ROOT := runs/$(RUN_ID)
STAGE7_REVIEW_ROOT ?= runs/stage7-analysis-review
STAGE7_BUILD_ROOT ?= runs/stage7-analysis-package
STAGE9_RESULT_ROOT ?= runs/stage9-result-crosscheck
STAGE9_MANUSCRIPT_ROOT ?= runs/stage9-manuscript-checks
STAGE9_FIGURE_STYLE_ROOT ?= runs/stage9-figure-style-check
STAGE9_EXACT_ATLAS_ROOT ?= runs/stage9-exact-threshold-atlas
STAGE9_VERSION_ROOT ?= $(STAGE9_MANUSCRIPT_ROOT)/versions
EXACT_ATLAS_FIGURE_MANIFESTS ?=
TARGET ?= DEFAULT
MEDRXIV_MAIN_PDF ?=
MEDRXIV_SUPPLEMENT_PDF ?=
TERMINOLOGY_PYTHON ?= .venv/bin/python
TERMINOLOGY_ARGS ?=
RELEASE_PROFILE ?= private
ifeq ($(RELEASE_PROFILE),public)
RELEASE_CHECK_OUT ?= ../ps4lr-release-candidate-public.json
else
RELEASE_CHECK_OUT ?= release/verification/release_candidate_private.json
endif
EMPIRICAL_PROVENANCE_ATTESTATION ?= runs/stage8-panel32/audit/empirical_provenance_private.json
EMPIRICAL_PROVENANCE_OUT ?= $(EMPIRICAL_PROVENANCE_ATTESTATION)
STAGE8_CONFIG ?= config/stage8/pipeline.yaml
STAGE8_STEPS ?= all
STAGE8_RUN ?=
REPRODUCE_SCRIPT := scripts/reproduce.sh
.PHONY: terminology-check

SWEEP_PROMOTE_FLAG :=
ifeq ($(PROMOTE),1)
SWEEP_PROMOTE_FLAG := --promote
endif
STAGE8_RUN_FLAG :=
ifneq ($(strip $(STAGE8_RUN)),)
STAGE8_RUN_FLAG := --run $(STAGE8_RUN)
endif

.PHONY: reproduce reproduce-full companion-derivation medrxiv-candidate medrxiv-release-check results review-walkthrough analysis-package-build stage9a-result-crosscheck stage9b-figure-package stage9b-manuscript-sync-tables stage9b-manuscript-checks stage9b-manuscript-signoffs stage9c-manuscript-export stage9d-visual-abstract stage9e-render-main-figures stage9e-figure-style-check stage9f-exact-threshold-atlas stage9f-supplementary-exact-figures exact-atlas-provenance-check stage9g-manuscript-versions stage8-panel32 stage8-list-runs stage8-target-policy-invariant stage8-endpoint-decomposition stage8-beta-tail-oracle empirical-provenance-check release-candidate-check rebuild-proofs verify-integrity release-hygiene regenerate-sweep run-notebooks clinical-analysis clinical-acquisition test clean check-paths help

reproduce:
	@bash $(REPRODUCE_SCRIPT) --run-id $(RUN_ID)

reproduce-full:
	@if [ "$(FORCE)" != "1" ]; then \
		echo "[make] refusing reproduce-full without FORCE=1"; \
		echo "[make] rerun explicitly as: make reproduce-full FORCE=1"; \
		exit 2; \
	fi
	@FORCE=1 bash $(REPRODUCE_SCRIPT) --run-id $(RUN_ID) --full

companion-derivation:
	@if [ "$(FORCE)" != "1" ]; then \
		echo "[make] refusing optional companion derivation without FORCE=1"; \
		echo "[make] rerun explicitly as: make companion-derivation FORCE=1"; \
		exit 2; \
	fi
	@$(SNK) companion_derivation

results:
	@echo "Canonical outputs for run-id=$(RUN_ID):"
	@echo "  Review HTML:        $(RUN_ROOT)/document/walkthrough.html"
	@echo "  Review DOCX:        $(RUN_ROOT)/document/analysis_package.docx"
	@echo "  Signoff:            $(RUN_ROOT)/audit/signoff.json"
	@echo "  Validation:         $(RUN_ROOT)/audit/validation.json"
	@echo "  Stray-digits:       $(RUN_ROOT)/audit/stray_digits_report.json"
	@echo "  Quantities:         $(RUN_ROOT)/quantities/quantities.json"
	@echo "  Assertions:         $(RUN_ROOT)/reporter/assertions.jsonl"
	@echo "  Result registry:    $(RUN_ROOT)/inputs/config/result_registry.yaml"
	@echo "  Stage 9A signoff:   $(STAGE9_RESULT_ROOT)/audit/signoff.json"
	@echo "  Stage 9B signoff:   $(STAGE9_MANUSCRIPT_ROOT)/audit/signoff.json"
	@echo "  Manuscript DOCX:    $(STAGE9_MANUSCRIPT_ROOT)/document/main_manuscript.docx"
	@echo "  Supplement DOCX:    $(STAGE9_MANUSCRIPT_ROOT)/document/supplementary_material.docx"
	@echo "  Combined DOCX:      $(STAGE9_MANUSCRIPT_ROOT)/document/combined_manuscript_with_supplement.docx"
	@echo "  Versioned bundles:  $(STAGE9_VERSION_ROOT)/"
	@echo "  Manuscript figures: manuscript/figures/"
	@echo "  Figures:            $(RUN_ROOT)/figures/"
	@echo "  Section payloads:   $(RUN_ROOT)/reporter/sections/"
	@echo "  Notebook outputs:   $(RUN_ROOT)/reporter/notebook_outputs/"
	@echo "  Theorem crosswalk:  $(RUN_ROOT)/inputs/formal/theorem_crosswalk.md"
	@echo ""
	@echo "Optional companion derivations: make companion-derivation FORCE=1"
	@echo "See RESULTS.md for the full map."

review-walkthrough:
	@echo "[make] build Stage 7A deterministic analytical evidence review walkthrough"
	@uv run python -m scripts.pipeline.build_stage7_review \
		--out-root $(STAGE7_REVIEW_ROOT)
	@echo "[make] Stage 7A review walkthrough: $(STAGE7_REVIEW_ROOT)/document/walkthrough.html"

analysis-package-build:
	@echo "[make] Stage 7B analytical package build is gated on manual Stage 7A signoff"
	@uv run python -m scripts.pipeline.check_stage7a_signoff \
		--review-root $(STAGE7_REVIEW_ROOT)
	@uv run python -m scripts.pipeline.build_stage7_manuscript \
		--review-root $(STAGE7_REVIEW_ROOT) \
		--source-run-root $(RUN_ROOT) \
		--out-root $(STAGE7_BUILD_ROOT)
	@echo "[make] Stage 7B analytical package build: $(STAGE7_BUILD_ROOT)/document/analysis_package.html"

stage9a-result-crosscheck:
	@echo "[make] run Stage 9A result-first representation crosscheck"
	@uv run python -m scripts.pipeline.stage9a_result_crosscheck \
		--run-root $(RUN_ROOT) \
		--result-registry config/result_registry.yaml \
		--out-root $(STAGE9_RESULT_ROOT)
	@echo "[make] Stage 9A result crosscheck: $(STAGE9_RESULT_ROOT)/audit/signoff.json"

stage9b-figure-package:
	@echo "[make] package manuscript-facing figures"
	@uv run python -m scripts.pipeline.package_manuscript_figures \
		--manifest manuscript/manuscript_manifest.yaml \
		--out manuscript/figures/figure_package_manifest.json
	@echo "[make] Manuscript figure package: manuscript/figures/figure_package_manifest.json"

stage9f-supplementary-exact-figures:
	@echo "[make] render exact-atlas supplementary figures"
	@uv run python -m scripts.pipeline.render_supplementary_exact_figures \
		--exact-atlas $(STAGE9_EXACT_ATLAS_ROOT)/exact/full_exact.csv \
		--output-root manuscript/figures/supplement_exact_v1
	@$(MAKE) exact-atlas-provenance-check \
		EXACT_ATLAS_FIGURE_MANIFESTS="manuscript/figures/supplement_exact_v1/supplementary_exact_figures.render.json"
	@echo "[make] Exact supplementary figures: manuscript/figures/supplement_exact_v1"

stage9b-manuscript-sync-tables:
	@echo "[make] regenerate and synchronize manuscript-facing tables"
	@uv run python -m scripts.pipeline.stage9b_manuscript_checks \
		--manifest manuscript/manuscript_manifest.yaml \
		--out-root $(STAGE9_MANUSCRIPT_ROOT) \
		--tables-only
	@uv run python -m scripts.pipeline.sync_manuscript_tables \
		--table-root $(STAGE9_MANUSCRIPT_ROOT)/tables
	@echo "[make] Manuscript tables synchronized from $(STAGE9_MANUSCRIPT_ROOT)/tables"

stage9b-manuscript-checks: stage9b-figure-package
	@echo "[make] run Stage 9B manuscript-facing assembly checks"
	@uv run python -m scripts.pipeline.stage9b_manuscript_checks \
		--manifest manuscript/manuscript_manifest.yaml \
		--versions-manifest manuscript/manuscript_versions.yaml \
		--out-root $(STAGE9_MANUSCRIPT_ROOT) \
		--target $(TARGET)
	@echo "[make] Stage 9B manuscript checks: $(STAGE9_MANUSCRIPT_ROOT)/audit/signoff.json"

stage9b-manuscript-signoffs: stage9b-figure-package
	@echo "[make] persist Stage 9B DEFAULT/JCE/MEDRXIV signoffs"
	@uv run python -m scripts.pipeline.stage9b_manuscript_checks \
		--manifest manuscript/manuscript_manifest.yaml \
		--versions-manifest manuscript/manuscript_versions.yaml \
		--out-root $(STAGE9_MANUSCRIPT_ROOT) \
		--target DEFAULT
	@uv run python -m scripts.pipeline.stage9b_manuscript_checks \
		--manifest manuscript/manuscript_manifest.yaml \
		--versions-manifest manuscript/manuscript_versions.yaml \
		--out-root $(STAGE9_MANUSCRIPT_ROOT) \
		--target JCE
	@uv run python -m scripts.pipeline.stage9b_manuscript_checks \
		--manifest manuscript/manuscript_manifest.yaml \
		--versions-manifest manuscript/manuscript_versions.yaml \
		--out-root $(STAGE9_MANUSCRIPT_ROOT) \
		--target MEDRXIV
	@echo "[make] Stage 9B target signoffs: $(STAGE9_MANUSCRIPT_ROOT)/default/audit/signoff.json $(STAGE9_MANUSCRIPT_ROOT)/jce/audit/signoff.json $(STAGE9_MANUSCRIPT_ROOT)/medrxiv/audit/signoff.json"

stage9c-manuscript-export: stage9b-manuscript-checks
	@echo "[make] export manuscript and supplement with pandoc"
	@uv run python -m scripts.pipeline.export_manuscript_pandoc \
		--manifest manuscript/manuscript_manifest.yaml \
		--out-root $(STAGE9_MANUSCRIPT_ROOT)/document
	@echo "[make] Stage 9C manuscript exports: $(STAGE9_MANUSCRIPT_ROOT)/document/"

stage9d-visual-abstract:
	@echo "[make] render visual abstract image"
	@uv run python -m scripts.pipeline.render_visual_abstract \
		--out-root manuscript/figures/visual_abstract
	@echo "[make] Visual abstract: manuscript/figures/visual_abstract/visual_abstract.png"

stage9e-render-main-figures:
	@echo "[make] render the main figure source pack from current release inputs"
	@uv run python -m scripts.pipeline.render_main_figure_redesigns \
		--out manuscript/figures/main_redesign_v2

stage9e-figure-style-check: stage9e-render-main-figures
	@echo "[make] run Stage 9E main-figure style checks"
	@uv run python -m scripts.pipeline.stage9e_figure_style_check \
		--figure-dir manuscript/figures/main_redesign_v2 \
		--renderer scripts/pipeline/render_main_figure_redesigns.py \
		--style-guide manuscript/figure_style_guide.md \
		--out $(STAGE9_FIGURE_STYLE_ROOT)/audit/signoff.json
	@echo "[make] Stage 9E figure style check: $(STAGE9_FIGURE_STYLE_ROOT)/audit/signoff.json"

stage9f-exact-threshold-atlas:
	@echo "[make] build deterministic exact atlas under the manuscript threshold convention"
	@mkdir -p $(STAGE9_EXACT_ATLAS_ROOT)/exact $(STAGE9_EXACT_ATLAS_ROOT)/audit
	@uv run python -m scripts.heavy.failure_atlas_exact \
		--plan-csv runs/stage6-failure-atlas/plan/full_cells.csv \
		--out-csv $(STAGE9_EXACT_ATLAS_ROOT)/exact/full_exact.csv \
		--manifest-out $(STAGE9_EXACT_ATLAS_ROOT)/exact/full_exact_manifest.json
	@uv run python -m scripts.heavy.validate_failure_atlas \
		--exact-csv $(STAGE9_EXACT_ATLAS_ROOT)/exact/full_exact.csv \
		--out-json $(STAGE9_EXACT_ATLAS_ROOT)/audit/validation.json
	@uv run python -m scripts.heavy.summarize_failure_atlas \
		--exact-csv $(STAGE9_EXACT_ATLAS_ROOT)/exact/full_exact.csv \
		--exact-manifest $(STAGE9_EXACT_ATLAS_ROOT)/exact/full_exact_manifest.json \
		--validation-json $(STAGE9_EXACT_ATLAS_ROOT)/audit/validation.json \
		--out-json $(STAGE9_EXACT_ATLAS_ROOT)/audit/summary.json \
		--top-n 20
	@$(MAKE) exact-atlas-provenance-check
	@echo "[make] Exact-threshold atlas: $(STAGE9_EXACT_ATLAS_ROOT)/audit/summary.json"

exact-atlas-provenance-check:
	@uv run python -m scripts.validators.verify_exact_atlas_provenance \
		--exact-csv $(STAGE9_EXACT_ATLAS_ROOT)/exact/full_exact.csv \
		--exact-manifest $(STAGE9_EXACT_ATLAS_ROOT)/exact/full_exact_manifest.json \
		--validation-json $(STAGE9_EXACT_ATLAS_ROOT)/audit/validation.json \
		--summary-json $(STAGE9_EXACT_ATLAS_ROOT)/audit/summary.json \
		$(foreach manifest,$(EXACT_ATLAS_FIGURE_MANIFESTS),--figure-manifest $(manifest)) \
		$(if $(EXACT_ATLAS_QUANTITIES_JSON),--quantities-json $(EXACT_ATLAS_QUANTITIES_JSON)) \
		--out $(STAGE9_EXACT_ATLAS_ROOT)/audit/provenance.json

stage9g-manuscript-versions: stage9b-figure-package
	@echo "[make] validate and export full technical, medRxiv, and JCE manuscript versions"
	@uv run python -m scripts.pipeline.build_manuscript_versions \
		--versions-manifest manuscript/manuscript_versions.yaml \
		--out-root $(STAGE9_VERSION_ROOT)
	@echo "[make] Versioned manuscript bundles: $(STAGE9_VERSION_ROOT)/"

medrxiv-candidate: reproduce
	@$(MAKE) medrxiv-documents

.PHONY: medrxiv-documents
medrxiv-documents:
	@$(MAKE) stage9b-figure-package
	@echo "[make] validate and export the medRxiv candidate DOCX bundle"
	@uv run python -m scripts.pipeline.stage9b_manuscript_checks \
		--manifest manuscript/manuscript_manifest.yaml \
		--versions-manifest manuscript/manuscript_versions.yaml \
		--out-root $(STAGE9_MANUSCRIPT_ROOT) \
		--target MEDRXIV
	@uv run python -m scripts.pipeline.export_manuscript_pandoc \
		--manifest manuscript/manuscript_manifest.yaml \
		--out-root $(STAGE9_VERSION_ROOT)/medrxiv/document \
		--main-source manuscript/versions/medrxiv/main_manuscript.md \
		--supplement-source manuscript/supplementary/supplementary_material.md \
		--admin-source manuscript/versions/medrxiv/submission_metadata.md
	@echo "[make] Convert paired DOCXs with scripts.pipeline.export_manuscript_pdf (LibreOffice); see REPRODUCE.md for the exact command and optional Word route"

medrxiv-release-check: medrxiv-candidate
	@if [ -z "$(MEDRXIV_MAIN_PDF)" ] || [ -z "$(MEDRXIV_SUPPLEMENT_PDF)" ]; then \
		echo "[make] MEDRXIV_MAIN_PDF and MEDRXIV_SUPPLEMENT_PDF are required"; \
		echo "[make] rerun as: make medrxiv-release-check MEDRXIV_MAIN_PDF=/absolute/path/main.pdf MEDRXIV_SUPPLEMENT_PDF=/absolute/path/supplement.pdf"; \
		exit 2; \
	fi
	@uv run python -m scripts.validators.validate_medrxiv_pdf \
		--main-pdf "$(MEDRXIV_MAIN_PDF)" \
		--supplement-pdf "$(MEDRXIV_SUPPLEMENT_PDF)" \
		--out release/medrxiv/audit/medrxiv_pdf_validation.json
	@uv run python -m scripts.pipeline.stage9b_manuscript_checks \
		--manifest manuscript/manuscript_manifest.yaml \
		--versions-manifest manuscript/manuscript_versions.yaml \
		--out-root $(STAGE9_MANUSCRIPT_ROOT) \
		--main-source manuscript/versions/medrxiv/main_manuscript.md \
		--supplement-source manuscript/supplementary/supplementary_material.md \
		--target RELEASE

stage8-panel32:
	@echo "[make] run Stage 8 panel32 pipeline from $(STAGE8_CONFIG)"
	@uv run python -m scripts.heavy.stage8.run_stage8_pipeline \
		--config $(STAGE8_CONFIG) \
		--steps $(STAGE8_STEPS) \
		$(STAGE8_RUN_FLAG)

stage8-list-runs:
	@uv run python -m scripts.heavy.stage8.run_stage8_pipeline \
		--config $(STAGE8_CONFIG) \
		--list-runs

stage8-target-policy-invariant:
	@echo "[make] run Stage 8 target-policy invariant audit"
	@uv run python -m scripts.validators.stage8_target_policy_invariant \
		--stage8-root runs/stage8-panel32 \
		--out runs/stage8-panel32/audit/target_policy_invariant.json
	@echo "[make] Stage 8 target-policy invariant audit: runs/stage8-panel32/audit/target_policy_invariant.json"

stage8-endpoint-decomposition:
	@echo "[make] run Stage 8 four-way endpoint decomposition audit"
	@uv run python -m scripts.validators.stage8_endpoint_decomposition \
		--stage8-root runs/stage8-panel32 \
		--out runs/stage8-panel32/audit/endpoint_decomposition.json \
		--rows-out runs/stage8-panel32/audit/endpoint_decomposition_rows.csv
	@echo "[make] Stage 8 endpoint decomposition audit: runs/stage8-panel32/audit/endpoint_decomposition.json"

stage8-beta-tail-oracle:
	@echo "[make] run Stage 8 beta-tail oracle audit"
	@uv run python -m scripts.validators.beta_tail_oracle \
		--stage8-root runs/stage8-panel32 \
		--out runs/stage8-panel32/audit/beta_tail_oracle.json
	@echo "[make] Stage 8 beta-tail oracle audit: runs/stage8-panel32/audit/beta_tail_oracle.json"

empirical-provenance-check:
	@if [ "$(RELEASE_PROFILE)" != "private" ] && [ "$(RELEASE_PROFILE)" != "public" ]; then \
		echo "[make] RELEASE_PROFILE must be private or public"; \
		exit 2; \
	fi
	@uv run python -m scripts.validators.empirical_provenance \
		--profile $(RELEASE_PROFILE) \
		--stage8-root runs/stage8-panel32 \
		--attestation $(EMPIRICAL_PROVENANCE_ATTESTATION) \
		--out $(EMPIRICAL_PROVENANCE_OUT)

release-candidate-check:
	@if [ "$(FORCE)" != "1" ]; then \
		echo "[make] refusing release-candidate-check without FORCE=1"; \
		echo "[make] rerun explicitly with FORCE=1 RELEASE_PROFILE=private|public and both PDF paths"; \
		exit 2; \
	fi
	@if [ "$(RELEASE_PROFILE)" != "private" ] && [ "$(RELEASE_PROFILE)" != "public" ]; then \
		echo "[make] RELEASE_PROFILE must be private or public"; \
		exit 2; \
	fi
	@if [ -z "$(MEDRXIV_MAIN_PDF)" ] || [ -z "$(MEDRXIV_SUPPLEMENT_PDF)" ]; then \
		echo "[make] MEDRXIV_MAIN_PDF and MEDRXIV_SUPPLEMENT_PDF are required"; \
		exit 2; \
	fi
	@uv run python -m scripts.validators.release_candidate_check \
		--profile $(RELEASE_PROFILE) \
		$(if $(filter public,$(RELEASE_PROFILE)),--frozen-publication-assets) \
		--main-pdf "$(MEDRXIV_MAIN_PDF)" \
		--supplement-pdf "$(MEDRXIV_SUPPLEMENT_PDF)" \
		--out "$(RELEASE_CHECK_OUT)"

rebuild-proofs:
	@if [ "$(FORCE)" != "1" ]; then \
		echo "[make] refusing rebuild-proofs without FORCE=1"; \
		echo "[make] rerun explicitly as: make rebuild-proofs FORCE=1"; \
		exit 2; \
	fi
	@echo "[make] rebuild Lean proof home and verify fingerprint"
	@mkdir -p $(RUN_ROOT)/audit
	@uv run python -m scripts.validators.verify_lean_fingerprint \
		--proof-home formal/lean \
		--manifest $(LEAN_MANIFEST) \
		--olean-manifest $(LEAN_OLEAN_MANIFEST) \
		--check-olean \
		--strict \
		--rebuild \
		--ok-out $(RUN_ROOT)/audit/lean_rebuild.ok

run-notebooks:
	@uv run python scripts/run_notebooks.py --run-id $(RUN_ID)

clinical-analysis:
	@uv run --extra dev snakemake -s workflow/clinical_analysis/Snakefile $(CLINICAL_SNAKEMAKE_FLAGS)

clinical-acquisition:
	@uv run --extra dev snakemake -s workflow/clinical_analysis/Snakefile $(CLINICAL_SNAKEMAKE_FLAGS) acquisition

verify-integrity:
	@echo "[make] verify sweep integrity"
	@uv run python -m scripts.validators.verify_sweep_integrity \
		--manifest $(SWEEP_MANIFEST) \
		--root $(SWEEP_ROOT) \
		--strict
	@echo "[make] verify lean source fingerprint"
	@uv run python -m scripts.validators.verify_lean_fingerprint \
		--proof-home formal/lean \
		--manifest $(LEAN_MANIFEST)
	@echo "[make] compiled Lean artifact verification is explicit: make rebuild-proofs FORCE=1"

release-hygiene:
	@echo "[make] run public-release hygiene checks"
	@uv run python -m scripts.validators.release_hygiene \
		--path runs/contract-check/document/analysis_package.pandoc.md \
		--path runs/stage8-panel32 \
		--require-license-metadata \
		--out runs/release-hygiene/audit/release_hygiene.json

regenerate-sweep:
	@if [ "$(PROMOTE)" = "1" ] && [ "$(FORCE)" != "1" ]; then \
		echo "[make] refusing mutating sweep promotion without FORCE=1"; \
		echo "[make] verify without mutation: make regenerate-sweep"; \
		echo "[make] promote explicitly as: make regenerate-sweep PROMOTE=1 FORCE=1"; \
		exit 2; \
	fi
	@echo "[make] verify frozen sweep regeneration in scratch"
	@uv run python -m scripts.heavy.regenerate_sweep \
		--manifest $(SWEEP_MANIFEST) \
		--source-root $(SWEEP_ROOT) \
		$(SWEEP_PROMOTE_FLAG)

test:
	@uv run pytest tests/ -v

clean:
	@echo "[make] remove run root $(RUN_ROOT) and workflow metadata"
	@rm -rf $(RUN_ROOT) .snakemake

check-paths:
	@test -d $(SWEEP_ROOT) || (echo "Missing sweep source root: $(SWEEP_ROOT)" && exit 1)
	@test -f $(SWEEP_MANIFEST) || (echo "Missing sweep manifest: $(SWEEP_MANIFEST)" && exit 1)
	@test -f $(LEAN_MANIFEST) || (echo "Missing lean manifest: $(LEAN_MANIFEST)" && exit 1)

help:
	@echo "Targets:"
	@echo "  reproduce         - frozen-input build, including rendered section notebooks"
	@echo "  companion-derivation - optional large AZ PheWAS regime decomposition; requires FORCE=1 and external inputs"
	@echo "  medrxiv-candidate  - validate and export separate main and supplementary medRxiv candidate DOCX files"
	@echo "  medrxiv-release-check - validate explicit tagged main/supplement PDFs and run the strict release gate"
	@echo "  results           - print canonical output paths for the current run-id"
	@echo "  review-walkthrough - build Stage 7A deterministic HTML review package"
	@echo "  analysis-package-build - gated Stage 7B analytical package build entry point"
	@echo "  stage9a-result-crosscheck - verify result IDs across quantities and representations"
	@echo "  stage9b-figure-package - package manuscript-facing main and supplementary figures"
	@echo "  stage9b-manuscript-sync-tables - regenerate and embed exact manuscript-facing tables"
	@echo "  stage9b-manuscript-checks - package figures and verify manuscript placement, terminology, callouts, citations, declarations, generated tables, and figure outputs; use TARGET=JCE, TARGET=MEDRXIV, or TARGET=RELEASE for stricter modes"
	@echo "  stage9b-manuscript-signoffs - persist DEFAULT/JCE/MEDRXIV Stage 9B signoffs"
	@echo "  stage9c-manuscript-export - export main, supplement, and combined main+supplement DOCX/HTML with pandoc"
	@echo "  stage9d-visual-abstract - render the final visual abstract PNG/PDF from the locked LR-axis spec"
	@echo "  stage9e-figure-style-check - verify proposed main_redesign_v2 figures against the tracked style guide"
	@echo "  stage9f-supplementary-exact-figures - render supplementary Figures S2-S4 from the exact-power atlas"
	@echo "  stage9f-exact-threshold-atlas - build and validate the deterministic 2,100-cell atlas under exact powers of 2.08"
	@echo "  stage9g-manuscript-versions - validate and Pandoc-export the full technical, medRxiv, and JCE manuscripts with the shared supplement"
	@echo "  stage8-panel32    - rerun Stage 8 panel32 prepare/audit/scoring from config"
	@echo "  stage8-list-runs  - list Stage 8 configured scoring runs"
	@echo "  stage8-target-policy-invariant - audit Stage 8 same-target policy replay"
	@echo "  stage8-endpoint-decomposition - audit Stage 8 four-way endpoint decomposition"
	@echo "  stage8-beta-tail-oracle - audit Stage 8 beta-tail clipping against log-space tails"
	@echo "  empirical-provenance-check - private replay or public attestation verification (RELEASE_PROFILE=private|public)"
	@echo "  release-candidate-check - authoritative PDF, rebuild, provenance, hygiene, and regression gate; FORCE=1 required"
	@echo "  reproduce-full    - gated full pipeline; requires FORCE=1"
	@echo "  rebuild-proofs    - rebuild Lean proof home and verify .olean fingerprints; requires FORCE=1"
	@echo "  release-hygiene   - check export JSON, local paths, and license metadata"
	@echo "  run-notebooks     - refresh rendered section notebooks and notebook_refs"
	@echo "  clinical-analysis - run clinical-analysis stages from frozen source root"
	@echo "  clinical-acquisition - run A00-A05 acquisition/freeze DAG"
	@echo "  verify-integrity  - verify frozen input and Lean source fingerprints"
	@echo "  regenerate-sweep  - scratch rerun and manifest parity check; PROMOTE=1 FORCE=1 to mutate"
	@echo "  test              - run pytest suite"
	@echo "  clean             - remove runs/$(RUN_ID) and .snakemake"

terminology-check:
	$(TERMINOLOGY_PYTHON) -m scripts.validators.terminology_check $(TERMINOLOGY_ARGS)
