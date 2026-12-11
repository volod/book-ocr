#!/usr/bin/env bash
# Review, publish, and export one recovery run: quick-start steps 3-5, shared with the merge.
# The caller defines `flow` (the log tag), `cli`, `step`, `worksheet_pid`, `book_language`, and `workflow_log`, and
# traps ERR and EXIT: `step` names the failing step, and `worksheet_pid` is stopped on exit.
# shellcheck disable=SC2154  # the caller defines flow, cli, book_language, and workflow_log

# Print the number of open review work items in a run's queue.
bocr_review_items() {
  "$PROJECT_ROOT/.venv/bin/python" -c '
import sys
from pathlib import Path

from book_ocr.recovery.review.io import queue_path, read_queue

print(len(read_queue(queue_path(Path(sys.argv[1]))).work_items()))
' "$1"
}

# Steps 3-5 over `run_dir`, writing the package beside it in `work_dir`.
bocr_finish_run() {
  local run_dir="$1" work_dir="$2"
  local vault corpus package review_items
  step="3/5 Build structure and review the scan"
  printf '\n[%s] %s\n' "$flow" "$step"
  make book-ocr-structure BOOK_RUN="$run_dir"
  make book-ocr-review-queue BOOK_RUN="$run_dir"
  review_items="$(bocr_review_items "$run_dir")"
  if [[ "$review_items" -eq 0 ]]; then
    printf '[%s] No review entries: the queue is empty, so the worksheet is skipped.\n' "$flow"
  elif [[ -t 0 ]]; then
    printf '[%s] %s review entries in the queue.\n' "$flow" "$review_items"
    "$cli" review-queue open "$run_dir" --port 0 &
    worksheet_pid=$!
    printf '[%s] Open the worksheet URL when it appears. Press Enter here to finish review.\n' "$flow"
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
    printf '[%s] Review deferred because stdin is non-interactive. Open it with:\n' "$flow"
    printf '  make book-ocr-review-queue-open BOOK_RUN=%q\n' "$run_dir"
  fi

  step="4/5 Publish and validate the Obsidian vault"
  printf '\n[%s] %s\n' "$flow" "$step"
  vault="$run_dir/vault"
  make book-ocr-render BOOK_RUN="$run_dir" BOOK_OUTPUT="$vault" BOOK_PAGE_FALLBACK=1
  make book-ocr-validate BOOK_RUN="$run_dir" BOOK_DIR="$vault"

  step="5/5 Export and verify the local-only corpus and knowledge package"
  printf '\n[%s] %s\n' "$flow" "$step"
  corpus="$run_dir/corpus"
  # The package must sit outside the run: the packager refuses a target inside it.
  package="$work_dir/knowledge.zip"
  make book-ocr-project BOOK_RUN="$run_dir" BOOK_CORPUS="$corpus" \
    BOOK_LICENCE=local-only BOOK_LANGUAGE="$book_language"
  make book-ocr-package BOOK_RUN="$run_dir" BOOK_PACKAGE="$package" \
    BOOK_LICENCE=local-only BOOK_LANGUAGE="$book_language"
  make book-ocr-validate-package BOOK_PACKAGE="$package"

  printf '\n[%s] Finished. Local artifacts\n' "$flow"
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
    'Workflow log' "$workflow_log"
  printf '\n[%s] Next: compare it with another scan (make compare-scan %q OTHER_RESULT)\n' \
    "$flow" "$work_dir"
  printf '[%s]   or record whether it is good enough (make approve-scan %q)\n' "$flow" "$work_dir"
}
