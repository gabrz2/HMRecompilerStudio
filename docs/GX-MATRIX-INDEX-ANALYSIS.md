# GX per-vertex matrix indices: implementation and validation

This note records the implementation against the pinned Starlet revision
`6061a292ed447f3600f484cc077e8d9f5d88e0ee`. It does not claim that the
Harvest Moon HUD defect is fixed.

## Confirmed stream contract

`StreamFormat::matrices` is enabled when any of the nine
`VertexLayout::matrix_indices` flags is explicit. The stream reserves 12 bytes at
`matrix_offset()`, represented as three 32-bit words. `convert_records` stores
the effective row indices there.

The packed order is PN, TEX0, TEX1, TEX2, TEX3, TEX4, TEX5, TEX6, TEX7. The high
byte of the first word carries `transform_normal_row(PN)`; the low six bits of
that byte identify the effective PN row. The other matrix slots carry effective
six-bit row indices. Implicit slots are filled from the current GX latches.

## Implemented line/point path

The build-time patch in `scripts/patch-starlet-linepoint-uniform-matrices.py`
updates three pinned Starlet files:

1. `GlesDirect::Impl::draw_batched` now admits explicit matrix records only
   for expanded line/point draws. Ordinary triangle batching continues to reject
   that format.
2. Each line/point input position is transformed on the CPU using the PN row
   stored in that vertex record. PN rows crossing the XF matrix table boundary
   are rejected before the transform reads them.
3. TEX matrix words are retained in the transformed batched record. The batched
   stream stride reserves the matrix words before the TEV registers, and the
   direct renderer binds the full XF matrix table for the shader's per-vertex
   `matrixIndex()` reads.
4. Where GX line/point pixel offsets are enabled, setup builds an offset table
   for each active texgen and each effective TEX matrix row. During expansion,
   each source vertex selects its own table row. Invalid/singular matrix
   combinations fail closed. The existing uniform-latch offset path remains
   intact for streams without explicit matrix words.

The current line/point pixel-offset path retains Starlet's existing constraints:
regular texgen sourced from a texture coordinate, affine/unprojected, no normalize
or ABC input, invertible 2D matrix, and affine dual-texture post-transform. It does
not broaden support for texgen types that the pinned line/point setup already
rejects.

## Tests added

- `scripts/test-patch-starlet-linepoint.py` checks all source anchors, idempotent
  patch application, and atomic fail-closed behavior when upstream source drifts.
- `tests/gx/line-point-matrix-test.cpp` is compiled against the pinned
  `src/gx/line_point.cpp` in the ARM64 workflow. It checks that two points with
  different TEX row indices receive the expected per-vertex S/T offsets, that
  expanded records preserve their matrix words, and that non-finite offsets are
  rejected.
- `scripts/check-starlet-linepoint-contract.py` verifies the patched source
  structure before the native build.

These tests exercise the patch applicator and the actual line/point expansion
helper. They do **not** yet prove the correctness of the complete GLES draw path,
PN transform cache, texture/TLUT decode, TEV state, or game framebuffer.

## Remaining validation

1. Confirm the new host-side C++ test, source-contract checks, and ARM64 build
   complete successfully in GitHub Actions.
2. Add/perform a real-game headless framebuffer comparison using the user's
   original game image.
3. Correlate HUD draws with texture descriptors, TLUT, UVs and TEV state. The
   observed vertical bars are not enough to identify the fault as a texture,
   palette, UV, TEV or line/point problem.
4. Validate HUD readability, controls, audio, frame pacing, REL loading and
   stability on the actual RK3326 R36S.

No original game image, DOL, REL or copyrighted asset is included in the repo
artifact. No playable beta or fixed HUD is claimed here.


## CI result — 2026-12-11

The ARM64 workflow completed successfully on commit
`00dc142951314f3e27dc6d03bd134856d095a878` (run
[48702081739](https://github.com/gabrz2/HMRecompilerStudio/actions/runs/48702081739)).
The Android debug APK workflow also completed successfully (run
[48702081729](https://github.com/gabrz2/HMRecompilerStudio/actions/runs/48702081729)).

The ARM64 job passed the Starlet patch application, source-contract check,
patch idempotency/fail-closed test, compilation and execution of
`line-point-matrix-test.cpp`, native toolchain build, synthetic-DOL smoke test,
PortMaster package validation, AArch64 ELF checks and dynamic dependency checks.

The generated PortMaster artifact is
`hmawl-r36s-archr-portmaster`, artifact ID `16481819450`, SHA-256
`d190044f621ecebf0056bb0914bd8891b128c5f3675c1c3294ac10a47635132a`.
This establishes a reproducible ARM64 build and package, not a playable game.
The smoke test uses a synthetic DOL; no original-game execution or HUD
framebuffer comparison was performed by this workflow.

The artifact is retained by GitHub until 2026-12-25. The PR remains a draft and
must not be merged based on this CI result alone.


## Original image verification

The user-provided RVZ was opened with the repository's `extract_dol.py`
reader (using the system zstd decoder for its compressed chunks). Its disc
header identifies GameCube ID `GYWEE9` and title
`Harvest Moon: A Wonderful Life`. The extracted DOL is 3,060,224 bytes and
has SHA-1 `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`, byte-for-byte matching
the separately supplied `main.dol`.

This confirms that the supplied RVZ and DOL belong to the expected executable
revision. It does not yet translate the DOL with the ARM64 tools or execute the
game.
