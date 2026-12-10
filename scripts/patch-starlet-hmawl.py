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

print("Applied HMAWL preloaded CI14X2 capture and GLES upload regression tests.")
