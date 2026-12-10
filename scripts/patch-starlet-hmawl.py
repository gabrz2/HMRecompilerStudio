#!/usr/bin/env python3
"""Apply the narrowly-scoped HMAWL preloaded-texture compatibility patch."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-starlet-hmawl.py PATH_TO_STARLET")

root = Path(sys.argv[1]).resolve()
source = root / "src/gx/texture.cpp"
tests = root / "tests/gx/texture_tests.cpp"
renderer_tests = root / "tests/gx/gles/renderer_tests.cpp"
fake_gles = root / "tests/gx/gles/fake_gles.cpp"
direct_gles = root / "src/gx/gles/direct.cpp"

src = source.read_text()
old = """(d.bp_words[3] & 0xe00000) ||
        (d.bp_words[4] & 0xe00000)"""
new = """// A preloaded IMAGE1 still retains IMAGE3 as its backing image. The software
        // decoder reads that immutable source instead of emulating GX cache residency.
        (d.bp_words[3] & 0xc00000) ||
        (d.bp_words[4] & 0xe00000)"""
if src.count(old) != 1:
    raise SystemExit("texture.cpp did not match the expected pinned source")
source.write_text(src.replace(old, new))

test_src = tests.read_text()
legacy = "    t.setup(1,1,1);t.bp(0x8c,1u<<21);error(t.capture(),TextureError::unsupported_state);"
if test_src.count(legacy) != 1:
    raise SystemExit("legacy IMAGE1 preload rejection test changed unexpectedly")
test_src = test_src.replace(legacy, "")
marker = "void failures_and_ownership() {"
preloaded_tests = r"""
void preloaded_textures() {
    // Reproduce map 0 from the failing R36S draw in r36s-debug.log:
    // CI14X2, 1008x8, IMAGE1=0x200c00, IMAGE3=0x080706, MODE0=0x190.
    // libogc's GX_InitTexPreloadRegion sets IMAGE1 bit 21 (0x200000).\n    // The software renderer reads the original tiled IMAGE3 backing bytes.
    Test t;
    t.memory.image_token = 0x080706u << 5;
    constexpr std::size_t image_bytes = 1008u * 8u * 2u;
    // Max CI14X2 index exercises the complete 16,384-entry IA8 TLUT range.
    t.memory.image.assign(image_bytes, 0xff);
    t.setup(10, 1008, 8, 0, 0x190, 0);
    t.memory.tlut.assign(32768, 0x99);
    t.palette(0, 0, 1024);
    t.bp(0x8c, 0x200c00);
    const auto calls_before_capture = t.memory.calls;
    const auto result = t.capture();
    ok(result);
    check(result.snapshot->descriptor().format == TextureFormat::ci14x2 &&
          result.snapshot->descriptor().width == 1008 &&
          result.snapshot->descriptor().height == 8 &&
          result.snapshot->descriptor().bp_words[3] == 0x200c00 &&
          result.snapshot->descriptor().bp_words[5] == 0x080706 &&
          result.snapshot->descriptor().address == (0x080706u << 5),
          "preloaded CI14X2 descriptor matches the R36S draw registers");
    pixel(*result.snapshot, 0, 0, {0x99, 0x99, 0x99, 0x99});
    check(t.memory.calls == calls_before_capture + 1 && t.memory.last_size == image_bytes,
          "preloaded CI14X2 decodes the original IMAGE3 backing bytes");
    check(result.snapshot->source_bytes_read() == image_bytes,
          "preloaded CI14X2 captures the complete tiled source image");

    // libogc's GX_InitTexPreloadRegion sets IMAGE1 bit 21 (0x200000).\n    // IMAGE2 bit 21 and IMAGE1
    // bits 22-23 remain reserved and must still be rejected.
    Test reserved;
    reserved.memory.image.assign(32, 1);
    reserved.setup(1, 8, 4);
    reserved.bp(0x90, 1u << 21);
    error(reserved.capture(), TextureError::unsupported_state);
    reserved.setup(1, 8, 4);
    reserved.bp(0x8c, 1u << 22);
    error(reserved.capture(), TextureError::unsupported_state);
}
"""
if test_src.count(marker) != 1:
    raise SystemExit("texture test insertion point changed unexpectedly")
test_src = test_src.replace(marker, preloaded_tests + "\n" + marker)

main_old = "content_cache(false);content_cache(true);cache_across_maps_and_eviction();direct_formats();tiling_and_padding();palettes();mipmaps_and_samplers();"
main_new = "content_cache(false);content_cache(true);cache_across_maps_and_eviction();direct_formats();tiling_and_padding();palettes();preloaded_textures();mipmaps_and_samplers();"
if test_src.count(main_old) != 1:
    raise SystemExit("texture test main call sequence changed unexpectedly")
test_src = test_src.replace(main_old, main_new)

old_error_helper = """void error(const TextureResult& result, TextureError expected) {
    check(result.error == expected && !result.snapshot, "error must publish no snapshot");
}"""
new_error_helper = """void error(const TextureResult& result, TextureError expected) {
    static unsigned assertion = 0;
    ++assertion;
    if (result.error != expected || result.snapshot) {
        std::cerr << "GX error assertion #" << assertion << ": expected " << static_cast<int>(expected)
                  << ", got " << static_cast<int>(result.error)
                  << ", message=" << result.message << std::endl;
        if (result.snapshot) {
            const auto& d = result.snapshot->descriptor();
            std::cerr << " format=" << static_cast<unsigned>(d.format)
                      << " IMAGE1=0x" << std::hex << d.bp_words[3]
                      << " IMAGE2=0x" << d.bp_words[4]
                      << " TLUT=0x" << d.bp_words[6] << std::dec << std::endl;
        }
        throw std::runtime_error("error assertion mismatch");
    }
}"""
if test_src.count(old_error_helper) != 1:
    raise SystemExit("texture_tests.cpp error helper changed unexpectedly")
test_src = test_src.replace(old_error_helper, new_error_helper)

tests.write_text(test_src)

renderer_src = renderer_tests.read_text()
if renderer_src.count("void complete_mip_cache_budget() {") != 1:
    raise SystemExit("renderer_tests.cpp insertion point changed unexpectedly")
renderer_src = renderer_src.replace("void complete_mip_cache_budget() {", "void preloaded_ci14x2_renderer_path() {\n    GlesRenderer renderer;\n    Fixture f;\n    constexpr std::size_t image_bytes = 1008u * 8u * 2u;\n    constexpr std::uint32_t image_address = 0x8000;\n    constexpr std::uint32_t palette_address = 0x10000;\n    f.memory.bytes.assign(0x10000, 0);\n    // CI14X2 texels are big-endian 14-bit indices, tiled in 4x4 blocks.\n    for (std::size_t i = 0; i < image_bytes; i += 2) {\n        f.memory.bytes[i] = 0;\n        f.memory.bytes[i + 1] = 1;\n    }\n    // IA8 palette entry 1 -> RGBA(0x99, 0x99, 0x99, 0xff).\n    auto* tlut = f.memory.bytes.data() + (palette_address - image_address);\n    for (std::size_t i = 0; i < 32768; i += 2) {\n        tlut[i] = 0xff;\n        tlut[i + 1] = 0x99;\n    }\n    // Match the exact logged map 0 texture; make the fixture's TEV stage sample map 0.\n    f.bp(0x28, 0x48);\n    f.bp(0x80, 0x190);\n    f.bp(0x84, 0);\n    f.bp(0x88, (10u << 20) | (7u << 10) | 1007u);\n    f.bp(0x8c, 0x200c00);\n    f.bp(0x90, 0);\n    f.bp(0x94, image_address >> 5);\n    f.bp(0x98, 0);\n    f.bp(0x64, palette_address >> 5);\n    f.bp(0x65, 1024u << 10);\n    const auto captured = f.capture();\n    const auto& draw = packet(captured);\n    const auto& texture = draw.textures[0];\n    check(texture && texture->descriptor().format == TextureFormat::ci14x2 &&\n          texture->descriptor().width == 1008 && texture->descriptor().height == 8 &&\n          texture->descriptor().bp_words[3] == 0x200c00 &&\n          texture->descriptor().address == image_address,\n          \"preloaded CI14X2 font texture survives draw capture\");\n    check(texture->levels()[0].rgba[0] == 0x99 &&\n          texture->levels()[0].rgba[3] == 0xff,\n          \"CI14X2 font texel resolves through the IA8 palette\");\n    renderer.draw(draw);\n    const auto upload_stats = renderer.stats();\n    check(upload_stats.texture_uploads == 1, \"preloaded CI14X2 map 0 texture is uploaded once\");\n    check(fake::upload_first == 0x99, \"preloaded CI14X2 map 0 palette color reaches GL texture storage\");\n}\n" + "\n" + "void complete_mip_cache_budget() {")
if renderer_src.count("depth_query_transfer_bounds(); captured_texture_cache(); complete_mip_cache_budget();") != 1:
    raise SystemExit("renderer_tests.cpp main call sequence changed unexpectedly")
renderer_src = renderer_src.replace("depth_query_transfer_bounds(); captured_texture_cache(); complete_mip_cache_budget();", "depth_query_transfer_bounds(); captured_texture_cache(); preloaded_ci14x2_renderer_path(); complete_mip_cache_budget();")
renderer_tests.write_text(renderer_src)

fake_src = fake_gles.read_text()
old_upload_counter = "unsigned uploads = 0, draws = 0, draw_first = 0, sampler_seen = 0,"
new_upload_counter = "unsigned uploads = 0, upload_first = 0, draws = 0, draw_first = 0, sampler_seen = 0,"
if fake_src.count(old_upload_counter) != 1:
    raise SystemExit("fake_gles upload counter declaration changed unexpectedly")
fake_src = fake_src.replace(old_upload_counter, new_upload_counter)
old_image_upload = """    if (!fake::unpack_seen && !fake::unpack_buffer)
        fake::first[fake::bound[fake::active]] = static_cast<const unsigned char *>(pixels)[0];"""
new_image_upload = """    if (!fake::unpack_seen && !fake::unpack_buffer) {
        fake::first[fake::bound[fake::active]] = static_cast<const unsigned char *>(pixels)[0];
        fake::upload_first = static_cast<const unsigned char *>(pixels)[0];
    }"""
if fake_src.count(old_image_upload) != 1:
    raise SystemExit("fake_gles image upload capture changed unexpectedly")
fake_src = fake_src.replace(old_image_upload, new_image_upload)
old_sub_upload = """    if(!fake::unpack_seen&&!fake::unpack_buffer)fake::first[fake::bound[fake::active]]=static_cast<const unsigned char*>(pixels)[0];"""
new_sub_upload = """    if (!fake::unpack_seen && !fake::unpack_buffer) {
        fake::first[fake::bound[fake::active]] = static_cast<const unsigned char*>(pixels)[0];
        fake::upload_first = static_cast<const unsigned char *>(pixels)[0];
    }"""
if fake_src.count(old_sub_upload) != 1:
    raise SystemExit("fake_gles subimage upload capture changed unexpectedly")
fake_src = fake_src.replace(old_sub_upload, new_sub_upload)
fake_gles.write_text(fake_src)

renderer_src = renderer_tests.read_text()
if renderer_src.count("extern unsigned clears, uploads, draws, draw_first, sampler_seen, pack_seen, unpack_seen, pack_pbo_seen, unpack_pbo_seen;") != 1:
    raise SystemExit("renderer_tests.cpp fake extern list changed unexpectedly")
renderer_src = renderer_src.replace(
    "extern unsigned clears, uploads, draws, draw_first, sampler_seen, pack_seen, unpack_seen, pack_pbo_seen, unpack_pbo_seen;",
    "extern unsigned clears, uploads, upload_first, draws, draw_first, sampler_seen, pack_seen, unpack_seen, pack_pbo_seen, unpack_pbo_seen;"
)
renderer_tests.write_text(renderer_src)



# The console also defines six dynamic indirect matrices (GX_ITM_S0..S2 and
# GX_ITM_T0..T2). They scale the stage's regular S/T coordinate by one component
# of the indirect sample. Keep the existing static-matrix path and add both
# dynamic families to the two GLES shader generators.
indirect_header = root / "include/starlet/gx/indirect.hpp"
indirect_source = root / "src/gx/indirect.cpp"
draw_source = root / "src/gx/draw.cpp"
fast_source = root / "src/gx/fast_shader.cpp"
draw_tests = root / "tests/gx/draw_tests.cpp"

header_src = indirect_header.read_text()
old_matrix_comment = "std::uint8_t lookup = 0, matrix = 0, bias = 0; // matrix 0: no offset; 1..3: static matrix."
new_matrix_comment = "std::uint8_t lookup = 0, matrix = 0, bias = 0; // 0: off; 1..3: static; 5..7: dynamic S; 9..11: dynamic T."
if header_src.count(old_matrix_comment) != 1:
    raise SystemExit("IndirectStage matrix comment changed unexpectedly")
header_src = header_src.replace(old_matrix_comment, new_matrix_comment)
old_docs = """// Static matrices and 8-, 5-, 4- or 3-bit offsets with optional wrapping and LOD from the unmodified
// coordinate; no feedback, bump alpha or dynamic matrices.
// Stages that only wrap (matrix off, or a disabled lookup) keep matrix 0 with their wrap modes."""
new_docs = """// Static and dynamic S/T matrices; 8-, 5-, 4- or 3-bit offsets, optional wrapping,
// and LOD from the unmodified coordinate. Feedback and bump alpha remain unsupported.
// Stages that only wrap (matrix off, or a disabled lookup) keep matrix 0 with their wrap modes."""
if header_src.count(old_docs) != 1:
    raise SystemExit("IndirectCapture documentation changed unexpectedly")
