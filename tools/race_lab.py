#!/usr/bin/env python3
"""Repeatable game-specific PC comparisons using sp00nznet's pcrecomp.

All inputs to the lab are synthetic except for the user's own UK executable and
its local translation. Only numeric summaries and field names leave the harness.
"""
import argparse
import csv
from collections import Counter
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

import wdw_inputs as wi

UK = "78a17285cdd52453e584ba48991f9c9062fde3af39a23639e3d6ca5dcb21e458"
SYSTEMS = {
    0x407900: "camera selection", 0x415F80: "voice channels", 0x421CC0: "gamepad clear",
    0x4268B0: "view selection", 0x426BB0: "page flip", 0x42C240: "ambient light",
    0x447600: "spline start", 0x447620: "spline stop", 0x4477C0: "ordering table limit",
    0x4478F0: "repetition counter", 0x4479B0: "resurrection",
    0x447B30: "hide backdrop", 0x447B50: "show backdrop",
    0x448580: "sky angle", 0x4485A0: "ground angle",
}
PROBES = {0x422040: "indexed product", 0x4537EC: "x87 status", 0x44FB50: "unsigned quotient"}
VALUES = (0, 1, 2, 3, 4, 5, 0xFFFF, 0xFFFFFFFF, 0x7FFFFFFF, 0x80000000, 0x31743BC1, 0xA8760D32)


def u32(value):
    return value & 0xFFFFFFFF


def signed(value, bits):
    sign = 1 << (bits - 1)
    return ((value & (2 * sign - 1)) ^ sign) - sign


def put(data, off, value, width=4):
    if off < 0 or off + width > len(data):
        raise ValueError("fixture outside the supplied buffer")
    data[off:off + width] = (value & ((1 << (width * 8)) - 1)).to_bytes(width, "little")


def image_state(dt, base, image):
    """Set up a private game state pointer and four simulated voice channels."""
    if base != 0x400000 or dt.FN_LEN < 0xC000:
        raise ValueError("unexpected PE base or scratch size")
    mem = bytearray(image)
    put(mem, 0x4697A4 - base, dt.FN_SCRATCH)
    put(mem, 0x4805A0 - base, 2)
    for channel in range(1, 5):
        put(mem, 0x4767A4 + channel * 0x150 - base, channel & 1)
    return bytes(mem)


