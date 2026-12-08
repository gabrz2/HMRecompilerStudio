#!/usr/bin/env bash
# Build the native AArch64 gc-recomp tools and translate a user-supplied DOL.
# The game executable and disc image stay local; this script never uploads them.
set -Eeuo pipefail

usage() {
  cat <<'EOF'
Uso:
  build-hmawl-gcbe.sh /caminho/main.dol [imagem.iso|imagem.rvz] [segundos-headless]

Variáveis opcionais:
  HM_WORK       Diretório de trabalho (padrão: ./build-hmawl)
  GC_RECOMP_DIR Checkout gc-recomp (padrão: $HM_WORK/gc-recomp)
  JOBS          Paralelismo CMake (padrão: 2)
  GAME_CONFIG   Arquivo de configuração gc-recomp (padrão: game-config/game.cfg)

O script exige Linux AArch64/ARM64. Em Android, execute dentro de um Debian/Ubuntu
proot com toolchain C/C++, CMake, Ninja e Git disponíveis.
EOF
}

[[ $# -ge 1 && $# -le 3 ]] || { usage; exit 2; }
DOL="$(realpath "$1")"
DISC=""
SECONDS_TO_RUN="${3:-30}"
[[ -f "$DOL" ]] || { echo "DOL não encontrado: $DOL" >&2; exit 1; }
if [[ $# -ge 2 ]]; then
  DISC="$(realpath "$2")"
  [[ -f "$DISC" ]] || { echo "Imagem não encontrada: $DISC" >&2; exit 1; }
fi

ARCH="$(uname -m)"
case "$ARCH" in aarch64|arm64) ;; *) echo "Arquitetura atual: $ARCH. Este build deve ser executado em Linux AArch64." >&2; exit 1;; esac

for cmd in git cmake ninja clang clang++ python3; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "Dependência ausente: $cmd" >&2; exit 1; }
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${HM_WORK:-$ROOT/build-hmawl}"
GC_DIR="${GC_RECOMP_DIR:-$WORK/gc-recomp}"
GC_RECOMP_REF="${GC_RECOMP_REF:-f0478559373feaa08deac2a4a5f117d978b6cf21}"
BUILD="$WORK/build"
OUT="$WORK/output"
CONFIG="${GAME_CONFIG:-$ROOT/game-config/game.cfg}"
mkdir -p "$WORK" "$OUT"

if [[ ! -d "$GC_DIR/.git" ]]; then
  mkdir -p "$(dirname "$GC_DIR")"
  git clone https://github.com/Producdevity/gc-recomp.git "$GC_DIR"
fi
git -C "$GC_DIR" fetch --depth 1 origin "$GC_RECOMP_REF"
git -C "$GC_DIR" checkout --detach FETCH_HEAD
git -C "$GC_DIR" submodule update --init --recursive

[[ -d "$GC_DIR/third_party/starlet" ]] || { echo "Submódulo Starlet não foi encontrado." >&2; exit 1; }
if [[ ! -f "$CONFIG" ]]; then
  : > "$WORK/game.cfg"
  CONFIG="$WORK/game.cfg"
fi

echo "[1/4] Configurando gc-recomp para AArch64 nativo…"
cmake -S "$GC_DIR" -B "$BUILD" -G Ninja \
  -DCMAKE_C_COMPILER=clang \
  -DCMAKE_CXX_COMPILER=clang++ \
  -DCMAKE_CXX_FLAGS="-include cstdint" \
  -DCMAKE_BUILD_TYPE=Release \
  -DGC_BUILD_RECOMPILER=ON \
  -DGC_BACKEND=ON \
  -DGC_FRONTEND=OFF \
  -DGC_TESTS=OFF \
  -DSTARLET_TESTS=OFF

echo "[2/4] Compilando gcrecomp, gcdiscover, gcbe e runtime headless…"
cmake --build "$BUILD" --parallel "${JOBS:-2}" --target gcrecomp gcdiscover gcbe gc-headless-gcbe

echo "[3/4] Descobrindo funções PowerPC com gcdiscover…"
"$BUILD/gcdiscover" --dol "$DOL" --out "$OUT/symbols.txt" 2>&1 | tee "$OUT/gcdiscover.log"

echo "[4/4] Traduzindo o DOL para imagem de código AArch64…"
"$BUILD/gcbe" --dol "$DOL" --symbols "$OUT/symbols.txt" --config "$CONFIG" \
  --out "$OUT/HarvestMoonAWL.gcbe" --progress 2>&1 | tee "$OUT/gcbe.log"

echo
echo "Imagem gcbe criada: $OUT/HarvestMoonAWL.gcbe"
echo "Símbolos: $OUT/symbols.txt"
echo "Logs: $OUT/gcdiscover.log e $OUT/gcbe.log"

if [[ -n "$DISC" ]]; then
  echo
  echo "Teste headless por $SECONDS_TO_RUN segundos de tempo convidado…"
  mkdir -p "$OUT/saves" "$OUT/cache"
  GCBE_BLOB="$OUT/HarvestMoonAWL.gcbe" \
  GCRT_VIRTUAL_TIME=1 \
  GCRT_SAVES="$OUT/saves" \
  GCRT_VERBOSE=1 \
  "$BUILD/gc-headless-gcbe" "$DISC" "$SECONDS_TO_RUN" 2>&1 | tee "$OUT/headless.log"
  echo "Log do teste: $OUT/headless.log"
fi

echo
echo "Aviso: gerar a imagem gcbe não garante que o jogo já seja jogável."
echo "Áudio/DSP, GX, módulos REL, controles e desempenho ainda precisam de validação."
