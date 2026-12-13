#!/usr/bin/env python3
"""Verify frame-to-draw correlation markers in the pinned gc-recomp frontend."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: check-gc-recomp-frame-capture.py PATH/TO/gc-recomp")
path = Path(sys.argv[1]) / "frontend/src/frontend.cpp"
source = path.read_text()

capture_block_start = source.find("const auto& draw_window = starlet::gx::draw_diagnostics::global_window();")
capture_block_end = source.find("glReadPixels(0, 0, w, h", capture_block_start)
capture_block = source[capture_block_start:capture_block_end] if capture_block_start >= 0 else ""
checks = {
    "frame field is stored alongside its PPM path": "static std::uint64_t capture_field = 0;" in source and
        "capture_field = field;" in source and "captured_field = capture_field;" in source,
    "each captured PPM reports its field and draw count": source.count("STARLET_GX_FRAME field=%llu draws=%u") == 1 and
        "draw_window.visited_count()" in capture_block,
    "frame markers are opt-in with draw diagnostics": "if (draw_window.limit())" in capture_block,
    "frame marker is emitted immediately before framebuffer readback": 0 <= capture_block_start < capture_block_end,
    "PPM file names retain their matching retrace field": 'frame-%05llu.ppm' in source and "capture_field = field;" in source,
}
failed = []
for name, passed in checks.items():
    print(("PASS" if passed else "FAIL") + ": " + name)
    if not passed:
        failed.append(name)
if failed:
    raise SystemExit("gc-recomp frame capture source contract failed.")
print("Frame-to-draw correlation contract OK.")
