"""What a Windows program says about itself: 32 or 64 bits, and the libraries it loads at its start."""

import re
import struct
from functools import lru_cache
from pathlib import Path

DIRECT3D = re.compile(r"^d3d(8|9|10|11|12)(?:_\d+|core)?\.dll$", re.I)


def bits(path):
    """32 or 64 from the header of a Windows program, None if it is not one."""
    try:
        with open(path, "rb") as f:
            f.seek(0x3C)
            f.seek(int.from_bytes(f.read(4), "little"))
            head = f.read(6)
    except OSError:
        return None
    return {0x14C: 32, 0x8664: 64}.get(int.from_bytes(head[4:6], "little")) if head[:4] == b"PE\0\0" else None


def imports(path):
    """Names of the libraries in lower case. Empty for a file that is no Windows program, or a packed one."""
    try:
        with open(path, "rb") as f:
            return _imports(f)
    except OSError, struct.error, ValueError:
        return []


def _imports(f):
    def at(offset, form):
        f.seek(offset)
        return struct.unpack(form, f.read(struct.calcsize(form)))

    if at(0, "2s")[0] != b"MZ":
        return []
    pe = at(0x3C, "<I")[0]
    if at(pe, "4s")[0] != b"PE\0\0":
        return []
    count, optional = at(pe + 6, "<H")[0], at(pe + 20, "<H")[0]
    wide = at(pe + 24, "<H")[0] == 0x20B
    sections = [at(pe + 24 + optional + 40 * i + 8, "<IIII") for i in range(count)]

    def place(rva):
        for virtual, start, size, raw in sections:
            if start <= rva < start + max(virtual, size):
                return raw + rva - start
        raise ValueError("outside the file")

    table = at(pe + 24 + (112 if wide else 96) + 8, "<I")[0]
    out, entry = [], place(table) if table else None
    while entry is not None and len(out) < 500:
        name = at(entry + 12, "<I")[0]
        if not name:
            break
        f.seek(place(name))
        out.append(f.read(64).split(b"\0")[0].decode("ascii", "replace").lower())
        entry += 20
    return out


@lru_cache(maxsize=512)
def _direct3d(path, _changed):
    return sorted({int(m[1]) for x in imports(path) if (m := DIRECT3D.match(x))})


def direct3d(path):
    """[9], [11, 12]... Empty when the program does not say: many games pick a version only while they run."""
    try:
        return _direct3d(str(path), Path(path).stat().st_mtime_ns)
    except OSError:
        return []
