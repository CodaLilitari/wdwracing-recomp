# Changelog

## Unreleased

### Added

- [A host for the whole game](docs/host.md): the converted program runs through films, menus and park map into races, under Wine.
- `--agent`: the game one frame at a time, with race observations in OpenMagicalRacingTour's terms, and `tools/pc_driver.py` for scripts.
- `--original`: the program's own machine code on the same host. `tools/compare.py original` finds no difference in the drives tried so far.
- `tools/compare.py dreamcast`: the same drive in the Dreamcast port, side by side.
- `tools/build_host.py`: builds with Clang and mingw-w64 on Linux. The recipe for Windows has not been tried.

### Corrected

- The original does run under Wine, on a desktop of 640 × 480. The black window of 24 December came from a larger one.

## v0.1.0 · 26 December 2026

### Added

- Function catalog, lift and lift checks for the UK build of `WDWRacing.exe` (10 November 2000).
- 182 function names and 3 data names, from OpenMagicalRacingTour.
- Notes on what the program needs in order to start, and a handoff for the first boot.
- A 32-bit Windows test host, structured fixture suite and [results](docs/lab.md).
- A read-only UK disc inspector and a single-command lab runner with isolated output folders.
- Strict counts for alternate entries, skipped inputs, missing reports and mismatches.
- A [recomp.board manifest](.recomp.json) for the Windows project.