header_src = header_src.replace(old_docs, new_docs)
old_decl = """std::string indirect_bias_glsl(const IndirectStage&);
const char* indirect_offset_glsl();"""
new_decl = """std::string indirect_bias_glsl(const IndirectStage&);
const char* indirect_offset_glsl();
// Emits one stage's dynamic S/T offset using its S17.7 base coordinate and matrix exponent.
std::string indirect_dynamic_offset_glsl(const IndirectStage&, const std::string& base,
                                         const std::string& sample, unsigned suffix,
                                         const std::string& offset_name);"""
if header_src.count(old_decl) != 1:
    raise SystemExit("indirect GLSL declaration point changed unexpectedly")
header_src = header_src.replace(old_decl, new_decl)
indirect_header.write_text(header_src)

indirect_src = indirect_source.read_text()
old_fail = """    auto fail = [](const char* message) {
        return IndirectCapture{{TevError::unsupported_state, message}, {}};
    };"""
new_fail = """    auto fail = [](const std::string& message) {
        return IndirectCapture{{TevError::unsupported_state, message}, {}};
    };"""
if indirect_src.count(old_fail) != 1:
    raise SystemExit("indirect failure helper changed unexpectedly")
indirect_src = indirect_src.replace(old_fail, new_fail)
old_guard = """        if ((word & ~0xffe7fu) || matrix > 3 || wrap_s == 7 || wrap_t == 7)
            return fail("indirect mapping requires static matrices without feedback or bump alpha");"""
