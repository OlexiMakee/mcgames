"""Files of other programs: replaced in one step, copied aside before a change, read from the end."""

import hashlib
import os
import re
import shutil
import time

from .paths import DATA

BACKUP = DATA / "backup"
KEEP = 10


def replace(path, data):
    """A crash or a full disk half-way leaves the old file, never half of the new one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(path.name + ".mcgames")
    try:
        new.write_bytes(data)
        if path.exists():
            shutil.copymode(path, new)
        os.replace(new, path)
    finally:
        new.unlink(missing_ok=True)


def backup(path, folder=None, now=None):
    """Copy aside what is about to change. The first copy shows how the file was before McGames and stays for good;
    of the later ones the last KEEP are enough."""
    folder = folder or BACKUP
    if not path.exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    # Many games call their file settings.xml, so the place is part of the name.
    name = "%s.%s" % (path.name, hashlib.sha256(str(path).encode()).hexdigest()[:6])
    shutil.copy2(path, folder / ("%s.%d" % (name, now or time.time())))
    own = re.compile(re.escape(name) + r"\.\d+")
    copies = sorted((p for p in folder.iterdir() if own.fullmatch(p.name)), key=lambda p: int(p.suffix[1:]))
    for old in copies[1:-KEEP]:
        old.unlink()


def head(path, size):
    """The first `size` bytes as text, "" without a file."""
    try:
        with path.open("rb") as f:
            return f.read(size).decode("utf-8", "replace")
    except FileNotFoundError:
        return ""


def tail(path, size):
    """The last `size` bytes as text, "" without a file."""
    try:
        with path.open("rb") as f:
            f.seek(max(0, os.fstat(f.fileno()).st_size - size))
            return f.read().decode("utf-8", "replace")
    except FileNotFoundError:
        return ""


_sizes = {}


def size(folder):
    """Counted once for each state of the folder: a big game has many thousands of files."""
    key = (folder, folder.stat().st_mtime_ns)
    if key not in _sizes:
        _sizes[key] = sum(os.lstat(os.path.join(root, f)).st_size for root, _, names in os.walk(folder) for f in names)
    return _sizes[key]
