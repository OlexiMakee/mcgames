"""Corrections to Whisky's Wine engine, and a copy of the last engine that took them.

A correction finds its place by meaning: the function's name, the library calls in it and their order. The registers and
offsets may differ, so it also fits engines that did not exist when it was written. Code that it does not know is left
alone, and then the copy can come back."""

import os
import plistlib
import re
import shutil
import struct
import subprocess

from . import engine_sound, files
from .macho import MachO
from .paths import DATA, WHISKY_LIBS
from .place import SUPPORT
from .store import event

LIBRARIES = WHISKY_LIBS
WINEMAC = "Wine/lib/wine/x86_64-unix/winemac.so"
VERSION = "WhiskyWineVersion.plist"
KEPT = SUPPORT / "engine/Libraries"

# macdrv_DestroyWindow drops the window's surfaces while it holds the window lock. Another thread that presents
# takes the same two locks in the opposite order, and both wait forever: black screen after GTA V's splash window.
# The end of the function: (A) release the surfaces, free the shape, (B) forget the window, unlock. A goes after B.
LOAD = rb"[\x48\x49]\x8b[\x78-\x7b\x7d-\x7f]."  # mov rdi, [register + offset]
A = LOAD + rb"\x48\x85\xff\x74\x05\xe8(....)" + LOAD + rb"\xe8(....)"
B = rb"\x48\x8b\x3d(....)[\x48\x4c]\x89[\xc6\xce\xd6\xde\xe6\xee\xf6\xfe]\xe8(....)\x48\x8d\x3d(....)\xe8(....)"
AFTER = rb"[\x48\x4c]\x89[\xc7\xcf\xd7\xdf\xe7\xef\xf7\xff]"  # mov rdi, register: the window's record is freed last
CALLS_A, CALLS_B = ["CFRelease", "free"], ["CFDictionaryRemoveValue", "pthread_mutex_unlock"]


def blocks(first, second):
    return re.compile(b"(?P<first>" + first + b")(?P<second>" + second + b")(?=" + AFTER + b")", re.S)


def moved(match, name, by):
    """The same instructions `by` bytes further: addresses are relative to the place, so they change by the opposite."""
    start, end = match.span(name)
    code = bytearray(match[name])
    for g in range(1, match.re.groups + 1):
        at = match.start(g)
        if g not in match.re.groupindex.values() and start <= at < end:
            struct.pack_into("<i", code, at - start, struct.unpack_from("<i", code, at - start)[0] - by)
    return bytes(code)


def calls(program, match, name):
    """Library functions called in this block, in order. Groups after a call instruction are its address."""
    start, end = match.span(name)
    places = [match.start(g) for g in range(1, match.re.groups + 1) if g not in match.re.groupindex.values()]
    return [program.called(p) for p in places if start <= p < end and program.data[p - 1] == 0xE8]


def unlock_first(data):
    """B before A. None if this is not the known code, the same data if it is already corrected."""
    try:
        program = MachO(data)
        span = program.function("macdrv_DestroyWindow")
    except ValueError, struct.error, IndexError:
        return None
    for first, second, names, done in ((B, A, CALLS_B + CALLS_A, True), (A, B, CALLS_A + CALLS_B, False)):
        found = [
            m
            for m in blocks(first, second).finditer(data, *span)
            if calls(program, m, "first") + calls(program, m, "second") == names
        ]
        if len(found) == 1:
            m = found[0]
            if done:
                return data
            return (
                data[: m.start()]
                + moved(m, "second", -len(m["first"]))
                + moved(m, "first", len(m["second"]))
                + data[m.end() :]
            )
    return None


_known = {}  # {(path, time, size): is it corrected}; the window asks often


def corrected(libraries=LIBRARIES):
    path = libraries / WINEMAC
    if not path.exists():
        return False
    s = path.stat()
    key = (str(path), s.st_mtime_ns, s.st_size)
    if key not in _known:
        data = path.read_bytes()
        _known[key] = unlock_first(data) == data
    return _known[key]


def correct(libraries=LIBRARIES):
    """True when the engine has the correction. A running game keeps the old file until it closes."""
    path = libraries / WINEMAC
    if not path.exists():
        return False
    data = path.read_bytes()
    new = unlock_first(data)
    if new is None or new == data:
        return new is not None
    backup = DATA / "backup" / "winemac.so.original"
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, backup)
    tmp = path.with_name("winemac.so.new")
    tmp.write_bytes(new)
    try:
        subprocess.run(["/usr/bin/codesign", "-f", "-s", "-", str(tmp)], check=True, capture_output=True, timeout=30)
        files.replace(path, tmp.read_bytes())
    finally:
        tmp.unlink(missing_ok=True)
    event("engine_corrected", file=path.name)
    return True


# ---- the copy


def stamp(libraries):
    """What tells one engine from another: its version and the two files that McGames changes in it."""
    parts = [libraries / WINEMAC, *sorted(libraries.glob("DXMT/**/d3d11.dll"))]
    with (libraries / VERSION).open("rb") as f:
        return [plistlib.load(f), [(str(p.relative_to(libraries)), p.stat().st_size) for p in parts]]


def clone(source, target):
    """APFS shares the blocks, so the copy of 1.5 GB takes no space until Whisky replaces its own."""
    subprocess.run(["/bin/cp", "-c", "-R", str(source), str(target)], check=True, capture_output=True, timeout=600)


def weight(folder):
    """(files, bytes): the same before and after a copy, unless something was writing into the folder."""
    sizes = [os.lstat(os.path.join(root, f)).st_size for root, _, names in os.walk(folder) for f in names]
    return len(sizes), sum(sizes)


def keep(libraries=LIBRARIES, kept=KEPT):
    """Remember this engine if it is corrected. False when there is nothing new or nothing good to remember."""
    try:
        if not corrected(libraries) or kept.exists() and stamp(kept) == stamp(libraries):
            return False
        new = kept.with_name("Libraries.new")
        shutil.rmtree(new, ignore_errors=True)
        new.parent.mkdir(parents=True, exist_ok=True)
        before = weight(libraries)
        clone(libraries, new)
        if not before == weight(new) == weight(libraries):
            shutil.rmtree(new, ignore_errors=True)
            return False  # Whisky is replacing its engine at this moment.
        shutil.rmtree(kept, ignore_errors=True)
        new.rename(kept)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        event("error", action="keep_engine", error=str(e)[:200])
        return False
    event("engine_kept")
    return True


def restore(libraries=LIBRARIES, kept=KEPT):
    """The remembered engine instead of one that no correction fits. Only while no Windows program runs."""
    if not corrected(kept):
        return False
    new, old = libraries.with_name("Libraries.mcgames"), libraries.with_name("Libraries.replaced")
    shutil.rmtree(new, ignore_errors=True)
    clone(kept, new)
    shutil.rmtree(old, ignore_errors=True)
    libraries.rename(old)
    new.rename(libraries)
    event("engine_restored")
    return True


def ensure(idle, libraries=LIBRARIES, kept=KEPT):
    """The engine with the correction, or the remembered one. idle(): no Windows program runs."""
    good = correct(libraries) or idle() and restore(libraries, kept)
    if good:
        engine_sound.protect(libraries)
    return good