new_guard = """        const bool static_matrix = matrix <= 3;
        const bool dynamic_s = matrix >= 5 && matrix <= 7;
        const bool dynamic_t = matrix >= 9 && matrix <= 11;
        const std::uint32_t unsupported = word & ~0xffe7fu;
        if (unsupported != 0 || !(static_matrix || dynamic_s || dynamic_t) || wrap_s == 7 || wrap_t == 7) {
            return fail("unsupported indirect stage=" + std::to_string(i) +
                " word=" + std::to_string(word) + " lookup=" + std::to_string(lookup) +
                " matrix=" + std::to_string(matrix) + " wrapS=" + std::to_string(wrap_s) +
                " wrapT=" + std::to_string(wrap_t) + " unsupportedBits=" + std::to_string(unsupported) +
                " (feedback bit20, bump-alpha bits7-8, reserved selector or wrap)");
        }"""
if indirect_src.count(old_guard) != 1:
    raise SystemExit("indirect matrix validation changed unexpectedly")
indirect_src = indirect_src.replace(old_guard, new_guard)

old_glsl = r"""const char* indirect_offset_glsl() {
    return R"(
int gxIndirectRow(ivec3 value, ivec4 row) {
    int fixedValue = (row.x*value.x + row.y*value.y + row.z*value.z) >> 3;
    uint scaled = row.w < 0 ? uint(fixedValue >> (-row.w)) :
        (row.w < 24 ? uint(fixedValue) << row.w : 0u);
    return int(scaled & 0x7fffffu) - int(scaled & 0x800000u);
}
ivec2 gxIndirectOffset(ivec4 sampleValue, ivec4 rowS, ivec4 rowT, ivec3 bias) {
    ivec3 value = sampleValue.abg - bias;
    return ivec2(gxIndirectRow(value,rowS), gxIndirectRow(value,rowT));
}
)";
}"""
new_glsl = r"""const char* indirect_offset_glsl() {
    return R"(
int gxIndirectRow(ivec3 value, ivec4 row) {
    int fixedValue = (row.x*value.x + row.y*value.y + row.z*value.z) >> 3;
    uint scaled = row.w < 0 ? uint(fixedValue >> (-row.w)) :
        (row.w < 24 ? uint(fixedValue) << row.w : 0u);
    return int(scaled & 0x7fffffu) - int(scaled & 0x800000u);
}
ivec3 gxIndirectValue(ivec4 sampleValue, ivec3 bias) {
    return sampleValue.abg - bias;
}
int gxIndirectDynamicRow(int coordinate, int component, int exponent) {
    // Split before multiplying so a full signed 24-bit S17.7 coordinate cannot overflow.
    int high = coordinate >> 8;
    int low = coordinate & 255;
    int fixedValue = high*component + ((low*component) >> 8);
    uint scaled = exponent < 0 ? uint(fixedValue >> (-exponent)) :
        (exponent < 24 ? uint(fixedValue) << exponent : 0u);
    return int(scaled & 0x7fffffu) - int(scaled & 0x800000u);
}
ivec2 gxIndirectDynamicOffset(ivec2 base, int component, int exponent) {
    return ivec2(gxIndirectDynamicRow(base.x,component,exponent),
                 gxIndirectDynamicRow(base.y,component,exponent));
}
ivec2 gxIndirectOffset(ivec4 sampleValue, ivec4 rowS, ivec4 rowT, ivec3 bias) {
    ivec3 value = gxIndirectValue(sampleValue,bias);
    return ivec2(gxIndirectRow(value,rowS), gxIndirectRow(value,rowT));
}
)";
}
std::string indirect_dynamic_offset_glsl(const IndirectStage& stage, const std::string& base,
                                         const std::string& sample, unsigned suffix,
                                         const std::string& offset_name) {
    const bool dynamic_s = stage.matrix >= 5 && stage.matrix <= 7;
    const bool dynamic_t = stage.matrix >= 9 && stage.matrix <= 11;
    if (!dynamic_s && !dynamic_t) throw std::invalid_argument("not a dynamic GX indirect matrix");
    const unsigned matrix = dynamic_s ? stage.matrix - 5 : stage.matrix - 9;
    const std::string value_name = "indirectValue" + std::to_string(suffix);
    return "ivec3 " + value_name + "=gxIndirectValue(" + sample + "," + indirect_bias_glsl(stage) + ");\n" +
           "ivec2 " + offset_name + "=gxIndirectDynamicOffset(" + base + "," + value_name +
           (dynamic_s ? ".x," : ".y,") + "uGxIndirectRows[" + std::to_string(matrix * 2) + "].w);\n";
}"""
if indirect_src.count(old_glsl) != 1:
    raise SystemExit("indirect GLSL helper changed unexpectedly")
