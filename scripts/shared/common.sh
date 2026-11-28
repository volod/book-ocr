#!/usr/bin/env bash
# Shared environment bootstrap. Source this file; do not execute it.

bocr_project_root() {
  (cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
}

PROJECT_ROOT="${PROJECT_ROOT:-$(bocr_project_root)}"

bocr_path_device() {
  local path="$1"
  local parent
  while [ -n "$path" ] && [ ! -e "$path" ]; do
    parent="$(dirname "$path")"
    [ "$parent" = "$path" ] && break
    path="$parent"
  done
  [ -e "$path" ] || return 1
  stat -c '%d' "$path" 2>/dev/null || stat -f '%d' "$path" 2>/dev/null
}

bocr_export_uv_link_mode() {
  local mode="${UV_LINK_MODE:-}"
  if [ -n "$mode" ] && [ "${mode,,}" != "auto" ]; then
    export UV_LINK_MODE
    return 0
  fi

  unset UV_LINK_MODE
  command -v uv >/dev/null 2>&1 || return 0
  local cache_device
  local root_device
  cache_device="$(bocr_path_device "$(uv cache dir 2>/dev/null)")" || cache_device=""
  root_device="$(bocr_path_device "$PROJECT_ROOT/.venv")" || root_device=""
  if [ -n "$cache_device" ] && [ -n "$root_device" ] && [ "$cache_device" != "$root_device" ]; then
    export UV_LINK_MODE=copy
  fi
}

bocr_export_tool_caches() {
  export RUFF_CACHE_DIR="${RUFF_CACHE_DIR:-$DATA_DIR/cache/ruff}"
  export MYPY_CACHE_DIR="${MYPY_CACHE_DIR:-$DATA_DIR/cache/mypy}"
}

bocr_load_env() {
  # shellcheck source=/dev/null
  if [ -f "$PROJECT_ROOT/.env" ]; then
    set -a
    . "$PROJECT_ROOT/.env"
    set +a
  fi
  DATA_DIR="${DATA_DIR:-$PROJECT_ROOT/.data}"
  case "$DATA_DIR" in
    /*) ;;
    *) DATA_DIR="$PROJECT_ROOT/$DATA_DIR" ;;
  esac
  export DATA_DIR
  bocr_export_tool_caches
  bocr_export_uv_link_mode
}

# Parallel jobs for any C++/CUDA source build a survey candidate triggers: half the cores, and
# at most one job per 14 GiB of RAM, never fewer than one.
bocr_max_jobs() {
  local cores mem_kb mem_gib by_cpu by_ram n
  cores="$(nproc 2>/dev/null || echo 1)"
  mem_kb="$(awk '/^MemTotal:/ {print $2}' /proc/meminfo 2>/dev/null || echo 0)"
  mem_gib=$(( mem_kb / 1024 / 1024 ))
  by_cpu=$(( cores / 2 ))
  by_ram=$(( mem_gib / 14 ))
  n=$by_cpu
  [ "$by_ram" -lt "$n" ] && n=$by_ram
  [ "$n" -lt 1 ] && n=1
  printf '%s' "$n"
}
