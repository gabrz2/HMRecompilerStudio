#!/usr/bin/env python3
"""Apply the HMAWL-specific, opt-in DI timing instrumentation to pinned gc-recomp."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-gc-recomp-di.py PATH/TO/runtime/src/di.cpp")

path = Path(sys.argv[1])
source = path.read_text()

old = """    std::uint64_t head = 0;
    std::uint64_t read_time(std::uint64_t offset, std::uint32_t size) {
        std::uint64_t ns = 0;
        if (offset != head) {
            std::uint64_t distance = offset > head ? offset - head : head - offset;
            ns += distance > 0x4000000 ? 120000000 : 60000000;
        }
        ns += std::uint64_t(size) * 1000000000ull / 3000000ull;
        head = offset + size;
        return std::max<std::uint64_t>(ns, 50000);
    }"""

new = """    std::uint64_t head = 0;
    std::uint64_t read_time(std::uint64_t offset, std::uint32_t size) {
        // Defaults preserve upstream behavior: 3 MB/s, 60 ms seek (120 ms for long seeks).
        // These opt-in overrides let us measure the effect of the storage medium on game pacing.
        const char* rate_text = std::getenv("GCRT_DISC_MBPS");
        double rate_mbps = rate_text ? std::atof(rate_text) : 3.0;
        if (!(rate_mbps > 0.0)) rate_mbps = 3.0;
        const char* seek_text = std::getenv("GCRT_DISC_SEEK_MS");
        double seek_base_ms = seek_text ? std::atof(seek_text) : 60.0;
        if (seek_base_ms < 0.0) seek_base_ms = 60.0;

        std::uint64_t seek_ns = 0;
        if (offset != head) {
            std::uint64_t distance = offset > head ? offset - head : head - offset;
            const double seek_ms = seek_base_ms * (distance > 0x4000000 ? 2.0 : 1.0);
            seek_ns = static_cast<std::uint64_t>(seek_ms * 1000000.0);
        }
        const std::uint64_t transfer_ns = static_cast<std::uint64_t>(double(size) * 1000.0 / rate_mbps);
        const std::uint64_t ns = seek_ns + transfer_ns;
        head = offset + size;
        const std::uint64_t delay = std::max<std::uint64_t>(ns, 50000);

        if (std::getenv("GCRT_DI_TRACE")) {
            log("DI timing t=%.3f offset=%08llx size=%x seek=%.2fms rate=%.2fMB/s transfer=%.2fms total=%.2fms\\n",
                now_ns() / 1e9, static_cast<unsigned long long>(offset), size,
                seek_ns / 1e6, rate_mbps, transfer_ns / 1e6, delay / 1e6);
        }
        return delay;
    }"""

if source.count(old) != 1:
    raise SystemExit("Expected exactly one upstream DI read_time block; source changed.")
source = source.replace(old, new, 1)
path.write_text(source)
print(f"Patched {path}: opt-in GCRT_DISC_MBPS, GCRT_DISC_SEEK_MS and GCRT_DI_TRACE")
