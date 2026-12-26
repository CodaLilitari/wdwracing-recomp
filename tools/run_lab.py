#!/usr/bin/env python3
"""Build the UK lab in a new private folder. The default run includes strict comparisons."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import native_lab
import race_lab
import wdw_inputs as wi


def prepare(exe, toolkit, parent, cc):
    exe = exe.resolve(strict=True)
    if not exe.is_file() or wi.digest(exe) != race_lab.UK:
        raise ValueError("Expected the verified UK WDWRacing.exe")
    toolkit = toolkit.resolve(strict=True)
    if not (toolkit / "tools/lift/difftest.py").is_file():
        raise ValueError("Set --toolkit to your sp00nznet/pcrecomp checkout")
    compiler = shutil.which(cc)
    if not compiler:
        raise ValueError(f"Cannot find {cc}")
    dest = wi.generated_dir(parent)
    dest.mkdir(parents=True, exist_ok=True)
    private = Path(tempfile.mkdtemp(prefix="wdw-", dir=dest))
    temp = private / "temp"
    temp.mkdir()
    env = dict(os.environ, WDW_EXE=str(exe), PCRECOMP=str(toolkit), WDW_WORK=str(private / "catalog"),
               WDW_GEN=str(private / "gen"), WDW_CC=compiler, RECOMP_CC=compiler, PYTHONDONTWRITEBYTECODE="1",
               TMP=str(temp), TEMP=str(temp), TMPDIR=str(temp))
    if os.name == "nt":
        # The pcrecomp comparison harness passes the Unix maths library flag to Clang.
        env["CCC_OVERRIDE_OPTIONS"] = "x-lm"
    return private, env


def launch(folder, env, script, args=(), *, comparison=False):
    path = wi.ROOT / script
    print(f"\nRunning {script}", flush=True)
    log = folder / (path.stem + ".log")
    with log.open("xb") as output:
        result = subprocess.run([sys.executable, "-B", "-u", path, *args], cwd=folder, env=env,
                                stdout=output, stderr=subprocess.STDOUT, timeout=2400)
    lines = log.read_text(encoding="utf8", errors="replace").splitlines()
    print("\n".join(lines[-(3 if result.returncode == 0 or comparison else 10):]), flush=True)
    if result.returncode and not (comparison and result.returncode == 1):
        raise RuntimeError(f"{script} failed. See {log}")
    return result.returncode


def summarize(report):
    rows = report["results"]
    expected = {f"{va:08X}" for va in {**race_lab.SYSTEMS, **race_lab.PROBES}}
    if report["suite"] != "all" or set(rows) != expected:
        raise ValueError("Incomplete game-specific comparison")
    for row in rows.values():
        if row["cases"] != len(race_lab.VALUES) or row["cases"] != sum(
                row[k] for k in ("matched", "different", "skipped")):
            raise ValueError("Incomplete case counts")
    out = {key: sum(r[key] for r in rows.values()) for key in
           ("cases", "matched", "different", "skipped", "output_checks")}
    out["output_errors"] = sum(len(r["output_errors"]) for r in rows.values())
    return out


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("exe", type=Path, help="Your own UK WDWRacing.exe")
    cli.add_argument("out", type=Path, help="External workspace parent. Each run has its own folder.")
    cli.add_argument("--toolkit", type=Path, default=wi.PCR)
    cli.add_argument("--cc", default=os.getenv("WDW_CC", "clang" if os.name == "nt" else "gcc"))
    cli.add_argument("--native-only", action="store_true", help="Only exercise the Windows native32 test host")
    a = cli.parse_args()
    if a.native_only and os.name != "nt":
        cli.error("--native-only requires Windows x86 build support")
    folder, env = prepare(a.exe, a.toolkit, a.out, a.cc)
    print("Private results in", folder, flush=True)
    launch(folder, env, "tools/catalog.py")
    launch(folder, env, "run_lift.py")
    if os.name == "nt":
        launch(folder, env, "tools/native_lab.py")
        native_lab.measurements((folder / "native_lab.log").read_text(encoding="utf8", errors="replace"))
    if a.native_only:
        print("Native32 checks passed. Strict CPU comparisons were not requested.")
        return 0
    report = folder / "routines.json"
    r = launch(folder, env, "tools/race_lab.py", ("--suite", "all", "--report", report), comparison=True)
    if not report.is_file():
        raise RuntimeError(f"Missing routine results. See {folder / 'race_lab.log'}")
    data = json.loads(report.read_text("utf8"))
    print("Game routines and probes", summarize(data), flush=True)
    c = launch(folder, env, "tools/check_lift.py", ("--count", "60", "--cases", "50", "--seed", "7"),
               comparison=True)
    if r or c or not race_lab.success(data):
        print("Strict comparison failed. Check routines.json and check_lift.log in", folder)
        return 1
    print("Both strict comparisons passed.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(f"run_lab: {exc}")
