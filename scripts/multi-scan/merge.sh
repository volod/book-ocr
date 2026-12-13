#!/usr/bin/env bash
# errtrace: the ERR trap also fires inside the shared finishing steps.
set -Eeuo pipefail

# shellcheck source=../shared/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/../shared/common.sh"
# shellcheck source=../quick-start/finish.sh
source "$(dirname "${BASH_SOURCE[0]}")/../quick-start/finish.sh"

# Merge two or more recovered scans into one result, then review, publish, and export it.
bocr_merge_scan() {
  local step="1/5 Compare the scans and compose the merged PDF"
  local run_dir
  local -a runs
  worksheet_pid=""
  cli="$PROJECT_ROOT/.venv/bin/book-ocr"
  flow="merge-scan"

  trap 'printf "[merge-scan] Failed during %s (exit %s). See %s.\n" "$step" "$?" "$workflow_log" >&2' ERR
  trap 'if [[ -n "$worksheet_pid" ]]; then
    kill "$worksheet_pid" 2>/dev/null || true
    wait "$worksheet_pid" 2>/dev/null || true
  fi' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  printf '[merge-scan] Output directory %s (rerun with SCAN_OUT=%q to resume)\n' \
    "$out_dir" "$out_dir"
  printf '\n[merge-scan] %s\n' "$step"
  "$cli" scan-merge "${in_args[@]}" "${override_args[@]}" --out "$out_dir" --dry-run
  printf '[merge-scan] Comparison report %s\n' "$out_dir/scan-comparison.md"

  step="2/5 Recover the merged pages, reusing the input runs' readings"
  printf '\n[merge-scan] %s\n' "$step"
  "$cli" scan-merge "${in_args[@]}" "${override_args[@]}" --out "$out_dir"
  runs=("$out_dir"/runs/*/config.json)
  if [[ ${#runs[@]} -ne 1 || ! -f "${runs[0]}" ]]; then
    printf '[merge-scan] Expected one merged run in %s/runs.\n' "$out_dir" >&2
    return 1
  fi
  run_dir="${runs[0]%/config.json}"

  bocr_finish_run "$run_dir" "$out_dir"
}

if [[ $# -lt 2 ]]; then
  printf 'Usage: [SCAN_OUT=/path/to/out] [SCAN_OVERRIDE_EDITION=reason] bash scripts/multi-scan/merge.sh RESULT RESULT...\n' >&2
  exit 2
fi
in_args=()
for result in "$@"; do
  if [[ ! -d "$result" ]]; then
    printf '[merge-scan] Not a result directory: %s\n' "$result" >&2
    exit 2
  fi
  in_args+=(--in "$(realpath -- "$result")")
done
# A stated reason lets inputs whose identity records read another edition be merged anyway.
override_args=()
if [[ -n "${SCAN_OVERRIDE_EDITION:-}" ]]; then
  override_args=(--override-edition "$SCAN_OVERRIDE_EDITION")
fi
book_language="${BOOK_LANGUAGE:-en}"
cd "$PROJECT_ROOT"
bocr_load_env
if [[ ! -x "$PROJECT_ROOT/.venv/bin/book-ocr" ]]; then
  printf "ERROR: run 'make bootstrap' first\n" >&2
  exit 1
fi
mkdir -p "$DATA_DIR/book-ocr"
if [[ -n "${SCAN_OUT:-}" ]]; then
  mkdir -p "$SCAN_OUT"
  out_dir="$(realpath -- "$SCAN_OUT")"
else
  out_dir="$(mktemp -d "$DATA_DIR/book-ocr/merge-scan.XXXXXXXX")"
fi
workflow_log="$out_dir/merge-scan.log"

# Put the workflow in a pipeline to capture both output streams without capturing its stdin.
bocr_merge_scan 2>&1 | tee -a "$workflow_log"
