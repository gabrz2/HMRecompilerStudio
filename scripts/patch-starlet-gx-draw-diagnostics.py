#!/usr/bin/env python3
"""Patch bounded, opt-in GX draw metadata diagnostics into pinned Starlet."""
from pathlib import Path
import sys

HEADER = r"""#pragma once

#include <algorithm>
#include <array>
#include <atomic>
#include <cstdarg>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace starlet::gx::draw_diagnostics {

inline constexpr unsigned max_draws = 256;
inline constexpr unsigned max_draw_stride = 1000000;
inline constexpr std::size_t max_line_bytes = 8192;
inline constexpr std::size_t max_uv_samples = 512;

struct Texture {
    bool valid = false;
    std::uint8_t map = 0, format = 0, wrap_s = 0, wrap_t = 0, min_filter = 0, linear_mag = 0;
    std::uint16_t width = 0, height = 0;
    std::uint32_t address = 0, tlut = 0, palette_offset = 0;
    std::uint8_t palette_format = 0, min_lod = 0, max_lod = 0;
    std::int16_t lod_bias = 0;
    std::uint64_t palette_generation = 0;
};

struct TevStage {
    std::uint8_t stage = 0, map = 0, coordinate = 0, texture_enabled = 0, raster = 0;
    std::uint8_t color_operation = 0, color_bias = 0, color_scale = 0, color_destination = 0;
    std::uint8_t alpha_operation = 0, alpha_bias = 0, alpha_scale = 0, alpha_destination = 0;
    std::uint16_t color_inputs = 0, alpha_inputs = 0;
    std::uint8_t color_konst_kind = 0, color_konst_index = 0, color_konst_component = 0;
    std::uint8_t alpha_konst_kind = 0, alpha_konst_index = 0, alpha_konst_component = 0;
    bool color_clamp = false, alpha_clamp = false;
    std::uint8_t texture_swap = 0, raster_swap = 0;
};

struct UvRange {
    std::uint8_t stage = 0, coordinate = 0, source_row = 0, texgen_type = 0;
    bool projected = false, valid = false;
    float scale_s = 0, scale_t = 0, image_width = 0, image_height = 0;
    float min_s = 0, min_t = 0, max_s = 0, max_t = 0;
    std::uint16_t scanned = 0, finite_samples = 0;
};

struct Summary {
    std::uint32_t sequence = 0, vertex_count = 0;
    std::uint8_t primitive = 0, map_mask = 0, tev_stage_count = 0, texgen_count = 0;
    std::uint8_t texture_count = 0, sampled_stage_count = 0, uv_count = 0;
    std::uint8_t alpha_compare_a = 0, alpha_compare_b = 0, alpha_logic = 0, alpha_ref_a = 0, alpha_ref_b = 0;
    std::uint8_t z_texture_op = 0, z_texture_type = 0;
    std::array<Texture, 8> textures{};
    std::array<TevStage, 16> stages{};
    std::array<UvRange, 16> uv{};
};

class Window {
public:
    explicit Window(unsigned limit, unsigned stride = 1)
        : limit_(std::min(limit, max_draws)),
          stride_(std::min(std::max(stride, 1u), max_draw_stride)) {}
    unsigned limit() const { return limit_; }
    std::uint32_t visited_count() const { return visited_.load(std::memory_order_relaxed); }

    bool try_claim(std::uint32_t& sequence) {
        if (!limit_) return false;
        const auto draw = visited_.fetch_add(1, std::memory_order_relaxed);
        if (emitted_.load(std::memory_order_relaxed) >= limit_) return false;
        if (draw % stride_ != 0) return false;
        auto current = emitted_.load(std::memory_order_relaxed);
        while (current < limit_) {
            if (emitted_.compare_exchange_weak(current, current + 1,
                                               std::memory_order_relaxed,
                                               std::memory_order_relaxed)) {
                sequence = draw + 1;
                return true;
            }
        }
        return false;
    }

private:
    const unsigned limit_;
    const unsigned stride_;
    std::atomic<std::uint32_t> visited_{0};
    std::atomic<unsigned> emitted_{0};
};

inline unsigned environment_limit(const char* value) {
    if (!value || !*value) return 0;
    for (const char* p = value; *p; ++p)
        if (*p < '0' || *p > '9') return 0;
    char* end = nullptr;
    const unsigned long parsed = std::strtoul(value, &end, 10);
    if (end == value || !end || *end || parsed == 0) return 0;
    return static_cast<unsigned>(std::min<unsigned long>(parsed, max_draws));
}

inline unsigned environment_limit() {
    return environment_limit(std::getenv("STARLET_GX_DRAW_DIAGNOSTICS"));
}

inline unsigned environment_stride(const char* value) {
    if (!value || !*value) return 1;
    for (const char* p = value; *p; ++p)
        if (*p < '0' || *p > '9') return 1;
    char* end = nullptr;
    const unsigned long parsed = std::strtoul(value, &end, 10);
    if (end == value || !end || *end || parsed == 0) return 1;
    return static_cast<unsigned>(std::min<unsigned long>(parsed, max_draw_stride));
}

inline unsigned environment_stride() {
    return environment_stride(std::getenv("STARLET_GX_DRAW_DIAGNOSTICS_STRIDE"));
}

inline Window& global_window() {
    static Window window{environment_limit(), environment_stride()};
    return window;
}

inline std::uint32_t visited_draw_count() {
    return global_window().visited_count();
}

inline UvRange summarize_uv(const std::uint8_t* records, std::size_t stride,
                            std::size_t offset, std::size_t vertex_count) {
    UvRange result;
    if (!records || !stride || offset > stride || stride - offset < sizeof(float) * 2) return result;
    const auto count = std::min(vertex_count, max_uv_samples);
    result.scanned = static_cast<std::uint16_t>(count);
    for (std::size_t vertex = 0; vertex < count; ++vertex) {
        float uv[2];
        std::memcpy(uv, records + vertex * stride + offset, sizeof uv);
        if (!std::isfinite(uv[0]) || !std::isfinite(uv[1])) continue;
        if (!result.valid) {
            result.min_s = result.max_s = uv[0];
            result.min_t = result.max_t = uv[1];
            result.valid = true;
        } else {
            result.min_s = std::min(result.min_s, uv[0]);
            result.min_t = std::min(result.min_t, uv[1]);
            result.max_s = std::max(result.max_s, uv[0]);
            result.max_t = std::max(result.max_t, uv[1]);
        }
        ++result.finite_samples;
    }
    return result;
}

struct Writer {
    char* cursor;
    std::size_t remaining;
    bool valid = true;

    void add(const char* format, ...) {
        if (!valid || !remaining) {
            valid = false;
            return;
        }
        va_list args;
        va_start(args, format);
        const int count = std::vsnprintf(cursor, remaining, format, args);
        va_end(args);
        if (count < 0 || static_cast<std::size_t>(count) >= remaining) {
            valid = false;
            return;
        }
        cursor += count;
        remaining -= static_cast<std::size_t>(count);
    }
};

inline bool format_line(const Summary& summary, char* output, std::size_t capacity) {
    if (!output || !capacity) return false;
    output[0] = '\0';
    Writer writer{output, capacity};
    writer.add("STARLET_GX_DRAW seq=%u prim=0x%02x vertices=%u maps=0x%02x tev_stages=%u texgens=%u alpha_test=%u/%u/%u/%u/%u ztex=%u/%u",
               summary.sequence, static_cast<unsigned>(summary.primitive), summary.vertex_count,
               static_cast<unsigned>(summary.map_mask), static_cast<unsigned>(summary.tev_stage_count),
               static_cast<unsigned>(summary.texgen_count), static_cast<unsigned>(summary.alpha_compare_a),
               static_cast<unsigned>(summary.alpha_compare_b), static_cast<unsigned>(summary.alpha_logic),
               static_cast<unsigned>(summary.alpha_ref_a), static_cast<unsigned>(summary.alpha_ref_b),
               static_cast<unsigned>(summary.z_texture_op), static_cast<unsigned>(summary.z_texture_type));

    for (unsigned i = 0; i < std::min<unsigned>(summary.sampled_stage_count, summary.stages.size()); ++i) {
        const auto& stage = summary.stages[i];
        writer.add(" tev%u=m%u/c%u/en%u/r%u/color=%u,%u,%u,%u,%u/alpha=%u,%u,%u,%u,%u/ci=%04x/ai=%04x/ck=%u,%u,%u/ak=%u,%u,%u/swap=%02x,%02x",
                   static_cast<unsigned>(stage.stage), static_cast<unsigned>(stage.map),
                   static_cast<unsigned>(stage.coordinate), static_cast<unsigned>(stage.texture_enabled),
                   static_cast<unsigned>(stage.raster), static_cast<unsigned>(stage.color_operation),
                   static_cast<unsigned>(stage.color_bias), static_cast<unsigned>(stage.color_scale),
                   static_cast<unsigned>(stage.color_clamp), static_cast<unsigned>(stage.color_destination),
                   static_cast<unsigned>(stage.alpha_operation), static_cast<unsigned>(stage.alpha_bias),
                   static_cast<unsigned>(stage.alpha_scale), static_cast<unsigned>(stage.alpha_clamp),
                   static_cast<unsigned>(stage.alpha_destination), static_cast<unsigned>(stage.color_inputs),
                   static_cast<unsigned>(stage.alpha_inputs), static_cast<unsigned>(stage.color_konst_kind),
                   static_cast<unsigned>(stage.color_konst_index), static_cast<unsigned>(stage.color_konst_component),
                   static_cast<unsigned>(stage.alpha_konst_kind), static_cast<unsigned>(stage.alpha_konst_index),
                   static_cast<unsigned>(stage.alpha_konst_component), static_cast<unsigned>(stage.texture_swap),
                   static_cast<unsigned>(stage.raster_swap));
    }
    for (unsigned i = 0; i < std::min<unsigned>(summary.uv_count, summary.uv.size()); ++i) {
        const auto& uv = summary.uv[i];
        writer.add(" uv%u(s%u,src%u,type%u,proj%u,scale=%.6g/%.6g,size=%.6g/%.6g,range=",
                   static_cast<unsigned>(uv.coordinate), static_cast<unsigned>(uv.stage),
                   static_cast<unsigned>(uv.source_row), static_cast<unsigned>(uv.texgen_type),
                   static_cast<unsigned>(uv.projected), static_cast<double>(uv.scale_s),
                   static_cast<double>(uv.scale_t), static_cast<double>(uv.image_width),
                   static_cast<double>(uv.image_height));
        if (uv.valid)
            writer.add("%.6g,%.6g..%.6g,%.6g[%u/%u])", static_cast<double>(uv.min_s),
                       static_cast<double>(uv.min_t), static_cast<double>(uv.max_s),
                       static_cast<double>(uv.max_t), static_cast<unsigned>(uv.finite_samples),
                       static_cast<unsigned>(uv.scanned));
        else
            writer.add("na[%u/%u])", static_cast<unsigned>(uv.finite_samples),
                       static_cast<unsigned>(uv.scanned));
    }
    for (unsigned i = 0; i < std::min<unsigned>(summary.texture_count, summary.textures.size()); ++i) {
        const auto& texture = summary.textures[i];
        if (!texture.valid) continue;
        writer.add(" tex%u=fmt%u/%ux%u/addr%08x/wrap%u,%u/filter%u/mag%u/lod%d:%u-%u/tlut%06x/palfmt%u/paloff%u/palgen%llu",
                   static_cast<unsigned>(texture.map), static_cast<unsigned>(texture.format),
                   static_cast<unsigned>(texture.width), static_cast<unsigned>(texture.height),
                   texture.address, static_cast<unsigned>(texture.wrap_s), static_cast<unsigned>(texture.wrap_t),
                   static_cast<unsigned>(texture.min_filter), static_cast<unsigned>(texture.linear_mag),
                   static_cast<int>(texture.lod_bias), static_cast<unsigned>(texture.min_lod),
                   static_cast<unsigned>(texture.max_lod), texture.tlut, static_cast<unsigned>(texture.palette_format),
                   texture.palette_offset, static_cast<unsigned long long>(texture.palette_generation));
    }
    return writer.valid;
}

inline bool write_line(FILE* output, const Summary& summary) {
    if (!output) return false;
    char line[max_line_bytes];
    if (!format_line(summary, line, sizeof line)) return false;
    return std::fprintf(output, "%s\n", line) >= 0;
}

inline bool emit(FILE* output, Window& window, Summary summary) {
    std::uint32_t sequence = 0;
    if (!window.try_claim(sequence)) return false;
    summary.sequence = sequence;
    return write_line(output, summary);
}

} // namespace starlet::gx::draw_diagnostics
"""

