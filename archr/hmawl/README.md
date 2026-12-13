# Harvest Moon: A Wonderful Life — Arch R / R36S

**Status: experimental.** This package contains an ARM64 recompilation toolchain and a PortMaster-style launcher. On the R36S, the title screen rendered and a user reported seeing the HUD as vertical bars; matching that HUD to a captured frame and confirming sustained playability are still pending.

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

## Optional GX diagnostic capture on the R36S

The normal PortMaster launcher sets up Arch R's Wayland, audio and controller
environment. To request one diagnostic run, create this marker over SSH:

```sh
touch /storage/roms/ports/hmawl/ENABLE_GX_CAPTURE
```

Then launch Harvest Moon from the Arch R menu and use the controls to reach the
HUD screen. The launcher consumes the marker once, runs for up to 60 guest
seconds, records at most 256 GX draw metadata entries, and captures one PPM
frame every 120 fields. For each PPM, `runtime.log` also records a
`STARLET_GX_FRAME field=<field> draws=<count>` line; the field matches the
`frame-<field>.ppm` filename, and the draw count locates the image in the
sampled draw sequence. Logs and frames are written locally to a new
`hmawl/gx-diagnostics-*/` folder. The original game image is neither copied nor
uploaded.


## Arch R integration

The launcher sources Arch R's PortMaster control files, obtains the SDL controller mapping, selects Wayland and PulseAudio (PipeWire compatibility), and asks the sway helper to fullscreen the SDL window. The native frontend requests OpenGL ES 3.1.

To capture system compatibility information on the R36S:

```sh
bash scripts/check-archr.sh
```

This writes `archr-diagnostic.txt` without including the game image.

## Included and excluded files

Included: native ARM64 launcher, `gcdiscover`, `gcbe`, headless runner, scripts, game configuration and the applicable open-source license notices.

Not included: ISO/RVZ, DOL, REL modules, saves, game assets or any copyrighted game data. You must supply your own original game files.

## Verification status

- All four executables compile as ELF64 AArch64.
- The build checks their dynamic dependencies.
- Shell and Python helper scripts are syntax-checked.
- A synthetic PowerPC DOL passes through `gcdiscover` and `gcbe`, producing a valid GCBE blob.
- The CI build does not translate the actual GYWEE9 DOL; on the R36S it reached the title screen.
- Gameplay and HUD rendering, audible output, OSLink/REL loading, controls and sustained performance remain unverified on the R36S.

Thanks to the original developers and publishers for creating Harvest Moon: A Wonderful Life. This package contains no game code or assets from the original release.
