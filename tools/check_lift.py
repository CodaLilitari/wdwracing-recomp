#!/usr/bin/env python3
"""Compile the lifted C and compare lifted functions with an emulated CPU. No game is run.

    python tools/check_lift.py             # gcc -m32 on every file, then 60 leaf functions
    python tools/check_lift.py --count 200

The checker uses pcrecomp's difftest harness (unicorn, capstone and a C compiler).
Aliases are reported separately. Skipped inputs are never credited as matches.
A partial comparison, difference or missing result returns a nonzero status.
"""
import argparse
import glob
import json
import os
import random
import re
import subprocess
import sys
import tempfile

import wdw_inputs as wi

PCR, WORK, GEN = str(wi.PCR), str(wi.WORK), str(wi.GEN)
FLAGS = ['-m32', '-O0', '-w', '-fwrapv', '-std=gnu11', '-DRECOMP_FLAT_MEMORY', '-DRECOMP_LOCAL_REGS',
         '-DRECOMP_RETADDR=0u', '-I' + GEN, '-I' + os.path.join(PCR, 'runtime', 'recomp32'),
         '-I' + os.path.join(PCR, 'runtime')]


def compile_all():
    files = sorted(glob.glob(os.path.join(GEN, 'wdwracing', 'recomp_0*.c'))) + [os.path.join(GEN, 'recomp_dispatch.c')]
    if len(files) < 2:
        sys.exit('no lifted C: run `python run_lift.py` first')
    with tempfile.TemporaryDirectory() as out:
        def one(path):
            return subprocess.run([os.environ.get('WDW_CC', 'gcc'), *FLAGS, '-c', path, '-o', os.path.join(out, os.path.basename(path) + '.o')],
                                  capture_output=True, text=True, timeout=180)
        results = [one(path) for path in files]
    bad = [(f, r.stderr) for f, r in zip(files, results) if r.returncode]
    for f, err in bad:
        print('FAILED %s\n%s' % (os.path.basename(f), err[:600]))
    print('compiled %d of %d files' % (len(files) - len(bad), len(files)))
    return not bad


def audit_inputs(dt, original, lifted):
    """Count only inputs for which both sides produced a comparable result."""
    match = skipped = 0
    differences = []
    if set(lifted) != set(range(len(original))):
        raise ValueError('harness returned incomplete or unexpected input indices')
    for i, ref in enumerate(original):
        got = lifted[i]
        if ref['stop'] in ('fault', 'hang') and got.get('stop') == 'skip':
            skipped += 1
            continue
        if not isinstance(ref['stop'], int) or not isinstance(got.get('stop'), int):
            differences.append((i, 'stop'))
            continue
        fields = dt.fn_diff(got, ref)
        if fields:
            differences.append((i, fields[0][0]))
        else:
            match += 1
    return match, skipped, differences


def worker(seed, cases, addresses):
    """Use the pinned toolkit's harness directly. Its CLI counts skips as agreements."""
    sys.path.insert(0, os.path.join(PCR, 'tools', 'lift'))
    import difftest as dt
    folder = os.path.join(GEN, 'wdwracing')
    bodies = dt.gen_bodies(folder)
    base, img = dt.pe_image(str(wi.EXE))
    inputs = dt.fn_cases(seed, cases)
    header = os.path.join(folder, 'recomp_funcs.h')
    for va in addresses:
        body = bodies[va]
        insns = dt.body_insns(body)
        real = [dt.uc_function(base, img, va, insns, case) for case in inputs]
        with tempfile.TemporaryDirectory(prefix='wdw-compare-') as tmp:
            exe = dt.build_harness(body, 'sub_%08X' % va, tmp, ['RECOMP_LOCAL_REGS'],
                                   header if os.path.isfile(header) else None, base, len(img))
            results = dt.run_harness(exe, tmp, img, inputs, [r['stop'] in ('fault', 'hang') for r in real])
        matched, skipped, diffs = audit_inputs(dt, real, results)
        if diffs:
            print('DIFF sub_%08X first differing inputs/fields: %s' % (va, diffs[:3]))
        print('RESULT %08X %d %d %d' % (va, matched, len(diffs), skipped), flush=True)


