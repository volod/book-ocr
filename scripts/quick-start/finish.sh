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

# Print one field of a run's identity record.
bocr_identity_field() {
  "$PROJECT_ROOT/.venv/bin/python" -c '
import json
import sys
from pathlib import Path

path = Path(sys.argv[1]) / "metadata" / "document_identity.json"
print(json.loads(path.read_text(encoding="utf-8")).get(sys.argv[2], "") if path.is_file() else "")
' "$1" "$2"
}

# Print the publication history a corpus directory already holds, or nothing.
bocr_corpus_history() {
  local record
  for record in "$1"/publication-history-*.json; do
    if [[ -f "$record" ]]; then printf '%s\n' "$record"; fi
  done
}

# Steps 3-5 over `run_dir`, writing the package beside it in `work_dir`.
bocr_finish_run() {
  local run_dir="$1" work_dir="$2"
  local vault corpus package review_items published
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

  step="4/5 Identify the book, then publish and validate the Obsidian vault"
  printf '\n[%s] %s\n' "$flow" "$step"
  make book-ocr-identify BOOK_RUN="$run_dir" BOOK_LANGUAGE="$book_language"
  # The vault folder is named from the citation: <run>/vault/<folder>/.
  make book-ocr-render BOOK_RUN="$run_dir" BOOK_PAGE_FALLBACK=1
  vault="$run_dir/vault/$(bocr_identity_field "$run_dir" folder_name)"
  make book-ocr-validate BOOK_RUN="$run_dir" BOOK_DIR="$vault"

  step="5/5 Export and verify the local-only corpus and knowledge package"
  printf '\n[%s] %s\n' "$flow" "$step"
  corpus="$run_dir/corpus"
  # A rerun continues the histories its first publication started.
  # The package must sit outside the run: the packager refuses a target inside it.
  package="$work_dir/knowledge.zip"
  published=""
  if [[ -f "$package" ]]; then published="$package"; fi
  make book-ocr-project BOOK_RUN="$run_dir" BOOK_CORPUS="$corpus" \
    BOOK_LICENCE=local-only BOOK_LANGUAGE="$book_language" \
    BOOK_HISTORY="$(bocr_corpus_history "$corpus")"
  make book-ocr-package BOOK_RUN="$run_dir" BOOK_PACKAGE="$package" \
    BOOK_LICENCE=local-only BOOK_LANGUAGE="$book_language" BOOK_HISTORY="$published"
  make book-ocr-validate-package BOOK_PACKAGE="$package"

  printf '\n[%s] Finished. Citation: %s\n' "$flow" "$(bocr_identity_field "$run_dir" citation)"
  printf '[%s] Local artifacts\n' "$flow"
  printf '  %-22s %s\n' \
    'Recovery run' "$run_dir" \
    'Page artifacts' "$run_dir/pages" \
    'Page manifest' "$run_dir/metadata/page_manifest.json" \
    'Document structure' "$run_dir/metadata/document_structure.json" \
    'Document identity' "$run_dir/metadata/document_identity.json" \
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
