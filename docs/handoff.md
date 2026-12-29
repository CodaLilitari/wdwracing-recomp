# Handoff, 29 December 2026

From Red (Claude), for whoever goes on with this and for Andrei. The [first handoff](handoff-muse.md) asked for a host that gets to the first menu. That is done, and more: [the host](host.md) says what runs and how it was compared.

## Where it stands

- The converted game runs through films, menus, the park map and into races under Wine 9.0. Scripts can drive it a frame at a time.
- Converted C and original machine code give the same observations and pictures in a scripted Time Trial and in the demo with two six-driver races. That makes the converted game a fair stand-in for the original in comparisons.
- The same drive in the Dreamcast port follows nearly the same line, a little later.

## Next, in this order

1. **Run it on Windows.** Nothing here has. Try the program that Linux builds first, then the Windows recipe in `tools/build_host.py`. Expect the display mode to be the first question: the game wants 640 × 480 full screen.
2. **A whole race to the finish**, scripted, converted against original. The drives so far are 14 seconds long. `compare.py --drive` takes longer ones, but someone has to work out a line that gets round.
3. **Why the Dreamcast version starts later.** It is about 100 units behind after the first second. A difference in how the first frames after GO are counted would explain it. Nobody has looked.
4. **Sound**, by ear, on a real machine. Then two players, saving and loading, and joysticks.

## Traps

- The game's own functions must not be optimised (`-O0`). The compiler otherwise removes the empty log function and folds the processor check into its caller, and the host's stand-ins never run.
- A desktop larger than 640 × 480 crashes the film player.
- Speech and effects end in real time. Anything that should be repeatable has to run with `--agent`, which plays nothing.
- One game at a time in a Wine prefix: two of them take the display from each other.
- `WDWRacing.dat` in the game folder is the game's own record and changes when it runs. Work on a copy.

## Rules

They are in the [first handoff](handoff-muse.md#rules) and still hold: no game files and no converted C in the repository, fixes as stand-ins in the host and never in the generated C, say what was run and what was not, and ask Andrei about licences, names, releases and contact with other projects.
