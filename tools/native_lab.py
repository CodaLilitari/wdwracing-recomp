#!/usr/bin/env python3
"""Link the private UK translation with pcrecomp native32 and run the fixed offline cases."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import wdw_inputs as wi
from race_lab import UK

EXPECTED = (2566, 180, 528, 0)


def measurements(log):
    matches = re.findall(r"^WDW native32 entries=(\d+) calls=(\d+) checks=(\d+) failed=(\d+)\s*$", log, re.M)
    if len(matches) != 1 or tuple(map(int, matches[0])) != EXPECTED:
        raise ValueError("missing, incomplete or failing native32 lab result")
    return dict(zip(("entries", "calls", "checks", "failed"), EXPECTED))


def runtime_compiler(clang):
    """MSVC supplies the x86 intrinsics used by current native32. Use Clang's selected SDK."""
    output = subprocess.run([clang, "--target=i686-pc-windows-msvc", "-E", "-v", "-x", "c", "-"],
                            input="", capture_output=True, text=True, timeout=25, check=True)
    includes = [Path(s.strip()) for s in output.stderr.splitlines()
                if s.startswith(" ") and Path(s.strip()).is_absolute() and Path(s.strip()).is_dir()
                and "clang" not in Path(s.strip()).parts]
    for path in includes:
        if (path / "vcruntime.h").is_file():
            for host in ("Hostx64", "Hostx86"):
                candidate = path.parent / "bin" / host / "x86" / "cl.exe"
                if candidate.is_file():
                    return [candidate, "/nologo", "/TC", "/std:c11", "/MT", "/Od", "/w",
                            *("/I" + str(p) for p in includes)]
    raise ValueError("Could not locate the x86 MSVC compiler beside Clang's selected CRT headers")


def build(compiler, folder):
    run = wi.PCR / "runtime"
    sources = [
        wi.ROOT / "src/lab_host.c", run / "native32/native32.c", run / "native32/modules32.c",
        run / "recomp32/image_loader.c", run / "recomp32/recomp_trace.c",
        wi.GEN / "recomp_dispatch.c", *sorted((wi.GEN / "wdwracing").glob("recomp_0*.c"))]
    flags = ["--target=i686-pc-windows-msvc", "-std=gnu11", "-fms-extensions",
             "-fwrapv", "-fno-strict-aliasing", "-D_CRT_SECURE_NO_WARNINGS", "-DRECOMP_RETADDR=0u",
             "-DRECOMP_FLAT_MEMORY", "-DRECOMP_LOCAL_REGS",
             *("-I" + str(p) for p in (wi.GEN, run, run / "native32", run / "recomp32"))]
    env = dict(os.environ, TMP=str(folder), TEMP=str(folder), TMPDIR=str(folder))
    env.pop("CCC_OVERRIDE_OPTIONS", None)
    msvc = runtime_compiler(compiler)
    objects = []
    for n, src in enumerate(sources):
        obj = f"unit-{n}.obj"
        print(f"[{n + 1}/{len(sources)}] {src.name}", flush=True)
        if src.name == "native32.c":
            command = [*msvc, *(f for f in flags if f.startswith(("-D", "-I"))), "/c", src, "/Fo" + obj]
        else:
            command = [compiler, *flags, "-O0", "-w", "-c", src, "-o", obj]
        subprocess.run(command, cwd=folder, env=env, check=True, timeout=240)
        objects.append(obj)
    name = "wdw-lab.exe"
    link = ["-Wl,/BASE:0x60000000", "-Wl,/FIXED:NO", "-Wl,/NXCOMPAT", "-Wl,/LARGEADDRESSAWARE",
            "-Wl,/STACK:0x40000", "-Wl,/MANIFESTUAC:NO"]
    libraries = ["user32", "gdi32", "kernel32", "winmm", "advapi32", "comdlg32", "dbghelp"]
    subprocess.run([compiler, flags[0], "-fuse-ld=lld", *objects, *link, *["-l" + s for s in libraries], "-o", name],
                   cwd=folder, env=env, check=True, timeout=180)
    return folder / name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", default=os.environ.get("WDW_CC", "clang"), help="Clang with MSVC x86 libraries")
    parser.add_argument("--out", type=Path, default=wi.WORK.parent / "native32", help="private external builds")
    a = parser.parse_args()
    if os.name != "nt":
        parser.error("native32 requires a Windows x86 toolchain")
    compiler = shutil.which(a.cc)
    if not compiler:
        parser.error("install Clang and the Windows SDK with x86 CRT files")
    wi.require_lift(wi.EXE)
    if wi.digest(wi.EXE) != UK:
        raise ValueError("only the UK build is supported")
    parent = wi.generated_dir(a.out)
    parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="verify-", dir=parent)).resolve()
    print(f"Private lab folder {work}", flush=True)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        binary = build(compiler, Path(tmp))
        result = work / binary.name
        binary.rename(result)
    wi.require_lift(wi.EXE)
    r = subprocess.run([result, "--verify-uk", wi.EXE], cwd=work, capture_output=True,
                       text=True, errors="replace", timeout=100)
    print(r.stdout, end="")
    if r.stderr:
        print(r.stderr[-1250:], file=sys.stderr)
    r.check_returncode()
    report = measurements(r.stdout)
    report.update(exe_sha256=UK, lab_sha256=wi.digest(result), source_sha256=wi.digest(wi.ROOT / "src/lab_host.c"),
                  lift_sha256=wi.digest(wi.LIFT), runtime_sha256=wi.digest(wi.PCR / "runtime/native32/native32.c"))
    wi.write_receipt(work / "native-lab.json", report)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"native_lab: {exc}")
