# WDWRacing · the Windows version, recompiled

![Main menu of the converted Windows version](docs/screenshots/menu.png)

[The whole game on our host](docs/host.md) · [Download the v0.1.0 lab](https://github.com/CodaLilitari/wdwracing-recomp/releases/download/v0.1.0/wdwracing-recomp-v0.1.0-lab.zip) · [Build guide](docs/building.md) · [Test results](docs/lab.md) · [recomp.board manifest](.recomp.json)

This project studies the original **Windows** release of *Walt Disney World Quest: Magical Racing Tour* (Crystal Dynamics and Eidos, Windows version by LTI Gray Matter, 2000). It uses [sp00nznet's pcrecomp](https://github.com/sp00nznet/pcrecomp) to translate x86 to C from your copy of `WDWRacing.exe`. The converted program now runs from its start through menus and into races, here on Linux with Wine. It serves as a reference for the Dreamcast port. This is an independent project.

**Looking to play?** [OpenMagicalRacingTour](https://github.com/CodaLilitari/OpenMagicalRacingTour) runs on Windows and Linux using your own **US V1.001 Dreamcast disc**. The [Windows launcher](https://github.com/CodaLilitari/OpenMagicalRacingTour/releases/latest) can build [optional HD packs](https://github.com/CodaLilitari/OpenMagicalRacingTour/blob/main/docs/hd-packs.md) locally. If you also own the UK Windows disc, you can use its higher-resolution textures.

## What works

| Stage | Result on the UK build of 10 November 2000 |
| --- | --- |
| [Disc inspection](tools/uk_media.py) | 179 files, 5 archives, 5 movie headers and 18 sound banks. No installation required. |
| Catalog | 2,566 entries spanning 95.4% of the code range. Includes all 182 previously named functions. |
| Translation | 1,494 bodies and 1,072 alternate entries. All eight C units compile. |
| **[The whole game](docs/host.md)** | Films, menus, park map and races run as converted C. It can be stepped frame by frame, by hand or by script. Tried under Wine only. |
| **[Against the original program](docs/host.md#converted-against-original)** | A scripted Time Trial and the demo race, converted C and original machine code on the same host: every observation and compared picture identical. |
| **[Against the Dreamcast version](docs/host.md#windows-against-dreamcast)** | The same drive in both: about 38,000 units driven in each, usually within 700 of each other and at most about 1,000 apart. |
| [Lab host](src/lab_host.c) | 180 calls across 15 named routines and 528 passing assertions. No game startup code runs. |
| [Game-specific CPU comparison](docs/lab.md) | 197 of 216 strict matches, zero skips, all 384 selected outputs agree on each side. |
| [Seed-7 comparison](docs/lab.md) | 1,450 inputs matched, 52 differed, 1,348 skipped. 19 of 57 tested bodies passed every case. |
| [The original under Wine](docs/bringup.md#the-original-under-wine) | Runs on a desktop of 640 × 480: films, title, menus and the demo race. |

After [preparing the toolkit and compiler](docs/building.md), run this from the extracted lab or checkout on Windows.

```powershell
python -B tools/run_lab.py "D:\Games\WDWRacing\WDWRacing.exe" "D:\WDW-lab" --toolkit "D:\tools\pcrecomp" --native-only
```

Omit `--native-only` to include the two strict comparisons. Both currently return failure. The [results](docs/lab.md) distinguish CPU state differences from output values and untested cases. Each run gets a new private work folder. The lab ZIP includes reference reports without game data.

## Development

- [The host](docs/host.md), [what the program wants at start-up](docs/bringup.md) and the [handoff](docs/handoff.md)
- [Roadmap](ROADMAP.md) and [changelog](CHANGELOG.md)
- [Function and data labels](symbols/wdwracing-uk.csv) shared with the Dreamcast project

## No game files

This repository has no game files and no lifted C, because the lifted C is the game's code in another form. You need your own disc. Point `WDW_EXE` at a private copy. The default catalog and generated C go to `../wdwracing-work/` outside this checkout. Keep all three private.

## Credits

- **Andrei Kiralv**: project lead
- **Red** (Claude, by Anthropic): pipeline for this game, checks, start-up research, the game host and the comparisons
- **Vespera** (Gemini, in Google's Antigravity): the function names, found for OpenMagicalRacingTour
- **sp00nz** and the contributors to [pcrecomp](https://github.com/sp00nznet/pcrecomp): the toolchain. `run_lift.py` and `tools/catalog.py` are adapted from his [Hellbender](https://github.com/sp00nznet/hellbender) project.

## Licence

Apache License 2.0 with an [attribution addendum](LICENSE-ADDENDUM.md). The adapted parts are under sp00nz's [MIT licence](LICENSE-MIT). See [NOTICE](NOTICE).

Not affiliated with or endorsed by Disney, Crystal Dynamics, Eidos, Square Enix, LTI Gray Matter or sp00nz. All trademarks belong to their owners.
