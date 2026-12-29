# The whole game on our host

[src/host.c](../src/host.c) runs the converted Windows program from its first instruction. It gets through the start-up checks, films, menus, park map and into races, and it can be stepped one frame at a time. It was built and run on 29 December 2026 on Linux with Wine 9.0 and software OpenGL.

![Main menu of the converted Windows version](screenshots/menu.png)

![Time Trial on Blizzard Beach, driven by a script](screenshots/blizzard-beach.png)

## What has been seen, and what has not

| | |
| --- | --- |
| Seen | Logo and intro films, the flight down Main Street, main menu, options, character and initials, park map, the start of an Adventure race with six drivers, a Time Trial driven by script, the demo race |
| Compared with the original | see [below](#converted-against-original) |
| Not tried yet | Windows itself, sound by ear, a whole race driven to the finish, two players, saving and loading, joysticks |

## Build

Follow [building](building.md) up to the lift: the catalog and the converted C. Then:

```sh
python3 -B tools/build_host.py --out ../wdwracing-work/host
```

On Debian and Ubuntu this needs `clang` and `gcc-mingw-w64-i686`. It takes seconds. pcrecomp's `runtime/native32` is written for Microsoft's compiler; [src/native32_clang.c](../src/native32_clang.c) lets Clang read its inline assembly without a change to the toolkit. pcrecomp's own self test, built the same way, passes here but for two checks that need a Japanese folder name, with one that needs `__try` left out.

The tool also has a recipe for Windows, taken from the lab's. **It has not been tried.** The program that Linux builds is a Windows program and should run there too.

The result holds the game's converted code. Keep it to yourself, like the C it is made from.

## Run

```sh
wine wdwracing.exe --run --game 'Z:\path\to\game'
```

The game folder is an installed or copied game: `WDWRacing.exe`, `winplay.dll` and the other DLLs beside it, the `.pkr` archives, `audio`, `movie` and `cd`. No installation, registry entry, disc or CD drive is needed. The host answers for them:

| The program asks for | The host answers |
| --- | --- |
| `InstallDir` in the registry | a file in the work folder, `wdwracing-recomp.reg` |
| Windows 95 or 98 | Windows 98 |
| a processor of 233 MHz, timed with a loop that overflows on anything modern | 800 MHz. If the requirement box comes up for another reason, it is answered with Yes and its text is in the log. |
| a CD drive with the game disc | a free drive letter whose files come from the game folder |
| its sound lock, before sound is started | the lock is there from the beginning |

Under Wine the desktop must be **640 × 480**, the size of the game's own picture. Its film player clears the whole desktop's size into a picture of 640 × 480 and crashes on a larger one. The original only showed a black window there. A virtual desktop does it, once for each Wine prefix:

```sh
wine reg add 'HKCU\Software\Wine\Explorer' /v Desktop /d wdw
wine reg add 'HKCU\Software\Wine\Explorer\Desktops' /v wdw /d 640x480
```

A sound device must exist, if only ALSA's `null`: without one the game does not get past its first sound bank.

Keys: the arrows and Enter in menus. While driving, `3` on the number pad accelerates and the arrows steer. *Options, Controls* shows and changes the rest.

| Option | |
| --- | --- |
| `--work DIR` | where settings, logs and pictures of a run go |
| `--log FILE` | the log, which includes the developers' own messages that the program still produces |
| `--no-films`, `--chatty`, `--native-trace`, `--watchdog SECONDS` | leave films out, log every message, log every Windows call, stop after a time |
| `--key VK@SECONDS[:MS]` | press a key at a time |
| `--original` | run the program's own machine code instead of the converted C, on the same host |
| `--agent` | wait for commands, see below |

## One frame at a time

With `--agent` the game stands still at the start of each frame and reads commands from standard input: `state`, `step FRAMES [KEY ...]`, `shot`, `peek ADDRESS WORDS`, `quit`. Each is answered with a line of JSON. While a race is on, `state` has the same names and units as [OpenMagicalRacingTour's observations](https://github.com/CodaLilitari/OpenMagicalRacingTour/blob/main/docs/replays.md): place, direction, speed, laps, race clock and progress along the course. [tools/pc_driver.py](../tools/pc_driver.py) wraps this for Python:

```python
from pc_driver import Game
with Game("wdwracing.exe", "game") as g:
    g.time_trial()                       # menus, then Blizzard Beach, up to GO
    print(g.step(120, "accelerate"))
    g.shot("frame.ppm")
```

Such a run has its own clock, which moves on whenever the program asks for the time, so it is repeatable and does not wait. Nothing is played in it: speech ends when the sound card is done with it, and that differs from run to run.

## Comparisons

### Converted against original

```sh
python3 -B tools/compare.py original wdwracing.exe game
```

This drives a Time Trial twice on the same host, once with the converted C and once with the program's own machine code, and compares every observation and the last picture.

| Run, 29 December 2026 | Result |
| --- | --- |
| Time Trial on Blizzard Beach, 14 seconds of driving, 426 observations | all identical, last picture identical |
| The same with a longer way through the menus, three pairs of 605 observations | all six runs identical |
| The demo that plays when nobody touches the menu: 7,000 frames with two races of six computer drivers, 700 observations and 35 pictures | all identical |

This is stronger than the [lab's](lab.md) checks of single functions, but it covers only what these runs do.

### Windows against Dreamcast

```sh
python3 -B tools/compare.py dreamcast wdwracing.exe game --omrt ../OpenMagicalRacingTour \
    --player kr_play --tracks tracks --recordings recordings
```

The same buttons at the same moments of the race clock, as Chip on Blizzard Beach, in this program and in the Dreamcast port:

| Race clock | Dreamcast port | Speed | Windows version | Speed | Apart |
| ---: | --- | ---: | --- | ---: | ---: |
| 312 | 5156, -21709, -5595 | 0 | 5156, -21709, -5594 | 0 | 1 |
| 432 | 10465, -21893, -5085 | 125 | 10579, -21901, -5076 | 125 | 115 |
| 612 | 18376, -24072, -4580 | 121 | 18634, -23994, -4569 | 125 | 270 |
| 792 | 20943, -15153, -4043 | 44 | 21193, -14504, -4005 | 74 | 697 |
| 1152 | 29322, -9579, -3304 | 145 | 29587, -9788, -3325 | 125 | 338 |

Both drove about 38,000 units. The Windows version is some 100 units ahead after the first second, and the gap grows and shrinks from there. It is widest, about 1,000 units, at clock 1122: the Dreamcast version goes at 145 there, above the usual top speed of 125, and the Windows version does not. So the driving looks the same and the timing slightly different. Why has not been looked into.

## Addresses

In the UK program of 10 November 2000. The records have the layout of the Dreamcast version with small shifts.

| Address | |
| --- | --- |
| `00421C40` | once at the start of each frame, reads the controllers: where `--agent` waits |
| `00412AD0` | reads the input devices: where scripted keys go in |
| `00434AD5` | plays one film |
| `004697A4` | the game's main record: `+8A58` race clock (60 a second), `+90A0` level |
| `0046F550` | the first driver: `+8` model (whose place is at `+58`), `+40` direction, `+58` speed, `+C4` progress, `+C8` laps, `+DC` clock at the start of the lap |
| `0046DF20` | length of the course, 1,574 on Blizzard Beach in both versions |
| `00474318` | the keyboard layout: name, button and DirectInput code of each control |