indirect_src = indirect_src.replace(old_glsl, new_glsl)
indirect_source.write_text(indirect_src)

draw_src = draw_source.read_text()
draw_start = draw_src.find("            if (stage_indirect.matrix)")
draw_end = draw_src.find("            const auto uv =", draw_start)
if draw_start < 0 or draw_end < 0:
    raise SystemExit("draw.cpp indirect GLSL insertion block changed unexpectedly")
draw_block = draw_src[draw_start:draw_end]
if "gxIndirectOffset(" not in draw_block or "stage_indirect.matrix" not in draw_block:
    raise SystemExit("draw.cpp indirect GLSL block is not the expected static implementation")
new_draw = """            if (stage_indirect.matrix >= 1 && stage_indirect.matrix <= 3)
                fragment << "    ivec2 offset" << i << "=gxIndirectOffset("
                    << indirect_sample_glsl(stage_indirect, "indirectSample" + std::to_string(unsigned(stage_indirect.lookup)))
                    << ",uGxIndirectRows[" << (stage_indirect.matrix-1)*2 << "],uGxIndirectRows["
                    << (stage_indirect.matrix-1)*2+1 << "]," << indirect_bias_glsl(stage_indirect) << ");\\n";
            else if (stage_indirect.matrix)
                fragment << "    " << indirect_dynamic_offset_glsl(stage_indirect, "base" + std::to_string(i),
                    indirect_sample_glsl(stage_indirect, "indirectSample" + std::to_string(unsigned(stage_indirect.lookup))),
                    i, "offset" + std::to_string(i));
            else fragment << "    ivec2 offset" << i << "=ivec2(0);\\n";
"""
draw_src = draw_src[:draw_start] + new_draw + draw_src[draw_end:]
draw_source.write_text(draw_src)

