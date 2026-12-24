# Walt Disney World Quest: Magical Racing Tour — Static Recompilation

Static recompilation of the **Windows version** of *Walt Disney World Quest: Magical Racing Tour* (Crystal Dynamics and Eidos; Windows version by LTI Gray Matter, 2000) from its shipping executable, `WDWRacing.exe`, to C. It is built with sp00nz's [pcrecomp](https://github.com/sp00nznet/pcrecomp) toolchain and follows the layout of his projects. It is our own project, not one of his.

> [!NOTE]
> **Paused on 24 December 2026, before the first run.** The whole program is lifted and its C compiles. There is no host program yet, so nothing starts.

## Status

| Stage | State |
| --- | --- |
| The build | UK disc, `WDWRacing.exe` of 10 November 2000, 454,656 bytes. Visual C++ 6, C, no RTTI, no relocations, no copy protection found in the file. `run_lift.py` refuses other builds. |
| Function catalog | 2,566 entries, 95.4% of the code range. All 182 functions that were named before are in it. |
| Lift | 1,494 function bodies and 1,072 alternate entries, 0 errors, 0 unimplemented instructions, 246,562 lines of C in 8 seconds |
| Compile | All 8 files compile with `gcc -m32` |
| Lift against an emulated CPU | 60 functions picked at random among those that call nothing: 55 match, 2 differ, 3 were not reported. Both that differ look like C runtime helpers ([bring-up](docs/bringup.md#the-lift)). |
| Host | Not started: DirectX 7 (`IDirect3D7`), DirectInput 7, DirectSound, films through the game's `winplay.dll` |
| The original, for comparison | Opens its window under Wine and stays black there ([bring-up](docs/bringup.md#the-original-under-wine)) |

## Where to go from here

- [docs/building.md](docs/building.md): from your own disc to the lifted C
- [docs/bringup.md](docs/bringup.md): what the program wants before it starts, and the walls found so far
- [docs/handoff-muse.md](docs/handoff-muse.md): the next piece of work, written for Muse Code
- [ROADMAP.md](ROADMAP.md), [CHANGELOG.md](CHANGELOG.md)

## The other project

[OpenMagicalRacingTour](https://github.com/CodaLilitari/OpenMagicalRacingTour) works on the same game from its Dreamcast version and aims for a full native port. This repository only covers the Windows program. The two share findings: the function names in [symbols/](symbols/wdwracing-uk.csv) come from there.

## No game files

This repository has no game files and no lifted C, because the lifted C is the game's code in another form. You need your own disc. `game/`, `work/` and `src/recomp/gen/` stay on your machine.

## Credits

- **Andrei Kiralv**: project lead
- **Red** (Claude, by Anthropic): pipeline for this game, checks, start-up research
- **Vespera** (Gemini, in Google's Antigravity): the function names, found for OpenMagicalRacingTour
- **sp00nz** and the contributors to [pcrecomp](https://github.com/sp00nznet/pcrecomp): the toolchain. `run_lift.py` and `tools/catalog.py` are adapted from his [Hellbender](https://github.com/sp00nznet/hellbender) project.

## Licence

Apache License 2.0 with an [attribution addendum](LICENSE-ADDENDUM.md). The adapted parts are under sp00nz's [MIT licence](LICENSE-MIT). See [NOTICE](NOTICE).

Not affiliated with or endorsed by Disney, Crystal Dynamics, Eidos, Square Enix, LTI Gray Matter or sp00nz. All trademarks belong to their owners.
