#!/usr/bin/env python3
"""Build the host that runs the whole converted game (src/host.c) with your private translation.

On Linux: Clang and the 32-bit mingw-w64 compiler (Debian and Ubuntu: clang gcc-mingw-w64-i686). The
result is a Windows program; Wine runs it. On Windows: the same Clang and x86 MSVC tools as the lab.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import wdw_inputs as wi
from race_lab import UK

DEFINES = ["-DRECOMP_FLAT_MEMORY", "-DRECOMP_LOCAL_REGS", "-DRECOMP_RETADDR=0u"]
LANGUAGE = ["-std=gnu11", "-fms-extensions", "-fwrapv", "-fno-strict-aliasing", "-w"]
LIBRARIES = ["ddraw", "dxguid", "dbghelp", "user32", "gdi32", "advapi32", "winmm", "ole32", "comdlg32"]


def units(gen=None, run=None):
    """(source, optimised). The game's own functions stay as they are written: the host puts jumps into some."""
    gen, run = gen or wi.GEN, run or wi.PCR / "runtime"
    game = [*sorted((gen / "wdwracing").glob("recomp_0*.c")), gen / "recomp_dispatch.c"]
    ours = [wi.ROOT / "src/host.c", run / "native32/modules32.c", run / "recomp32/image_loader.c",
            run / "recomp32/recomp_trace.c"]
    return [(p, False) for p in game] + [(p, True) for p in ours]


def includes():
    run = wi.PCR / "runtime"
    return ["-I" + str(p) for p in (wi.GEN, run, run / "native32", run / "recomp32")]


def build_mingw(clang, linker, folder):
    base = [clang, "--target=i686-w64-windows-gnu", *LANGUAGE, "-fasm-blocks", "-mstack-alignment=16",
            *DEFINES, *includes()]
    objects, running = [], []
    # native32 is written for MSVC. src/native32_clang.c lets Clang read its inline assembly.
    for n, (src, optimised) in enumerate([*units(), (wi.ROOT / "src/native32_clang.c", False)]):
        obj = f"unit-{n}.o"
        print(f"[{n + 1}] {src.name}", flush=True)
        running.append(subprocess.Popen([*base, "-O1" if optimised else "-O0", "-c", str(src), "-o", obj], cwd=folder))
        objects.append(obj)
        if len(running) >= (os.cpu_count() or 2):
            finish(running)
    finish(running)
    subprocess.run([linker, "-static-libgcc", "-o", "wdwracing.exe", *objects, *("-l" + s for s in LIBRARIES),
                    "-Wl,--nxcompat", "-Wl,--image-base,0x60000000", "-Wl,--stack,0x40000",
                    "-Wl,--large-address-aware"], cwd=folder, check=True, timeout=300, stderr=subprocess.DEVNULL)
    return folder / "wdwracing.exe"


def finish(running):
    while running:
        child = running.pop()
        if child.wait(600):
            for other in running:
                other.kill()
            raise subprocess.CalledProcessError(child.returncode, child.args)


def build_msvc(clang, folder):
    """The lab's recipe with this host. Not tried yet: see docs/host.md."""
    from native_lab import runtime_compiler
    base = [clang, "--target=i686-pc-windows-msvc", *LANGUAGE, "-D_CRT_SECURE_NO_WARNINGS", *DEFINES, *includes()]
    objects = []
    for n, (src, optimised) in enumerate(units()):
        obj = f"unit-{n}.obj"
        subprocess.run([*base, "-O1" if optimised else "-O0", "-c", src, "-o", obj], cwd=folder, check=True, timeout=600)
        objects.append(obj)
    subprocess.run([*runtime_compiler(clang), "-D_CRT_SECURE_NO_WARNINGS", *DEFINES, *includes(), "/c",
                    wi.PCR / "runtime/native32/native32.c", "/Fonative32.obj"], cwd=folder, check=True, timeout=600)
    subprocess.run([clang, base[1], "-fuse-ld=lld", *objects, "native32.obj", "-Wl,/BASE:0x60000000", "-Wl,/FIXED:NO",
                    "-Wl,/NXCOMPAT", "-Wl,/LARGEADDRESSAWARE", "-Wl,/STACK:0x40000", "-Wl,/MANIFESTUAC:NO",
                    *("-l" + s for s in LIBRARIES), "-o", "wdwracing.exe"], cwd=folder, check=True, timeout=300)
    return folder / "wdwracing.exe"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cc", default="clang")
    parser.add_argument("--out", type=Path, default=wi.WORK.parent / "host", help="private folder for the program")
    a = parser.parse_args()
    clang = shutil.which(a.cc)
    linker = None if os.name == "nt" else shutil.which("i686-w64-mingw32-gcc")
    if not clang or (os.name != "nt" and not linker):
        parser.error("this needs Clang" + ("" if os.name == "nt" else " and i686-w64-mingw32-gcc"))
    wi.require_lift(wi.EXE)
    if wi.digest(wi.EXE) != UK:
        raise ValueError("only the UK build of 10 November 2000 is supported")
    out = wi.generated_dir(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        built = build_msvc(clang, Path(tmp)) if os.name == "nt" else build_mingw(clang, linker, Path(tmp))
        built.replace(out / built.name)
    print(f"\n{out / 'wdwracing.exe'}\nIt holds the game's converted code: keep it to yourself.\n"
          "docs/host.md says how to run it.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"build_host: {exc}")
