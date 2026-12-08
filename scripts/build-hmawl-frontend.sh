#!/usr/bin/env bash
# Build the R36S SDL2/GLES frontend. The original game disc stays on the user's device.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${HM_WORK:-$ROOT/build-hmawl}"
GC_DIR="${GC_RECOMP_DIR:-$WORK/gc-recomp}"
GC_RECOMP_REF="${GC_RECOMP_REF:-f0478559373feaa08deac2a4a5f117d978b6cf21}"
BUILD="${HM_FRONTEND_BUILD:-$ROOT/build-hmawl-frontend}"

for cmd in git cmake ninja clang clang++; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "Dependência ausente: $cmd" >&2; exit 1; }
done

ARCH="$(uname -m)"
case "$ARCH" in aarch64|arm64) ;; *) echo "Build esperado em Linux AArch64; arquitetura atual: $ARCH" >&2; exit 1;; esac

if [[ ! -d "$GC_DIR/.git" ]]; then
  mkdir -p "$(dirname "$GC_DIR")"
  git clone https://github.com/Producdevity/gc-recomp.git "$GC_DIR"
fi
git -C "$GC_DIR" fetch --depth 1 origin "$GC_RECOMP_REF"
git -C "$GC_DIR" checkout --detach FETCH_HEAD
git -C "$GC_DIR" submodule update --init --recursive

mkdir -p "$BUILD"
echo "Configurando frontend SDL2/OpenGL ES 3.1…"
cmake -S "$ROOT/native-port" -B "$BUILD" -G Ninja \
  -DCMAKE_C_COMPILER=clang \
  -DCMAKE_CXX_COMPILER=clang++ \
  -DCMAKE_BUILD_TYPE=Release \
  -DGC_RECOMP_DIR="$GC_DIR"

echo "Compilando launcher hmawl_port…"
cmake --build "$BUILD" --parallel "${JOBS:-2}" --target hmawl_port

echo
echo "Executável: $BUILD/hmawl_port"
echo "Execute a partir da raiz do projeto:"
echo "  $BUILD/hmawl_port /caminho/para/jogo.rvz ./SAVES ./SHADER_CACHE"
echo
echo "O primeiro lançamento traduz o DOL da imagem do usuário e cria o cache."
echo "Isso ainda é uma versão experimental; valide GL/GX, áudio DSP, controles e módulos REL."
