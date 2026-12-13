#!/usr/bin/env python3
"""Patch the pinned Starlet GX line/point path for per-vertex PN/TEX matrices.

The batched shader already reads per-vertex TEX matrix indices. This patch keeps
those packed words in the batched stream, binds the full XF matrix table, and
selects the PN transform on the CPU before line/point expansion. Pixel-setup
texture offsets are resolved from each vertex's TEX matrix index.
"""
from pathlib import Path
import sys

def replace_once(source: str, old: str, new: str, label: str) -> str:
    # Check the replacement first: some old anchors (notably include pairs) also
    # remain as substrings of the expanded replacement and would otherwise repeat.
    if new in source:
        return source
    count = source.count(old)
    if count == 1:
        return source.replace(old, new, 1)
    raise SystemExit(f"Starlet {label} anchor changed ({count} old matches); refusing unsafe patch.")

def read(root: Path, relative: str) -> str:
    path = root / relative
    if not path.is_file():
        raise SystemExit(f"Missing pinned Starlet file: {path}")
    return path.read_text()

def write(root: Path, relative: str, source: str) -> None:
    (root / relative).write_text(source)

arg = Path(sys.argv[1])
root = arg.parent.parent.parent.parent if arg.name == "direct.cpp" else arg
if not (root / "src/gx/gles/direct.cpp").is_file():
    raise SystemExit("Pass the pinned Starlet source root (or its src/gx/gles/direct.cpp).")

# The stream header carries the per-texgen/per-matrix-row offsets used by point/line setup.
path = "include/starlet/gx/line_point.hpp"
source = read(root, path)
old = """    std::array<std::array<float, 4>, 8> offsets{};
};"""
new = """    std::array<std::array<float, 4>, 8> offsets{};
    // Per-vertex TEX matrix rows: [texgen][effective XF row], same S/T layout as offsets.
    std::array<std::array<std::array<float, 4>, 64>, 8> matrix_offsets{};
    std::array<std::uint8_t, 8> matrix_offset_inputs{};
    std::uint8_t matrix_offset_texgens = 0;
};"""
source = replace_once(source, old, new, "LinePointSetup matrix offset fields")
line_point_header = source

# Expansion reads the matrix indices from the source record for each generated corner.
path = "src/gx/line_point.cpp"
source = read(root, path)
source = replace_once(source, "#include <cmath>\n#include <cstring>",
                      "#include <algorithm>\n#include <cmath>\n#include <cstring>\n#include <stdexcept>",
                      "line-point includes")
old = """        if (!ds && !dt) return;
        for (unsigned k = 0; k < 8; ++k) {
            if (!(format.texcoords & (1u << k))) continue;
            const auto& o = setup.offsets[k];
            float st[2];
            std::memcpy(st, out + format.texcoord_offset(k), sizeof st);
            st[0] += ds * o[0] + dt * o[2];
            st[1] += ds * o[1] + dt * o[3];
            std::memcpy(out + format.texcoord_offset(k), st, sizeof st);
        }"""
new = """        if (!ds && !dt) return;
        std::array<std::array<float, 4>, 8> vertex_offsets{};
        std::array<bool, 8> vertex_offset_used{};
        if (format.matrices && setup.matrix_offset_texgens) {
            std::uint32_t matrix_words[3]{};
            std::memcpy(matrix_words, records + source * stride + format.matrix_offset(), sizeof matrix_words);
            for (unsigned i = 0; i < 8; ++i) {
                if (!(setup.matrix_offset_texgens & (1u << i))) continue;
                const unsigned slot = i + 1;
                const unsigned row = (matrix_words[slot / 3] >> ((slot % 3) * 8)) & 63u;
                const auto& offset = setup.matrix_offsets[i][row];
                if (!std::all_of(offset.begin(), offset.end(), [](float value) { return std::isfinite(value); }))
                    throw std::runtime_error("GX line and point texture offset has an invalid per-vertex matrix");
                const unsigned input = setup.matrix_offset_inputs[i];
                if (input >= 8) throw std::runtime_error("GX line and point texture offset names an invalid input coordinate");
                if (vertex_offset_used[input] && vertex_offsets[input] != offset)
                    throw std::runtime_error("GX line and point texture offsets disagree on a shared input coordinate");
                vertex_offset_used[input] = true;
                vertex_offsets[input] = offset;
            }
        }
        for (unsigned k = 0; k < 8; ++k) {
            if (!(format.texcoords & (1u << k))) continue;
            const auto& o = vertex_offset_used[k] ? vertex_offsets[k] : setup.offsets[k];
            float st[2];
            std::memcpy(st, out + format.texcoord_offset(k), sizeof st);
            st[0] += ds * o[0] + dt * o[2];
            st[1] += ds * o[1] + dt * o[3];
            std::memcpy(out + format.texcoord_offset(k), st, sizeof st);
        }"""
