# GX per-vertex matrix indices: renderer investigation

This note records the implementation constraints found in the pinned Starlet revision
`6061a292ed447f3600f484cc077e8d9f5d88e0ee`. It is an engineering note, not a claim
that the Harvest Moon HUD defect has been fixed.

## Confirmed stream contract

`StreamFormat::matrices` is enabled when any of the nine `VertexLayout::matrix_indices`
flags is explicit. The stream reserves 12 bytes at `matrix_offset()`, represented as
three 32-bit words. `convert_records` stores the effective row indices there.

The packing performed by `stream_matrix_latches` documents the order:

- byte 0 of word 0: PN effective row;
- byte 1..3 of word 0: TEX0..TEX2 effective rows;
- word 1: TEX3..TEX5;
- word 2: TEX6..TEX7 and the normal-row transform metadata in the high byte of word 0.

The normal row is transformed through `transform_normal_row`; it is not safe to treat
the PN index as a raw XF matrix address without preserving that mapping.

## Why simply enabling varying indices is incorrect

The fast batched line/point path currently computes one `StreamEyeTransform` from
`state.matrix_index(0)` and applies it to every input position. It also builds
`LinePointSetup` from the current state and the selected program's texgen plan.
`expand_lines_points` then consumes eye-space positions and already-converted
texture coordinates, creates quads, and applies the line/point texture offsets.

Consequently, accepting a stream whose per-vertex PN indices vary while retaining
the current loop would transform some vertices with the wrong PN matrix. Likewise,
varying TEX indices cannot be made correct by changing only the position transform:
each active texgen's texture coordinate must use the matrix row selected by that
vertex, with the existing texgen source, projected/normalize behavior, dual-texture
post-transform, and line/point offset semantics preserved.

The current PR patch therefore remains deliberately conservative: it accepts
explicit matrix words only when every record matches the current latches, then
removes the matrix words from the transformed batched layout. Mismatches fail closed.

## Required implementation before broadening support

1. Decode the three packed words into effective PN and TEX row indices using the
   exact stream contract, including the normal-row metadata.
2. For each vertex, apply the selected PN matrix before line/point expansion.
3. For each enabled texgen, apply the selected TEX matrix to the correct source
   coordinate and preserve the existing texgen and dual-texture rules. Do not
   assume every texgen is a simple affine 2D transform.
4. Keep the existing uniform-latch fast path as the optimized case. Route unsupported
   matrix/texgen combinations to a safe fallback or reject them explicitly.
5. Add behavioral tests for PN uniform/variable, TEX uniform/variable, multiple
   texgens, dual-texture post transforms, invalid row indices, and line/point
   expansion. Compare output positions and ST coordinates against an independent
   scalar reference.
6. Only after those tests pass, use real-game traces and framebuffer comparisons to
   investigate the HUD bars. The current source-contract and patch-applicator tests
   do not validate rendered pixels.

## Validation status

- The ARM64 workflow for commit `c8e72f683a24b62938d60d7241a7e365eea05aa9`
  completed successfully.
- That workflow validates compilation, synthetic-DOL smoke tests, and PortMaster
  package assembly/metadata. It does not execute the original game or validate the
  HUD on the R36S.
- No claim of a playable beta or fixed HUD is made by this note.