# Improve the line/point failure log without changing draw or fallback semantics.
direct_gles_src = direct_gles.read_text()
old_linepoint = """        if (line_point(draw)) {
            if (!p.batchable || !draw_batched(p, state, draw, memory, cmpr))
                throw std::runtime_error("GX lines and points need a fast unlit program without per-vertex matrices");
            return;
        }"""
new_linepoint = """        if (line_point(draw)) {
            if (!p.batchable) {
                throw std::runtime_error("GX line/point rejected: primitive=" + std::to_string(draw.primitive) +
                    " vertices=" + std::to_string(draw.vertex_count) + " fast=" + std::to_string(p.plan->fast) +
                    " latchedNormal=" + std::to_string(p.plan->transform.latched_normal) +
                    " objectSpaceInputs=" + std::to_string(transform_reads_object_space(p.plan->transform)) +
                    " texgens=" + std::to_string(p.plan->transform.texgen_count));
            }
            if (!draw_batched(p, state, draw, memory, cmpr)) {
                const auto format = stream_format(draw.layout);
                const auto pn = state.matrix_index(0);
                std::string reason = format.matrices ? "per-vertex matrix attributes" :
                    (pn > 61 ? "position matrix index out of bounds" :
                     (draw.merged() ? "merged primitive" : "batched program unavailable"));
                for (unsigned i = 0; i < p.plan->transform.texgen_count; ++i) {
                    if (p.plan->transform.texgens[i].type >= 2) continue;
                    const unsigned row = state.matrix_index(static_cast<std::uint8_t>(1 + i));
                    if (row + 3 > pn && row < pn + 3) {
                        reason = "texgen matrix overlaps position matrix";
                        break;
                    }
                }
                throw std::runtime_error("GX line/point batching rejected: " + reason +
                    " primitive=" + std::to_string(draw.primitive) +
                    " vertices=" + std::to_string(draw.vertex_count) +
                    " matrixIndex=" + std::to_string(pn) +
                    " matrixAttributes=" + std::to_string(format.matrices) +
                    " texgens=" + std::to_string(p.plan->transform.texgen_count));
            }
            return;
        }"""
