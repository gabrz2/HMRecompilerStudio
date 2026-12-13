#include "starlet/gx/draw_diagnostics.hpp"

#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

using namespace starlet::gx::draw_diagnostics;

namespace {
int failures = 0;
void check(bool ok, const char* name) {
    std::printf("%s: %s\n", ok ? "PASS" : "FAIL", name);
    if (!ok) ++failures;
}

Summary sample_summary() {
    Summary summary{};
    summary.primitive = 0x90;
    summary.vertex_count = 600;
    summary.map_mask = 1;
    summary.tev_stage_count = 2;
    summary.texgen_count = 1;
    summary.sampled_stage_count = 1;
    summary.stages[0] = {0, 0, 0};
    summary.stages[0].texture_enabled = 1;
    summary.stages[0].color_operation = 8;
    summary.stages[0].color_scale = 1;
    summary.stages[0].color_clamp = true;
    summary.stages[0].color_destination = 2;
    summary.stages[0].color_inputs = 0x4321;
    summary.stages[0].alpha_inputs = 0x3210;
    summary.stages[0].color_konst_kind = 2;
    summary.stages[0].color_konst_index = 3;
    summary.stages[0].alpha_konst_component = 1;
    summary.alpha_compare_a = 1;
    summary.alpha_compare_b = 5;
    summary.alpha_logic = 2;
    summary.alpha_ref_a = 96;
    summary.alpha_ref_b = 128;
    summary.texture_count = 1;
    auto& texture = summary.textures[0];
    texture.valid = true;
    texture.map = 0;
    texture.format = 8;
    texture.width = 32;
    texture.height = 16;
    texture.address = 0x00123400;
    texture.tlut = 0x123456;
    texture.palette_format = 2;
    texture.palette_offset = 1024;
    texture.palette_generation = 42;
    texture.wrap_s = 1;
    texture.wrap_t = 2;
    texture.min_filter = 4;
    texture.linear_mag = 1;
    texture.lod_bias = -2;
    texture.min_lod = 0;
    texture.max_lod = 16;
    return summary;
}

std::string file_text(FILE* file) {
    std::fflush(file);
    std::fseek(file, 0, SEEK_END);
    const auto length = std::ftell(file);
    std::rewind(file);
    std::string text(static_cast<std::size_t>(length), '\0');
    if (length > 0) std::fread(text.data(), 1, text.size(), file);
    return text;
}
}

int main() {
    check(environment_limit(nullptr) == 0 && environment_limit("") == 0,
          "diagnostics are disabled without an opt-in value");
    check(environment_limit("32") == 32 && environment_limit("9999") == max_draws &&
          environment_limit("12x") == 0 && environment_limit("-1") == 0,
          "environment limit accepts decimal counts and clamps safely");
    check(environment_stride(nullptr) == 1 && environment_stride("1250") == 1250 &&
          environment_stride("0") == 1 && environment_stride("12x") == 1 &&
          environment_stride("999999999") == max_draw_stride,
          "draw sampling stride defaults safely, validates decimals and clamps");

    std::vector<std::uint8_t> records(600 * 8);
    for (std::size_t i = 0; i < 600; ++i) {
        const float uv[2] = {static_cast<float>(i) * 0.5f, 1.0f};
        std::memcpy(records.data() + i * 8, uv, sizeof uv);
    }
    const float invalid[2] = {NAN, 2.0f};
    std::memcpy(records.data() + 3 * 8, invalid, sizeof invalid);
    const float beyond_sample[2] = {99999.0f, 99999.0f};
    std::memcpy(records.data() + 599 * 8, beyond_sample, sizeof beyond_sample);
    auto uv = summarize_uv(records.data(), 8, 0, 600);
    check(uv.valid && uv.scanned == max_uv_samples && uv.finite_samples == max_uv_samples - 1 &&
          uv.max_s < 99999.0f, "UV summary samples at most 512 finite coordinate pairs");
    check(!summarize_uv(nullptr, 8, 0, 10).valid &&
          !summarize_uv(records.data(), 8, 8, 10).valid,
          "UV summary rejects missing or out-of-stride input safely");

    auto summary = sample_summary();
    summary.uv_count = 1;
    summary.uv[0] = uv;
    summary.uv[0].stage = 0;
    summary.uv[0].coordinate = 0;
    summary.uv[0].source_row = 5;
    summary.uv[0].texgen_type = 0;
    summary.uv[0].scale_s = 0.5f;
    summary.uv[0].scale_t = 1.0f;
    summary.uv[0].image_width = 32.0f;
    summary.uv[0].image_height = 16.0f;

    FILE* output = std::tmpfile();
    check(output != nullptr, "test output stream is available");
    if (!output) return 1;
    Window window(2);
    const bool first = emit(output, window, summary);
    const bool second = emit(output, window, summary);
    const bool third = emit(output, window, summary);
    const std::string text = file_text(output);
    check(first && second && !third && window.limit() == 2,
          "diagnostic window stops after its configured draw count");
    check(text.find("STARLET_GX_DRAW seq=1 prim=0x90 vertices=600") != std::string::npos &&
          text.find("tev0=m0/c0/en1/r0/color=8,0,1,1,2") != std::string::npos &&
          text.find("alpha_test=1/5/2/96/128") != std::string::npos &&
          text.find("ci=4321/ai=3210/ck=2,3,0/ak=0,0,1") != std::string::npos &&
          text.find("tlut123456") != std::string::npos &&
          text.find("palgen42") != std::string::npos &&
          text.find("range=0,1..255.5,1[511/512]") != std::string::npos,
          "line contains TEV, TLUT, texture descriptor and sampled UV metadata");
    check(text.find("99999") == std::string::npos &&
          text.find("payload") == std::string::npos &&
          text.size() <= 2 * max_line_bytes,
          "output contains no later UVs or payload data and stays within the line cap");
    std::fclose(output);

    FILE* disabled_output = std::tmpfile();
    if (!disabled_output) return 1;
    Window disabled(0);
    check(!emit(disabled_output, disabled, summary) && file_text(disabled_output).empty(),
          "zero-cap window emits nothing");
    std::fclose(disabled_output);

    Window oversized(9999);
    check(oversized.limit() == max_draws,
          "window constructor enforces the global maximum");
    Window sampled(2, 3);
    std::uint32_t sampled_sequence = 0;
    const bool first_claim = sampled.try_claim(sampled_sequence);
    const auto first_sample = sampled_sequence;
    const bool second_claim = sampled.try_claim(sampled_sequence);
    const bool third_claim = sampled.try_claim(sampled_sequence);
    const bool fourth_claim = sampled.try_claim(sampled_sequence);
    const auto fourth_sample = sampled_sequence;
    const bool after_cap = sampled.try_claim(sampled_sequence);
    check(first_claim && first_sample == 1 && !second_claim && !third_claim &&
          fourth_claim && fourth_sample == 4 && !after_cap && sampled.visited_count() == 5,
          "draw sampling preserves original sequences, counts visits after the output cap, and keeps the cap");
    check(!disabled.try_claim(sampled_sequence) && disabled.visited_count() == 0,
          "disabled diagnostics do not count or emit draw visits");

    return failures ? 1 : 0;
}
