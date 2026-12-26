"""Inspect the UK disc without installing, mounting, launching or changing it."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import sys

import wdw_inputs as wi
from race_lab import UK

DISC = "414dde0c9dd7b81de990f2dc6863dd9ecbfdd7dbd5e55d8ecd4558e06e9af3e3"
SIZE = 605708288


def read_at(stream, address, count):
    if address < 0 or count < 0 or count > 1048576 or address + count > SIZE:
        raise ValueError("Invalid disc range")
    stream.seek(address)
    data = stream.read(count)
    if len(data) != count:
        raise ValueError("Incomplete disc read")
    return data


def contents(stream):
    volume = read_at(stream, 16 * 2048, 2048)
    if volume[:6] != b"\x01CD001" or struct.unpack_from("<H", volume, 128)[0] != 2048:
        raise ValueError("Expected the UK ISO 9660 volume")
    files, seen = {}, set()

    def walk(row, prefix):
        lba, n = struct.unpack_from("<I4xI", row, 2)
        if lba in seen or len(seen) >= 128:
            raise ValueError("Unexpected directory tree")
        seen.add(lba)
        block = read_at(stream, 2048 * lba, n)
        pos = 0
        while pos < n:
            length = block[pos]
            if not length:
                pos += 2048 - pos % 2048
                continue
            item = block[pos:pos + length]
            if len(item) != length or length < 34 or item[32] > length - 33:
                raise ValueError("Truncated directory record")
            pos += length
            name = item[33:33 + item[32]]
            if name in (b"\x00", b"\x01"):
                continue
            key = prefix + name.split(b";")[0].decode("ascii").upper()
            if item[25] & 2:
                walk(item, key + "/")
            else:
                addr, size = struct.unpack_from("<I4xI", item, 2)
                if key in files or addr * 2048 + size > SIZE:
                    raise ValueError("Unexpected disc layout")
                files[key] = (addr * 2048, size)

    walk(volume[156:190], "")
    return files


def bank(stream, addr, size):
    count, = struct.unpack("<I", read_at(stream, addr, 4))
    if count > 4096:
        raise ValueError("Unexpected audio slot count")
    formats = Counter()
    offset = 4
    for _ in range(count):
        if offset + 22 > size:
            raise ValueError("Short sound bank")
        code, channels, rate, _, _, bits, _, n = struct.unpack("<HHIIHHHI", read_at(stream, addr + offset, 22))
        offset += 22 + n
        if code == 1:
            formats[f"pcm-{rate}Hz-{channels}ch-{bits}bit"] += 1
        elif code == 0 and not n:
            formats["empty"] += 1
        else:
            raise ValueError("Unknown sound format")
    if offset != size:
        raise ValueError("Unexpected sound bank length")
    return formats


def movie(header):
    lines = header.splitlines()
    if len(lines) < 13 or lines[0] != b"ARMovie" or any(not l.split() for l in lines[4:13]):
        raise ValueError("Invalid RPL header")
    codec, w, h, bpp, fps, audio, rate, channels, depth = [l.split()[0] for l in lines[4:13]]
    return dict(codec=int(codec), width=int(w), height=int(h), rgb_bits=int(bpp), fps=round(float(fps), 2),
                audio_codec=int(audio), hz=int(rate), channels=int(channels), sample_bits=int(depth))


def survey(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or path.stat().st_size != SIZE:
        raise ValueError("Expected a 605,708,288-byte UK image with 2048-byte sectors")
    with path.open("rb") as f:
        h = hashlib.sha256()
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
        if h.hexdigest() != DISC:
            raise ValueError("This image does not match the UK disc")
        files = contents(f)
        exe = read_at(f, *files["SETUP/WDWRAC~1/WDWRAC~1.EXE"])
        if hashlib.sha256(exe).hexdigest() != UK:
            raise ValueError("Unexpected UK executable")
        movies, archives, samples = {}, {}, Counter()
        banks = 0
        for name, (addr, size) in files.items():
            short = name.split("/")[-1]
            if name.endswith(".RPL"):
                movies[short] = movie(read_at(f, addr, min(size, 768)))
            elif name.endswith(".SD3"):
                samples.update(bank(f, addr, size))
                banks += 1
            elif name.endswith(".PKR"):
                magic, version, folders, count = struct.unpack("<4sIII", read_at(f, addr, 16))
                if magic != b"PKR2" or version != 1:
                    raise ValueError("Unexpected archive version")
                archives[short] = dict(folders=folders, entries=count)
    return dict(schema=1, disc_sha256=DISC, exe_sha256=UK, files=len(files), archives=archives,
                movies=movies, sound_banks=banks, slots=sum(samples.values()), formats=dict(samples))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--report", type=Path, help="Write metadata to a new JSON file outside Git")
    a = parser.parse_args()
    result = survey(a.image)
    if a.report:
        if a.report.suffix.lower() != ".json":
            parser.error("use a .json report")
        parent = wi.generated_dir(a.report.parent)
        parent.mkdir(parents=True, exist_ok=True)
        with (parent / a.report.name).open("x", encoding="utf8") as out:
            json.dump(result, out, indent=2, sort_keys=True)
            out.write("\n")
    print(f"Verified UK disc, {result['files']} files. Executable SHA-256 {UK}")
    print(f"{result['sound_banks']} sound banks, {result['slots']} slots, {result['formats'].get('empty', 0)} empty")
    for name, info in result["archives"].items():
        print(f"{name:16} {info['folders']:2} folders, {info['entries']:2} files")
    for name, info in result["movies"].items():
        print(f"{name:16} {info['width']} x {info['height']} at {info['fps']:.2f} fps, "
              f"{info['channels']} channels at {info['hz']} Hz")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, struct.error) as exc:
        sys.exit(f"uk_media: {exc}")
