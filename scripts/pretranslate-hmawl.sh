#!/usr/bin/env bash
# Discover GYWEE9 functions and pretranslate the DOL to an ARM64 GCBE cache.
# The user's DOL, disc image and generated blob remain local; nothing is uploaded.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DOL="${1:-$ROOT/main.dol}"
DOL="$(realpath "$DOL")"
EXPECTED_SHA1="1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374"

for tool in sha1sum python3; do command -v "$tool" >/dev/null 2>&1 || { echo "Dependência ausente: $tool" >&2; exit 1; }; done
GC_DISCOVER="$ROOT/gcdiscover"
GCBE="$ROOT/gcbe"
[[ -x "$GC_DISCOVER" ]] || GC_DISCOVER="$(command -v gcdiscover || true)"
[[ -x "$GCBE" ]] || GCBE="$(command -v gcbe || true)"
[[ -x "$GC_DISCOVER" && -x "$GCBE" ]] || { echo "gcdiscover/gcbe ausentes. Use o pacote ARM64 completo." >&2; exit 1; }
[[ -f "$DOL" ]] || { echo "main.dol não encontrado: $DOL" >&2; exit 1; }

ACTUAL_SHA1="$(sha1sum "$DOL" | awk '{print $1}')"
[[ "$ACTUAL_SHA1" == "$EXPECTED_SHA1" ]] || {
  echo "SHA-1 inesperado: $ACTUAL_SHA1" >&2
  echo "Esperado para o main.dol GYWEE9: $EXPECTED_SHA1" >&2
  exit 1
}

mkdir -p "$ROOT/SHADER_CACHE"
echo "[1/2] Descobrindo funções PowerPC…"
"$GC_DISCOVER" --dol "$DOL" --out "$ROOT/symbols.txt" 2>&1 | tee "$ROOT/gcdiscover.log"
[[ -s "$ROOT/symbols.txt" ]] || { echo "gcdiscover não criou symbols.txt" >&2; exit 1; }

echo "[2/2] Recompilando o DOL para o blob ARM64…"
"$GCBE" --dol "$DOL" --symbols "$ROOT/symbols.txt" \
  --config "$ROOT/game-config/game.cfg" \
  --out "$ROOT/SHADER_CACHE/GYWEE9.gcbe" --progress 2>&1 | tee "$ROOT/gcbe.log"

python3 - "$ROOT/SHADER_CACHE/GYWEE9.gcbe" "$EXPECTED_SHA1" <<'PY'
import hashlib, pathlib, struct, sys
p = pathlib.Path(sys.argv[1])
b = p.read_bytes()
expected = bytes.fromhex(sys.argv[2])
if len(b) < 76 or b[:4] != b"GCBE":
    raise SystemExit("Blob GCBE inválido ou truncado.")
magic, version, flags, translator = struct.unpack_from("<4I", b, 0)
if (version, flags, translator) != (1, 0, 32):
    raise SystemExit(f"Versão/flags incompatíveis: version={version}, flags={flags}, translator={translator}")
if b[24:44] != expected:
    raise SystemExit("SHA-1 do DOL no blob não corresponde ao main.dol esperado.")
print(f"GCBE validado: {len(b)} bytes; SHA-256 {hashlib.sha256(b).hexdigest()}")
PY

echo
echo "Pré-tradução concluída."
echo "Cache: $ROOT/SHADER_CACHE/GYWEE9.gcbe"
echo "Símbolos: $ROOT/symbols.txt"
echo "Agora execute: bash $ROOT/run-hmawl.sh /caminho/HarvestMoon.rvz"
