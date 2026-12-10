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
marker = "void failures_and_ownership() {"
preloaded_tests = r"""
void preloaded_textures() {
    // Reproduce the failing R36S draw from r36s-debug.log:
    // CI14X2, 1008x648, IMAGE1=0x200c00, IMAGE3=0x080706.
    // The renderer can decode the backing IMAGE3 directly; the GX preload cache
    // changes where hardware samples, not the content stored at IMAGE3.
    Test t;
    t.memory.image_token = 0x080706u << 5;
    constexpr std::size_t image_bytes = 1008u * 648u * 2u;
    t.memory.image.assign(image_bytes, 0);
    t.setup(10, 1008, 648, 0, 0x190, 0);
    t.memory.tlut.assign(32, 0x99);
    t.palette(0, 0, 1);
    t.bp(0x8c, 0x200c00);
    const auto calls_before_capture = t.memory.calls;
    const auto result = t.capture();
    ok(result);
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

tests.write_text(test_src)
print("Applied HMAWL IMAGE1-preloaded compatibility patch and R36S regression test.")
