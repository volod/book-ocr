#!/usr/bin/env bash
# errtrace: the ERR trap also fires inside the shared finishing steps.
set -Eeuo pipefail

# shellcheck source=../shared/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/../shared/common.sh"
# shellcheck source=finish.sh
source "$(dirname "${BASH_SOURCE[0]}")/finish.sh"

bocr_quick_start() {
  local step="1/5 Prepare the source and CUDA engine"
  local cache="$DATA_DIR/cache/book-survey"
  local profile="samples/aerospace-engineering/mineru-standard-cuda.yaml"
  worksheet_pid=""
  local -a runs
  local run_dir
  cli="$PROJECT_ROOT/.venv/bin/book-ocr"
  flow="quick-start"

  trap 'printf "[quick-start] Failed during %s (exit %s). See %s.\n" "$step" "$?" "$workflow_log" >&2' ERR
  trap 'if [[ -n "$worksheet_pid" ]]; then
    kill "$worksheet_pid" 2>/dev/null || true
    wait "$worksheet_pid" 2>/dev/null || true
  fi' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  printf '[quick-start] Source PDF %s\n' "$pdf"
  printf '[quick-start] Work directory %s\n' "$work_dir"
  printf '\n[quick-start] %s\n' "$step"
  nvidia-smi
  make bootstrap
  make book-survey-install BOOK_SURVEY_ENVS=mineru-cuda
  make doctor-cuda
  HF_HOME="$cache/huggingface" MINERU_HOME="$cache/mineru" \
    "$DATA_DIR/venvs/book-mineru-cuda/bin/mineru-models-download" \
    --tier standard --small-backend torch --vlm-engine vllm --source huggingface

  step="2/5 Preflight and recover every PDF page"
  printf '\n[quick-start] %s\n' "$step"
  "$cli" run "$pdf" --config "$profile" --dry-run
  "$cli" run "$pdf" --config "$profile" --out-dir "$work_dir"
  runs=("$work_dir"/*/config.json)
  if [[ ${#runs[@]} -ne 1 || ! -f "${runs[0]}" ]]; then
    printf '[quick-start] Expected one recovery run in %s.\n' "$work_dir" >&2
    return 1
  fi
  run_dir="${runs[0]%/config.json}"
  make book-ocr-status BOOK_RUN="$run_dir" BOOK_SHOW=open

  bocr_finish_run "$run_dir" "$work_dir"
}

if [[ $# -ne 1 || -z "$1" ]]; then
  printf 'Usage: bash scripts/quick-start/qs.sh /path/to/book.pdf\n' >&2
  exit 2
fi
if [[ ! -f "$1" || ! -r "$1" ]]; then
  printf '[quick-start] Cannot read source PDF %s\n' "$1" >&2
  exit 2
fi

pdf="$(realpath -- "$1")"
book_language="${BOOK_LANGUAGE:-en}"
cd "$PROJECT_ROOT"
bocr_load_env
mkdir -p "$DATA_DIR/book-ocr"
# The work directory names the PDF, so the results of two scans are told apart at a glance.
stem="$(basename -- "$pdf")"
stem="${stem%.*}"
stem="${stem//[^A-Za-z0-9._-]/-}"
work_dir="$(mktemp -d "$DATA_DIR/book-ocr/quick-start.${stem:0:48}.XXXXXXXX")"
workflow_log="$work_dir/quick-start.log"

# Put the workflow in a pipeline to capture both output streams without capturing its stdin.
bocr_quick_start 2>&1 | tee "$workflow_log"
