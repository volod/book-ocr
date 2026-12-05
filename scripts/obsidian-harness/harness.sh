#!/usr/bin/env bash
# Obsidian app harness: a pinned Obsidian and pinned plugins, run headless with the network off,
# check both Obsidian checklists through what the app resolves and renders.
#
#   harness.sh install                 download and verify the pins, build the container image
#   harness.sh run [<book-slug>]       plant, prepare, check, and write the verdicts
#
# Every download is pinned by sha256 in pins.json and lands under
# $DATA_DIR/book-ocr/obsidian-harness/env. Nothing is downloaded at run time: the check phase
# runs with --network none. Settings: HARNESS_APP_VAULT, HARNESS_PROFILES, HARNESS_CORPUS,
# HARNESS_SESSIONS (comma list, a subset), HARNESS_RUN_ID.
set -euo pipefail

HARNESS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../shared/common.sh
. "$HARNESS_DIR/../shared/common.sh"
bocr_load_env

HARNESS_IMAGE="book-ocr-obsidian-harness:1"
HARNESS_ROOT="$DATA_DIR/book-ocr/obsidian-harness"
HARNESS_ENV="$HARNESS_ROOT/env"
HARNESS_PINS="$HARNESS_DIR/pins.json"

bocr_harness_pin() {
  python3 -c 'import json, sys; d = json.load(open(sys.argv[1]))
for key in sys.argv[2].split("/"): d = d[key]
print(d)' "$HARNESS_PINS" "$1"
}

# Download $1 to $2 unless the file there already has sha256 $3; refuse any other digest.
bocr_harness_fetch() {
  local url="$1" dest="$2" want="$3"
  if [ ! -f "$dest" ] || [ "$(sha256sum "$dest" | cut -d' ' -f1)" != "$want" ]; then
    mkdir -p "$(dirname "$dest")"
    curl -fsSL -o "$dest.part" "$url"
    mv "$dest.part" "$dest"
  fi
  if [ "$(sha256sum "$dest" | cut -d' ' -f1)" != "$want" ]; then
    echo "ERROR: $dest does not match its pinned sha256" >&2
    return 1
  fi
}

# Unpack the AppImage's squashfs without running it: the image starts after the ELF runtime.
bocr_harness_extract() {
  local image="$1" dest="$2" offset
  offset="$(python3 -c 'import struct, sys
head = open(sys.argv[1], "rb").read(64)
shoff = struct.unpack_from("<Q", head, 0x28)[0]
size, count = struct.unpack_from("<HH", head, 0x3A)
print(shoff + size * count)' "$image")"
  rm -rf "$dest"
  unsquashfs -q -o "$offset" -d "$dest" "$image" >/dev/null
}

bocr_harness_install() {
  local version id name repo plugin_version
  for tool in curl sha256sum unsquashfs docker python3; do
    command -v "$tool" >/dev/null || { echo "ERROR: $tool is required" >&2; return 1; }
  done
  version="$(bocr_harness_pin "obsidian/version")"
  bocr_harness_fetch "$(bocr_harness_pin "obsidian/url")" "$HARNESS_ENV/$(bocr_harness_pin "obsidian/file")" \
    "$(bocr_harness_pin "obsidian/sha256")"
  if [ ! -x "$HARNESS_ENV/obsidian-$version/obsidian" ]; then
    bocr_harness_extract "$HARNESS_ENV/$(bocr_harness_pin "obsidian/file")" "$HARNESS_ENV/obsidian-$version"
  fi
  for id in $(python3 -c 'import json, sys; print(" ".join(json.load(open(sys.argv[1]))["plugins"]))' "$HARNESS_PINS"); do
    repo="$(bocr_harness_pin "plugins/$id/repo")"
    plugin_version="$(bocr_harness_pin "plugins/$id/version")"
    for name in main.js manifest.json styles.css; do
      bocr_harness_fetch "https://github.com/$repo/releases/download/$plugin_version/$name" \
        "$HARNESS_ENV/plugins/$id/$name" "$(bocr_harness_pin "plugins/$id/sha256/$name")"
    done
  done
  bocr_harness_fetch "$(bocr_harness_pin "engines/open-ontologies/url")" \
    "$HARNESS_ENV/engines/$(bocr_harness_pin "engines/open-ontologies/file")" \
    "$(bocr_harness_pin "engines/open-ontologies/sha256")"
  chmod +x "$HARNESS_ENV/engines/$(bocr_harness_pin "engines/open-ontologies/file")"
  docker build -q -t "$HARNESS_IMAGE" "$HARNESS_DIR" >/dev/null
  echo "[obsidian-harness] Obsidian $version and $(ls "$HARNESS_ENV/plugins" | wc -l) plugins in $HARNESS_ENV"
}

