# Bring-up notes

Addresses are those of `WDWRacing.exe`, UK build of 10 November 2000. Function names are in [symbols/wdwracing-uk.csv](../symbols/wdwracing-uk.csv).

## What it imports

134 functions from 9 DLLs: DirectDraw (`DirectDrawCreateEx`, so DirectX 7), DirectInput (`DirectInputCreateEx`), DirectSound, `winplay.dll` (23, the films), KERNEL32 (69), USER32 (29), WINMM (6, reading WAV files), ADVAPI32 (2) and GDI32 (1). The interface IDs in its data are `IDirectDraw7`, `IDirect3D7`, `IDirectInput7A`, `IDirectInputDevice7A` and `IDirectSoundNotify`.

## Before the first window

1. **The game folder.** `004301D0` reads `InstallDir` from `HKLM\Software\Disney Interactive\Walt Disney World Quest Magical Racing Tour`. Without it, the folder of the program is used.
2. **Minimum requirements.** The code from about `00430400` on wants a Direct3D card, Windows 95, 98 or 98 SE, a processor of 233 MHz and a CD drive of 4x speed. If one is missing, a box titled *WARNING: Your system fails to meet minimum requirements* says so. For the Windows version and the processor it asks whether to play anyway.
   - **A fast processor fails the speed check.** `004302A0` times ten million divisions and works out the speed in Hz, in 32 bits. If they take less than about 51 milliseconds the number overflows, so the result means nothing. Under Wine set to Windows 98 the box asked for 233 MHz.
   - The time is also a divisor. With a clock that advances every millisecond, as under Wine, it is zero if the loop is gone in less than one, so do not let a compiler remove the loop.
3. **The CD.** `00431458` goes through the drive letters and `GetDriveTypeA`. It wants a CD drive with `Setup\WDWRacing\cd\wav\BGMUSIC.PKR`, and it also times a read from it.

## Walls

### It hangs without a sound device

`00414010` (sound start-up) creates its critical section at `00476D88` only after DirectSound has opened. `D3DSOUND_Update` (`00414D70`), called once for each pass of the main loop, enters it regardless. Under Wine without a sound device the program waits there for ever: *RtlpWaitForCriticalSection section 00476D88 wait timed out*. A host should create that critical section before the program starts, or answer `EnterCriticalSection` for it.

### The game can narrate itself

`DEBUG_Log` (`00431430`) is a bare `ret`, but 136 places still call it with text such as `Loading level: %s`, `Playing Movie: %s` and `D3DSOUND_Init()`. A host that puts its own function there gets the developers' own log.

## The original under Wine

For comparison, the original was run on Linux with Wine 9.0, a virtual desktop of 1024 x 768 and software OpenGL:

- `D:` is a folder that holds `Setup/WDWRacing`, and is marked `cdrom` under `HKLM\Software\Wine\Drives`.
- `WDWRacing.exe` is set to `win98` under `HKCU\Software\Wine\AppDefaults`.
- The five DLLs from `System/` lie next to the program, and `InstallDir` names its folder.
- ALSA's default device is of type `null`. Without any device it hangs, as above.
- Ubuntu's Wine aborts with *free(): invalid pointer* if `/run/user/<uid>` does not exist.

After the requirement box is answered, its window opens and stays black for the 66 seconds that were watched. Whether that is a film without a clock, Direct3D under Wine or something else has not been looked at. **It has not been seen running correctly here**, so there is no reference picture yet.

## The lift

The original table below uses pcrecomp `0498c7f`. For the newer pin, native32 results and flag differences see [the Windows lab](lab.md).

On 26 December, `tools/check_lift.py --seed 7 --count 60 --cases 50` compared the translated C with the original bytes executed by Unicorn. The sample covers leaf entries. The original summary grouped skipped cases with successful matches. Three entries without reports are explicit jumps into existing bodies.

| Alternate entry | Enclosing body |
| --- | --- |
| `00440000` | `0043FCA0` |
| `00455636` | `0045546E` |
| `00451DBC` | `00451B10` |

Of 57 bodies, 19 matched all 50 inputs, 30 matched only the inputs that ran, six had every input skipped and two had differences. The harness compared 1,502 of 2,850 inputs. It found 1,451 matches and 51 differences. It skipped 1,348 inputs after the emulator faulted or failed to finish. Each of the 57 bodies produced a report. The strict checker returned failure.

The two discrepancies were in these helpers. The last column gives the working explanation from the earlier bring-up work.

| Function | What it looks like | Difference |
| --- | --- | --- |
| `004537EC` | C runtime, reads and clears the floating-point status word | All 50 inputs differed in `EAX`. The translation keeps the last comparison result and omits stack top and exception flags. |
| `0044FB50` | C runtime, division of 64-bit numbers | One input differed in stop reason. Dividing by zero raises an exception on the processor while the translation returns. |

Neither is known to matter to the game. Functions that call others or Windows are not tested this way.
