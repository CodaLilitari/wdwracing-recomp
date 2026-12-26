"""Disc-format and lab checks with synthetic headers only."""
import io
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import run_lab
import uk_media as uk
import race_lab


class Media(unittest.TestCase):
    def test_media_counts_and_endpoint(self):
        head = struct.pack("<I", 2)
        pcm = struct.pack("<HHIIHHHI", 1, 1, 11025, 22050, 2, 16, 0, 4)
        bank = head + pcm + bytes(4) + bytes(22)
        self.assertEqual(uk.bank(io.BytesIO(bank), 0, len(bank)), {"pcm-11025Hz-1ch-16bit": 1, "empty": 1})
        for size in (3, len(bank) - 1, len(bank) + 1):
            with self.assertRaises(ValueError):
                uk.bank(io.BytesIO(bank), 0, size)

    def test_read_movie_header(self):
        data = b"ARMovie\nexample\nx\ny\n130 x\n8\n4\n16\n29.969999\n101\n44100\n2\n4\n"
        meta = uk.movie(data)
        self.assertEqual((meta["width"], meta["height"], meta["fps"]), (8, 4, 29.97))
        self.assertNotIn("example", str(meta))
        with self.assertRaises(ValueError):
            uk.movie(data[:17])

    def test_short_input_creates_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "short").write_bytes(b"test")
            with self.assertRaises(ValueError):
                uk.survey(base / "short")
            with self.assertRaises(ValueError):
                run_lab.prepare(base / "short", base, base / "output", sys.executable)
            self.assertFalse((base / "output").exists())

    def test_new_lab_directories_keep_inputs_separate(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            f = base / "tools/lift/difftest.py"
            f.parent.mkdir(parents=True)
            f.write_bytes(b"input")
            with mock.patch.object(race_lab, "UK", uk.wi.digest(f)):
                a, env = run_lab.prepare(f, base, base / "work", sys.executable)
                b, _ = run_lab.prepare(f, base, base / "work", sys.executable)
            self.assertNotEqual(a, b)
            self.assertEqual(Path(env["WDW_GEN"]), a / "gen")
            self.assertEqual(Path(env["TMP"]), a / "temp")
            self.assertEqual(Path(env["WDW_EXE"]), f.resolve())

    def test_summary_requires_complete_results(self):
        row = dict(cases=12, matched=10, different=1, skipped=1, output_checks=2, output_errors=[])
        report = {"suite": "all", "results": {f"{va:08X}": row.copy()
                  for va in {**race_lab.SYSTEMS, **race_lab.PROBES}}}
        self.assertEqual(run_lab.summarize(report)["different"], len(report["results"]))
        key = next(iter(report["results"]))
        report["results"][key]["skipped"] = 0
        with self.assertRaises(ValueError):
            run_lab.summarize(report)
        del report["results"][key]
        with self.assertRaises(ValueError):
            run_lab.summarize(report)
