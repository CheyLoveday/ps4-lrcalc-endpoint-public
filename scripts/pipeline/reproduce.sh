#!/usr/bin/env bash
set -euo pipefail

RUN_ID="contract-check"
FULL=0

usage() {
  cat <<'USAGE'
Usage: scripts/reproduce.sh [--run-id <id>] [--full]

Run the analytical-package pipeline for the PS4-LR refutation repository.

Options:
  --run-id <id>   Snakemake run id (default: contract-check)
  --full          Verify sweep regeneration and rebuild Lean proofs before pipeline (requires FORCE=1)
  --notebooks     Deprecated; notebooks are part of the default Snakemake DAG
  --help          Show this message

Environment:
  FORCE=1         Required when passing --full
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --run-id)
      RUN_ID="$2"
      shift 2
      ;;
    --full)
      FULL=1
      shift
      ;;
    --notebooks)
      echo "[reproduce] --notebooks is deprecated; notebooks are part of the default DAG."
      shift
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1"
      usage
      exit 2
      ;;
  esac
done

if [[ "${FULL}" == "1" && "${FORCE:-0}" != "1" ]]; then
  echo "Refusing --full without FORCE=1."
  echo "Rerun explicitly as: FORCE=1 scripts/reproduce.sh --run-id ${RUN_ID} --full"
  exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ -f "${SCRIPT_DIR}/../Snakefile" ]]; then
  ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
else
  ROOT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
fi
cd "$ROOT_DIR"

# Keep plotting and notebook caches inside a writable run-local location.
# The release gate supplies its own temporary cache roots; preserve those.
: "${MPLCONFIGDIR:=${ROOT_DIR}/.snakemake/matplotlib-cache}"
: "${XDG_CACHE_HOME:=${ROOT_DIR}/.snakemake/xdg-cache}"
mkdir -p "$MPLCONFIGDIR" "$XDG_CACHE_HOME"
export MPLCONFIGDIR XDG_CACHE_HOME

echo "[1/6] Checking required tooling"
if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required to run this repository; please install it first."
  exit 1
fi
if ! command -v python >/dev/null 2>&1 && ! command -v python3 >/dev/null 2>&1; then
  echo "python or python3 is required on PATH."
  exit 1
fi
if ! command -v snakemake >/dev/null 2>&1; then
  echo "snakemake not available in environment; uv will provide it for this repo."
fi
if ! command -v pandoc >/dev/null 2>&1; then
  echo "pandoc is required for DOCX generation; install pandoc before running the pipeline."
  exit 1
fi

if [[ "${FULL}" == "1" ]]; then
  echo "[2/6] Verifying frozen sweep regeneration in scratch for reproduce-full"
  uv run python -m scripts.heavy.regenerate_sweep \
    --report-out "runs/${RUN_ID}/audit/frozen_sweep_regeneration.json"

  echo "[3/6] Running full pipeline with proof rebuild"
  PROOFS=1 uv run --extra dev snakemake --cores 1 --config run_id="${RUN_ID}" --forceall
else
  echo "[2/6] Running baseline reproducibility pipeline"
  uv run --extra dev snakemake --cores 1 --config run_id="${RUN_ID}" --forceall
fi

echo "[4/6] Notebook execution is included in the Snakemake DAG"

echo "[5/6] Verifying primary outputs"
SIGNOFF_FILE="runs/${RUN_ID}/audit/signoff.json"
if [[ ! -f "$SIGNOFF_FILE" ]]; then
  echo "Missing signoff report: $SIGNOFF_FILE"
  exit 1
fi

if ! uv run python - "$RUN_ID" <<'PY'
import json
import sys

run_id = sys.argv[1]
path = f"runs/{run_id}/audit/signoff.json"
with open(path, "r", encoding="utf-8") as fp:
    payload = json.load(fp)

status = payload.get("status")
if status != "PASS":
    raise SystemExit(f"Pipeline signoff status is {status!r}; expected PASS")
print(f"Signoff status: {status}")
PY
then
  echo "Signoff failed."
  exit 1
fi

echo "[6/6] Reproducibility run complete"
echo "Artifacts:"
echo " - runs/${RUN_ID}/document/walkthrough.html"
echo " - runs/${RUN_ID}/document/analysis_package.docx"
echo " - runs/${RUN_ID}/reporter/notebook_outputs/"
echo " - runs/${RUN_ID}/reporter/notebook_refs/"
echo " - runs/${RUN_ID}/audit/signoff.json"
echo " - runs/${RUN_ID}/audit/stray_digits_report.json"