if direct_gles_src.count(old_linepoint) != 1:
    raise SystemExit("Starlet line/point rejection path changed unexpectedly")
direct_gles_src = direct_gles_src.replace(old_linepoint, new_linepoint)
direct_gles.write_text(direct_gles_src)

fast_src = fast_source.read_text()
fast_start = fast_src.find("                if (s.matrix)")
fast_end = fast_src.find("                f << \"        ivec2 fixedUV=", fast_start)
if fast_start < 0 or fast_end < 0:
    raise SystemExit("fast_shader.cpp indirect GLSL insertion block changed unexpectedly")
fast_block = fast_src[fast_start:fast_end]
if "gxIndirectOffset(" not in fast_block or "s.matrix" not in fast_block:
    raise SystemExit("fast_shader.cpp indirect GLSL block is not the expected static implementation")
new_fast = """                if (s.matrix >= 1 && s.matrix <= 3)
                    f << "        ivec2 offset=gxIndirectOffset(" << indirect_sample_glsl(s, "indirectSample" + std::to_string(unsigned(s.lookup)))
                      << ",uGxIndirectRows[" << (s.matrix - 1) * 2 << "],uGxIndirectRows[" << (s.matrix - 1) * 2 + 1 << "],"
                      << indirect_bias_glsl(s) << ");\\n";
                else if (s.matrix)
                    f << "        " << indirect_dynamic_offset_glsl(s, "base",
                        indirect_sample_glsl(s, "indirectSample" + std::to_string(unsigned(s.lookup))), i, "offset");
                else f << "        ivec2 offset=ivec2(0);\\n";
"""
fast_src = fast_src[:fast_start] + new_fast + fast_src[fast_end:]
fast_source.write_text(fast_src)

