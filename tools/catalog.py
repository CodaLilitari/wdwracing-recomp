#!/usr/bin/env python3
"""The function catalog for game/WDWRacing.exe, with pcrecomp's own disasm32.

The game is C, without RTTI. The seeds are the code addresses that its data
holds right behind the padding between functions; disasm32's recursive descent
finds the rest. No IDA. About fifteen seconds; skipped when the catalog exists.

    python tools/catalog.py            # -> work/wdwracing.functions.json
    python tools/catalog.py --force    # again

Adapted from sp00nz's Hellbender project (LICENSE-MIT).
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCR = os.environ.get('PCRECOMP', os.path.join(ROOT, '..', 'pcrecomp'))
WORK = os.path.join(ROOT, 'work')
NAME = 'wdwracing'

# What MSVC pads between functions with, or the ret of the function before.
PADS = (b'\x8d\x49\x00', b'\x8d\xa4\x24\x00\x00\x00\x00', b'\x8d\x9b\x00\x00\x00\x00', b'\x8d\x64\x24\x00',
        b'\x8b\xc0', b'\xcc', b'\x90', b'\xc3')


def padded_pointers(exe):
    """Code addresses in data that start right behind padding: tables of handlers and callbacks."""
    import pefile
    pe = pefile.PE(exe, fast_load=True)
    base, img = pe.OPTIONAL_HEADER.ImageBase, pe.get_memory_mapped_image()
    code = [(base + x.VirtualAddress, base + x.VirtualAddress + x.Misc_VirtualSize)
            for x in pe.sections if x.Characteristics & 0x20000000]
    out = set()
    for x in pe.sections:
        if x.Characteristics & 0x20000000:
            continue
        lo = x.VirtualAddress
        for o in range(lo, lo + min(x.SizeOfRawData, x.Misc_VirtualSize) - 3, 4):
            v = int.from_bytes(img[o:o + 4], 'little')
            if any(a <= v < b for a, b in code) and img[v - base - 8:v - base].endswith(PADS):
                out.add(v)
    return sorted(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--exe', default=os.path.join(ROOT, 'game', 'WDWRacing.exe'))
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    disasm = os.path.join(PCR, 'tools', 'disasm', 'disasm32.py')
    if not os.path.exists(disasm):
        sys.exit('no pcrecomp at %s (clone it beside this folder, or set PCRECOMP)' % PCR)
    if not os.path.exists(a.exe):
        sys.exit('no %s: copy your own game folder to game/ (docs/building.md)' % a.exe)
    cat = os.path.join(WORK, NAME + '.functions.json')
    if os.path.exists(cat) and not a.force:
        print('catalog already there (--force makes it again)')
        return 0
    os.makedirs(WORK, exist_ok=True)
    seeds, logp = os.path.join(WORK, NAME + '.seeds.json'), os.path.join(WORK, NAME + '.catalog.log')
    found = padded_pointers(a.exe)
    with open(seeds, 'w') as f:
        json.dump(found, f)
    print('%d seeds from the data' % len(found))
    with open(logp, 'w') as log:
        if subprocess.run([sys.executable, disasm, a.exe, '-o', cat, '--seed-functions', seeds],
                          stdout=log, stderr=subprocess.STDOUT).returncode:
            print('disasm32 failed, see %s' % logp)
            return 1
    for line in open(logp):
        if 'Functions:' in line or 'coverage' in line:
            print(line.strip())
    return 0


if __name__ == '__main__':
    sys.exit(main())
