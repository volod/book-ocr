#!/usr/bin/env bash
# Apply an image reviewer's batch, resolve changed pages and republish the merged result.
set -Eeuo pipefail

# shellcheck source=../shared/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/../shared/common.sh"
# shellcheck source=../quick-start/finish.sh
source "$(dirname "${BASH_SOURCE[0]}")/../quick-start/finish.sh"

bocr_agent_recheck() {
  local work_dir="$1" proposal="$2" run_dir
  local -a configs=("$work_dir"/runs/*/config.json)
  if [[ "${#configs[@]}" != 1 || ! -f "${configs[0]}" || ! -f "$work_dir/merge-plan.json" ]]; then
    echo 'Expected a merge directory with exactly one run and a merge plan.' >&2
    return 2
  fi
  run_dir="${configs[0]%/config.json}"
  "$cli" review-queue agent-edits "$run_dir" "$proposal"
  make book-ocr BOOK_RESUME="$run_dir"
  bocr_finish_run "$run_dir" "$work_dir" </dev/null
}

if [[ $# != 2 || ! -d "$1" || ! -f "$2" ]]; then
  echo 'Usage: agent-recheck.sh MERGE_DIR PROPOSAL.json' >&2
  exit 2
fi
bocr_load_env
cli="$PROJECT_ROOT/.venv/bin/book-ocr"
book_language="${BOOK_LANGUAGE:-en}"
flow="agent-recheck"
workflow_log="$1/agent-recheck.log"
bocr_agent_recheck "$1" "$2" 2>&1 | tee -a "$workflow_log"
