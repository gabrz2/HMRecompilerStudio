#!/usr/bin/env bash
# Launch the experimental native R36S port using the user's own GameCube image.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ $# -gt 0 ]]; then
  DISC="$(realpath "$1")"
  shift
else
  DISC="$ROOT/HarvestMoon.rvz"
fi
cd "$ROOT"
[[ -x "$ROOT/hmawl_port" ]] || { echo "hmawl_port não encontrado. Use o pacote ARM64 completo." >&2; exit 1; }
[[ -f "$DISC" ]] || { echo "Imagem do jogo não encontrada: $DISC" >&2; exit 1; }
[[ -s "$ROOT/symbols.txt" ]] || { echo "symbols.txt ausente. Rode: bash scripts/pretranslate-hmawl.sh /caminho/main.dol" >&2; exit 1; }
mkdir -p "$ROOT/SAVES" "$ROOT/SHADER_CACHE"
exec "$ROOT/hmawl_port" "$DISC" "$ROOT/SAVES" "$ROOT/SHADER_CACHE" "$@"
