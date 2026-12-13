#pragma once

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
