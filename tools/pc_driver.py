"""Run the converted Windows game one frame at a time. Used by compare.py, and handy in a Python shell."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading

# DirectInput codes of the game's default keyboard layout
KEYS = {"up": 200, "down": 208, "left": 203, "right": 205, "enter": 28, "back": 14, "escape": 1,
        "accelerate": 0x51, "look-back": 0x49, "map": 0x4B}
TIME_TRIAL = [("down", 10), *[("enter", 45)] * 8]      # from the main menu to Blizzard Beach as Chip


def codes(names):
    try:
        return [KEYS[n] for n in names]
    except KeyError as exc:
        raise ValueError(f"unknown key {exc.args[0]!r}, use {', '.join(KEYS)}") from None


def command(host, game, work, log, original=False, windows=os.name == "nt"):
    def there(path):
        path = str(Path(path).resolve())
        return path if windows else "Z:" + path.replace("/", "\\")
    line = [str(host), "--run", "--agent", "--game", there(game), "--work", there(work), "--log", there(log)]
    return ([] if windows else ["wine"]) + line + (["--original"] if original else [])


class Game:
    """`with Game(host, game) as g:` The process has a work folder of its own; the game folder is only read,
    except for WDWRacing.dat, the game's own record of best times and settings."""

    def __init__(self, host, game, *, original=False, timeout=300, start=None):
        self.host, self.game, self.original, self.timeout, self.start = host, game, original, timeout, start

    def __enter__(self):
        self.temp = tempfile.TemporaryDirectory(prefix="wdw-run-")
        self.folder = Path(self.temp.name)
        self.log = self.folder / "game.log"
        line = self.start or command(self.host, self.game, self.folder, self.log, self.original)
        self.child = subprocess.Popen(line, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        return self

    def __exit__(self, *_):
        try:
            self.child.stdin.write("quit\n")
            self.child.stdin.flush()
            self.child.wait(15)
        except (OSError, subprocess.SubprocessError):
            self.child.kill()
            self.child.wait(10)
        finally:
            for pipe in (self.child.stdin, self.child.stdout):
                try:
                    pipe.close()
                except OSError:                        # it closed first, with something still to be sent
                    pass
            self.temp.cleanup()

    def ask(self, line):
        timer = threading.Timer(self.timeout, self.child.kill)
        timer.daemon = True
        timer.start()
        try:
            self.child.stdin.write(line + "\n")
            self.child.stdin.flush()
            while True:
                reply = self.child.stdout.readline()
                if not reply:
                    tail = self.log.read_text("utf-8", "replace")[-1500:] if self.log.is_file() else ""
                    raise RuntimeError(f"the game closed. Its log ends with:\n{tail}")
                if reply.startswith("{"):              # Wine may print lines of its own
                    break
        except OSError as exc:
            raise RuntimeError("the game closed") from exc
        finally:
            timer.cancel()
        data = json.loads(reply)
        if "error" in data:
            raise ValueError(data["error"])
        return data

    def step(self, frames, *names):
        return self.ask(" ".join(["step", str(frames), *map(str, codes(names))]))

    def tap(self, name, after=30):
        self.step(3, name)
        return self.step(after)

    def state(self):
        return self.ask("state")

    def shot(self, target):
        self.ask("shot")
        (self.folder / "frame.ppm").replace(target)

    def peek(self, address, words=1):
        return self.ask(f"peek {address:x} {words}")["words"]

    def time_trial(self):
        """From the start to the moment the race clock begins to run on Blizzard Beach."""
        self.step(1250)
        for name, after in TIME_TRIAL:
            last = self.tap(name, after)
        clock = last["game"].get("race_ticks", -1)
        if not last["game"]["active"]:
            raise RuntimeError("the menus did not lead to a race")
        for _ in range(900):
            state = self.step(1)
            if state["game"]["race_ticks"] < clock:
                return state
            clock = state["game"]["race_ticks"]
        raise RuntimeError("the race did not start")