direct_source = root / "src/gx/direct.cpp"
direct_src = direct_source.read_text()
old_direct_validation = """        const auto& s = p->indirect.stages[i];
        if (s.matrix > 3 || s.lookup > 3 || s.bias > 7 || s.wrap_s > 6 || s.wrap_t > 6 ||
            (s.matrix && !(p->indirect.lookup_mask & (1u << s.lookup))))
            return fail(DrawError::unsupported_state, "invalid captured indirect stage");"""
new_direct_validation = """        const auto& s = p->indirect.stages[i];
        const bool static_matrix = s.matrix <= 3;
        const bool dynamic_s = s.matrix >= 5 && s.matrix <= 7;
        const bool dynamic_t = s.matrix >= 9 && s.matrix <= 11;
        if (!(static_matrix || dynamic_s || dynamic_t) || s.lookup > 3 || s.bias > 7 ||
            s.wrap_s > 6 || s.wrap_t > 6 ||
            (s.matrix && !(p->indirect.lookup_mask & (1u << s.lookup))))
            return fail(DrawError::unsupported_state, "invalid captured indirect stage");"""
if direct_src.count(old_direct_validation) != 1:
    raise SystemExit("direct.cpp indirect stage validation changed unexpectedly")
direct_src = direct_src.replace(old_direct_validation, new_direct_validation)
direct_source.write_text(direct_src)

old_draw_validation = """        const auto& indirect = packet.indirect->stages[i];
        if (indirect.matrix > 3 || indirect.lookup > 3 || indirect.bias > 7 ||
            (indirect.matrix && !(packet.indirect->lookup_mask & (1u << indirect.lookup))))
            return reject("invalid captured indirect stage");"""
new_draw_validation = """        const auto& indirect = packet.indirect->stages[i];
        const bool static_matrix = indirect.matrix <= 3;
        const bool dynamic_s = indirect.matrix >= 5 && indirect.matrix <= 7;
        const bool dynamic_t = indirect.matrix >= 9 && indirect.matrix <= 11;
        if (!(static_matrix || dynamic_s || dynamic_t) || indirect.lookup > 3 || indirect.bias > 7 ||
            (indirect.matrix && !(packet.indirect->lookup_mask & (1u << indirect.lookup))))
            return reject("invalid captured indirect stage");"""
