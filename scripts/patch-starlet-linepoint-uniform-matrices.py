#!/usr/bin/env python3
"""Apply a conservative Starlet fast-path for GX lines/points.

Only accepts explicit per-vertex matrix records when every PN/TEX row exactly
matches the current GX matrix latches. This preserves the existing uniform
matrix transform and line-point texgen setup. Varying per-vertex indices still
fail closed; the general CPU transform path is intentionally not guessed here.
"""
from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()

old_guard = "if (draw.merged() || (!expanded && draw.vertex_count > 64) || format.matrices) return false;"
new_guard = "if (draw.merged() || (!expanded && draw.vertex_count > 64) || (format.matrices && !expanded)) return false;"
if old_guard in source:
    source = source.replace(old_guard, new_guard, 1)
elif new_guard not in source:
    raise SystemExit("Starlet draw_batched guard changed; refusing unsafe patch.")

old_append = """        if (!result) throw std::runtime_error(result.message);
        const auto registers = capture_tev_uniforms(state).registers;"""
new_append = """        if (!result) throw std::runtime_error(result.message);
        // Explicit matrix-index records are safe for this fast path only when every
        // vertex selects exactly the current PN/TEX latches. The eye transform and
        // line-point texgen setup below are uniform, so varying indices must fail closed.
        if (expanded && format.matrices) {
            const auto expected = stream_matrix_latches(state);
            for (std::uint32_t v = 0; v < result.vertices; ++v) {
                const auto* record = batch_vertices.data() + std::size_t{v} * format.stride;
                if (std::memcmp(record + format.matrix_offset(), expected.data(), sizeof expected)) {
                    // Opt-in, bounded diagnostics for the HUD investigation. No vertex
                    // payloads or game texture contents are written to the log.
                    static unsigned trace_count = 0;
                    if (std::getenv("HMAWL_GX_LINEPOINT_TRACE") && trace_count++ < 32) {
                        std::uint32_t actual[3]{};
                        std::memcpy(actual, record + format.matrix_offset(), sizeof actual);
                        std::fprintf(stderr,
                            "[HMAWL-GX-LP] matrix-mismatch prim=0x%02x vertex=%u/%u "
                            "actual=%08x,%08x,%08x expected=%08x,%08x,%08x\\n",
                            draw.primitive, v, result.vertices, actual[0], actual[1], actual[2],
                            expected[0], expected[1], expected[2]);
                    }
                    return false;
                }
            }
        }
        const auto registers = capture_tev_uniforms(state).registers;"""
if old_append in source:
    source = source.replace(old_append, new_append, 1)
elif new_append not in source:
    raise SystemExit("Starlet stream append anchor changed; refusing unsafe patch.")

old_batched = """        auto batched = format;
        batched.normal_vectors = 0;"""
new_batched = """        auto batched = format;
        // The per-vertex matrix words were checked against current latches above;
        // transformed batched vertices no longer carry matrix-index attributes.
        batched.matrices = false;
        batched.normal_vectors = 0;"""
if old_batched in source:
    source = source.replace(old_batched, new_batched, 1)
elif new_batched not in source:
    raise SystemExit("Starlet batched format anchor changed; refusing unsafe patch.")

path.write_text(source)
print("Applied conservative uniform-latch GX line/point fast-path.")