source = replace_once(source, old, new, "per-vertex line-point offset expansion")
line_point_source = source

# Direct renderer: setup tables are built for every effective TEX matrix row when the
# input stream has explicit per-vertex matrix indices; the legacy uniform path is kept.
path = "src/gx/gles/direct.cpp"
source = read(root, path)
source = replace_once(source, "#include <list>\n#include <map>",
                      "#include <list>\n#include <limits>\n#include <map>",
                      "direct renderer limits include")
source = replace_once(
    source,
    "static LinePointSetup line_point_setup(const State& state, const DirectProgram& plan, std::uint8_t primitive) {",
    "static LinePointSetup line_point_setup(const State& state, const DirectProgram& plan, std::uint8_t primitive, bool per_vertex_matrices) {",
    "line-point setup signature")

old = """        const float amount = line_point_texture_offset((sizes >> (points ? 19 : 16)) & 7);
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
        return setup;"""
new = """        const float amount = line_point_texture_offset((sizes >> (points ? 19 : 16)) & 7);
        if (!amount) return setup;
        const auto& transform = plan.transform;
        std::array<bool, 8> used{};
        for (unsigned i = 0; i < transform.texgen_count; ++i) {
            if (!((state.bp(static_cast<std::uint8_t>(0x30 + 2 * i)) >> (points ? 19 : 18)) & 1)) continue;
            const auto& g = transform.texgens[i];
            if (g.type != 0 || g.source_row < 5 || g.source_row > 12 || g.projected || g.normalize || g.input_abc1)
                throw std::runtime_error("GX line and point texture offsets need an affine texgen from a texture coordinate");
            const unsigned input = g.source_row - 5u;
            if (per_vertex_matrices) {
                setup.matrix_offset_texgens |= static_cast<std::uint8_t>(1u << i);
                setup.matrix_offset_inputs[i] = static_cast<std::uint8_t>(input);
                for (unsigned row = 0; row < 64; ++row) {
                    auto& offset = setup.matrix_offsets[i][row];
                    const float invalid = std::numeric_limits<float>::quiet_NaN();
                    offset.fill(invalid);
                    if (row > 62) continue;
                    float m[8], q[12];
                    std::memcpy(m, state.xf_data() + row * 4, sizeof m);
                    float a = m[0], b = m[1], c = m[4], d = m[5];
                    if (transform.dual_texture) {
                        std::memcpy(q, state.xf_data() + 0x500 + g.post_row * 4, sizeof q);
                        if (q[8] || q[9]) continue;
                        const float pa = q[0] * a + q[1] * c, pb = q[0] * b + q[1] * d;
                        const float pc = q[4] * a + q[5] * c, pd = q[4] * b + q[5] * d;
                        a = pa; b = pb; c = pc; d = pd;
                    }
                    const float det = a * d - b * c;
                    if (!std::isfinite(det) || !det) continue;
                    offset = {{d * amount / det, -c * amount / det, -b * amount / det, a * amount / det}};
                }
                continue;
            }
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
            if (used[input] && setup.offsets[input] != offset)
                throw std::runtime_error("GX line and point texture offsets disagree on a shared input coordinate");
            used[input] = true;
            setup.offsets[input] = offset;
        }
        return setup;"""
source = replace_once(source, old, new, "per-vertex line-point setup tables")

old = """        if (draw.merged() || (!expanded && draw.vertex_count > 64) || format.matrices) return false;
        const unsigned pn = state.matrix_index(0);
        if (pn > 61) return false;
        const auto& transform = base.plan->transform;
        for (unsigned i = 0; i < transform.texgen_count; ++i) {
            if (transform.texgens[i].type >= 2) continue;
            const unsigned row = state.matrix_index(static_cast<std::uint8_t>(1 + i));
            if (row + 3 > pn && row < pn + 3) return false;
        }"""
new = """        if (draw.merged() || (!expanded && draw.vertex_count > 64) || (format.matrices && !expanded)) return false;
        const unsigned pn = state.matrix_index(0);
        const auto& transform = base.plan->transform;
        if (!format.matrices) {
            if (pn > 61) return false;
            for (unsigned i = 0; i < transform.texgen_count; ++i) {
                if (transform.texgens[i].type >= 2) continue;
                const unsigned row = state.matrix_index(static_cast<std::uint8_t>(1 + i));
                if (row + 3 > pn && row < pn + 3) return false;
            }
        }"""
source = replace_once(source, old, new, "matrix-record guard and latch validation")
source = replace_once(source,
    "const auto setup = expanded ? line_point_setup(state, *p->plan, draw.primitive) : LinePointSetup{};",
    "const auto setup = expanded ? line_point_setup(state, *p->plan, draw.primitive, format.matrices) : LinePointSetup{};",
    "line-point setup call")

