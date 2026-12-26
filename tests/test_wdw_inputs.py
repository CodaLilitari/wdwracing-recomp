"""Small synthetic receipts only, with no dependency on PC game files."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import wdw_inputs as wi  # noqa: E402


class Inputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        work = base / "catalog"
        gen = base / "gen"
        mock = patch.multiple(wi, ROOT=base / "repo", PCR=base / "pcrecomp", WORK=work, GEN=gen,
                              CATALOG=work / "functions.json", RECEIPT=work / "input.json",
                              LIFT=gen / "input.json", EXE=base / "example.exe")
        mock.start()
        self.addCleanup(mock.stop)
        self.chunk = wi.GEN / "wdwracing/recomp_0000.c"
        self.sources = [wi.EXE, wi.CATALOG, wi.ROOT / "tools/catalog.py", wi.ROOT / "run_lift.py",
                        wi.GEN / "recomp_dispatch.c", wi.GEN / "recomp_funcs.h", self.chunk]
        for source in ("pe/pe_analyze.py", "disasm/disasm32.py", "lift/drive32.py", "lift/eh32.py",
                       "lift/lift32.py", "lift/lift32_sse.py", "lift/generate.py"):
            self.sources.append(wi.PCR / "tools" / source)
        for path in self.sources:
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text("fixture")
        wi.write_receipt(wi.RECEIPT, wi.catalog_inputs(wi.EXE))
        wi.write_receipt(wi.LIFT, wi.lift_inputs(wi.EXE))

    def test_every_input_and_output_is_checked(self):
        wi.require_lift(wi.EXE)
        for path in self.sources:
            with self.subTest(source=path):
                path.write_text("changed")
                with self.assertRaises(ValueError):
                    wi.require_lift(wi.EXE)
                path.write_text("fixture")

    def test_missing_and_extra_chunks_are_detected(self):
        self.chunk.unlink()
        with self.assertRaises(ValueError):
            wi.require_lift(wi.EXE)
        self.chunk.write_text("fixture")
        self.chunk.with_name("recomp_0001.c").write_text("new")
        with self.assertRaises(ValueError):
            wi.require_lift(wi.EXE)

    def test_preserve_unrelated_files_and_unverified_work(self):
        wi.check_destination(wi.EXE)
        keep = self.chunk.parent / "keep.txt"
        keep.write_text("notes")
        with self.assertRaises(ValueError):
            wi.check_destination(wi.EXE)
        self.assertEqual(keep.read_text(), "notes")
        keep.unlink()
        wi.LIFT.unlink()
        with self.assertRaises(ValueError):
            wi.check_destination(wi.EXE)

    def test_external_only_for_directories_and_linked_worktrees(self):
        self.assertEqual(wi.generated_dir(wi.GEN), wi.GEN)
        (wi.ROOT / ".git").mkdir()
        with self.assertRaises(ValueError):
            wi.generated_dir(wi.ROOT / "build/out")
        (wi.ROOT / ".git").rmdir()
        (wi.ROOT / ".git").write_text("gitdir: unused")
        with self.assertRaises(ValueError):
            wi.generated_dir(wi.ROOT / "another")
