#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SOURCE="$REPO_ROOT/scripts/capture-hmawl-gx-diagnostics.sh"
TEMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TEMP_ROOT"' EXIT
PACKAGE="$TEMP_ROOT/package"
mkdir -p "$PACKAGE/scripts" "$PACKAGE/SHADER_CACHE"
cp "$SOURCE" "$PACKAGE/scripts/capture-hmawl-gx-diagnostics.sh"
printf 'fixture\n' > "$PACKAGE/symbols.txt"
printf 'fixture\n' > "$PACKAGE/SHADER_CACHE/GYWEE9.gcbe"
: > "$PACKAGE/test.rvz"

cat > "$PACKAGE/hmawl_port" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$CAPTURE_TEST_ARGS"
MOCK
chmod +x "$PACKAGE/hmawl_port"

CAPTURE_TEST_ARGS="$TEMP_ROOT/args" bash "$PACKAGE/scripts/capture-hmawl-gx-diagnostics.sh" \
  "$PACKAGE/test.rvz" 5 "$TEMP_ROOT/output" 120 >/dev/null
mapfile -t args < "$TEMP_ROOT/args"

assert_eq() {
  local expected="$1" actual="$2" label="$3"
  [[ "$actual" == "$expected" ]] || {
    echo "FAIL: $label (expected '$expected', got '$actual')" >&2
    exit 1
  }
}
assert_eq 13 "${#args[@]}" "argument count"
assert_eq "$PACKAGE/test.rvz" "${args[0]}" "disc path"
assert_eq "$PACKAGE/SAVES" "${args[1]}" "save directory"
assert_eq "$PACKAGE/SHADER_CACHE" "${args[2]}" "shader cache directory"
assert_eq --seconds "${args[3]}" "duration option"
assert_eq 5 "${args[4]}" "duration"
assert_eq --capture "${args[5]}" "capture option"
assert_eq "$TEMP_ROOT/output/frames" "${args[6]}" "frame output directory"
assert_eq --capture-every "${args[7]}" "capture interval option"
assert_eq 120 "${args[8]}" "capture interval"
assert_eq --env "${args[9]}" "diagnostics environment option"
assert_eq STARLET_GX_DRAW_DIAGNOSTICS=256 "${args[10]}" "bounded draw limit"
assert_eq --env "${args[11]}" "verbosity environment option"
assert_eq GCRT_VERBOSE=1 "${args[12]}" "runtime verbosity"
[[ -d "$TEMP_ROOT/output/frames" ]]
[[ -f "$TEMP_ROOT/output/runtime.log" ]]

if CAPTURE_TEST_ARGS="$TEMP_ROOT/args" bash "$PACKAGE/scripts/capture-hmawl-gx-diagnostics.sh" \
   "$PACKAGE/test.rvz" 61 "$TEMP_ROOT/bad-duration" 120 >/dev/null 2>&1; then
  echo "FAIL: duration above 60 seconds was accepted." >&2
  exit 1
fi
if CAPTURE_TEST_ARGS="$TEMP_ROOT/args" bash "$PACKAGE/scripts/capture-hmawl-gx-diagnostics.sh" \
   "$PACKAGE/test.rvz" 5 "$TEMP_ROOT/bad-interval" 119 >/dev/null 2>&1; then
  echo "FAIL: capture interval below 120 fields was accepted." >&2
  exit 1
fi

echo "GX diagnostic capture launcher tests passed."
