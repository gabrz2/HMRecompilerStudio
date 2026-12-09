#!/usr/bin/env python3
"""Add opt-in tracing at the game's OSNotifyLink/OSNotifyUnlink HLE boundary."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-gc-recomp-osnotify.py PATH/TO/runtime/src/cpu.cpp")

path = Path(sys.argv[1])
source = path.read_text()

old = """void hle_OSNotifyLink(gc_ctx*) { modules_changed(); }
void hle_OSNotifyUnlink(gc_ctx*) { modules_changed(); }"""

new = """void hle_OSNotifyLink(gc_ctx* c) {
    if (std::getenv("GCRT_OSLINK_TRACE")) {
        log("gcrt: OSNotifyLink t=%.3f lr=%08x r3=%08x r4=%08x r5=%08x r6=%08x\\n",
            now_ns() / 1e9, c ? c->lr : 0, c ? c->r[3] : 0, c ? c->r[4] : 0,
            c ? c->r[5] : 0, c ? c->r[6] : 0);
    }
    modules_changed();
}

void hle_OSNotifyUnlink(gc_ctx* c) {
    if (std::getenv("GCRT_OSLINK_TRACE")) {
        log("gcrt: OSNotifyUnlink t=%.3f lr=%08x r3=%08x r4=%08x r5=%08x r6=%08x\\n",
            now_ns() / 1e9, c ? c->lr : 0, c ? c->r[3] : 0, c ? c->r[4] : 0,
            c ? c->r[5] : 0, c ? c->r[6] : 0);
    }
    modules_changed();
}"""

if source.count(old) != 1:
    raise SystemExit("Expected the two upstream OSNotify HLE definitions exactly once; source changed.")
source = source.replace(old, new, 1)
path.write_text(source)
print(f"Patched {path}: opt-in GCRT_OSLINK_TRACE")