def fixture(dt, va, i, template):
    """Return a fresh, bounded state plus expected fields for each independent check."""
    v = VALUES[i]
    h = dt.FN_SCRATCH
    heap = bytearray(template["heap"])
    stack = bytearray(template["stack"])
    row = dict(template)
    args = [h, h + 0xA000]
    expected = {}
    # The second argument of signal handlers is a two-word command.
    def word(offset, value):
        put(heap, offset, value)
    def want(addr, value, width=4):
        expected[(addr, width)] = value & ((1 << (8 * width)) - 1)
    if va == 0x407900:
        args[0] = v
        expected["eax"] = 0x48D0A0 if v else 0x48CE80
    elif va == 0x415F80:
        args[0] = v
        expected["eax"] = int(v in (1, 3))
    elif va == 0x421CC0:
        for off in (0x8A60, 0x8A88):
            word(off, v ^ off)
            want(h + off, 0)
    elif va == 0x4268B0:
        view, page, size = i % 2, (i // 2) % 2, 64 + 32 * i
        args[0] = view
        word(0x8A4C, page)
        word(0x28, size)
        word(0x3C, h + 0x1000)
        want(0x4805A4, view)
        want(h + 0x38, h + 0x1400 + 8 * (size + 128) * (2 * page + view))
    elif va == 0x426BB0:
        word(0x8A4C, i % 2)
        want(h + 0x8A4C, 1 - i % 2)
    elif va == 0x42C240:
        word(4, h + 0xA000)
        word(0xA000, v)
        for j, addr in enumerate((0x481400, 0x481D78, 0x481D6C)):
            want(addr, ((v >> (8 * j)) & 254) * 8)
        want(0x48B930, v)
    elif va in (0x447600, 0x447620):
        word(0xA004, h + 0xA100)
        word(0xA120, h + 0xA200 if i else 0)
        word(0xA210, v)
        flag = 0x2000000
        want(h + 0xA210, (v | flag if va == 0x447600 else v & ~flag) if i else v)
        expected["eax"] = 2
    elif va == 0x4477C0:
        word(0xA004, v)
        word(0x2C, i % 4)
        word(0x60, h + 0xA400)
        word(0xA500, 256)
        want(h + 0x28, min(256, signed(v, 32) >> (i % 4)))
        expected["eax"] = 2
    elif va == 0x4478F0:
        word(0xA004, v)
        positive = signed(v, 32) > 0
        want(h + 0xA004, v - 1 if positive else v)
        expected["eax"] = 2 if positive else 0
    elif va == 0x4479B0:
        word(0xA004, h + 0xA100)
        word(0xA118, v)
        want(h + 0xA118, v & ~16)
        expected["eax"] = 2
    elif va in (0x447B30, 0x447B50):
        word(0x9060, v)
        want(h + 0x9060, int(va == 0x447B30))
        expected["eax"] = 1
    elif va in (0x448580, 0x4485A0):
        word(0xA004, v)
        want(h + (0x9088 if va == 0x448580 else 0x908C), v)
        expected["eax"] = 2
    elif va == 0x422040:
        # A linked record with one table entry. No game names assumed.
        word(0x1C, h + 0xA100)
        put(heap, 0xA2, 0, 2)
        word(0xA110, h + 0xA200)
        word(0xA200, h + 0xA300)
        word(0xA31C, h + 0xA400 if i else 0)
        word(0xA408, 7)
        put(heap, 0xA40C, 113 * i, 2)
        put(heap, 0x9E, 0x5555, 2)
        args[1] = v
        want(h + 0x9E, 113 * i * min(6, max(0, signed(v, 16))) if i else 0x5555, 2)
    elif va == 0x4537EC:
        # The status word depends on how each implementation models the FPU.
        args = []
        row["depth"] = i % 2
    elif va == 0x44FB50:
        # Exercise the ordinary unsigned quotient separately from the zero-divisor probe.
        dividend = (v << 32) | VALUES[-1 - i]
        divisor = (1, 2, 3, 0xFFFFFFFF, 0x100000001, 0x7FFFFFFFFFFFFFFF)[i % 6]
        args = [u32(dividend), dividend >> 32, u32(divisor), divisor >> 32]
        expected.update(eax=u32(dividend // divisor), edx=(dividend // divisor) >> 32)
    else:
        raise ValueError(f"unregistered address {va:08X}")
    for n, arg in enumerate(args):
        put(stack, dt.FN_ESP - dt.FN_STACK + 4 * (n + 1), arg)
    row.update(stack=bytes(stack), heap=bytes(heap))
    return row, expected


def field_failures(dt, result, base, image, case, expected):
    """Reconstruct sparse writes over the actual initial bytes, including zero bytes."""
    if result.get("stop") != dt.FN_RET:
        return ["return"]
    errors = []
    for key, want in expected.items():
        if isinstance(key, str):
            got = result["regs"][key]
            name = key
        else:
            addr, width = key
            offset, buf = ((dt.FN_SCRATCH, case["heap"]) if addr >= dt.FN_SCRATCH else (base, image))
            raw = bytes(result["mem"].get(addr + i, buf[addr + i - offset]) for i in range(width))
            got = int.from_bytes(raw, "little")
            name = f"field@{addr:08X}"
        if got != want:
            errors.append(name)
    return errors


def run_body(dt, base, image, va, body, cases, expectations):
    import check_lift
    instructions = dt.body_insns(body)
    if va not in instructions or len(cases) != len(expectations) or not cases:
        raise ValueError(f"missing code or fixtures for {va:08X}")
    reference = [dt.uc_function(base, image, va, instructions, c) for c in cases]
    with tempfile.TemporaryDirectory(prefix="wdw-system-") as tmp:
        exe = dt.build_harness(body, f"sub_{va:08X}", tmp, ["RECOMP_LOCAL_REGS"],
                               None, base, len(image))
        lifted = dt.run_harness(exe, tmp, image, cases, [r["stop"] in ("fault", "hang") for r in reference])
    matches, skipped, diffs = check_lift.audit_inputs(dt, reference, lifted)
    bad, mismatches = [], Counter()
    for i, ref in enumerate(reference):
        for side, output in (("original", ref), ("lift", lifted[i])):
            errors = field_failures(dt, output, base, image, cases[i], expectations[i])
            if errors:
                bad.append({"case": i, "side": side, "fields": errors})
        if isinstance(ref["stop"], int) and isinstance(lifted[i].get("stop"), int):
            mismatches.update(name for name, *_ in dt.fn_diff(lifted[i], ref))
    return {"cases": len(cases), "matched": matches, "skipped": skipped, "different": len(diffs),
            "fields": dict(mismatches), "output_checks": sum(map(len, expectations)),
            "output_errors": bad, "different_indices": [i for i, _ in diffs]}


def run(suite):
    wi.require_lift(wi.EXE)
    if wi.digest(wi.EXE) != UK:
        raise ValueError("the system fixtures require the UK build")
    sys.path.insert(0, str(wi.PCR / "tools/lift"))
    import difftest as dt
    base, image = dt.pe_image(str(wi.EXE))
    image = image_state(dt, base, image)
    bodies = dt.gen_bodies(str(wi.GEN / "wdwracing"))
    with (wi.ROOT / "symbols/wdwracing-uk.csv").open(encoding="utf-8", newline="") as src:
        names = {int(d["address"], 16): d["name"] for d in csv.DictReader(s for s in src if not s.startswith("#"))}
    templates = dt.fn_cases(7, len(VALUES))
    systems = {"systems": SYSTEMS, "probes": PROBES, "all": {**SYSTEMS, **PROBES}}[suite]
    rows = {}
    for va, purpose in systems.items():
        if va not in bodies:
            raise ValueError(f"no translated body for {va:08X}")
        tests = [fixture(dt, va, i, case) for i, case in enumerate(templates)]
        result = run_body(dt, base, image, va, bodies[va], *zip(*tests))
        rows[f"{va:08X}"] = dict(purpose=purpose, symbol=names.get(va), **result)
        print(f"{va:08X} {purpose:24s} {result['matched']}/{result['cases']} strict, "
              f"{result['skipped']} skipped, {len(result['output_errors'])} output errors "
              f"{result['fields']}", flush=True)
    return {"schema": 1, "suite": suite, "seed": 7, "exe_sha256": UK,
            "lift_receipt_sha256": wi.digest(wi.LIFT), "comparator_sha256": wi.digest(Path(dt.__file__)),
            "results": rows}


def success(report):
    wanted = {"systems": SYSTEMS, "probes": PROBES, "all": {**SYSTEMS, **PROBES}}[report["suite"]]
    rows = report["results"]
    return (set(rows) == {f"{va:08X}" for va in wanted}
            and all(r["matched"] == r["cases"] == len(VALUES) and not r["skipped"]
                    and not r["different"] and not r["output_errors"] for r in rows.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("systems", "probes", "all"), default="systems")
    parser.add_argument("--report", type=Path, help="new JSON file outside any Git checkout")
    args = parser.parse_args()
    if args.report:
        folder = wi.generated_dir(args.report.parent)
        if args.report.suffix.lower() != ".json" or os.path.lexists(args.report):
            parser.error("choose a new .json file")
        folder.mkdir(parents=True, exist_ok=True)
    report = run(args.suite)
    if args.report:
        with args.report.open("x", encoding="utf-8") as out:
            json.dump(report, out, indent=2, sort_keys=True)
            out.write("\n")
    return 0 if success(report) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"race_lab: {exc}")
