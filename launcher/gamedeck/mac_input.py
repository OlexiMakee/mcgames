"""Controller settings of single Mac games, for the games in recipes/vibration.json that have a `domain`.

Such a game keeps its choices in the settings that macOS holds for it. Only the few keys of the recipe are written,
through macOS itself: the same place holds the rest of the game's data."""

import subprocess

from . import choices, files, recipes
from .paths import HOME
from .store import event


def recipe(key):
    r = recipes.of("vibration", key)
    return r if "domain" in r else None


def file(r):
    return HOME / "Library/Preferences" / (r["domain"] + ".plist")


def read(r):
    out = {}
    for name in r["keys"]:
        cmd = ["/usr/bin/defaults", "read", r["domain"], name]
        text = subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
        out[name] = int(text) if text.lstrip("-").isdigit() else None
    return out


def state(key):
    """True on, False off, None not supported, or the game has never run and has no settings yet."""
    r = recipe(key)
    if not r or not file(r).exists():
        return None
    return read(r) == {name: on for name, (_, on) in r["keys"].items()}


def switch(key, on):
    """The game has to be closed: it writes its settings back when it ends."""
    r, now = recipe(key), read(recipe(key))
    files.backup(file(r))
    before = choices.of(key).get("input_before") or {}
    if on and not state(key):
        before = {k: v for k, v in now.items() if v is not None}
    for name, (off, wanted) in r["keys"].items():
        value = wanted if on else before.get(name, off)
        subprocess.run(["/usr/bin/defaults", "write", r["domain"], name, "-int", str(value)], check=True, timeout=20)
    choices.save(key, input_done=True, input_before=before)
    event("vibration", key=key, on=on)


def first_time(key, gamepads):
    """Before a start: once, and only for the controller that the recipe was tested with. Whatever the person changes
    afterwards, here or in the game, stays."""
    r = recipe(key)
    if not r or choices.of(key).get("input_done") or not any(r["controller"] in p["name"] for p in gamepads):
        return
    now = state(key)
    if now is False:
        switch(key, True)
    elif now:
        choices.save(key, input_done=True)