old = """        std::array<std::uint32_t, 3> latches;
        pack_matrix_rows(state, p->plan->transform, true, latches);
        const Blocks blocks{matrix_block(), shared_offset(state, *p, 0), post_offset(state, *p)};"""
new = """        std::array<std::uint32_t, 3> latches{};
        if (format.matrices) full_matrix_rows(state);
        else pack_matrix_rows(state, p->plan->transform, true, latches);
        const Blocks blocks{matrix_block(), shared_offset(state, *p, 0), post_offset(state, *p)};"""
source = replace_once(source, old, new, "full matrix block selection")

source = replace_once(source,
    "batched.stride = static_cast<std::uint16_t>(batched.texcoord_offset(8) + 32);",
    "batched.stride = static_cast<std::uint16_t>(batched.texcoord_offset(8) + (batched.matrices ? 12u : 0u) + 32u);",
    "batched matrix-word stride")

old = """            std::memcpy(out + batched.texcoord_offset(0), in + format.texcoord_offset(0), texcoord_bytes);
            std::memcpy(out + batched.register_offset(), registers.data(), sizeof registers);"""
new = """            std::memcpy(out + batched.texcoord_offset(0), in + format.texcoord_offset(0), texcoord_bytes);
            if (batched.matrices) std::memcpy(out + batched.matrix_offset(), in + format.matrix_offset(), 12);
            std::memcpy(out + batched.register_offset(), registers.data(), sizeof registers);"""
source = replace_once(source, old, new, "copy packed matrix words into batched records")

old = """        float m[12];
        std::memcpy(m, state.xf_data() + pn * 4, sizeof m);
        const StreamEyeTransform eye_transform(m);"""
new = """        std::array<std::array<float, 12>, 64> eye_matrices{};
        std::array<bool, 64> eye_matrix_loaded{};
        std::array<std::optional<StreamEyeTransform>, 64> eye_transforms;"""
source = replace_once(source, old, new, "per-vertex PN transform cache")

old = """            float eye[3];
            eye_transform.apply(position, eye);
            if (verify_eye) {
                float reference[3];
                for (unsigned k = 0; k < 3; ++k)
                    reference[k] = m[k * 4] * position[0] + m[k * 4 + 1] * position[1] + m[k * 4 + 2] * position[2] + m[k * 4 + 3];
                if (std::memcmp(reference, eye, sizeof eye)) throw std::runtime_error("SIMD eye transform differs from scalar");
            }"""
new = """            unsigned vertex_pn = pn;
            if (format.matrices) {
                std::uint32_t matrix_words[3]{};
                std::memcpy(matrix_words, in + format.matrix_offset(), sizeof matrix_words);
                vertex_pn = matrix_words[0] & 63u;
                if (vertex_pn > 61) throw std::runtime_error("GX line and point PN matrix crosses XF memory end");
                for (unsigned i = 0; i < transform.texgen_count; ++i) {
                    const auto& texgen = transform.texgens[i];
                    if (texgen.type != 0) continue;
                    const unsigned slot = i + 1;
                    const unsigned row = (matrix_words[slot / 3] >> ((slot % 3) * 8)) & 63u;
                    const unsigned rows = texgen.projected ? 3u : 2u;
                    if (row + rows > 64) throw std::runtime_error("GX line and point TEX matrix crosses XF memory end");
                }
            }
            if (vertex_pn > 61) throw std::runtime_error("GX line and point PN matrix crosses XF memory end");
            if (!eye_matrix_loaded[vertex_pn]) {
                std::memcpy(eye_matrices[vertex_pn].data(), state.xf_data() + vertex_pn * 4, sizeof eye_matrices[vertex_pn]);
                eye_transforms[vertex_pn].emplace(eye_matrices[vertex_pn].data());
                eye_matrix_loaded[vertex_pn] = true;
            }
            float eye[3];
            eye_transforms[vertex_pn]->apply(position, eye);
            if (verify_eye) {
                float reference[3];
                const auto& m = eye_matrices[vertex_pn];
                for (unsigned k = 0; k < 3; ++k)
                    reference[k] = m[k * 4] * position[0] + m[k * 4 + 1] * position[1] + m[k * 4 + 2] * position[2] + m[k * 4 + 3];
                if (std::memcmp(reference, eye, sizeof eye)) throw std::runtime_error("SIMD eye transform differs from scalar");
            }"""
source = replace_once(source, old, new, "per-vertex PN position transformation")
direct_source = source

write(root, "include/starlet/gx/line_point.hpp", line_point_header)
write(root, "src/gx/line_point.cpp", line_point_source)
write(root, "src/gx/gles/direct.cpp", direct_source)

print("Applied per-vertex PN/TEX matrix support for GX line/point expansion.")
