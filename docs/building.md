# Building

So far this ends at the lifted C. There is no program to run yet.

## What you need

- **Your own disc** of the Windows version. Only the UK release was tried.
- **Python 3.10 or newer** with `pip install capstone pefile`. `tools/check_lift.py` also needs `unicorn` and a 32-bit GCC (on Ubuntu: `gcc-multilib`).
- **pcrecomp**, cloned next to this folder, or anywhere with `PCRECOMP` set to it. Commit `0498c7f` of 23 December 2026 was used.

```
git clone https://github.com/sp00nznet/pcrecomp
git clone https://github.com/CodaLilitari/wdwracing-recomp
cd wdwracing-recomp
```

## The game folder

Copy the contents of `Setup\WDWRacing` from the disc to `game/`:

```
game/WDWRacing.exe      SHA-256 78a17285cdd52453e584ba48991f9c9062fde3af39a23639e3d6ca5dcb21e458
game/level.pkr  AMBIENT.PKR  INVINCE.PKR  WDWRacing.dat
game/audio/  game/movie/  game/cd/  game/System/
```

`game/System/` has `Winplay.dll` and the four DLLs it uses. The game's installer puts them elsewhere, and the program does not start without them.

## Catalog, lift, check

```
python tools/catalog.py      # work/wdwracing.functions.json, about 10 seconds
python run_lift.py           # src/recomp/gen/, about 8 seconds
python tools/check_lift.py   # compiles it and tests 60 functions, about a minute
```

All three folders are ignored by Git. Before anything is pushed, run `python ../pcrecomp/tools/audit_repo.py .` as well.