# Run the container as the caller, with $DATA_DIR at its own path. Extra docker arguments first.
bocr_harness_docker() {
  docker run --rm --init --network none --user "$(id -u):$(id -g)" \
    -e HARNESS_ENV="$HARNESS_ENV" -e HARNESS_PINS=/harness/pins.json -e HARNESS_SAMPLES=/samples \
    -e HARNESS_APP_VAULT -e HARNESS_PROFILES -e HARNESS_CORPUS -e HARNESS_SESSIONS \
    -v "$HARNESS_DIR:/harness:ro" "$@"
}

bocr_harness_run() {
  local slug="${1:-aerospace-engineering}" run_id run mounts=()
  local samples="$PROJECT_ROOT/samples/$slug"
  [ -x "$HARNESS_ENV/obsidian-$(bocr_harness_pin "obsidian/version")/obsidian" ] || {
    echo "ERROR: run 'make book-obsidian-harness-install' first" >&2; return 1; }
  : "${HARNESS_PROFILES:?set HARNESS_PROFILES to the directory of the four profile vaults}"
  export HARNESS_APP_VAULT="${HARNESS_APP_VAULT:-$HARNESS_PROFILES/core}" HARNESS_CORPUS="${HARNESS_CORPUS:-}"
  export HARNESS_SESSIONS="${HARNESS_SESSIONS:-}"
  run_id="${HARNESS_RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)}"
  run="$HARNESS_ROOT/runs/$run_id"
  mkdir -p "$run/out"
  [ -d "$run/plants" ] || "$PROJECT_ROOT/.venv/bin/python" "$HARNESS_DIR/planted_book.py" "$run/plants" >/dev/null
  bocr_harness_docker -v "$DATA_DIR:$DATA_DIR" -v "$samples:/samples:ro" "$HARNESS_IMAGE" \
    node /harness/driver/prepare.mjs "$run" | tee "$run/out/prepare.log"
  while IFS= read -r dir; do
    [ -n "$dir" ] && mounts+=(-v "$dir:$dir")
  done < "$run/out/mounts.txt"
  bocr_harness_docker -v "$DATA_DIR:$DATA_DIR:ro" -v "$run/out:$run/out" "${mounts[@]}" "$HARNESS_IMAGE" \
    node /harness/driver/main.mjs "$run/out" | tee "$run/out/check.log"
  bocr_harness_docker -v "$run/out:$run/out" -v "$samples:/samples:ro" "$HARNESS_IMAGE" \
    node /harness/driver/summarize.mjs "$run/out" > "$run/out/obsidian-harness-verdicts.json"
  # Only a run of every session replaces the committed verdicts.
  if [ -z "$HARNESS_SESSIONS" ]; then
    cp "$run/out/obsidian-harness-verdicts.json" "$samples/obsidian-harness-verdicts.json"
    echo "[obsidian-harness] verdicts -> samples/$slug/obsidian-harness-verdicts.json (run $run)"
  else
    echo "[obsidian-harness] partial run ($HARNESS_SESSIONS): verdicts -> $run/out/obsidian-harness-verdicts.json"
  fi
}

case "${1:-}" in
  install) bocr_harness_install ;;
  run) shift; bocr_harness_run "$@" ;;
  *) echo "usage: $0 install | run [<book-slug>]" >&2; exit 2 ;;
esac
