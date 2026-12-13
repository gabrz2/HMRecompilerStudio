#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LAUNCHER="$REPO_ROOT/archr/Harvest Moon A Wonderful Life.sh"
TEMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TEMP_ROOT"' EXIT
XDG_DATA_HOME="$TEMP_ROOT/xdg"
GAMEDIR="$TEMP_ROOT/roms/ports/hmawl"
mkdir -p "$XDG_DATA_HOME/PortMaster" "$GAMEDIR/scripts" "$GAMEDIR/SHADER_CACHE"
cp "$LAUNCHER" "$TEMP_ROOT/launcher.sh"
: > "$GAMEDIR/HarvestMoon.rvz"
printf 'symbols\n' > "$GAMEDIR/symbols.txt"
printf 'gcbe\n' > "$GAMEDIR/SHADER_CACHE/GYWEE9.gcbe"

cat > "$XDG_DATA_HOME/PortMaster/control.txt" <<'CONTROL'
directory="$TEST_ROOT/roms"
CFW_NAME="test"
GPTOKEYB=true
sdl_controllerconfig="test-controller-map"
get_controls() { :; }
pm_platform_helper() { :; }
pm_finish() { :; }
CONTROL

cat > "$GAMEDIR/hmawl_port" <<'MOCK_APP'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$LAUNCH_TEST_ARGS"
env | grep -E '^GCRT_(DI|AUDIO|MODULE|OSLINK|VERBOSE)' | sort > "$LAUNCH_TEST_ENV"
MOCK_APP
chmod +x "$GAMEDIR/hmawl_port"

cat > "$GAMEDIR/scripts/capture-hmawl-gx-diagnostics.sh" <<'MOCK_CAPTURE'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$LAUNCH_TEST_CAPTURE_ARGS"
mkdir -p "$3/frames"
: > "$3/runtime.log"
MOCK_CAPTURE

run_launcher() {
  TEST_ROOT="$TEMP_ROOT" XDG_DATA_HOME="$XDG_DATA_HOME" \
  LAUNCH_TEST_ARGS="$TEMP_ROOT/app-args" \
  LAUNCH_TEST_ENV="$TEMP_ROOT/app-env" \
  LAUNCH_TEST_CAPTURE_ARGS="$TEMP_ROOT/capture-args" \
    bash "$TEMP_ROOT/launcher.sh" >/dev/null
}

GAMEDIR_PLACEHOLDER="$GAMEDIR"
# The launcher derives the test game's directory from the PortMaster variable.
sed -i "s|GAMEDIR=\"/\$directory/ports/hmawl\"|GAMEDIR=\"/\$directory/ports/hmawl\"|" "$TEMP_ROOT/launcher.sh"

touch "$GAMEDIR/ENABLE_GX_CAPTURE"
run_launcher
[[ ! -e "$GAMEDIR/ENABLE_GX_CAPTURE" ]]
[[ ! -e "$TEMP_ROOT/app-args" ]]
mapfile -t capture_args < "$TEMP_ROOT/capture-args"
[[ "${#capture_args[@]}" -eq 4 ]]
[[ "${capture_args[0]}" == "$GAMEDIR/HarvestMoon.rvz" ]]
[[ "${capture_args[1]}" == "60" ]]
[[ "${capture_args[3]}" == "120" ]]
[[ -d "${capture_args[2]}/frames" ]]
[[ -f "${capture_args[2]}/runtime.log" ]]

touch "$GAMEDIR/ENABLE_DIAGNOSTICS"
run_launcher
mapfile -t app_args < "$TEMP_ROOT/app-args"
[[ "${#app_args[@]}" -eq 3 ]]
grep -qx 'GCRT_DI_TRACE=1' "$TEMP_ROOT/app-env"
grep -qx 'GCRT_AUDIO_TRACE=1' "$TEMP_ROOT/app-env"
grep -qx 'GCRT_MODULE_TRACE=1' "$TEMP_ROOT/app-env"
grep -qx 'GCRT_OSLINK_TRACE=1' "$TEMP_ROOT/app-env"
grep -qx 'GCRT_VERBOSE=1' "$TEMP_ROOT/app-env"
[[ -s "$GAMEDIR/r36s-runtime.log" ]]

rm -f "$GAMEDIR/ENABLE_DIAGNOSTICS"
run_launcher
[[ -s "$TEMP_ROOT/app-args" ]]
[[ ! -s "$TEMP_ROOT/app-env" ]]

echo "Arch R launcher capture tests passed."
