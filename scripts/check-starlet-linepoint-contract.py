#!/usr/bin/env python3
"""Check the pinned Starlet source contract used by the HMAWL line/point investigation.

This checks the conservative uniform-latch patch and pinned source contract; it is not a behavioral renderer test.
It prevents the investigation notes from silently drifting away from the pinned upstream
implementation. The real fix still requires behavioral tests and framebuffer comparison.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1])
direct = (root / "src/gx/gles/direct.cpp").read_text()
stream = (root / "src/gx/vertex_stream.cpp").read_text()
header = (root / "include/starlet/gx/vertex_stream.hpp").read_text()
line_point = (root / "src/gx/line_point.cpp").read_text()

checks = {
    "line/point batching rejects only non-expanded matrix records":
        "(format.matrices && !expanded)) return false" in direct,
    "line/point path requires successful batched draw":
        "GX lines and points need a fast unlit program without per-vertex matrices" in direct,
    "stream format reserves 3 packed matrix words":
        "if (f.matrices) f.stride = static_cast<std::uint16_t>(f.stride + 12);" in stream,
    "matrix words store PN/TEX row indices":
        "words[m / 3] |= row << ((m % 3) * 8);" in stream,
    "matrix words are stored at matrix_offset":
        "std::memcpy(out + format.matrix_offset(), words.data(), 12);" in stream,
    "line/point expansion consumes already eye-space records":
        "expand_lines_points(draw.primitive, expansion.data(), result.vertices" in direct,
    "line/point helper reads eye-space position":
        "std::memcpy(&e, records + v * stride, 12);" in line_point,
    "uniform explicit matrix records are checked before transform":
        "std::memcmp(record + format.matrix_offset(), expected.data(), sizeof expected)" in direct,
    "matrix words removed from transformed batched layout":
        "batched.matrices = false;" in direct,
    "record layout documents packed PN/TEX words":
        "PN|TEX0|TEX1" in header,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
if failed:
    raise SystemExit("Starlet source contract changed; review the investigation before patching.")
print("Source contract OK. Behavioral rendering and HUD correctness remain unproven.")
