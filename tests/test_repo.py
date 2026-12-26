"""What must hold for the repository itself: no game files, no lifted C, no dead links."""

import csv
from functools import lru_cache
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME_EXTENSIONS = {".exe", ".dll", ".iso", ".pkr", ".rpl", ".sd3", ".dat", ".dfx", ".vd3", ".zip", ".7z", ".bin"}


@lru_cache(maxsize=1)
def tracked():
    listed = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True, check=True, timeout=30)
    return listed.stdout.splitlines()


class Repository(unittest.TestCase):
    def test_tracker_matches_the_input(self):
        import json
        raw = (ROOT / ".recomp.json").read_bytes()
        self.assertLess(len(raw), 8192)
        manifest = json.loads(raw.decode("utf-8"))
        self.assertEqual(manifest["$schema"], "https://recomp.fyi/schema/v1.json")
        self.assertEqual(manifest["wikidata"], "Q7963953")
        self.assertEqual(manifest["system"], "PC (Windows)")
        self.assertEqual(manifest["toolchain"], "pcrecomp")
        self.assertIn("Windows", manifest["targets"])
        self.assertEqual(manifest["type"], "recomp")

    def test_no_game_files_and_no_lifted_code(self):
        self.assertTrue(tracked())
        for path in tracked():
            with self.subTest(path=path):
                self.assertNotIn(Path(path).suffix.lower(), GAME_EXTENSIONS)
                self.assertFalse(path.startswith(("game/", "work/", "src/recomp/")))
                if not path.startswith("docs/screenshots/"):
                    data = (ROOT / path).read_bytes()
                    self.assertLess(len(data), 300_000)
                    self.assertNotIn(b"\0", data, "a binary file outside docs/screenshots")
                    self.assertIsNone(re.search(rb"^void sub_[0-9A-F]{8}\(void\) \{", data, re.M), "lifted code")

    def test_links_lead_somewhere(self):
        for path in tracked():
            if not path.endswith(".md"):
                continue
            for target in re.findall(r"\]\(([^)\s]+)\)", (ROOT / path).read_text(encoding="utf-8")):
                if "://" in target or target.startswith("#"):
                    continue
                name, _, heading = target.partition("#")
                with self.subTest(page=path, link=target):
                    page = (ROOT / path).parent / name
                    self.assertTrue(page.exists())
                    if heading:
                        found = re.findall(r"^#+ (.+)$", page.read_text(encoding="utf-8"), re.M)
                        self.assertIn(heading, [re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in found])

    def test_symbols_are_well_formed(self):
        with open(ROOT / "symbols/wdwracing-uk.csv", encoding="utf-8", newline="") as file:
            rows = list(csv.DictReader(line for line in file if not line.startswith("#")))
        addresses = [int(row["address"], 16) for row in rows]
        self.assertEqual(len(addresses), len(set(addresses)))
        for row, address in zip(rows, addresses):
            self.assertTrue(row["name"])
            self.assertTrue(0x401000 <= address < 0x48F038, row["address"])


if __name__ == "__main__":
    unittest.main()
