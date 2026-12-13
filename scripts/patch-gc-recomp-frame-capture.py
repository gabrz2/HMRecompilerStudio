#!/usr/bin/env python3
"""Add bounded framebuffer-to-draw sequence markers to the pinned gc-recomp frontend."""
from pathlib import Path
import sys

INCLUDE_OLD = '#include <starlet/gx/gles/renderer.hpp>\n'
INCLUDE_NEW = INCLUDE_OLD + '#include <starlet/gx/draw_diagnostics.hpp>\n'
STATE_OLD = """    static std::mutex capture_mutex;
    static std::string capture_path;"""
STATE_NEW = STATE_OLD + "\n    static std::uint64_t capture_field = 0;"
SWAP_OLD = """        std::string path;
        {
            std::lock_guard<std::mutex> lock(capture_mutex);
            path.swap(capture_path);
        }
        if (!path.empty()) {
            int w = 0, h = 0;"""
SWAP_NEW = """        std::string path;
        std::uint64_t captured_field = 0;
        {
            std::lock_guard<std::mutex> lock(capture_mutex);
            path.swap(capture_path);
            captured_field = capture_field;
        }
        if (!path.empty()) {
            const auto& draw_window = starlet::gx::draw_diagnostics::global_window();
            if (draw_window.limit()) {
                std::fprintf(stderr, "STARLET_GX_FRAME field=%llu draws=%u\\n",
                             static_cast<unsigned long long>(captured_field),
                             draw_window.visited_count());
            }
            int w = 0, h = 0;"""
PATH_OLD = """            capture_path = capture + name;
            ++stats.captures;"""
PATH_NEW = """            capture_path = capture + name;
            capture_field = field;
            ++stats.captures;"""

def replace_once(source: str, old: str, new: str, label: str) -> str:
    if new in source:
        return source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"gc-recomp {label} anchor changed ({count} old matches); refusing unsafe patch.")
    return source.replace(old, new, 1)

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: patch-gc-recomp-frame-capture.py PATH/TO/gc-recomp")
    root = Path(sys.argv[1])
    source_path = root / "frontend/src/frontend.cpp"
    if not source_path.is_file():
        raise SystemExit(f"Missing pinned gc-recomp file: {source_path}")
    source = source_path.read_text()

    markers = (
        "#include <starlet/gx/draw_diagnostics.hpp>",
        "static std::uint64_t capture_field = 0;",
        "captured_field = capture_field;",
        "capture_field = field;",
        "STARLET_GX_FRAME field=%llu draws=%u",
    )
    if all(marker in source for marker in markers):
        print("gc-recomp frame-to-draw markers already applied.")
        return
    if any(marker in source for marker in markers):
        raise SystemExit("Partial frame-to-draw marker patch detected; refusing to overwrite gc-recomp source.")

    source = replace_once(source, INCLUDE_OLD, INCLUDE_NEW, "diagnostic include")
    source = replace_once(source, STATE_OLD, STATE_NEW, "frame capture state")
    source = replace_once(source, SWAP_OLD, SWAP_NEW, "frame readback marker")
    source = replace_once(source, PATH_OLD, PATH_NEW, "captured field assignment")
    source_path.write_text(source)
    print("Applied bounded frame-to-draw correlation marker.")

if __name__ == "__main__":
    main()
