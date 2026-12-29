"""The build, driver and comparison tools for the whole game, with no game files, compiler or Wine."""
import json
from pathlib import Path
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_host
import compare
import pc_driver

# Answers like the host does: the race clock is at 90 when the menus are through and starts again after 5 frames.
STAND_IN = textwrap.dedent("""
    import json, sys
    frame, log = 1, []
    print("wine: a line that is not an answer", flush=True)
    for line in sys.stdin:
        word, *rest = line.split()
        if word == "quit": break
        if word == "step":
            frame += int(rest[0])
            log.append([int(k) for k in rest[1:]])
        elif word == "shot":
            open(sys.argv[1], "wb").write(b"P6 1 1 255 abc")
        elif word == "peek":
            print(json.dumps({"words": [int(rest[0], 16)] * int(rest[1])}), flush=True); continue
        elif word != "state":
            print(json.dumps({"error": "unknown"}), flush=True); continue
        since = frame - 1648
        clock = 90 + 2 * since if since < 5 else 2 * (since - 5)
        game = {"active": since >= 0, "race_ticks": clock, "position": [frame, 0, 0], "keys": log[-1] if log else []}
        print(json.dumps({"frame": frame, "game": game}), flush=True)
""")


class Driver(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def game(self):
        g = pc_driver.Game("host", "game")
        g.start = [sys.executable, "-c", STAND_IN, "frame.ppm"]
        return g

    def test_steps_keys_and_the_way_to_a_race(self):
        with self.game() as g:
            self.assertEqual(g.step(2, "accelerate", "left")["game"]["keys"], [0x51, 203])
            self.assertEqual(g.peek(0x46F550, 2), [0x46F550] * 2)
            with self.assertRaisesRegex(ValueError, "unknown key"):
                g.step(1, "jump")
            with self.assertRaisesRegex(ValueError, "unknown"):
                g.ask("nonsense")
        with self.game() as g:
            state = g.time_trial()
            self.assertTrue(state["game"]["active"])
            self.assertEqual(state["game"]["race_ticks"], 0)

    def test_a_closed_game_is_reported(self):
        g = pc_driver.Game("host", "game")
        g.start = [sys.executable, "-c", "pass"]
        with g, self.assertRaisesRegex(RuntimeError, "closed"):
            g.state()

    def test_command_lines(self):
        line = pc_driver.command("host.exe", self.base, self.base, self.base / "x.log", original=True, windows=False)
        self.assertEqual(line[:4], ["wine", "host.exe", "--run", "--agent"])
        self.assertIn("Z:" + str(self.base.resolve()).replace("/", "\\"), line)
        self.assertEqual(line[-1], "--original")
        line = pc_driver.command("host.exe", self.base, self.base, self.base / "x.log", windows=True)
        self.assertEqual(line[0], "host.exe")
        self.assertNotIn("--original", line)


class Comparison(unittest.TestCase):
    def test_drives(self):
        self.assertEqual(compare.read_drive("120:accelerate 40:accelerate+right 10:"),
                         [(120, ["accelerate"]), (40, ["accelerate", "right"]), (10, [])])
        self.assertTrue(compare.read_drive(compare.DRIVE))
        for bad in ("", "120", "15:accelerate", "0:", "x:left", "20:fly"):
            with self.assertRaises(ValueError):
                compare.read_drive(bad)

    def test_first_difference_and_distances(self):
        rows = [{"game": {"position": [x, 0, 0]}} for x in (0, 3, 10)]
        self.assertIsNone(compare.first_difference(rows, json.loads(json.dumps(rows))))
        self.assertEqual(compare.first_difference(rows, rows[:2]), 2)
        self.assertEqual(compare.first_difference(rows, [rows[0], rows[2], rows[2]]), 1)
        self.assertEqual(compare.travelled(rows), 10)
        self.assertEqual(compare.apart({"position": [0, 0, 0]}, {"position": [2, 3, 6]}), 7)


class Build(unittest.TestCase):
    def test_the_games_functions_are_not_optimised(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = Path(tmp)
            (gen / "wdwracing").mkdir()
            for name in ("recomp_0000.c", "recomp_0001.c", "recomp_part.c"):
                (gen / "wdwracing" / name).touch()
            units = {p.name: optimised for p, optimised in build_host.units(gen, Path("run"))}
        self.assertEqual([n for n, o in units.items() if not o], ["recomp_0000.c", "recomp_0001.c", "recomp_dispatch.c"])
        self.assertTrue(units["host.c"])


if __name__ == "__main__":
    unittest.main()
