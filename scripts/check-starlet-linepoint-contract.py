#!/usr/bin/env python3
"""Check the pinned Starlet source contract for per-vertex GX line/point matrices.

This validates patch application anchors and implementation structure. The
separate C++ line-point test exercises per-vertex TEX offset selection, but
neither check proves the full Harvest Moon HUD renders correctly.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1])
direct = (root / "src/gx/gles/direct.cpp").read_text()
stream = (root / "src/gx/vertex_stream.cpp").read_text()
header = (root / "include/starlet/gx/vertex_stream.hpp").read_text()
line_point_header = (root / "include/starlet/gx/line_point.hpp").read_text()
line_point = (root / "src/gx/line_point.cpp").read_text()

checks = {
    "matrix records are allowed only on expanded line/point draws":
        "(format.matrices && !expanded)) return false" in direct,
    "per-vertex PN matrix selects CPU eye transform":
        "eye_transforms[vertex_pn]->apply(position, eye)" in direct,
    "explicit matrix streams bind the complete XF matrix block":
        "if (format.matrices) full_matrix_rows(state);" in direct,
    "per-vertex texture matrix rows are validated":
        "row + rows > 64" in direct,
    "batched stride preserves the packed matrix words":
        "(batched.matrices ? 12u : 0u)" in direct,
    "batched records copy their PN/TEX matrix words":
        "in + format.matrix_offset(), 12" in direct,
    "line-point setup precomputes row-specific texture offsets":
        "setup.matrix_offsets[i][row]" in direct,
    "line-point expansion reads each vertex TEX index":
        "matrix_words[slot / 3]" in line_point and "matrix_offsets[i][row]" in line_point,
    "invalid per-vertex offset data is rejected":
        "invalid per-vertex matrix" in line_point,
    "stream format reserves three packed matrix words":
        "if (f.matrices) f.stride = static_cast<std::uint16_t>(f.stride + 12);" in stream,
    "matrix words store PN/TEX row indices":
        "words[m / 3] |= row << ((m % 3) * 8);" in stream,
    "matrix words are stored at matrix_offset":
        "std::memcpy(out + format.matrix_offset(), words.data(), 12);" in stream,
    "record layout documents packed PN/TEX words":
        "PN|TEX0|TEX1" in header,
    "LinePointSetup declares per-texgen/per-row offsets":
        "matrix_offsets{}" in line_point_header and "matrix_offset_texgens" in line_point_header,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
if failed:
    raise SystemExit("Starlet per-vertex line/point source contract failed; review before building.")
print("Source contract OK. Full framebuffer/HUD correctness remains unproven.")
