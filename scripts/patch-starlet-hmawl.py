#!/usr/bin/env python3
"""Apply the narrowly-scoped HMAWL compatibility patch to the pinned Starlet checkout."""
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
new = """// HMAWL compatibility probe: allow bit 21, but this path still samples
        // the texture's main-memory image source. It does not implement GX
        // TMEM transfer/address semantics; bits 22-23 remain reserved.
        (d.bp_words[3] & 0xc00000) ||
        (d.bp_words[4] & 0xc00000)"""
if src.count(old) != 1:
    raise SystemExit("texture.cpp did not match the expected pinned source")
source.write_text(src.replace(old, new))

# Model the 1 MiB GX texture memory and the BP preload DMA operation. The
# 32-byte-line validity map prevents draws from sampling uninitialized TMEM.
def patch_once(path, old_text, new_text, label):
    text = path.read_text()
    if text.count(old_text) != 1:
        raise SystemExit(f"{label} did not match the pinned Starlet source")
    path.write_text(text.replace(old_text, new_text))

state_h = root / "include/starlet/gx/state.hpp"
state_cpp = root / "src/gx/state.cpp"
decoder_h = root / "include/starlet/gx/decoder.hpp"
decoder_cpp = root / "src/gx/decoder.cpp"
texture_cpp = root / "src/gx/texture.cpp"

