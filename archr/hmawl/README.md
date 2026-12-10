# Harvest Moon: A Wonderful Life — Arch R / R36S

**Status: experimental.** This package contains an ARM64 recompilation toolchain and a PortMaster-style launcher. The actual game has not yet been confirmed to boot on the R36S.

## Manual installation on Arch R

Copy these two items from the package into the Ports folder on the ROMs partition:

- `Harvest Moon A Wonderful Life.sh` → `/storage/roms/ports/`
- `hmawl/` → `/storage/roms/ports/hmawl/`

The same location may be exposed as `/roms/ports/` by the PortMaster environment.

Place your own files in `hmawl/`:

- `HarvestMoon.rvz`: your original GameCube image, NTSC-U GYWEE9.
- `main.dol`: optional DOL exported by HM Recompiler Studio 0.2.1. It is only needed if you want the R36S itself to run the first translation.

The launcher checks for `symbols.txt` and `SHADER_CACHE/GYWEE9.gcbe`. When both are present, a separate `main.dol` is not required on the R36S. You can generate the cache on another Linux AArch64 machine and transfer those two outputs into `hmawl/`.

## Optional pretranslation on Linux AArch64

From the `hmawl/` folder, with `main.dol` copied there:

```sh
bash scripts/pretranslate-hmawl.sh ./main.dol
```

The script verifies the known DOL SHA-1 before running `gcdiscover` and `gcbe`. It writes `symbols.txt` and `SHADER_CACHE/GYWEE9.gcbe`, then validates the GCBE header, DOL hash, offsets, functions, imports and relocations.

For a preliminary headless test:

```sh
bash scripts/run-hmawl-headless.sh ./HarvestMoon.rvz 30
```

The headless test does not render video or play audio. It is intended to capture the first boot/runtime failure.

## Arch R integration

The launcher sources Arch R's PortMaster control files, obtains the SDL controller mapping, selects Wayland and PulseAudio (PipeWire compatibility), and asks the sway helper to fullscreen the SDL window. The native frontend requests OpenGL ES 3.1.

To capture system compatibility information on the R36S:

```sh
bash scripts/check-archr.sh
```

This writes `archr-diagnostic.txt` without including the game image.

### Runtime trace for simultaneous audio/video stalls

For one diagnostic run, create an empty file named `ENABLE_DIAGNOSTICS` inside `/roms/ports/hmawl/` (the same folder as `hmawl_port`). Launch the game normally from Ports and reproduce the area where audio and video stall. The launcher then enables DI timing, REL link/module tracing and host audio-queue timing, and writes combined stdout/stderr to:

```
/roms/ports/hmawl/r36s-runtime.log
```

After the test, remove `ENABLE_DIAGNOSTICS` to return to normal logging and avoid trace overhead. Also run `bash scripts/check-archr.sh`. Send `r36s-runtime.log` and `archr-diagnostic.txt`; do not send the RVZ, DOL, REL files or saves. The audio trace reports average and maximum time spent submitting 30 audio blocks to the host queue; DI lines report simulated seek/transfer time and module lines report REL list changes. The trace does not change disc speed, disable waits, or claim to fix the slowdown—it helps separate guest-side scheduling, disc waits and host audio submission.

## Included and excluded files

Included: native ARM64 launcher, `gcdiscover`, `gcbe`, headless runner, scripts, game configuration and the applicable open-source license notices.

Not included: ISO/RVZ, DOL, REL modules, saves, game assets or any copyrighted game data. You must supply your own original game files.

## Verification status

- All four executables compile as ELF64 AArch64.
- The build checks their dynamic dependencies.
- Shell and Python helper scripts are syntax-checked.
- A synthetic PowerPC DOL passes through `gcdiscover` and `gcbe`, producing a valid GCBE blob.
- The actual GYWEE9 DOL has not yet been translated in the build workflow.
- Boot, DSP/audio, GX, OSLink/REL loading, controls and performance remain unverified on the R36S.

Thanks to the original developers and publishers for creating Harvest Moon: A Wonderful Life. This package contains no game code or assets from the original release.
