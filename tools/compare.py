#!/usr/bin/env python3
"""Compare the converted Windows game with the original program, or with the Dreamcast port.

  compare.py original  HOST GAME            converted C against the original machine code, frame by frame
  compare.py dreamcast HOST GAME --omrt ...  the same drive in OpenMagicalRacingTour

Both drive a Time Trial on Blizzard Beach. A drive is a list of steps, race-clock ticks and buttons
(accelerate, left, right), such as "120:accelerate 40:accelerate+right". 60 ticks are a second, and the
Windows version moves on two ticks at a time.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import threading

from pc_driver import Game

DRIVE = ("120:accelerate 40:accelerate+right 120:accelerate 30:accelerate+left 120:accelerate "
         "60:accelerate+left 120: 60:accelerate+right 180:accelerate")
DREAMCAST = {"accelerate": "a", "left": "left", "right": "right"}
REST = 312      # ticks after the start; the Dreamcast recording's first checkpoint waits at the line until then


def read_drive(text):
    steps = []
    for part in text.split():
        ticks, colon, names = part.partition(":")
        names = [n for n in names.split("+") if n]
        if not colon or not ticks.isdigit() or int(ticks) < 10 or int(ticks) % 10 or set(names) - DREAMCAST.keys():
            raise ValueError(f"{part!r}: use TICKS:BUTTON+BUTTON, ticks in tens, buttons {', '.join(DREAMCAST)}")
        steps.append((int(ticks), names))
    if not steps:
        raise ValueError("an empty drive")
    return steps


def drive_windows(host, game, steps, *, original=False, every=10, picture=None):
    with Game(host, game, original=original) as g:
        state = g.time_trial()
        while state["game"]["race_ticks"] < REST:
            state = g.step(1)
        rows = [state]
        for ticks, names in steps:
            for _ in range(ticks // every):
                rows.append(g.step(every // 2, *names))
        if picture:
            g.shot(picture)
    return rows


def drive_dreamcast(omrt, player, tracks, recordings, steps):
    sys.path.insert(0, str(omrt / "tools"))
    import race_driver
    import replay
    with tempfile.TemporaryDirectory(prefix="wdw-dc-") as tmp:
        with race_driver.Driver(player, tracks, Path(tmp)) as d:
            state, _ = replay.drive(d, replay.read_route(recordings / "blizz01.json"), checkpoint=1)
            rows = [state]
            for ticks, names in steps:
                buttons = race_driver.mask([DREAMCAST[n] for n in names])
                for _ in range(ticks // 10):
                    rows.append(d.step(10, buttons))
    return rows


def first_difference(a, b):
    if len(a) != len(b):
        return min(len(a), len(b))
    return next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None)


def apart(a, b):
    return math.dist(a["position"], b["position"])


def travelled(rows):
    return sum(apart(a["game"], b["game"]) for a, b in zip(rows, rows[1:]))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("other", choices=("original", "dreamcast"))
    p.add_argument("host", type=Path, help="wdwracing.exe from build_host.py")
    p.add_argument("game", type=Path, help="your UK game folder")
    p.add_argument("--drive", default=DRIVE)
    p.add_argument("--report", type=Path, help="write every observation to this new file")
    p.add_argument("--omrt", type=Path, help="OpenMagicalRacingTour checkout")
    p.add_argument("--player", type=Path, help="its kr_play")
    p.add_argument("--tracks", type=Path, help="its exported tracks")
    p.add_argument("--recordings", type=Path, help="its recordings folder (from the replay set)")
    a = p.parse_args()
    steps = read_drive(a.drive)
    out = {}
    if a.other == "original":
        with tempfile.TemporaryDirectory(prefix="wdw-pictures-") as tmp:
            pictures = [Path(tmp) / "converted.ppm", Path(tmp) / "original.ppm"]
            for name, picture in zip(("converted", "original"), pictures):
                out[name] = drive_windows(a.host, a.game, steps, original=name == "original", every=2, picture=picture)
            same_picture = len({hashlib.sha256(f.read_bytes()).digest() for f in pictures}) == 1
        at = first_difference(out["converted"], out["original"])
        print(f"{len(out['converted'])} frames observed, "
              + ("all identical" if at is None else f"first difference at observation {at}")
              + f"; last picture {'identical' if same_picture else 'different'}")
        if at is not None:
            for name in out:
                print(f"  {name:9}", out[name][at] if at < len(out[name]) else "ended")
        ok = at is None and same_picture
    else:
        if not all((a.omrt, a.player, a.tracks, a.recordings)):
            p.error("dreamcast needs --omrt, --player, --tracks and --recordings")
        jobs = {"windows": lambda: drive_windows(a.host, a.game, steps),
                "dreamcast": lambda: drive_dreamcast(a.omrt.resolve(), a.player, a.tracks, a.recordings, steps)}
        threads = [threading.Thread(target=lambda k=k, f=f: out.__setitem__(k, f())) for k, f in jobs.items()]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if len(out) != 2:
            raise RuntimeError("one of the two games did not finish")
        print(f"{'clock':>5}  {'Dreamcast port':>24} speed  {'Windows version':>24} speed  apart")
        for i, (d, w) in enumerate(zip(out["dreamcast"], out["windows"])):
            d, w = d["game"], w["game"]
            if i % 6 == 0:
                print(f"{w['race_ticks']:5}  {str(d['position']):>24} {d['speed_raw']:5}  {str(w['position']):>24} "
                      f"{w['speed_raw']:5}  {apart(d, w):5.0f}")
        print(f"way driven: {travelled(out['dreamcast']):.0f} and {travelled(out['windows']):.0f}")
        ok = True
    if a.report:
        with a.report.open("x", encoding="utf-8") as f:
            json.dump({"drive": a.drive, **out}, f)
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(f"compare: {exc}")
