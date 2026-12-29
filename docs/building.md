# Checking the UK PC translation

The UK lab builds translated C and a native32 test host and compares game routines with the original CPU code. For the whole game, follow this page up to the lift and go on with [the host](host.md).

## Set up a private workspace

Use your own Windows disc. For these checks, only `Setup\WDWRacing\WDWRacing.exe` is needed. The UK release of 10 November 2000 has SHA-256 `78a17285cdd52453e584ba48991f9c9062fde3af39a23639e3d6ca5dcb21e458`. Keep any other files used for comparison with the original, including the five DLLs under `System/`, together in your private game folder.

Use Python 3.10 or later with `capstone`, `pefile` and `unicorn`, and a compiler with 32-bit target support. The release uses `d0e6a59`. The earlier comparison used `0498c7f`. Place [pcrecomp](https://github.com/sp00nznet/pcrecomp) next to this checkout or set `PCRECOMP` to its absolute path.

| Environment variable | Meaning | Default |
| --- | --- | --- |
| `WDW_EXE` | Private executable | `game/WDWRacing.exe` for an existing installation |
| `WDW_WORK` | Catalog and statistics | `../wdwracing-work/catalog` |
| `WDW_GEN` | Translated C and input record | `../wdwracing-work/gen` |
| `WDW_CC` | Compiler for all translation units | `gcc` |
| `RECOMP_CC` | Compiler for pcrecomp's comparison harness | Toolkit default |

Select absolute paths for overrides. Keep both outputs, the Python environment and temporary files outside all Git checkouts. The easiest way to switch discs or toolkit versions is to select two new empty output folders.

## One command per run

Use an external Python environment. The release checks used Python 3.13, `capstone==5.0.9`, `pefile==2024.8.26` and `unicorn==2.1.4`. On Windows, install LLVM Clang with LLD, Visual Studio C++ build tools with **x86** support and a Windows SDK. Put `clang.exe` on the search path. The native test host uses the x86 MSVC compiler and headers detected through Clang for the runtime file that needs MSVC intrinsics. The other translation units use Clang targeting i686 and the MSVC ABI.

The following PowerShell example starts in this project's root. Pick your own external folders and an unused toolkit directory. An existing checkout at the same revision works too.

```powershell
git clone https://github.com/sp00nznet/pcrecomp.git D:\tools\pcrecomp
git -C D:\tools\pcrecomp checkout --detach d0e6a59009a848c38bd60d86f5de25010b472ce4
python -m venv D:\WDW-venv
$python = 'D:\WDW-venv\Scripts\python.exe'
& $python -m pip install capstone==5.0.9 pefile==2024.8.26 unicorn==2.1.4
& $python -B tools/run_lab.py 'D:\Games\WDWRacing\WDWRacing.exe' D:\WDW-lab --toolkit D:\tools\pcrecomp
```

`run_lab.py` writes the catalog, translation, temporary files, executable, logs and reports to a fresh directory below the output parent. It runs one stage at a time. The current full run exits 1 on strict comparisons. Inspect `routines.json`, `race_lab.log` and `check_lift.log` for the [expected counts](lab.md) and any new differences. For the Windows native test alone, add `--native-only`. A successful run prints 2,566 entries, 180 calls, 528 checks and zero failures. The host exercises fixed fixtures without opening a window. Linux runs the comparison stages only with a 32-bit-capable GCC.

To inspect the exact UK disc without exporting any assets, run `python -B tools/uk_media.py D:\private\game.iso --report D:\WDW-lab\media.json`. This optional check reads the image directly. It never changes the disc or supplies an executable to the lab.

## Run the individual stages

On Linux, install 32-bit development support such as `gcc-multilib`. On Windows, use a Clang environment with the Windows SDK and 32-bit CRT. In the tested PowerShell process the compiler settings were as follows.

```powershell
$env:WDW_EXE = 'D:\private\WDWRacing.exe'
$env:WDW_CC = 'clang'
$env:RECOMP_CC = 'clang'
$env:CCC_OVERRIDE_OPTIONS = 'x-lm'
```

The last setting removes the harness's Unix `-lm` linker argument for this Clang process. Use a dedicated shell or remove that setting afterwards.

```sh
python -B tools/catalog.py
python -B run_lift.py
python -B tools/check_lift.py --seed 7 --count 60 --cases 50
```

The catalog run records hashes for the input, generator and output. `--force` rebuilds it. The lift checks the catalog before use and records the C files and key toolkit sources. The checker rejects stale output. If prior files have no matching record or there are other files in the generated subdirectory, choose a new `WDW_GEN` and preserve the originals.

A successful compile alone is insufficient. The checker requires a successful worker, one result per sampled body, and a match on every input. It identifies alternate entries separately. The current UK [comparison](bringup.md#the-lift) exits 1 because of skips and differences. To check the scripts without game files, use `python -B -m unittest discover -s tests`.

Before sharing source, run `python ../pcrecomp/tools/audit_repo.py .` and review the exact files. Keep the executable, the generated C and the contents of the disc private.