patch_once(
    state_h,
    "    static constexpr std::size_t palette_bytes = 512 * 1024;\n",
    "    static constexpr std::size_t palette_bytes = 512 * 1024;\n"
    "    static constexpr std::size_t texture_memory_bytes = 1024 * 1024;\n",
    "State TMEM size"
)
patch_once(
    state_h,
    "    bool read_palette(std::size_t offset, std::uint8_t* destination, std::size_t size) const;\n",
    "    bool read_palette(std::size_t offset, std::uint8_t* destination, std::size_t size) const;\n"
    "    // Reads initialized 32-byte lines from the 1 MiB GX TMEM address space.\n"
    "    bool read_texture_memory(std::size_t offset, std::uint8_t* destination, std::size_t size) const;\n",
    "State TMEM reader declaration"
)
patch_once(
    state_h,
    "    std::array<std::shared_ptr<const PaletteBlock>, palette_bytes / 512> palette_{};\n",
    "    std::array<std::shared_ptr<const PaletteBlock>, palette_bytes / 512> palette_{};\n"
    "    std::array<std::uint8_t, texture_memory_bytes> texture_memory_{};\n"
    "    std::array<std::uint8_t, texture_memory_bytes / 32> texture_memory_valid_{};\n",
    "State TMEM storage"
)
patch_once(
    state_cpp,
    "\n} // namespace starlet::gx\n",
    "\n"
    "bool State::read_texture_memory(std::size_t offset, std::uint8_t* destination, std::size_t size) const {\n"
    "    if (offset > texture_memory_bytes || size > texture_memory_bytes - offset || (size && !destination)) return false;\n"
    "    while (size) {\n"
    "        const auto line = offset / 32;\n"
    "        if (!texture_memory_valid_[line]) return false;\n"
    "        const auto count = std::min(size, 32 - offset % 32);\n"
    "        std::memcpy(destination, texture_memory_.data() + offset, count);\n"
    "        destination += count;\n"
    "        size -= count;\n"
    "        offset += count;\n"
    "    }\n"
    "    return true;\n"
    "}\n"
    "\n} // namespace starlet::gx\n",
    "State TMEM reader implementation"
)
patch_once(
    decoder_h,
    "    bool load_palette(std::uint32_t control);\n",
    "    bool load_palette(std::uint32_t control);\n"
    "    bool preload_texture(std::uint32_t control);\n",
    "Decoder preload declaration"
)
patch_once(
    decoder_cpp,
    "bool Decoder::apply_bp(std::uint32_t word) {\n",
    "bool Decoder::preload_texture(std::uint32_t control) {\n"
    "    const auto lines = std::size_t{control & 0x7fff};\n"
    "    const auto type = (control >> 15) & 3;\n"
    "    if (lines == 0) return true; // GX_TexModeSync / empty preload.\n"
    "    const bool split_planes = type == 3;\n"
    "    const auto bytes_per_line = split_planes ? std::size_t{64} : std::size_t{32};\n"
    "    if (lines > std::numeric_limits<std::size_t>::max() / bytes_per_line)\n"
    "        return fail(Error::invalid_input, \"GX texture preload size overflows\");\n"
    "    const auto source_size = lines * bytes_per_line;\n"
    "    const auto even = std::size_t{state_.bp_[0x61] & 0x7fff} * 32;\n"
    "    const auto odd = std::size_t{state_.bp_[0x62] & 0x7fff} * 32;\n"
    "    const auto bank_bytes = lines * 32;\n"
    "    if (even > State::texture_memory_bytes || bank_bytes > State::texture_memory_bytes - even ||\n"
    "        (split_planes && (odd > State::texture_memory_bytes || bank_bytes > State::texture_memory_bytes - odd)))\n"
    "        return fail(Error::invalid_input, \"GX texture preload exceeds TMEM\");\n"
    "    std::vector<std::uint8_t> source(source_size);\n"
    "    const auto source_address = (state_.bp_[0x60] & 0xffffff) << 5;\n"
    "    if (source_size && !read_memory(source_address, source.data(), source_size)) return false;\n"
    "    for (std::size_t line = 0; line < lines; ++line) {\n"
    "        const auto input = line * bytes_per_line;\n"
    "        const auto even_offset = even + line * 32;\n"
    "        std::memcpy(state_.texture_memory_.data() + even_offset, source.data() + input, 32);\n"
    "        state_.texture_memory_valid_[even_offset / 32] = 1;\n"
    "        if (split_planes) {\n"
    "            const auto odd_offset = odd + line * 32;\n"
    "            std::memcpy(state_.texture_memory_.data() + odd_offset, source.data() + input + 32, 32);\n"
    "            state_.texture_memory_valid_[odd_offset / 32] = 1;\n"
    "        }\n"
    "    }\n"
    "    return true;\n"
    "}\n"
    "\n"
    "bool Decoder::apply_bp(std::uint32_t word) {\n",
    "Decoder preload implementation"
)
patch_once(
    decoder_cpp,
    "        const bool special = a == 0x65 || a == 0x66 || a == 0xfe;\n",
    "        const bool special = a == 0x63 || a == 0x65 || a == 0x66 || a == 0xfe;\n",
    "Decoder special BP routing"
)
patch_once(
    decoder_cpp,
    "    bool changed = address == 0x65 || address == 0x66;\n",
    "    bool changed = address == 0x63 || address == 0x65 || address == 0x66;\n",
    "Decoder BP operation revisions"
)
patch_once(
    decoder_cpp,
    "        if (address == 0x65 && !load_palette(merged)) {\n"
    "            return false;\n"
    "        }\n",
    "        if (address == 0x63 && !preload_texture(merged)) return false;\n"
    "        if (address == 0x65 && !load_palette(merged)) {\n"
    "            return false;\n"
    "        }\n",
    "Decoder preload dispatch"
)

