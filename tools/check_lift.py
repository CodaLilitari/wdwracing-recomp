#!/usr/bin/env python3
"""Compile the lifted C and compare lifted functions with an emulated CPU. No game is run.

    python tools/check_lift.py             # gcc -m32 on every file, then 60 leaf functions
    python tools/check_lift.py --count 200

The comparison is pcrecomp's tools/lift/difftest.py (needs unicorn, capstone and a 32-bit gcc).
It says nothing and exits with 0 when it is given a folder without recomp_*.c, so this script
counts the functions it reports.
"""
import argparse
import glob
import json
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCR = os.path.abspath(os.environ.get('PCRECOMP', os.path.join(ROOT, '..', 'pcrecomp')))
GEN = os.path.join(ROOT, 'src', 'recomp', 'gen')
FLAGS = ['-m32', '-O0', '-w', '-fwrapv', '-std=gnu11', '-DRECOMP_FLAT_MEMORY', '-DRECOMP_LOCAL_REGS',
         '-DRECOMP_RETADDR=0u', '-I' + GEN, '-I' + os.path.join(PCR, 'runtime', 'recomp32'),
         '-I' + os.path.join(PCR, 'runtime')]


def compile_all():
    files = sorted(glob.glob(os.path.join(GEN, 'wdwracing', 'recomp_0*.c'))) + [os.path.join(GEN, 'recomp_dispatch.c')]
    if len(files) < 2:
        sys.exit('no lifted C: run `python run_lift.py` first')
    with tempfile.TemporaryDirectory() as out:
        def one(path):
            return subprocess.run(['gcc', *FLAGS, '-c', path, '-o', os.path.join(out, os.path.basename(path) + '.o')],
                                  capture_output=True, text=True)
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            results = list(pool.map(one, files))
    bad = [(f, r.stderr) for f, r in zip(files, results) if r.returncode]
    for f, err in bad:
        print('FAILED %s\n%s' % (os.path.basename(f), err[:600]))
    print('compiled %d of %d files' % (len(files) - len(bad), len(files)))
    return not bad


def compare(count, seed, cases):
    functions = json.load(open(os.path.join(ROOT, 'work', 'wdwracing.functions.json')))['functions']
    leaves = [f['address'] for f in functions if f['entry_kind'] == 'start' and not f['is_thunk']
              and 8 <= f['num_instructions'] <= 400 and not f['calls_to']]
    picked = random.Random(seed).sample(leaves, min(count, len(leaves)))
    run = subprocess.run([sys.executable, os.path.join(PCR, 'tools', 'lift', 'difftest.py'), '-v', '--seed', str(seed),
                          '--cases', str(cases), '--pe', os.path.join(ROOT, 'game', 'WDWRacing.exe'),
                          '--gen', os.path.join(GEN, 'wdwracing'), *('%08X' % a for a in picked)],
                         capture_output=True, text=True)
    lines = run.stdout.splitlines()
    same = [x for x in lines if x.startswith('ok ')]
    differ = [x for x in lines if x.startswith('DIFF')]
    for x in differ:
        print(x)
    print('%d functions picked: %d match, %d differ, %d not reported' %
          (len(picked), len(same), len(differ), len(picked) - len(same) - len(differ)))
    if not same:
        print(run.stdout[-500:] + run.stderr[-500:])
    return bool(same)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--count', type=int, default=60)
    ap.add_argument('--cases', type=int, default=50, help='inputs for each function')
    ap.add_argument('--seed', type=int, default=7)
    a = ap.parse_args()
    return 0 if compile_all() and compare(a.count, a.seed, a.cases) else 1


if __name__ == '__main__':
    sys.exit(main())
