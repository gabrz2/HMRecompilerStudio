#include "starlet/gx/line_point.hpp"

#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <stdexcept>
#include <vector>

using namespace starlet::gx;

namespace starlet::gx {
std::uint16_t StreamFormat::color_offset(unsigned channel) const {
    unsigned offset = 12 + normal_vectors * 12u;
    for (unsigned i = 0; i < channel; ++i) if (colors & (1u << i)) offset += 4;
    return static_cast<std::uint16_t>(offset);
}
std::uint16_t StreamFormat::texcoord_offset(unsigned coordinate) const {
    unsigned offset = color_offset(2);
    for (unsigned i = 0; i < coordinate; ++i) if (texcoords & (1u << i)) offset += 8;
    return static_cast<std::uint16_t>(offset);
}
}

namespace {
void check(bool condition, const char* message) {
    if (!condition) {
        std::fprintf(stderr, "line_point_matrix_test: %s\n", message);
        std::abort();
    }
}
bool near(float a, float b) { return std::fabs(a - b) < 1e-5f; }

void put_record(std::uint8_t* record, float x, float y, float z, float s, float t, unsigned tex_row) {
    const float position[3] = {x, y, z};
    const float st[2] = {s, t};
    std::memcpy(record, position, sizeof position);
    std::memcpy(record + 12, st, sizeof st);
    // Slot zero is PN, slot one is TEXGEN 0. The high byte is normal-row metadata.
    const std::uint32_t words[3] = {tex_row << 8, 0, 0};
    std::memcpy(record + 20, words, sizeof words);
}

void test_per_vertex_texture_offsets() {
    StreamFormat format;
    format.texcoords = 1;
    format.matrices = true;
    format.stride = 32;

    std::vector<std::uint8_t> records(2 * format.stride);
    put_record(records.data(), 0, 0, -5, 0.5f, 0.5f, 5);
    put_record(records.data() + format.stride, 4, 0, -5, 1, 1, 6);

    LinePointSetup setup;
    setup.projection = {1.0f / 320, 0, 1.0f / 228, 0, -0.001f, -1};
    setup.orthographic = true;
    setup.viewport_x = 320;
    setup.viewport_y = -228;
    setup.size = 2;
    setup.matrix_offset_texgens = 1;
    setup.matrix_offset_inputs[0] = 0;
    setup.matrix_offsets[0][5] = {0.5f, 0.25f, 0.1f, 0.2f};
    setup.matrix_offsets[0][6] = {2.0f, 0.5f, 0.25f, 0.75f};

    std::vector<std::uint8_t> expanded;
    std::vector<std::uint32_t> indices;
    const auto result = expand_lines_points(0xb8, records.data(), 2, format, setup, expanded, indices, 0);
    check(result.vertices == 8 && result.indices == 12, "two points expand to eight vertices");
    check(expanded.size() == 8 * format.stride, "expanded records preserve the matrix-word stride");

    const auto st_at = [&](unsigned vertex) {
        float st[2];
        std::memcpy(st, expanded.data() + vertex * format.stride + 12, sizeof st);
        return std::array<float, 2>{st[0], st[1]};
    };
    const auto a0 = st_at(0), a1 = st_at(1), a2 = st_at(2), a3 = st_at(3);
    check(near(a0[0], 0.5f) && near(a0[1], 0.5f), "first point upper-left keeps the source ST");
    check(near(a1[0], 1.0f) && near(a1[1], 0.75f), "first point S offset uses TEX row 5");
    check(near(a2[0], 1.1f) && near(a2[1], 0.95f), "first point S+T offset uses TEX row 5");
    check(near(a3[0], 0.6f) && near(a3[1], 0.7f), "first point T offset uses TEX row 5");

    const auto b0 = st_at(4), b1 = st_at(5), b2 = st_at(6), b3 = st_at(7);
    check(near(b0[0], 1.0f) && near(b0[1], 1.0f), "second point upper-left keeps the source ST");
    check(near(b1[0], 3.0f) && near(b1[1], 1.5f), "second point S offset uses TEX row 6");
    check(near(b2[0], 3.25f) && near(b2[1], 2.25f), "second point S+T offset uses TEX row 6");
    check(near(b3[0], 1.25f) && near(b3[1], 1.75f), "second point T offset uses TEX row 6");

    std::uint32_t first_words[3]{}, second_words[3]{};
    std::memcpy(first_words, expanded.data() + format.matrix_offset(), sizeof first_words);
    std::memcpy(second_words, expanded.data() + 4 * format.stride + format.matrix_offset(), sizeof second_words);
    check(((first_words[0] >> 8) & 63u) == 5 && ((second_words[0] >> 8) & 63u) == 6,
          "expanded vertices retain their originating TEX matrix indices");
}

void test_line_endpoints_select_independent_texture_rows() {
    StreamFormat format;
    format.texcoords = 1;
    format.matrices = true;
    format.stride = 32;

    std::vector<std::uint8_t> records(2 * format.stride);
    put_record(records.data(), 0, 0, -5, 0.25f, 0.5f, 5);
    put_record(records.data() + format.stride, 4, 0, -5, 0.75f, 1.0f, 6);

    LinePointSetup setup;
    setup.projection = {1.0f / 320, 0, 1.0f / 228, 0, -0.001f, -1};
    setup.orthographic = true;
    setup.viewport_x = 320;
    setup.viewport_y = -228;
    setup.size = 2;
    setup.matrix_offset_texgens = 1;
    setup.matrix_offset_inputs[0] = 0;
    setup.matrix_offsets[0][5] = {0.5f, 0.25f, 0.1f, 0.2f};
    setup.matrix_offsets[0][6] = {2.0f, 0.5f, 0.25f, 0.75f};

    std::vector<std::uint8_t> expanded;
    std::vector<std::uint32_t> indices;
    const auto result = expand_lines_points(0xa8, records.data(), 2, format, setup, expanded, indices, 0);
    check(result.vertices == 4 && result.indices == 6, "one line expands to four vertices");
    const auto st_at = [&](unsigned vertex) {
        float st[2];
        std::memcpy(st, expanded.data() + vertex * format.stride + 12, sizeof st);
        return std::array<float, 2>{st[0], st[1]};
    };
    const auto a0 = st_at(0), a1 = st_at(1), b1 = st_at(2), b0 = st_at(3);
    check(near(a0[0], 0.25f) && near(a0[1], 0.5f), "line start keeps its original ST");
    check(near(a1[0], 0.75f) && near(a1[1], 0.75f), "line start applies its own TEX row 5");
    check(near(b1[0], 2.75f) && near(b1[1], 1.5f), "line end applies its own TEX row 6");
    check(near(b0[0], 0.75f) && near(b0[1], 1.0f), "line end keeps its original ST");

    std::uint32_t first_words[3]{}, second_words[3]{};
    std::memcpy(first_words, expanded.data() + format.matrix_offset(), sizeof first_words);
    std::memcpy(second_words, expanded.data() + 2 * format.stride + format.matrix_offset(), sizeof second_words);
    check(((first_words[0] >> 8) & 63u) == 5 && ((second_words[0] >> 8) & 63u) == 6,
          "line endpoints preserve independent TEX matrix indices");
}

void test_invalid_matrix_offset_is_rejected() {
    StreamFormat format;
    format.texcoords = 1;
    format.matrices = true;
    format.stride = 32;
    std::vector<std::uint8_t> record(format.stride);
    put_record(record.data(), 0, 0, -5, 0.5f, 0.5f, 5);
    LinePointSetup setup;
    setup.projection = {1.0f / 320, 0, 1.0f / 228, 0, -0.001f, -1};
    setup.orthographic = true;
    setup.viewport_x = 320;
    setup.viewport_y = -228;
    setup.size = 2;
    setup.matrix_offset_texgens = 1;
    setup.matrix_offset_inputs[0] = 0;
    setup.matrix_offsets[0][5].fill(std::numeric_limits<float>::quiet_NaN());
    std::vector<std::uint8_t> expanded;
    std::vector<std::uint32_t> indices;
    bool rejected = false;
    try {
        expand_lines_points(0xb8, record.data(), 1, format, setup, expanded, indices, 0);
    } catch (const std::runtime_error&) {
        rejected = true;
    }
    check(rejected, "non-finite per-vertex texture offsets fail closed");
}
}

int main() {
    test_per_vertex_texture_offsets();
    test_line_endpoints_select_independent_texture_rows();
    test_invalid_matrix_offset_is_rejected();
    std::puts("line_point_matrix_test passed");
}