def alias_entries(folder):
    """Only exact, one-line alternate entries are outside the body comparator."""
    pattern = re.compile(r'^void sub_([0-9A-F]{8})\(void\) \{ g_alias_entry = 0x\1u; sub_([0-9A-F]{8})\(\); \}$')
    out = {}
    for filename in sorted(glob.glob(os.path.join(folder, 'recomp_*.c'))):
        with open(filename, encoding='utf-8') as source:
            for line in source:
                m = pattern.fullmatch(line.rstrip('\r\n'))
                if m:
                    out[int(m[1], 16)] = int(m[2], 16)
    return out


def check_reports(run, expected, cases):
    """Refuse failed workers, missing, extra or repeated bodies, differences and untested inputs."""
    seen = {}
    valid = run.returncode == 0
    if not valid:
        print('comparison worker exit %s: %s' % (run.returncode, run.stderr[-600:]))
    for line in run.stdout.splitlines():
        if line.startswith('DIFF '):
            print(line)
            valid = False
            continue
        if not line.startswith('RESULT'):
            continue
        m = re.fullmatch(r'RESULT ([0-9A-F]{8}) (\d+) (\d+) (\d+)', line)
        if not m:
            valid = False
            print('malformed result: ' + line[:120])
            continue
        va, row = int(m[1], 16), tuple(map(int, m.groups()[1:]))
        if va in seen or va not in expected or sum(row) != cases:
            print('invalid count, duplicate or unexpected result: ' + line)
            valid = False
            continue
        seen[va] = row
        if row != (cases, 0, 0):
            print('sub_%08X: %d match, %d differ, %d skipped' % (va, *row))
    absent = set(expected) - set(seen)
    if absent:
        print('missing: ' + ', '.join('%08X' % va for va in sorted(absent)))
    full = sum(row == (cases, 0, 0) for row in seen.values())
    partial = sum(m > 0 and d == 0 and s > 0 for m, d, s in seen.values())
    zero = sum(s == cases for m, d, s in seen.values())
    differ = sum(d > 0 for m, d, s in seen.values())
    print('%d bodies: %d complete, %d partial, %d differ, %d entirely skipped, %d missing' %
          (len(expected), full, partial, differ, zero, len(absent)))
    print('inputs: %d matched, %d differed, %d skipped' %
          tuple(sum(row[i] for row in seen.values()) for i in range(3)))
    return valid and bool(expected) and cases > 0 and full == len(expected)


def compare(count, seed, cases):
    with open(os.path.join(WORK, 'wdwracing.functions.json')) as f:
        functions = json.load(f)['functions']
    leaves = [f['address'] for f in functions if f['entry_kind'] == 'start' and not f['is_thunk']
              and 8 <= f['num_instructions'] <= 400 and not f['calls_to']]
    if not leaves or count <= 0 or cases <= 0:
        return False
    picked = random.Random(seed).sample(leaves, min(count, len(leaves)))
    aliases = alias_entries(os.path.join(GEN, 'wdwracing'))
    bodies = [va for va in picked if va not in aliases]
    print('%d selected, %d bodies, %d aliases excluded' % (len(picked), len(bodies), len(picked) - len(bodies)))
    for va in picked:
        if va in aliases:
            print('alias %08X -> %08X' % (va, aliases[va]))
    if not bodies or len(set(bodies)) != len(bodies):
        return False
    run = subprocess.run([sys.executable, '-B', os.path.abspath(__file__), '--audit-worker',
                          '--seed', str(seed), '--cases', str(cases), *map(str, bodies)],
                         capture_output=True, text=True, timeout=max(120, 35 * len(bodies)))
    return check_reports(run, set(bodies), cases)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--count', type=int, default=60)
    ap.add_argument('--cases', type=int, default=50, help='inputs for each function')
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--audit-worker', action='store_true', help=argparse.SUPPRESS)
    ap.add_argument('addresses', nargs='*', type=int, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.count < 1 or a.cases < 1:
        ap.error('count and cases must be positive')
    if a.audit_worker:
        worker(a.seed, a.cases, a.addresses)
        return 0
    if a.addresses:
        ap.error('unexpected positional arguments')
    wi.require_lift(wi.EXE)
    return 0 if compile_all() and compare(a.count, a.seed, a.cases) else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit('check_lift: %s' % exc)
