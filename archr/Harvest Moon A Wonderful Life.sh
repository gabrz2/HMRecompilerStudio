#!/bin/bash
# PORTMASTER: hmawl.zip, Harvest Moon A Wonderful Life.sh
# Native experimental GameCube port for Arch R (RK3326/aarch64).
XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"

if [ -d "/opt/system/Tools/PortMaster/" ]; then
    controlfolder="/opt/system/Tools/PortMaster"
elif [ -d "/opt/tools/PortMaster/" ]; then
    controlfolder="/opt/tools/PortMaster"
elif [ -d "$XDG_DATA_HOME/PortMaster/" ]; then
    controlfolder="$XDG_DATA_HOME/PortMaster"
else
    controlfolder="/roms/ports/PortMaster"
fi

[ -f "$controlfolder/control.txt" ] || {
    echo "PortMaster control.txt não encontrado: $controlfolder"
    exit 1
}
source "$controlfolder/control.txt"
[ -f "$controlfolder/mod_${CFW_NAME}.txt" ] && source "$controlfolder/mod_${CFW_NAME}.txt"

GAMEDIR="/$directory/ports/hmawl"
cd "$GAMEDIR" || {
    echo "Pasta do port não encontrada: $GAMEDIR"
    pm_finish
    exit 1
}

# Arch R exposes Wayland + SDL2 GLES and routes audio through PipeWire/PulseAudio.
export SDL_VIDEODRIVER="${SDL_VIDEODRIVER:-wayland}"
export SDL_AUDIODRIVER="${SDL_AUDIODRIVER:-pulseaudio}"
# Match the app_id used by Arch R pm_platform_helper/sway fullscreen.
export SDL_APP_ID="hmawl_port"
# Legacy SDL2 Wayland/X11 class hints for systems older than unified SDL_APP_ID support.
export SDL_VIDEO_WAYLAND_WMCLASS="hmawl_port"
export SDL_VIDEO_X11_WMCLASS="hmawl_port"

# Generate the R36S controller mapping and set Arch R compatibility library paths.
get_controls
export SDL_GAMECONTROLLERCONFIG="$sdl_controllerconfig"

DISC="$GAMEDIR/HarvestMoon.rvz"
DOL="$GAMEDIR/main.dol"
if [ ! -f "$DISC" ]; then
    echo "Coloque sua imagem original em: $DISC"
    pm_finish
    exit 1
fi

if [ ! -s "$GAMEDIR/symbols.txt" ] || [ ! -s "$GAMEDIR/SHADER_CACHE/GYWEE9.gcbe" ]; then
    if [ ! -f "$DOL" ]; then
        echo "Cache ARM64 ausente. Coloque main.dol em $DOL ou pré-traduza no Debian AArch64 do celular e copie symbols.txt + SHADER_CACHE/GYWEE9.gcbe."
        pm_finish
        exit 1
    fi
    echo "Preparando tradução ARM64 do DOL GYWEE9. A primeira execução pode demorar."
    if ! bash "$GAMEDIR/scripts/pretranslate-hmawl.sh" "$DOL"; then
        echo "A pré-tradução falhou. Consulte gcdiscover.log e gcbe.log em $GAMEDIR."
        pm_finish
        exit 1
    fi
fi

mkdir -p "$GAMEDIR/SAVES" "$GAMEDIR/SHADER_CACHE"

# Enable PortMaster exit hotkey handling. SDL itself reads the Arch R controller database.
$GPTOKEYB "hmawl_port" &
# The native frontend creates a fullscreen Wayland window with app_id hmawl_port.
pm_platform_helper "$GAMEDIR/hmawl_port"
if [ -f "$GAMEDIR/ENABLE_GX_CAPTURE" ]; then
    rm -f "$GAMEDIR/ENABLE_GX_CAPTURE"
    CAPTURE_DIR="$GAMEDIR/gx-diagnostics-$(date +%Y%m%d-%H%M%S)"
    echo "GX capture enabled; local output: $CAPTURE_DIR"
    bash "$GAMEDIR/scripts/capture-hmawl-gx-diagnostics.sh" "$DISC" 60 "$CAPTURE_DIR" 120
    status=$?
elif [ -f "$GAMEDIR/ENABLE_DIAGNOSTICS" ]; then
    export GCRT_DI_TRACE=1
    export GCRT_AUDIO_TRACE=1
    export GCRT_MODULE_TRACE=1
    export GCRT_OSLINK_TRACE=1
    export GCRT_VERBOSE=1
    echo "HMAWL diagnostics enabled; log: $GAMEDIR/r36s-runtime.log"
    set -o pipefail
    "$GAMEDIR/hmawl_port" "$DISC" "$GAMEDIR/SAVES" "$GAMEDIR/SHADER_CACHE" 2>&1 | tee "$GAMEDIR/r36s-runtime.log"
    status=${PIPESTATUS[0]}
else
    "$GAMEDIR/hmawl_port" "$DISC" "$GAMEDIR/SAVES" "$GAMEDIR/SHADER_CACHE"
    status=$?
fi
pm_finish
exit "$status"