if draw_src.count(old_draw_validation) != 1:
    raise SystemExit("draw.cpp indirect stage validation changed unexpectedly")
draw_src = draw_src.replace(old_draw_validation, new_draw_validation)
draw_source.write_text(draw_src)

test_src = draw_tests.read_text()
old_legacy_dynamic = 'f.bp(0x10,0xa70); check(!f.capture(),"dynamic matrices remain explicit");'
new_legacy_dynamic = """f.bp(0x10,0xa70); const auto dynamic_s0=f.capture();
    check(dynamic_s0 && packet(dynamic_s0).indirect->stages[0].matrix==5 &&
          pipeline(plan_gles_draw(packet(dynamic_s0))).fragment.find("gxIndirectDynamicOffset")!=std::string::npos,
          "dynamic S0 matrix scales the stage coordinate");"""
if test_src.count(old_legacy_dynamic) != 1:
    raise SystemExit("obsolete dynamic indirect rejection assertion changed unexpectedly")
test_src = test_src.replace(old_legacy_dynamic, new_legacy_dynamic)
test_marker = "void direct_parity_cases() {"
dynamic_tests = r"""
void dynamic_indirect_matrices() {
    for (unsigned selector : {5u,6u,7u,9u,10u,11u}) {
        Fixture f;
        f.bp(0,0x10012); f.bp(0x10,selector << 9); f.bp(0x27,1);
        f.bp(6,0xc00200); f.bp(7,0xd00000); f.bp(8,0);
        f.bp(0x81,0); f.bp(0x85,0); f.bp(0x89,0x100c07); f.bp(0x95,0x8000>>5);
        const auto captured = f.capture();
        const auto& draw = packet(captured);
        check(draw.indirect->lookup_mask == 1 && draw.indirect->stages[0].matrix == selector,
              "dynamic indirect S/T selector is captured without being mistaken for a static matrix");
        const auto& gpu = pipeline(plan_gles_draw(draw));
        const unsigned scale = selector <= 7 ? selector - 5 : selector - 9;
        const char* component = selector <= 7 ? ".x," : ".y,";
        const auto dynamic = std::string("gxIndirectDynamicOffset(base0,indirectValue0") + component +
                             "uGxIndirectRows[" + std::to_string(scale * 2) + "].w)";
        check(gpu.fragment.find(dynamic) != std::string::npos,
              "generic GLES shader uses the correct dynamic S/T component and exponent slot");
        const auto command = f.command();
        const auto fast = plan_direct_program(f.decoder.state(), command.layout, FramebufferFetch::none,
                                              DirectShading::fast, false);
        check(bool(fast), fast.status.message.c_str());
        const auto fast_expr = std::string("gxIndirectDynamicOffset(base,indirectValue0") + component +
                               "uGxIndirectRows[" + std::to_string(scale * 2) + "].w)";
        check(fast.program->fragment.find(fast_expr) != std::string::npos,
              "fast GLES shader uses the correct dynamic S/T component and exponent slot");
        direct_parity(f, FramebufferFetch::none, "dynamic indirect matrix parity");
    }
}
"""
if test_src.count(test_marker) != 1:
    raise SystemExit("draw_tests.cpp dynamic matrix insertion point changed unexpectedly")
test_src = test_src.replace(test_marker, dynamic_tests + "\n" + test_marker)
if test_src.count("direct_parity_cases();") != 1:
    raise SystemExit("draw_tests.cpp main call changed unexpectedly")
test_src = test_src.replace("direct_parity_cases();", "dynamic_indirect_matrices(); direct_parity_cases();")
draw_tests.write_text(test_src)

print("Applied HMAWL preloaded CI14X2 and dynamic indirect S/T compatibility tests.")
