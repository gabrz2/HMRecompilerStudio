#!/usr/bin/env python3
"""Add opt-in timing around the SDL host audio queue write."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-gc-recomp-audio.py PATH/TO/frontend/src/frontend.cpp")

path = Path(sys.argv[1])
source = path.read_text()
old = """        output.write(samples, frames);
    }
};

struct Pads"""
new = """        const std::uint64_t push_start = now_ns();
        output.write(samples, frames);
        if (std::getenv("GCRT_AUDIO_TRACE")) {
            const std::uint64_t elapsed = now_ns() - push_start;
            static std::uint64_t calls = 0, total_ns = 0, max_ns = 0;
            total_ns += elapsed;
            max_ns = std::max(max_ns, elapsed);
            if (++calls % 30 == 0) {
                log("Audio host push: %llu calls, %zu frames @ %u Hz, avg %.3f ms, max %.3f ms\\n",
                    static_cast<unsigned long long>(calls), frames, rate,
                    (total_ns / 30.0) / 1e6, max_ns / 1e6);
                total_ns = 0;
                max_ns = 0;
            }
        }
    }
};

struct Pads"""
if source.count(old) != 1:
    raise SystemExit("Expected exactly one Audio::push output.write block; upstream frontend changed.")
path.write_text(source.replace(old, new, 1))
print(f"Patched {path}: opt-in GCRT_AUDIO_TRACE")
