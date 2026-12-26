"""Plain-file storage. JSON/JSONL is the source of truth; no hidden database."""

import json
import os
import tempfile
import threading
import time

from .paths import DATA

_lock = threading.RLock()


def read_json(path, default=None):
    try:
        return json.loads(path.read_text("utf-8"))
    except FileNotFoundError:
        return default


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False, indent=1, sort_keys=True)
        os.replace(tmp, path)


def append_jsonl(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock, path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n")


def read_jsonl(path):
    if not path.exists():
        return []
    out = []
    for line in path.read_text("utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            # A power cut can leave one torn last line; the rest stays valid.
            continue
    return out


def event(kind, **fields):
    append_jsonl(DATA / "events.jsonl", {"at": int(time.time()), "kind": kind, **fields})


DEFAULT_CONFIG = {
    "bottle": "Steam",
    "lang": "en",
    "theme": "auto",  # or one of THEMES; "auto" follows macOS with the two below
    "theme_light": "light-cool",
    "theme_dark": "dark-cool",
    "sort": "recent",
    "sidebar": True,  # False = only icons
    "mac_info": True,  # False = only the chip and the memory
    "game_settings": False,  # True = the settings on a game's page are unfolded
    "game_language": None,
    "ask_feedback": True,
    "keep_awake": True,  # The screen stays on while a game runs
    "remote": False,  # The Mac from a PlayStation controller
    "display": None,  # Monitor for games that have no own choice; None = the main one
    "sound_output": None,  # {id, name}; None = the same as macOS
    "sound_input": None,
    "overlay": True,
    "overlay_items": ["fps", "gpu", "cpu", "ram", "vram", "swap", "gpu_c", "cpu_c"],
}


THEMES = {"theme_light": ("light", "light-warm", "light-cool"), "theme_dark": ("black", "dark-warm", "dark-cool")}


def config():
    return {**DEFAULT_CONFIG, **(read_json(DATA / "config.json", {}) or {})}


def set_config(**changes):
    unknown = set(changes) - set(DEFAULT_CONFIG)
    if unknown:
        raise ValueError("unknown config keys: %s" % sorted(unknown))
    with _lock:
        write_json(DATA / "config.json", {**config(), **changes})
