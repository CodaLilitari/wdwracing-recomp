"""Use matching, external work folders for the Windows project."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT.parent / "wdwracing-work"
EXE = Path(os.environ.get("WDW_EXE", ROOT / "game/WDWRacing.exe")).resolve()
WORK = Path(os.environ.get("WDW_WORK", PRIVATE / "catalog")).resolve()
GEN = Path(os.environ.get("WDW_GEN", PRIVATE / "gen")).resolve()
PCR = Path(os.environ.get("PCRECOMP", ROOT.parent / "pcrecomp")).resolve()
CATALOG = WORK / "wdwracing.functions.json"
RECEIPT = WORK / "wdwracing.catalog-inputs.json"
LIFT = GEN / "wdwracing.lift-inputs.json"


def generated_dir(folder):
    path = Path(folder).resolve()
    if any(p.name.lower() == ".git" or os.path.lexists(p / ".git") for p in (path, *path.parents)):
        raise ValueError(f"choose an output directory outside Git for {path}")
    return path


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_receipt(path, data):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
        json.dump(data, out, indent=2, sort_keys=True)
        out.write("\n")
    Path(out.name).replace(path)


def _sources(paths):
    return {name: digest(PCR / "tools" / name) for name in paths}


def catalog_inputs(exe):
    return {"exe_sha256": digest(exe), "catalog_script_sha256": digest(ROOT / "tools/catalog.py"),
            "toolkit": _sources(("disasm/disasm32.py", "pe/pe_analyze.py")), "catalog_sha256": digest(CATALOG)}


def require_catalog(exe):
    if not CATALOG.is_file() or not RECEIPT.is_file() or json.loads(RECEIPT.read_text()) != catalog_inputs(exe):
        raise ValueError("missing or stale catalog. Run tools/catalog.py --force with the selected executable")


def lift_inputs(exe):
    files = sorted(p for p in GEN.glob("wdwracing/recomp_*") if p.suffix in {".c", ".h"})
    if not any(p.match("recomp_0*.c") for p in files):
        raise ValueError("no generated chunks. Choose a fresh WDW_GEN and run run_lift.py")
    files.extend((GEN / "recomp_funcs.h", GEN / "recomp_dispatch.c"))
    if any(p.is_symlink() or p.resolve() != p for p in files):
        raise ValueError("linked C output. Choose a real WDW_GEN directory")
    return {"catalog": catalog_inputs(exe), "lift_script_sha256": digest(ROOT / "run_lift.py"),
            "toolkit": _sources(("lift/drive32.py", "lift/generate.py", "lift/lift32.py", "lift/lift32_sse.py",
                                 "lift/eh32.py")),
            "generated_sha256": {p.relative_to(GEN).as_posix(): digest(p) for p in files}}


def require_lift(exe):
    require_catalog(exe)
    if not LIFT.is_file() or json.loads(LIFT.read_text()) != lift_inputs(exe):
        raise ValueError("missing or stale C output. Choose a fresh WDW_GEN and run run_lift.py")


def check_destination(exe):
    """Refuse to replace unverified work. drive32 recreates its output folder."""
    generated_dir(GEN)
    target = GEN / "wdwracing"
    if target.is_symlink() or target.resolve() != target or (target.exists() and not target.is_dir()):
        raise ValueError("choose a real directory under WDW_GEN")
    if any(os.path.lexists(p) for p in (target, GEN / "recomp_funcs.h", GEN / "recomp_dispatch.c", LIFT)):
        require_lift(exe)
        expected = set(lift_inputs(exe)["generated_sha256"])
        if any(p.is_symlink() or p.is_dir() or p.relative_to(GEN).as_posix() not in expected
               for p in target.iterdir()):
            raise ValueError("other files under WDW_GEN/wdwracing. Choose a new WDW_GEN directory")
