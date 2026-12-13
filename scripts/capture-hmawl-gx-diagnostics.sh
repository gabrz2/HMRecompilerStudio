#!/usr/bin/env bash
# Capture a short local run with bounded GX draw metadata and presented frames.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
usage() {
  cat <<'EOF'
Usage: capture-hmawl-gx-diagnostics.sh [disc] [seconds:1-60] [output-dir] [capture-every-fields:120-1200]

Writes runtime.log and PPM screenshots into output-dir. The game image and
captured frames remain on the device; this helper does not upload either.
EOF
}

if [[ ${1:-} == "--help" ]]; then usage; exit 0; fi
if [[ $# -gt 4 ]]; then usage >&2; exit 2; fi
DISC="${1:-$ROOT/HarvestMoon.rvz}"
GAME_SECONDS="${2:-30}"
OUTPUT_DIR="${3:-$ROOT/gx-diagnostics-$(date +%Y%m%d-%H%M%S)}"
CAPTURE_EVERY="${4:-120}"

[[ -x "$ROOT/hmawl_port" ]] || { echo "hmawl_port not found in $ROOT" >&2; exit 1; }
[[ -f "$DISC" ]] || { echo "Game image not found: $DISC" >&2; exit 1; }
[[ -s "$ROOT/symbols.txt" ]] || { echo "symbols.txt is missing; run pretranslation first." >&2; exit 1; }
[[ -s "$ROOT/SHADER_CACHE/GYWEE9.gcbe" ]] || {
  echo "Pretranslated SHADER_CACHE/GYWEE9.gcbe is missing." >&2
  exit 1
}
[[ "$GAME_SECONDS" =~ ^[1-9][0-9]?$ ]] && (( GAME_SECONDS <= 60 )) || {
  echo "seconds must be an integer from 1 to 60." >&2; exit 2;
}
[[ "$CAPTURE_EVERY" =~ ^[1-9][0-9]{2,3}$ ]] && (( CAPTURE_EVERY >= 120 && CAPTURE_EVERY <= 1200 )) || {
  echo "capture interval must be an integer from 120 to 1200 fields." >&2; exit 2;
}

DISC="$(realpath "$DISC")"
CAPTURE_DATA="$(mktemp -d "${TMPDIR:-/tmp}/hmawl-gx-capture.XXXXXX")"
cleanup_capture_data() { rm -rf -- "$CAPTURE_DATA"; }
trap cleanup_capture_data EXIT
SAVES_DIR="$CAPTURE_DATA/SAVES"
SHADER_CACHE_DIR="$CAPTURE_DATA/SHADER_CACHE"
mkdir -p "$SAVES_DIR" "$SHADER_CACHE_DIR" "$OUTPUT_DIR/frames"
cp -a "$ROOT/SHADER_CACHE/." "$SHADER_CACHE_DIR/"
OUTPUT_DIR="$(cd "$OUTPUT_DIR" && pwd -P)"
cd "$ROOT"

"$ROOT/hmawl_port" "$DISC" "$SAVES_DIR" "$SHADER_CACHE_DIR" \
  --seconds "$GAME_SECONDS" \
  --capture "$OUTPUT_DIR/frames" \
  --capture-every "$CAPTURE_EVERY" \
  --env STARLET_GX_DRAW_DIAGNOSTICS=256 \
  --env STARLET_GX_DRAW_DIAGNOSTICS_STRIDE=1250 \
  --env GCRT_VERBOSE=1 2>&1 | tee "$OUTPUT_DIR/runtime.log"
