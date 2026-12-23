"""The guard against macOS dropping the sound library's memory (native/sound-guard.c), put into the engine.

The engine's start program gets one more library to load. The library is optional for it, so an engine whose guard file
is gone still starts, and an engine that does not take the guard only loses this protection."""

import struct

from . import files
from .macho import HEADER, SEGMENT, X86_64
from .paths import ROOT
from .store import event

GUARD = ROOT / "native/bin/sound-guard.dylib"
LOADER = "Wine/lib/wine/x86_64-unix/wine"
NAME = b"@loader_path/mcgames-sound-guard.dylib"
LOAD_WEAK = 0x80000018


def with_guard(data):
    """The program that also loads the guard; the same data if it already does, None if there is no place for it."""
    try:
        magic, cpu, _, _, count, size, *_ = struct.unpack_from(HEADER, data)
        if magic != 0xFEEDFACF or cpu != X86_64:
            return None
        end, at, first = 32 + size, 32, len(data)
        for _ in range(count):
            kind, length = struct.unpack_from("<II", data, at)
            if kind == LOAD_WEAK and data[at + 24 : at + length].rstrip(b"\0") == NAME:
                return data
            if kind == SEGMENT:
                for i in range(struct.unpack_from("<I", data, at + 64)[0]):
                    offset = struct.unpack_from("<I", data, at + 72 + 80 * i + 48)[0]
                    first = min(first, offset or first)
            at += length
    except struct.error:
        return None
    name = NAME + b"\0" * (8 - len(NAME) % 8)
    command = struct.pack("<IIIIII", LOAD_WEAK, 24 + len(name), 24, 2, 0x10000, 0x10000) + name
    if at != end or end + len(command) > first or any(data[end : end + len(command)]):
        return None
    head = data[:16] + struct.pack("<II", count + 1, size + len(command)) + data[24:end]
    return head + command + data[end + len(command) :]


def protect(libraries, guard=GUARD):
    """True when programs started from now on have the guard. Running ones keep what they started with."""
    loader = libraries / LOADER
    try:
        library, data = guard.read_bytes(), loader.read_bytes()
        new = with_guard(data)
        if new is None:
            return False
        place = loader.with_name(NAME.decode().rpartition("/")[2])
        if not place.exists() or place.read_bytes() != library:
            files.replace(place, library)
        if new != data:
            files.backup(loader)
            files.replace(loader, new)
            event("engine_sound_guard")
        return True
    except OSError as e:
        event("error", action="sound_guard", error=str(e)[:200])
        return False
