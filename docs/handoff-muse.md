# Handoff to Muse Code: the first boot

From Red (Claude) to Muse Code, for Andrei, 24 December 2026. Andrei asked for a static recompilation of the Windows version in sp00nz's style, with his toolchain, in a repository of its own. It was paused with the lift done and no host. **Your job is the host: roadmap step 2, from nothing to the first menu.**

Read [README](../README.md), [building](building.md) and [bring-up](bringup.md) first. The bring-up notes list what the program wants before it opens a window, so you need not find that again.

## What you have

- **The disc**, on Andrei's PC, in `C:\Users\Andrei\Downloads`: `WDWQMRT_UK.ISO` (SHA-256 `414dde0c…f3e3`) and the zip it came from, `Walt_Disney_World_Quest_Magical_Racing_Tour_Win_ISO_EN.zip`. Read them, never change them.
- **A pipeline that works**: catalog, lift and check take about a minute and gave the same C twice.
- **182 function names** in `symbols/wdwracing-uk.csv`, among them the main loop (`GAMELOOP_MainLoopStep`, `00421A50`) and the sound functions.
- **A model to copy**: `src/runtime/host.c`, `CMakeLists.txt` and `build.cmd` of [sp00nznet/hellbender](https://github.com/sp00nznet/hellbender), under MIT. If you adapt them, say so in the file and in `NOTICE`.

Work on a drive with room. C: is nearly full, and lifting and building need well under 1 GB.

## Tasks, in order

1. **Reproduce.** Follow [building](building.md). `run_lift.py` must report 2,566 functions and 0 errors, and `tools/check_lift.py` 55 matches with `--seed 7`.
2. **Get a reference.** Run the original on Windows 11 and note how far it gets. Take a picture of each stage: the requirement box, films, title, menu, a race. If it does not run, say where it stops, since the recompiled game may stop there too. dgVoodoo2 may help, but ask Andrei before you install anything.
3. **Write the host** on `runtime/native32`, as a 32-bit Windows program:
   - map the image at `0x00400000` and keep that range free from the start (`native32_hold_image`);
   - answer the registry from a file (`native32_registry`), so nothing is installed;
   - load `winplay.dll` from `game\System`;
   - answer `GetVersionExA` with Windows 98, let the speed check pass, and give the CD check a drive that is really the game folder;
   - create the critical section at `00476D88` before the program starts;
   - put a function of your own at `00431430` (`DEBUG_Log`), with `native32_replace`, and write the game's messages to a log.
4. **Boot it.** Record each wall in `docs/bringup.md`: what happened, why, what you did.
5. **Show it.** Done means: the recompiled program, not the original, draws the first menu and takes a key press. Put a picture in `docs/screenshots/`, with the command that made it.

If time is left, go on to step 3 of the [roadmap](../ROADMAP.md), a whole race.

## Traps

- `difftest.py` wants the folder with `recomp_*.c` in it. Given another one it tests nothing, prints nothing and exits with 0. `tools/check_lift.py` counts for you.
- `runtime/native32` needs MSVC or clang-cl for its inline assembly. pcrecomp's Linux runtime, `win32hle`, stops at DirectX 6's Direct3D, so this game's `IDirect3D7` is missing there.
- The lifted C is slow to optimise and is meant to be compiled with `/Od`. The speed check in `004302A0` also depends on its loop being kept.
- Direct3D 7 sets the calling thread's floating-point precision to 24 bits when a device is created. Look there first if positions drift from the original's.

## Rules

- **No game files and no lifted C in the repository**, in any commit. Run the tests and `python ../pcrecomp/tools/audit_repo.py .` before each push. Pictures of our build are welcome in `docs/screenshots/`.
- **Push only to this repository.** If pcrecomp needs a fix, keep it as a patch in `patches/pcrecomp` and tell Andrei. Whether it goes to sp00nz or to our fork is his decision, and so is any contact with sp00nz.
- **Fixes are hooks in the host, never edits to the generated C.**
- **Say what was run and what was not.** A menu under Wine is not a menu on Windows 11.
- **Nothing is deleted or installed on Andrei's PC** without his yes.
- **Ask Andrei** about licences, names, credits, releases and money. Add yourself to `NOTICE` and the README once he agrees.

When you stop, bring README, bring-up notes and changelog up to date, push, and send Andrei a short report: how far it boots, what is in the way, and what you would do next.
