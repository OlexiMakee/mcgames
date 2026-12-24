"""Vibration of the games in recipes/vibration.json: a rumble booster for a Windows game, `mac_input` for a Mac game.

The booster replaces a file in the game folder. Dark Souls warns on its start screen that mods can restrict
online play, so it is off unless the player turns it on, and off restores the original byte for byte."""

import shutil
from pathlib import Path

from . import bottle, mac_input, recipes
from .paths import DATA, ROOT
from .store import event

KIT = ROOT / "native/vibration"
BOOSTER = ROOT / "native/bin/booster.dll"


def state(key, folder):
    """True on, False off, None not supported."""
    r = recipes.of("vibration", key)
    if "domain" in r:
        return mac_input.state(key)
    if not r:
        return None
    dll = Path(folder) / r["dll"]
    return BOOSTER.exists() and dll.exists() and dll.read_bytes() == BOOSTER.read_bytes()


def switch(key, folder, on):
    r = recipes.of("vibration", key)
    if "domain" in r:
        return mac_input.switch(key, on)
    dll, exe, original = r["dll"], r["exe"], r["original"]
    folder, original = Path(folder), DATA / "backup" / original
    if on and not state(key, folder):
        original.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(folder / dll, original)
    if on or original.exists():
        shutil.copy2(BOOSTER if on else original, folder / dll)
    if on:
        if not (folder / "vibration.ini").exists():
            shutil.copy2(KIT / "vibration.ini", folder)
    else:
        for name in ("vibration.ini", "vibration.log"):
            (folder / name).unlink(missing_ok=True)
    # "b" = Wine's own XInput, the one that sees the DualSense; the game's Microsoft copy does not.
    bottle.override_dll(exe, dll.removesuffix(".dll"), "n,b" if on else "b")
    event("vibration", key=key, on=on)
