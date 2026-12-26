"""Synthetic fixtures only. No compiler, disc, Unicorn or toolkit needed."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import native_lab
import race_lab as lab


class Fake:
    FN_LEN = 0x10000
    FN_SCRATCH = 0x10000000
    FN_STACK = 0x20000000
    FN_ESP = FN_STACK + 0x8000
    FN_RET = 0x30000F00


class Fixtures(unittest.TestCase):
    def setUp(self):
        self.base = 0x400000
        self.data = bytes(0x95000)
        self.row = dict(heap=bytes(Fake.FN_LEN), stack=bytes(Fake.FN_LEN), depth=0)

    def test_voice_and_counters(self):
        image = lab.image_state(Fake, self.base, self.data)
        self.assertEqual([image[0x767A4 + i * 336] for i in range(1, 5)], [1, 0, 1, 0])
        self.assertEqual(self.data, bytes(len(self.data)))
        self.assertRaises(ValueError, lab.image_state, Fake, 0x500000, self.data)
        for i, result in [(0, 0), (1, 0), (5, 4), (7, 0xFFFFFFFF), (8, 0x7FFFFFFE)]:
            case, want = lab.fixture(Fake, 0x4478F0, i, self.row)
            self.assertEqual(want[(Fake.FN_SCRATCH + 0xA004, 4)], result)
            self.assertEqual(int.from_bytes(case["stack"][0x8008:0x800C], "little"), Fake.FN_SCRATCH + 0xA000)

    def test_all_cases_bounded(self):
        checks = 0
        for va in {**lab.SYSTEMS, **lab.PROBES}:
            for i in range(len(lab.VALUES)):
                sample, expected = lab.fixture(Fake, va, i, self.row)
                self.assertEqual(len(sample["heap"]), Fake.FN_LEN)
                self.assertEqual(len(sample["stack"]), Fake.FN_LEN)
                checks += len(expected)
        self.assertEqual(checks, 384)
        self.assertEqual(self.row["heap"], bytes(Fake.FN_LEN))
        self.assertRaises(ValueError, lab.put, bytearray(2), 1, 2, 2)
        self.assertRaises(ValueError, lab.put, bytearray(2), -2, 1, 2)
        self.assertRaises(ValueError, lab.fixture, Fake, 0x400000, 1, self.row)

    def test_partial_writes_and_private_image(self):
        original = bytearray(self.row["heap"])
        lab.put(original, 40, 0x11223344)
        expected = {(Fake.FN_SCRATCH + 40, 4): 0x11220044, "eax": 1}
        result = {"stop": Fake.FN_RET, "regs": {"eax": 1}, "mem": {Fake.FN_SCRATCH + 41: 0}}
        before = dict(self.row, heap=bytes(original))
        self.assertEqual(lab.field_failures(Fake, result, self.base, self.data, before, expected), [])
        result["mem"].clear()
        self.assertEqual(lab.field_failures(Fake, result, self.base, self.data, before, expected), ["field@10000028"])
        result["stop"] = "fault"
        self.assertEqual(lab.field_failures(Fake, result, self.base, self.data, before, expected), ["return"])

    def test_oracle_can_reject_matching_outputs(self):
        rows = {f"{va:08X}": dict(cases=12, matched=12, skipped=0, different=0, output_errors=[])
                for va in lab.SYSTEMS}
        report = dict(suite="systems", results=rows)
        self.assertTrue(lab.success(report))
        rows["00407900"]["output_errors"].append("camera")
        self.assertFalse(lab.success(report))
        rows["00407900"]["output_errors"].clear()
        rows["00407900"]["different"] = 1
        self.assertFalse(lab.success(report))
        del rows["00407900"]
        self.assertFalse(lab.success(report))

    def test_host_requires_exact_counts(self):
        good = "WDW native32 entries=2566 calls=180 checks=528 failed=0\n"
        self.assertEqual(native_lab.measurements(good)["checks"], 528)
        for bad in ("", good * 2, good.replace("528", "524"), good.replace("failed=0", "failed=1")):
            self.assertRaises(ValueError, native_lab.measurements, bad)
