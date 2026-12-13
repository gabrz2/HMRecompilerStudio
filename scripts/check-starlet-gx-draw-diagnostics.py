#!/usr/bin/env python3
"""Verify the pinned Starlet GX diagnostics contract after patch application."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: check-starlet-gx-draw-diagnostics.py PATH/TO/starlet")
root = Path(sys.argv[1])
direct = (root / "src/gx/gles/direct.cpp").read_text()
header = (root / "include/starlet/gx/draw_diagnostics.hpp").read_text()

checks = {
    "opt-in environment variable and hard draw cap": "STARLET_GX_DRAW_DIAGNOSTICS" in header and "max_draws = 256" in header and "STARLET_GX_DRAW_DIAGNOSTICS_STRIDE" in header and "max_draw_stride = 1000000" in header,
    "UV scanning has a fixed vertex cap": "max_uv_samples = 512" in header and "summarize_uv(" in direct,
    "texture format, dimensions, address and sampler are recorded": all(x in direct for x in (
        "item.format =", "item.width =", "item.height =", "item.address =", "item.min_filter =")),
    "TLUT metadata and palette generation are recorded": "item.tlut = texture.bp_words[6]" in direct and "item.palette_generation = palette_generation(state, texture)" in direct,
    "TEV routing, combiner operations and alpha-test state are recorded": all(x in direct for x in (
        "routed.stage =", "routed.map = stage.texture_map", "routed.coordinate = stage.texture_coord",
        "routed.color_operation =", "routed.alpha_operation =", "routed.color_inputs =", "routed.alpha_konst_kind =",
        "summary.alpha_compare_a =")),
    "UV ranges are aggregate samples, not per-vertex dumps": "range.min_s" in direct and "range.max_t" in direct and "max_uv_samples" in header,
    "diagnostics have exactly three draw-path hooks": direct.count("log_gx_draw_diagnostic(state, draw,") == 3,
    "no texture payload extraction is used by diagnostics": all(x not in direct for x in (
        "draw_diagnostics::capture_texture", "draw_diagnostics::TextureLevel", "draw_diagnostics::TexturePaletteChunk")),
}
failed = []
for name, passed in checks.items():
    print(("PASS" if passed else "FAIL") + ": " + name)
    if not passed:
        failed.append(name)
if failed:
    raise SystemExit("Starlet GX draw diagnostics source contract failed.")
print("Source contract OK; runtime output remains metadata-only.")
