"""What the player chose for each game, and what the launcher has already written for it."""

import threading

from .paths import DATA
from .store import config, read_json, write_json

FILE = DATA / "user_profiles.json"
# Notes about files on the disk. They mean nothing for a game installed anew.
WRITTEN = ("applied", "checked", "fitted", "language_written", "pad_bound", "pad_seen")
_lock = threading.RLock()


def everything():
    return read_json(FILE, {})


def of(key):
    return everything().get(key, {})


def save(key, **changes):
    with _lock:
        users = everything()
        users[key] = {**users.get(key, {}), **changes}
        write_json(FILE, users)


def forget_written(key):
    if any(of(key).get(x) for x in WRITTEN):
        save(key, **dict.fromkeys(WRITTEN))


def display(key):
    """The game's own monitor, else the common one. None = the main one."""
    return of(key).get("display") or config()["display"]


def overlay_on(key=None):
    """The game's own choice, else the common setting."""
    own = of(key).get("overlay") if key else None
    return config()["overlay"] if own is None else own


def set_overlay(key, on):
    save(key, overlay=None if on == config()["overlay"] else on)
