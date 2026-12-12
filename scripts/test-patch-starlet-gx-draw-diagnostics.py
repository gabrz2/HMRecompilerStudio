#!/usr/bin/env python3
"""Regression tests for the Starlet GX draw-diagnostics patch applicator."""
from pathlib import Path
import subprocess
import sys
import tempfile

PATCH = Path(__file__).with_name("patch-starlet-gx-draw-diagnostics.py")

DIRECT = r"""#include "starlet/gx/gles/direct.hpp"
    static std::uint64_t palette_generation(const State& state, const TextureDescriptor& d) {
        const auto bytes = palette_bytes(d.format);
        std::uint64_t generation = 0;
        if (bytes && !state.palette_generation(d.palette_offset, bytes, generation)) return ~std::uint64_t{0};
        return generation;
    }
    bool same_palettes(const State& state, const Program& p) const {
    }
    bool draw_batched() {
        const auto registers = capture_tev_uniforms(state).registers;
    }
    bool cached_geometry() {
                g = converted.indices ? insert_geometry(state, draw, memory, hash, format, converted) : nullptr;
    }
    bool streamed_geometry() {
        if (result.indices && !format.matrices && outside_clip(state, state.matrix_index(0), object_bounds)) {
    }
}
"""

def check(name, passed):
    print(("PASS" if passed else "FAIL") + ": " + name)
    if not passed:
        raise SystemExit(1)

def make_tree(root: Path, source: str):
    direct = root / "src/gx/gles/direct.cpp"
    direct.parent.mkdir(parents=True, exist_ok=True)
    direct.write_text(source)

def apply(root: Path):
    return subprocess.run([sys.executable, str(PATCH), str(root)], text=True, capture_output=True)

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary) / "starlet"
    make_tree(root, DIRECT)
    first = apply(root)
    if first.returncode:
        print(first.stderr, first.stdout)
    check("applies the bounded diagnostics to all draw paths", first.returncode == 0)
    direct_path = root / "src/gx/gles/direct.cpp"
    header_path = root / "include/starlet/gx/draw_diagnostics.hpp"
    direct = direct_path.read_text()
    header = header_path.read_text()
    check("writes the standalone metadata formatter", "max_line_bytes = 8192" in header)
    check("adds three runtime hooks", direct.count("log_gx_draw_diagnostic(state, draw,") == 3)
    before = direct
    second = apply(root)
    check("reapplication is idempotent", second.returncode == 0 and direct_path.read_text() == before)

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary) / "starlet"
    changed = DIRECT.replace("const auto registers =", "const auto other_registers =", 1)
    make_tree(root, changed)
    before = (root / "src/gx/gles/direct.cpp").read_text()
    failed = apply(root)
    check("source drift fails closed", failed.returncode != 0 and "anchor changed" in failed.stderr)
    check("failed application writes no partial helper or source changes",
          (root / "src/gx/gles/direct.cpp").read_text() == before and
          not (root / "include/starlet/gx/draw_diagnostics.hpp").exists())

print("Starlet GX diagnostics patch-applicator tests passed.")