METHODS = r"""    static draw_diagnostics::Window& gx_draw_diagnostic_window() {
        return draw_diagnostics::global_window();
    }
    void log_gx_draw_diagnostic(const State& state, const Draw& draw, const DirectProgram& program,
                                const DrawStateView& planned, const StreamFormat& stream,
                                const std::uint8_t* records, std::size_t record_count) {
        auto& window = gx_draw_diagnostic_window();
        std::uint32_t sequence = 0;
        if (!window.try_claim(sequence)) return;

        draw_diagnostics::Summary summary{};
        summary.sequence = sequence;
        summary.primitive = draw.primitive;
        summary.vertex_count = draw.vertex_count;
        summary.map_mask = program.maps;
        summary.tev_stage_count = program.tev.stage_count;
        summary.texgen_count = program.transform.texgen_count;
        summary.alpha_compare_a = static_cast<std::uint8_t>(program.tev.alpha_compare[0]);
        summary.alpha_compare_b = static_cast<std::uint8_t>(program.tev.alpha_compare[1]);
        summary.alpha_logic = static_cast<std::uint8_t>(program.tev.alpha_logic);
        summary.alpha_ref_a = planned.tev.alpha_reference[0];
        summary.alpha_ref_b = planned.tev.alpha_reference[1];
        summary.z_texture_op = program.tev.z_texture_op;
        summary.z_texture_type = program.tev.z_texture_type;
        const auto pack_inputs = [](const auto& inputs) {
            std::uint16_t packed = 0;
            for (unsigned i = 0; i < 4; ++i)
                packed |= static_cast<std::uint16_t>(static_cast<unsigned>(inputs[i]) & 15u) << (i * 4);
            return packed;
        };
        const auto pack_swap = [](const std::array<std::uint8_t, 4>& swap) {
            return static_cast<std::uint8_t>((swap[0] & 3u) | ((swap[1] & 3u) << 2) |
                                             ((swap[2] & 3u) << 4) | ((swap[3] & 3u) << 6));
        };

        for (unsigned map = 0; map < 8; ++map) if (program.maps & (1u << map)) {
            auto& item = summary.textures[summary.texture_count++];
            const auto& texture = planned.textures[map];
            item.valid = true;
            item.map = static_cast<std::uint8_t>(map);
            item.format = static_cast<std::uint8_t>(texture.format);
            item.width = texture.width;
            item.height = texture.height;
            item.address = texture.address;
            item.tlut = texture.bp_words[6];
            item.palette_format = static_cast<std::uint8_t>(texture.palette_format);
            item.palette_offset = static_cast<std::uint32_t>(texture.palette_offset);
            item.palette_generation = palette_generation(state, texture);
            item.wrap_s = static_cast<std::uint8_t>(texture.sampler.wrap_s);
            item.wrap_t = static_cast<std::uint8_t>(texture.sampler.wrap_t);
            item.min_filter = static_cast<std::uint8_t>(texture.sampler.min_filter);
            item.linear_mag = texture.sampler.linear_magnification ? 1 : 0;
            item.lod_bias = texture.sampler.lod_bias_thirtyseconds;
            item.min_lod = texture.sampler.min_lod_sixteenths;
            item.max_lod = texture.sampler.max_lod_sixteenths;
        }

        for (unsigned i = 0; i < program.tev.stage_count && i < program.tev.stages.size(); ++i) {
            if (!tev_stage_samples(program.tev, i)) continue;
            const auto& stage = program.tev.stages[i];
            auto& routed = summary.stages[summary.sampled_stage_count++];
            routed.stage = static_cast<std::uint8_t>(i);
            routed.map = stage.texture_map;
            routed.coordinate = stage.texture_coord;
            routed.texture_enabled = stage.texture_enabled ? 1 : 0;
            routed.raster = static_cast<std::uint8_t>(stage.raster);
            routed.color_operation = static_cast<std::uint8_t>(stage.color.operation);
            routed.color_bias = static_cast<std::uint8_t>(stage.color.bias);
            routed.color_scale = static_cast<std::uint8_t>(stage.color.scale);
            routed.color_clamp = stage.color.clamp;
            routed.color_destination = static_cast<std::uint8_t>(stage.color.destination);
            routed.alpha_operation = static_cast<std::uint8_t>(stage.alpha.operation);
            routed.alpha_bias = static_cast<std::uint8_t>(stage.alpha.bias);
            routed.alpha_scale = static_cast<std::uint8_t>(stage.alpha.scale);
            routed.alpha_clamp = stage.alpha.clamp;
            routed.alpha_destination = static_cast<std::uint8_t>(stage.alpha.destination);
            routed.color_inputs = pack_inputs(stage.color.inputs);
            routed.alpha_inputs = pack_inputs(stage.alpha.inputs);
            routed.color_konst_kind = static_cast<std::uint8_t>(stage.color_konst.kind);
            routed.color_konst_index = stage.color_konst.index;
            routed.color_konst_component = stage.color_konst.component;
            routed.alpha_konst_kind = static_cast<std::uint8_t>(stage.alpha_konst.kind);
            routed.alpha_konst_index = stage.alpha_konst.index;
            routed.alpha_konst_component = stage.alpha_konst.component;
            routed.texture_swap = pack_swap(stage.texture_swap);
            routed.raster_swap = pack_swap(stage.raster_swap);

            if (summary.uv_count >= summary.uv.size()) continue;
            auto& uv = summary.uv[summary.uv_count++];
            uv.stage = static_cast<std::uint8_t>(i);
            uv.coordinate = stage.texture_coord;
            if (stage.texture_coord < program.transform.texgen_count) {
                const auto& texgen = program.transform.texgens[stage.texture_coord];
                uv.source_row = texgen.source_row;
                uv.texgen_type = texgen.type;
                uv.projected = texgen.projected;
            }
            uv.scale_s = planned.coordinate_scale[i][0];
            uv.scale_t = planned.coordinate_scale[i][1];
            uv.image_width = planned.image_size[i][0];
            uv.image_height = planned.image_size[i][1];
            if (stage.texture_coord < 8 && (stream.texcoords & (1u << stage.texture_coord))) {
                const auto range = draw_diagnostics::summarize_uv(
                    records, stream.stride, stream.texcoord_offset(stage.texture_coord), record_count);
                uv.valid = range.valid;
                uv.min_s = range.min_s; uv.min_t = range.min_t;
                uv.max_s = range.max_s; uv.max_t = range.max_t;
                uv.scanned = range.scanned; uv.finite_samples = range.finite_samples;
            }
        }
        draw_diagnostics::write_line(stderr, summary);
    }
"""

