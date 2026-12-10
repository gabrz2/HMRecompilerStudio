#!/usr/bin/env bash
# Collect Arch R compatibility information for the experimental HMAWL port.
set +e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/archr-diagnostic.txt"
{
  echo "HM AWL / Arch R diagnostic"
  date -Is 2>/dev/null
  echo
  echo "[SYSTEM]"
  uname -a
  uname -m
  getconf GNU_LIBC_VERSION 2>&1
  cat /etc/os-release 2>/dev/null
  echo
  echo "[DEVICE]"
  echo "HW_DEVICE=$HW_DEVICE"
  echo "DEVICE_CPU=$DEVICE_CPU"
  echo "DEVICE_ARCH=$DEVICE_ARCH"
  echo "DISPLAY_WIDTH=$DISPLAY_WIDTH"
  echo "DISPLAY_HEIGHT=$DISPLAY_HEIGHT"
  echo
  echo "[GPU]"
  if [ -d /sys/module/panfrost ]; then echo "GPU=panfrost"; elif [ -e /dev/mali0 ]; then echo "GPU=libmali"; else echo "GPU=unknown"; fi
  command -v gpudriver >/dev/null 2>&1 && gpudriver 2>&1
  ls -l /dev/mali0 /dev/dri/card0 /dev/dri/renderD128 2>&1
  echo
  echo "[DISPLAY/AUDIO]"
  echo "SDL_VIDEODRIVER=${SDL_VIDEODRIVER:-}"
  echo "SDL_AUDIODRIVER=${SDL_AUDIODRIVER:-}"
  echo "WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-}"
  echo "XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-}"
  echo "LD_LIBRARY_PATH=${LD_LIBRARY_PATH:-}"
  echo
  echo "[LIBRARIES]"
  for lib in libSDL2-2.0.so.0 libGLESv2.so.2 libEGL.so.1 libgbm.so.1 libpulse.so.0 libstdc++.so.6; do
    printf "%s: " "$lib"
    ldconfig -p 2>/dev/null | grep -m1 "$lib" || echo "não encontrado no cache ldconfig"
  done
  echo
  echo "[HMAWL BINARIES]"
  for bin in hmawl_port gcdiscover gcbe gc-headless-gcbe; do
    if [ -x "$ROOT/$bin" ]; then
      echo "-- $bin"
      file "$ROOT/$bin"
      ldd "$ROOT/$bin" 2>&1
    else
      echo "$bin: ausente"
    fi
  done
  echo
  echo "[GAME FILES]"
  for f in main.dol HarvestMoon.rvz symbols.txt SHADER_CACHE/GYWEE9.gcbe gcdiscover.log gcbe.log headless.log ENABLE_DIAGNOSTICS r36s-runtime.log; do
    [ -f "$ROOT/$f" ] && ls -lh "$ROOT/$f" || echo "$f: ausente"
  done
} > "$OUT" 2>&1
echo "Diagnóstico salvo em: $OUT"
echo "Envie esse arquivo e, se houver, gcdiscover.log, gcbe.log e headless.log."
