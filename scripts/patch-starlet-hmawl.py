#!/usr/bin/env python3
"""Apply the narrowly-scoped HMAWL preloaded-texture compatibility patch."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-starlet-hmawl.py PATH_TO_STARLET")

root = Path(sys.argv[1]).resolve()
source = root / "src/gx/texture.cpp"
tests = root / "tests/gx/texture_tests.cpp"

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
    // CI14X2, 496x648, IMAGE1=0x200c00, IMAGE3=0x080706, MODE0=0x190.
    // The software renderer reads the original tiled IMAGE3 backing bytes.
    Test t;
    t.memory.image_token = 0x080706u << 5;
    constexpr std::size_t image_bytes = 496u * 648u * 2u;
    // Max CI14X2 index exercises the complete 16,384-entry IA8 TLUT range.
    t.memory.image.assign(image_bytes, 0xff);
    t.setup(10, 496, 648, 0, 0x190, 0);
    t.memory.tlut.assign(32768, 0x99);
    t.palette(0, 0, 1024);
    t.bp(0x8c, 0x200c00);
    const auto calls_before_capture = t.memory.calls;
    const auto result = t.capture();
    ok(result);
    check(result.snapshot->descriptor().format == TextureFormat::ci14x2 &&
          result.snapshot->descriptor().width == 496 &&
          result.snapshot->descriptor().height == 648 &&
          result.snapshot->descriptor().bp_words[3] == 0x200c00 &&
          result.snapshot->descriptor().bp_words[5] == 0x080706 &&
          result.snapshot->descriptor().address == (0x080706u << 5),
          "preloaded CI14X2 descriptor matches the R36S draw registers");
    pixel(*result.snapshot, 0, 0, {0x99, 0x99, 0x99, 0x99});
    check(t.memory.calls == calls_before_capture + 1 && t.memory.last_size == image_bytes,
          "preloaded CI14X2 decodes the original IMAGE3 backing bytes");
    check(result.snapshot->source_bytes_read() == image_bytes,
          "preloaded CI14X2 captures the complete tiled source image");

    // Bit 21 is the preloaded IMAGE1 flag only. IMAGE2 bit 21 and IMAGE1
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
print("Applied HMAWL IMAGE1-preloaded compatibility patch and R36S regression test.")
