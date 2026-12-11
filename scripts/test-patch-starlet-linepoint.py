#!/usr/bin/env python3
"""Regression tests for the Starlet per-vertex GX line/point patch.

The patch-applicator tests check anchoring, atomic failure and idempotency.
Behavioral expansion of per-vertex texture offsets is exercised separately by
line_point_matrix_test.cpp against the pinned Starlet line_point.cpp.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

PATCH = Path(__file__).with_name("patch-starlet-linepoint-uniform-matrices.py")

HEADER = """struct LinePointSetup {
    std::array<std::array<float, 4>, 8> offsets{};
};"""

LINE_POINT = """#include <cmath>
#include <cstring>
        if (!ds && !dt) return;
        for (unsigned k = 0; k < 8; ++k) {
            if (!(format.texcoords & (1u << k))) continue;
            const auto& o = setup.offsets[k];
            float st[2];
            std::memcpy(st, out + format.texcoord_offset(k), sizeof st);
            st[0] += ds * o[0] + dt * o[2];
            st[1] += ds * o[1] + dt * o[3];
            std::memcpy(out + format.texcoord_offset(k), st, sizeof st);
        }"""

DIRECT = r"""#include <list>
#include <map>
static LinePointSetup line_point_setup(const State& state, const DirectProgram& plan, std::uint8_t primitive) {
        const float amount = line_point_texture_offset((sizes >> (points ? 19 : 16)) & 7);
        if (!amount) return setup;
        const auto& transform = plan.transform;
        std::array<bool, 8> used{};
        for (unsigned i = 0; i < transform.texgen_count; ++i) {
            if (!((state.bp(static_cast<std::uint8_t>(0x30 + 2 * i)) >> (points ? 19 : 18)) & 1)) continue;
            const auto& g = transform.texgens[i];
            if (g.type != 0 || g.source_row < 5 || g.source_row > 12 || g.projected || g.normalize || g.input_abc1)
                throw std::runtime_error("GX line and point texture offsets need an affine texgen from a texture coordinate");
            float m[8], q[12];
            std::memcpy(m, state.xf_data() + state.matrix_index(static_cast<std::uint8_t>(1 + i)) * 4, sizeof m);
            float a = m[0], b = m[1], c = m[4], d = m[5];
            if (transform.dual_texture) {
                std::memcpy(q, state.xf_data() + 0x500 + g.post_row * 4, sizeof q);
                if (q[8] || q[9]) throw std::runtime_error("GX line and point texture offsets need an affine post-transform");
                const float pa = q[0] * a + q[1] * c, pb = q[0] * b + q[1] * d, pc = q[4] * a + q[5] * c, pd = q[4] * b + q[5] * d;
                a = pa; b = pb; c = pc; d = pd;
            }
            const float det = a * d - b * c;
            if (!std::isfinite(det) || !det) throw std::runtime_error("GX line and point texture offsets need an invertible texgen");
            const std::array<float, 4> offset{{d * amount / det, -c * amount / det, -b * amount / det, a * amount / det}};
            const unsigned input = g.source_row - 5u;
            if (used[input] && setup.offsets[input] != offset)
                throw std::runtime_error("GX line and point texture offsets disagree on a shared input coordinate");
            used[input] = true;
            setup.offsets[input] = offset;
        }
        return setup;
    }
    bool draw_batched(Program& base, const State& state, const Draw& draw, MemoryReader& memory, TextureCmprModel cmpr) {
        const auto format = stream_format(draw.layout);
        const bool expanded = line_point(draw);
        if (draw.merged() || (!expanded && draw.vertex_count > 64) || format.matrices) return false;
        const unsigned pn = state.matrix_index(0);
        if (pn > 61) return false;
        const auto& transform = base.plan->transform;
        for (unsigned i = 0; i < transform.texgen_count; ++i) {
            if (transform.texgens[i].type >= 2) continue;
            const unsigned row = state.matrix_index(static_cast<std::uint8_t>(1 + i));
            if (row + 3 > pn && row < pn + 3) return false;
        }
        const auto setup = expanded ? line_point_setup(state, *p->plan, draw.primitive) : LinePointSetup{};
        std::array<std::uint32_t, 3> latches;
        pack_matrix_rows(state, p->plan->transform, true, latches);
        const Blocks blocks{matrix_block(), shared_offset(state, *p, 0), post_offset(state, *p)};
        auto batched = format;
        batched.normal_vectors = 0;
        batched.registers = true;
        batched.stride = static_cast<std::uint16_t>(batched.texcoord_offset(8) + 32);
            std::memcpy(out + batched.texcoord_offset(0), in + format.texcoord_offset(0), texcoord_bytes);
            std::memcpy(out + batched.register_offset(), registers.data(), sizeof registers);
        float m[12];
        std::memcpy(m, state.xf_data() + pn * 4, sizeof m);
        const StreamEyeTransform eye_transform(m);
            float eye[3];
            eye_transform.apply(position, eye);
            if (verify_eye) {
                float reference[3];
                for (unsigned k = 0; k < 3; ++k)
                    reference[k] = m[k * 4] * position[0] + m[k * 4 + 1] * position[1] + m[k * 4 + 2] * position[2] + m[k * 4 + 3];
                if (std::memcmp(reference, eye, sizeof eye)) throw std::runtime_error("SIMD eye transform differs from scalar");
            }"""

def make_tree(root: Path, direct: str = DIRECT):
    header = root / "include/starlet/gx/line_point.hpp"
    line_point = root / "src/gx/line_point.cpp"
    direct_path = root / "src/gx/gles/direct.cpp"
    for path in (header, line_point, direct_path):
        path.parent.mkdir(parents=True, exist_ok=True)
    header.write_text(HEADER)
    line_point.write_text(LINE_POINT)
    direct_path.write_text(direct)

def apply(root: Path):
    return subprocess.run([sys.executable, str(PATCH), str(root)], text=True, capture_output=True)

def check(name, condition):
    print(("PASS" if condition else "FAIL") + ": " + name)
    if not condition:
        raise SystemExit(1)

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / "starlet"
    make_tree(root)
    rc = apply(root)
    if rc.returncode:
        print("PATCH STDERR:", rc.stderr)
        print("PATCH STDOUT:", rc.stdout)
    check("applies to all three expected upstream files", rc.returncode == 0)
    header = (root / "include/starlet/gx/line_point.hpp").read_text()
    line_point = (root / "src/gx/line_point.cpp").read_text()
    direct = (root / "src/gx/gles/direct.cpp").read_text()
    check("stores per-texgen/per-row offset tables", "matrix_offsets{}" in header and "matrix_offset_texgens" in header)
    check("expansion selects TEX rows from each source vertex", "matrix_words[slot / 3]" in line_point and "matrix_offsets[i][row]" in line_point)
    check("only expanded line/point records may carry matrix words", "(format.matrices && !expanded)" in direct)
    check("per-vertex PN position transform is implemented", "eye_transforms[vertex_pn]->apply(position, eye)" in direct)
    check("full XF matrix block is bound for TEX indices", "if (format.matrices) full_matrix_rows(state);" in direct)
    check("batched records retain packed PN/TEX matrix words", "batched.matrices ? 12u : 0u" in direct and "in + format.matrix_offset(), 12" in direct)
    check("legacy uniform matrix path remains available", "pack_matrix_rows(state, p->plan->transform, true, latches);" in direct)
    rc2 = apply(root)
    check("patch is idempotent across all files", rc2.returncode == 0 and
          (root / "src/gx/gles/direct.cpp").read_text() == direct and
          (root / "src/gx/line_point.cpp").read_text() == line_point and
          (root / "include/starlet/gx/line_point.hpp").read_text() == header)

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / "starlet"
    broken = DIRECT.replace("format.matrices) return false;", "some_new_guard) return false;", 1)
    make_tree(root, broken)
    before = {p: (root / p).read_text() for p in (
        "include/starlet/gx/line_point.hpp", "src/gx/line_point.cpp", "src/gx/gles/direct.cpp")}
    rc = apply(root)
    after = {p: (root / p).read_text() for p in before}
    check("upstream drift fails closed", rc.returncode != 0 and "anchor changed" in rc.stderr)
    check("failed patch leaves every file untouched", before == after)

print("Starlet patch-applicator regression tests passed.")
