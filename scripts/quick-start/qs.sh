#!/usr/bin/env bash
set -euo pipefail

# shellcheck source=../shared/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/../shared/common.sh"

# Print the number of open review work items in a run's queue.
bocr_review_items() {
  "$PROJECT_ROOT/.venv/bin/python" -c '
import sys
from pathlib import Path

from book_ocr.recovery.review.io import queue_path, read_queue

print(len(read_queue(queue_path(Path(sys.argv[1]))).work_items()))
' "$1"
}

bocr_quick_start() {
  local step="1/5 Prepare the source and CUDA engine"
  local cache="$DATA_DIR/cache/book-survey"
  local profile="samples/aerospace-engineering/mineru-standard-cuda.yaml"
  worksheet_pid=""
  local -a runs
  local run_dir vault corpus package review_items
  local cli="$PROJECT_ROOT/.venv/bin/book-ocr"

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

  step="3/5 Build structure and review the scan"
  printf '\n[quick-start] %s\n' "$step"
  make book-ocr-structure BOOK_RUN="$run_dir"
  make book-ocr-review-queue BOOK_RUN="$run_dir"
  review_items="$(bocr_review_items "$run_dir")"
  if [[ "$review_items" -eq 0 ]]; then
    printf '[quick-start] No review entries: the queue is empty, so the worksheet is skipped.\n'
  elif [[ -t 0 ]]; then
    printf '[quick-start] %s review entries in the queue.\n' "$review_items"
    "$cli" review-queue open "$run_dir" --port 0 &
    worksheet_pid=$!
    printf '[quick-start] Open the worksheet URL when it appears. Press Enter here to finish review.\n'
    read -r
    if kill "$worksheet_pid" 2>/dev/null; then
      wait "$worksheet_pid" || true
    else
      wait "$worksheet_pid"
    fi
    worksheet_pid=""
    if [[ -f "$run_dir/review/decisions.json" ]]; then
      make book-ocr BOOK_RESUME="$run_dir"
      make book-ocr-structure BOOK_RUN="$run_dir"
      make book-ocr-review-queue BOOK_RUN="$run_dir"
    fi
  else
    printf '[quick-start] Review deferred because stdin is non-interactive. Open it with:\n'
    printf '  make book-ocr-review-queue-open BOOK_RUN=%q\n' "$run_dir"
  fi

  step="4/5 Publish and validate the Obsidian vault"
  printf '\n[quick-start] %s\n' "$step"
  vault="$run_dir/vault"
  make book-ocr-render BOOK_RUN="$run_dir" BOOK_OUTPUT="$vault" BOOK_PAGE_FALLBACK=1
  make book-ocr-validate BOOK_RUN="$run_dir" BOOK_DIR="$vault"

  step="5/5 Export and verify the local-only corpus and knowledge package"
  printf '\n[quick-start] %s\n' "$step"
  corpus="$run_dir/corpus"
  # The package must sit outside the run: the packager refuses a target inside it.
  package="$work_dir/knowledge.zip"
  make book-ocr-project BOOK_RUN="$run_dir" BOOK_CORPUS="$corpus" \
    BOOK_LICENCE=local-only BOOK_LANGUAGE="$book_language"
  make book-ocr-package BOOK_RUN="$run_dir" BOOK_PACKAGE="$package" \
    BOOK_LICENCE=local-only BOOK_LANGUAGE="$book_language"
  make book-ocr-validate-package BOOK_PACKAGE="$package"

  printf '\n[quick-start] Finished. Local artifacts\n'
  printf '  %-22s %s\n' \
    'Recovery run' "$run_dir" \
    'Page artifacts' "$run_dir/pages" \
    'Page manifest' "$run_dir/metadata/page_manifest.json" \
    'Document structure' "$run_dir/metadata/document_structure.json" \
    'Review queue' "$run_dir/review/queue.json" \
    'Quality manifest' "$run_dir/metadata/quality_manifest.json" \
    'Obsidian vault' "$vault" \
    'Validation report' "$vault/metadata/processing_report.md" \
    'Retrieval corpus' "$corpus" \
    'Knowledge package' "$package" \
    'Recovery log' "$run_dir/logs/run.jsonl" \
    'Quick-start log' "$workflow_log"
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
work_dir="$(mktemp -d "$DATA_DIR/book-ocr/quick-start.XXXXXXXX")"
workflow_log="$work_dir/quick-start.log"

# Put the workflow in a pipeline to capture both output streams without capturing its stdin.
bocr_quick_start 2>&1 | tee "$workflow_log"
