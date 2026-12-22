"""Corrections to Whisky's Wine engine. Each one matches exact bytes, so another engine version is left alone."""
import os
import shutil
import struct
import subprocess

from .paths import DATA, WHISKY_LIBS
from .store import event

LIBRARIES = WHISKY_LIBS
WINEMAC = "Wine/lib/wine/x86_64-unix/winemac.so"

# macdrv_DestroyWindow drops the window's surfaces while it holds the window lock. Another thread that presents
# takes the same two locks in the opposite order, and both wait forever: black screen after GTA V's splash window.
# The end of the function, `?` = address bytes: (A) release the surfaces, free the shape, (B) forget the window, unlock.
A = "498b7e68 4885ff 7405 e8???????? 498b7e18 e8????????"
B = "488b3d???????? 4889de e8???????? 488d3d???????? e8????????"
AFTER = "4c89f7 5b 415e 5d e9"


def pattern(text):
    text = text.replace(" ", "")
    return [None if text[i:i + 2] == "??" else int(text[i:i + 2], 16) for i in range(0, len(text), 2)]


def find(data, pat):
    """Every offset where the pattern matches."""
    head = bytes(pat[:next((i for i, b in enumerate(pat) if b is None), len(pat))])
    out, i = [], data.find(head)
    while i >= 0:
        if len(data) >= i + len(pat) and all(b is None or data[i + k] == b for k, b in enumerate(pat)):
            out.append(i)
        i = data.find(head, i + 1)
    return out


def moved(code, pat, by):
    """The same instructions `by` bytes further: addresses are relative to the place, so they change by the opposite."""
    code, k = bytearray(code), 0
    while k < len(pat):
        if pat[k] is None:
            struct.pack_into("<i", code, k, struct.unpack_from("<i", code, k)[0] - by)
            k += 4
        else:
            k += 1
    return bytes(code)


def unlock_first(data):
    """B before A. None if this is not the known code, the same data if it is already corrected."""
    a, b, after = pattern(A), pattern(B), pattern(AFTER)
    if len(find(data, b + a + after)) == 1:
        return data
    at = find(data, a + b + after)
    if len(at) != 1:
        return None
    i, n, m = at[0], len(a), len(b)
    return data[:i] + moved(data[i + n:i + n + m], b, -n) + moved(data[i:i + n], a, m) + data[i + n + m:]


def corrected(libraries=LIBRARIES):
    path = libraries / WINEMAC
    data = path.read_bytes() if path.exists() else b""
    return bool(data) and unlock_first(data) == data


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
    shutil.copymode(path, tmp)
    try:
        subprocess.run(["/usr/bin/codesign", "-f", "-s", "-", str(tmp)], check=True, capture_output=True, timeout=30)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    event("engine_corrected", file=path.name)
    return True
