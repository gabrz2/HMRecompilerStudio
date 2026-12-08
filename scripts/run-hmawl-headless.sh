#!/usr/bin/env bash
# Headless boot triage: decode GX command streams without drawing video/audio.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ $# -gt 0 ]]; then DISC="$(realpath "$1")"; else DISC="$ROOT/HarvestMoon.rvz"; fi
SECONDS_TO_RUN="${2:-30}"
BIN="$ROOT/gc-headless-gcbe"
BLOB="$ROOT/SHADER_CACHE/GYWEE9.gcbe"
[[ -x "$BIN" ]] || { echo "gc-headless-gcbe ausente no pacote." >&2; exit 1; }
[[ -f "$BLOB" ]] || { echo "Cache ausente. Rode pretranslate-hmawl.sh primeiro." >&2; exit 1; }
[[ -f "$DISC" ]] || { echo "Imagem não encontrada: $DISC" >&2; exit 1; }
mkdir -p "$ROOT/SAVES"
GCBE_BLOB="$BLOB" GCRT_VIRTUAL_TIME=1 GCRT_SAVES="$ROOT/SAVES" GCRT_VERBOSE=1 \
  "$BIN" "$DISC" "$SECONDS_TO_RUN" 2>&1 | tee "$ROOT/headless.log"
