"""How much a game takes before it is installed. Each store tells it in its own way; the answer is kept for two weeks."""
import subprocess
import threading
import time

from .paths import CACHE
from .store import read_json, write_json

FILE = CACHE / "sizes.json"
KEEP = 14 * 86400
_lock = threading.Lock()


def of(key, game, profile, language, store, file=FILE, now=None):
    """{disk, download, about} in bytes, or None when the store does not say. about: only the shop's rounded figure."""
    now = now or time.time()
    tag = "|".join((key, profile["where"], profile.get("branch") or "", language or ""))
    old = read_json(file, {}).get(tag)
    if old and now - old["at"] < KEEP:
        return old["size"]
    try:
        size = store.size(game, profile, language)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
        return old and old["size"]  # No answer now; it is asked for again next time.
    if size:
        with _lock:
            write_json(file, {**read_json(file, {}), tag: {"at": int(now), "size": size}})
    return size
