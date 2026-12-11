#!/usr/bin/env python3
"""Regression tests for the conservative Starlet line/point patch applicator.

These tests validate patch application, idempotency and fail-closed behavior.
They do NOT execute GX rendering or prove HUD correctness.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

PATCH = Path(__file__).with_name("patch-starlet-linepoint-uniform-matrices.py")
BASE = """if (draw.merged() || (!expanded && draw.vertex_count > 64) || format.matrices) return false;
        if (!result) throw std::runtime_error(result.message);
        const auto registers = capture_tev_uniforms(state).registers;
        auto batched = format;
        batched.normal_vectors = 0;
"""

def apply(source: str):
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "direct.cpp"
        target.write_text(source)
        result = subprocess.run(
            [sys.executable, str(PATCH), str(target)],
            text=True, capture_output=True,
        )
        return result.returncode, target.read_text(), result.stdout + result.stderr

def check(name, condition):
    print(("PASS" if condition else "FAIL") + ": " + name)
    if not condition:
        raise SystemExit(1)

rc, patched, output = apply(BASE)
check("applies to the expected upstream anchors", rc == 0)
check("allows matrix records only on expanded path", "(format.matrices && !expanded)" in patched)
check("checks every expanded vertex against matrix latches", "v < result.vertices" in patched and "std::memcmp(record + format.matrix_offset()" in patched)
check("adds bounded opt-in HUD matrix diagnostics", "HMAWL_GX_LINEPOINT_TRACE" in patched and "trace_count++ < 32" in patched)
check("does not log vertex or texture payloads", "actual=%08x,%08x,%08x expected=" in patched)
check("removes matrix attributes only after the equality check", "batched.matrices = false;" in patched)
check("reports successful patch", "Applied conservative" in output)

rc2, patched_twice, _ = apply(patched)
check("is idempotent", rc2 == 0 and patched_twice == patched)

drift = BASE.replace("format.matrices) return false;", "some_new_guard) return false;")
rc3, unchanged, error = apply(drift)
check("fails closed when upstream guard drifts", rc3 != 0 and unchanged == drift and "refusing unsafe patch" in error)

print("Patch applicator regression tests passed; renderer behavior remains untested.")