patch_once(
    texture_cpp,
    "    std::vector<std::uint8_t> owned_source;\n"
    "    auto source = memory.view(d.address, source_bytes);\n"
    "    if (!source.data || source.size != source_bytes) {\n"
    "        owned_source.resize(source_bytes);\n"
    "        if (!memory.copy(d.address, owned_source.data(), owned_source.size()))\n"
    "            return failure(TextureError::memory_read, \"GX texture source read failed\");\n"
    "        source = {owned_source.data(), owned_source.size()};\n"
    "    }\n",
    "    std::vector<std::uint8_t> owned_source;\n"
    "    ByteView source;\n"
    "    const bool preloaded = (d.bp_words[3] & (1u << 21)) != 0;\n"
    "    if (preloaded) {\n"
    "        owned_source.resize(source_bytes);\n"
    "        const auto even_base = std::size_t{d.bp_words[3] & 0x7fff} * 32;\n"
    "        const auto odd_base = std::size_t{d.bp_words[4] & 0x7fff} * 32;\n"
    "        if (d.format == TextureFormat::rgba8) {\n"
    "            if (count != 1)\n"
    "                return failure(TextureError::unsupported_state, \"preloaded RGBA8 mipmaps are not verified\");\n"
    "            const auto tiles = layout[0].source_size / 64;\n"
    "            for (std::size_t tile_index = 0; tile_index < tiles; ++tile_index) {\n"
    "                auto* output = owned_source.data() + tile_index * 64;\n"
    "                if (!state.read_texture_memory(even_base + tile_index * 32, output, 32) ||\n"
    "                    !state.read_texture_memory(odd_base + tile_index * 32, output + 32, 32))\n"
    "                    return failure(TextureError::memory_read, \"GX preloaded RGBA8 TMEM range is unavailable\");\n"
    "            }\n"
    "        } else {\n"
    "            std::size_t even_cursor = 0, odd_cursor = 0;\n"
    "            for (std::size_t level = 0; level < count; ++level) {\n"
    "                const bool odd_lod = mipmapped && (level & 1);\n"
    "                auto& cursor = odd_lod ? odd_cursor : even_cursor;\n"
    "                const auto base = odd_lod ? odd_base : even_base;\n"
    "                if (!state.read_texture_memory(base + cursor, owned_source.data() + layout[level].source_offset,\n"
    "                                               layout[level].source_size))\n"
    "                    return failure(TextureError::memory_read, \"GX preloaded texture TMEM range is unavailable\");\n"
    "                cursor += layout[level].source_size;\n"
    "            }\n"
    "        }\n"
    "        source = {owned_source.data(), owned_source.size()};\n"
    "    } else {\n"
    "        source = memory.view(d.address, source_bytes);\n"
    "        if (!source.data || source.size != source_bytes) {\n"
    "            owned_source.resize(source_bytes);\n"
    "            if (!memory.copy(d.address, owned_source.data(), owned_source.size()))\n"
    "                return failure(TextureError::memory_read, \"GX texture source read failed\");\n"
    "            source = {owned_source.data(), owned_source.size()};\n"
    "        }\n"
    "    }\n",
    "Texture capture TMEM source"
)

test_src = tests.read_text()
preloaded_tests = r"""
void preloaded_textures() {
    // CI14X2 is a 32-byte tiled color-index texture. A preloaded draw must use
    // IMAGE1's TMEM address and must not fall back to the valid IMAGE3 address.
    Test ci;
    ci.setup(10,4,4);
    ci.memory.image.assign(32,0);
    ci.memory.tlut.assign(32,0x99);
    ci.palette(0,0,1);
    ci.bp(0x60,ci.memory.image_token >> 5);
    ci.bp(0x61,0x0100);
    ci.bp(0x62,0);
    ci.bp(0x63,1); // one 32-byte line, linear transfer into the even bank
    ci.bp(0x8c,(1u<<21)|0x0100);
    ci.memory.fail=true;
    const auto calls=ci.memory.calls;
    auto indexed=ci.capture();ok(indexed);
    pixel(*indexed.snapshot,0,0,{0x99,0x99,0x99,0x99});
    check(ci.memory.calls==calls,"preloaded CI14X2 samples TMEM without reading IMAGE3");
    check(indexed.snapshot->source_bytes_read()==32,"preloaded CI14X2 owns exactly one tiled line");

    // A repeated PRELOAD_MODE write is an operation even when its value is unchanged.
    Test rgba;
    rgba.setup(6,4,4);
    rgba.memory.image.resize(64);
    for(unsigned n=0;n<16;++n) {
        rgba.memory.image[n*2]=0xff;
        rgba.memory.image[n*2+1]=0x11;
        rgba.memory.image[32+n*2]=0x22;
        rgba.memory.image[33+n*2]=0x33;
    }
    rgba.bp(0x60,rgba.memory.image_token >> 5);
    rgba.bp(0x61,0x0100);
    rgba.bp(0x62,0x4000); // high 512 KiB bank
    const std::uint32_t preload_mode=1u|(3u<<15); // one RGBA8 pair of 32-byte planes
    rgba.bp(0x63,preload_mode);
    rgba.bp(0x8c,(1u<<21)|0x0100);
    rgba.bp(0x90,0x4000);
    rgba.memory.fail=true;
    const auto rgba_calls=rgba.memory.calls;
    auto color=rgba.capture();ok(color);
    pixel(*color.snapshot,0,0,{0x11,0x22,0x33,0xff});
    check(rgba.memory.calls==rgba_calls,"preloaded RGBA8 samples both TMEM banks, not IMAGE3");
    rgba.memory.fail=false;
    rgba.memory.image[1]=0x44;
    rgba.bp(0x63,preload_mode);
    rgba.memory.fail=true;
    auto updated=rgba.capture();ok(updated);
    pixel(*updated.snapshot,0,0,{0x44,0x22,0x33,0xff});

    Test missing;
    missing.setup(1,8,4);
    missing.bp(0x8c,1u<<21);
    error(missing.capture(),TextureError::memory_read);

    Test overflow;
    overflow.setup(1,8,4);
    overflow.bp(0x60,overflow.memory.image_token >> 5);
    overflow.bp(0x61,0x7fff);
    bool rejected=false;
    try { overflow.bp(0x63,2); } catch(const std::exception&) { rejected=true; }
    check(rejected && overflow.decoder.status().error==Error::invalid_input,
          "preload destination beyond 1 MiB TMEM is rejected");
}
"""
marker = "void failures_and_ownership() {"
if test_src.count(marker) != 1:
    raise SystemExit("texture test insertion point changed unexpectedly")
