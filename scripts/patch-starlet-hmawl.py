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

test_src = tests.read_text()
old_test = """    t.setup(1,1,1);t.bp(0x8c,1u<<21);error(t.capture(),TextureError::unsupported_state);"""
new_test = """    Test preloaded;
    preloaded.setup(1,8,4);preloaded.memory.image.assign(32,0x5a);preloaded.bp(0x8c,1u<<21);
    auto preloaded_even=preloaded.capture();ok(preloaded_even);pixel(*preloaded_even.snapshot,0,0,{0x5a,0x5a,0x5a,0x5a});
    preloaded.bp(0x90,1u<<21);auto preloaded_odd=preloaded.capture();ok(preloaded_odd);
    pixel(*preloaded_odd.snapshot,7,3,{0x5a,0x5a,0x5a,0x5a});
    // Indexed CI14X2 exercises TLUT expansion with the preloaded flag enabled.
    // This is a compatibility probe, not a complete emulation of TMEM loading.
    preloaded.setup(10,1,1);preloaded.memory.image.assign(32,0);preloaded.memory.tlut.assign(32,0x99);
    preloaded.palette(0,0,1);preloaded.bp(0x8c,1u<<21);
    auto preloaded_ci14=preloaded.capture();ok(preloaded_ci14);
    pixel(*preloaded_ci14.snapshot,0,0,{0x99,0x99,0x99,0x99});
    t.setup(1,1,1);t.bp(0x8c,1u<<22);error(t.capture(),TextureError::unsupported_state);"""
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
