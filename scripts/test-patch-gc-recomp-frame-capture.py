#!/usr/bin/env python3
"""Exercise the frame capture patcher, including idempotence and fail-closed drift handling."""
from pathlib import Path
import subprocess
import sys
import tempfile

PATCH = Path(__file__).with_name("patch-gc-recomp-frame-capture.py")
CHECK = Path(__file__).with_name("check-gc-recomp-frame-capture.py")
FIXTURE = """#include <starlet/gx/gles/renderer.hpp>
#include <mutex>
#include <string>
struct Fixture {
    static std::mutex capture_mutex;
    static std::string capture_path;
    renderer.set_swap([&display, &game] {
        std::string path;
        {
            std::lock_guard<std::mutex> lock(capture_mutex);
            path.swap(capture_path);
        }
        if (!path.empty()) {
            int w = 0, h = 0;
            glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, rgba.data());
            write_ppm(path, rgba, w, h);
        }
        SDL_GL_SwapWindow(display.window);
    });
    void retrace(std::uint64_t field) {
        if (!capture.empty() && field % capture_every == 0) {
            char name[64];
            std::snprintf(name, sizeof name, \"/frame-%05llu.ppm\", static_cast<unsigned long long>(field));
            std::lock_guard<std::mutex> lock(capture_mutex);
            capture_path = capture + name;
            ++stats.captures;
        }
    }
};
"""

def run(script: Path, root: Path, expected: int = 0) -> subprocess.CompletedProcess:
    result = subprocess.run([sys.executable, str(script), str(root)], capture_output=True, text=True)
    if (result.returncode == 0) != (expected == 0):
        raise SystemExit(f"{script.name} exited {result.returncode}; expected {expected}.\n{result.stdout}{result.stderr}")
    return result

with tempfile.TemporaryDirectory(prefix="gc-recomp-frame-capture-test-") as tmp:
    root = Path(tmp)
    source_path = root / "frontend/src/frontend.cpp"
    source_path.parent.mkdir(parents=True)
    source_path.write_text(FIXTURE)

    run(PATCH, root)
    patched = source_path.read_text()
    if "STARLET_GX_FRAME field=%llu draws=%u" not in patched:
        raise SystemExit("patch did not add the frame/draw marker")
    run(CHECK, root)
    run(PATCH, root)
    if source_path.read_text() != patched:
        raise SystemExit("patch is not idempotent")

    drifted = FIXTURE.replace("capture_path = capture + name;", "capture_path = changed_upstream_anchor;")
    source_path.write_text(drifted)
    run(PATCH, root, expected=1)
    if source_path.read_text() != drifted:
        raise SystemExit("failed patch changed the drifted source")

print("gc-recomp frame capture patch tests passed.")