test_src = test_src.replace(marker, preloaded_tests + "\n" + marker)
main_old = "content_cache(false);content_cache(true);cache_across_maps_and_eviction();direct_formats();tiling_and_padding();palettes();mipmaps_and_samplers();"
main_new = "content_cache(false);content_cache(true);cache_across_maps_and_eviction();direct_formats();tiling_and_padding();palettes();preloaded_textures();mipmaps_and_samplers();"
if test_src.count(main_old) != 1:
    raise SystemExit("texture test main call sequence changed unexpectedly")
test_src = test_src.replace(main_old, main_new)
old_test = """    t.setup(1,1,1);t.bp(0x8c,1u<<21);error(t.capture(),TextureError::unsupported_state);"""
new_test = """    t.setup(1,1,1);t.bp(0x8c,1u<<22);error(t.capture(),TextureError::unsupported_state);"""
if test_src.count(old_test) != 1:
    raise SystemExit("texture_tests.cpp did not match the expected pinned source")
test_src = test_src.replace(old_test, new_test)

# Include the actual decoder result in a failing negative assertion. This keeps
# the upstream helper intact in successful runs while identifying the exact
# unsupported-state case when a future GX change regresses.
old_error_helper = """void error(const TextureResult& result, TextureError expected) {
    check(result.error == expected && !result.snapshot, "error must publish no snapshot");
}"""
new_error_helper = """void error(const TextureResult& result, TextureError expected) {
    static unsigned assertion = 0;
    ++assertion;
    if (result.error != expected || result.snapshot) {
        std::cerr << "GX error assertion #" << assertion << ": expected error enum " << static_cast<int>(expected)
                  << ", got " << static_cast<int>(result.error)
                  << ", snapshot=" << static_cast<bool>(result.snapshot)
                  << ", message=" << result.message << '\\n';
        if (result.snapshot) {
            const auto& d = result.snapshot->descriptor();
            std::cerr << " texture format=" << static_cast<unsigned>(d.format)
                      << " palette offset=" << d.palette_offset
                      << " map=" << static_cast<unsigned>(d.map)
                      << " IMAGE0=0x" << std::hex << d.bp_words[2]
                      << " TLUT=0x" << d.bp_words[6] << std::dec << '\n';
        }
        throw std::runtime_error("error assertion mismatch");
    }
}"""
if test_src.count(old_error_helper) != 1:
    raise SystemExit("texture_tests.cpp error helper changed unexpectedly")
test_src = test_src.replace(old_error_helper, new_error_helper)

tests.write_text(test_src)

print("Applied HMAWL preloaded-texture compatibility patch and regression test.")