def replace_once(source: str, old: str, new: str, label: str) -> str:
    if new in source:
        return source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Starlet {label} anchor changed ({count} old matches); refusing unsafe patch.")
    return source.replace(old, new, 1)

def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: patch-starlet-gx-draw-diagnostics.py PATH/TO/starlet")
    root = Path(sys.argv[1])
    direct_path = root / "src/gx/gles/direct.cpp"
    header_path = root / "include/starlet/gx/draw_diagnostics.hpp"
    if not direct_path.is_file():
        raise SystemExit(f"Missing pinned Starlet file: {direct_path}")

    source = direct_path.read_text()
    already = '"starlet/gx/draw_diagnostics.hpp"' in source
    has_calls = source.count("log_gx_draw_diagnostic(state, draw,") == 3
    if header_path.exists() or already or has_calls:
        if header_path.is_file() and header_path.read_text() == HEADER and already and has_calls:
            print("Starlet GX draw diagnostics already applied.")
            return
        raise SystemExit("Partial GX draw diagnostics patch detected; refusing to overwrite Starlet source.")

    source = replace_once(
        source,
        '#include "starlet/gx/gles/direct.hpp"\n',
        '#include "starlet/gx/gles/direct.hpp"\n#include "starlet/gx/draw_diagnostics.hpp"\n',
        "draw diagnostics include",
    )

    old_method = """    static std::uint64_t palette_generation(const State& state, const TextureDescriptor& d) {
        const auto bytes = palette_bytes(d.format);
        std::uint64_t generation = 0;
        if (bytes && !state.palette_generation(d.palette_offset, bytes, generation)) return ~std::uint64_t{0};
        return generation;
    }
    bool same_palettes(const State& state, const Program& p) const {"""
    new_method = old_method.replace(
        "    bool same_palettes(const State& state, const Program& p) const {",
        METHODS + "    bool same_palettes(const State& state, const Program& p) const {",
    )
    source = replace_once(source, old_method, new_method, "draw diagnostic helper")

    source = replace_once(
        source,
        "        const auto registers = capture_tev_uniforms(state).registers;",
        "        log_gx_draw_diagnostic(state, draw, *p->plan, state_view(planned_index), format, batch_vertices.data(), result.vertices);\n"
        "        const auto registers = capture_tev_uniforms(state).registers;",
        "batched draw diagnostic call",
    )
    source = replace_once(
        source,
        "                g = converted.indices ? insert_geometry(state, draw, memory, hash, format, converted) : nullptr;",
        "                log_gx_draw_diagnostic(state, draw, *p.plan, state_view(last_state.index), format, geometry_vertices.data(), converted.vertices);\n"
        "                g = converted.indices ? insert_geometry(state, draw, memory, hash, format, converted) : nullptr;",
        "geometry-cache draw diagnostic call",
    )
    source = replace_once(
        source,
        "        if (result.indices && !format.matrices && outside_clip(state, state.matrix_index(0), object_bounds)) {",
        "        const auto* diagnostic_records = format.stride && at <= vertices.size() &&\n"
        "            static_cast<std::size_t>(result.vertices) <= (vertices.size() - at) / format.stride\n"
        "                ? vertices.data() + at : nullptr;\n"
        "        log_gx_draw_diagnostic(state, draw, *p.plan, state_view(last_state.index), format, diagnostic_records, result.vertices);\n"
        "        if (result.indices && !format.matrices && outside_clip(state, state.matrix_index(0), object_bounds)) {",
        "streamed draw diagnostic call",
    )

    if source.count("log_gx_draw_diagnostic(state, draw,") != 3:
        raise SystemExit("Expected exactly three bounded diagnostic call sites; refusing partial patch.")
    header_path.parent.mkdir(parents=True, exist_ok=True)
    header_path.write_text(HEADER)
    direct_path.write_text(source)
    print("Applied opt-in, bounded GX texture/TLUT/UV/TEV draw diagnostics.")

if __name__ == "__main__":
    main()
