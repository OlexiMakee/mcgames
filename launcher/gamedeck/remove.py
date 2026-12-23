"""Taking McGames off this Mac. Everything goes to the Trash, so nothing is lost until the person empties it.

The program and its downloaded data always go. Everything else is a separate choice, off until it is ticked."""

import os
import shutil
import subprocess
from pathlib import Path

from . import bottle, epic, place
from .paths import BASE, BOTTLES, CACHE, DATA, WHISKY_CMD, WHISKY_LIBS
from .proc import to_trash

APP = os.environ.get("MCGAMES_APP")  # Set by the window; a copy started from the source folder has nothing to remove.
WHISKY = (WHISKY_CMD.parent.parent.parent, WHISKY_LIBS.parent)


def whisky_is_ours(registered=bottle.registered):
    """Another bottle in Whisky means that the person uses it for something else."""
    return all(p.is_relative_to(BOTTLES) or not p.exists() for p in registered())


def paths():
    """{choice: what it takes away}, only what is there."""
    out = {"games": [BOTTLES], "data": [DATA], "whisky": list(WHISKY) if whisky_is_ours() else []}
    return {k: have for k, v in out.items() if (have := [p for p in v if p.exists()])}


def size(folders):
    """du counts 200 GB of games in seconds; walking them in Python takes much longer."""
    out = subprocess.run(["/usr/bin/du", "-sk", *map(str, folders)], capture_output=True, text=True, timeout=300).stdout
    return sum(int(line.split("\t")[0]) for line in out.splitlines()) * 1024


def choices():
    return {"app": bool(APP), "folder": str(BASE), "parts": {k: size(v) for k, v in paths().items()}}


def remove(names, app=APP, trash=to_trash):
    """The program itself goes last: after a failure it is still there to say so."""
    if not app:
        raise RuntimeError("remove_source")
    have = paths()
    if set(names) - set(have):
        raise ValueError("bad_settings")
    if "data" in names and epic.has_account():
        epic.logout()
    if "games" in names and WHISKY_CMD.exists():
        for p in bottle.registered():
            if p.is_relative_to(BOTTLES):
                subprocess.run([str(WHISKY_CMD), "remove", p.name], capture_output=True, timeout=60)
    for name in ("games", "whisky", "data"):
        for p in have.get(name, []) if name in names else []:
            trash(p)
    if CACHE.exists():
        trash(CACHE)
    trash(Path(app))
    shutil.rmtree(place.SUPPORT, ignore_errors=True)  # The remembered folder, signing key, engine copy, gogdl
    drop_empty(BASE)


def drop_empty(folder):
    if folder.is_dir() and all(x.name == ".DS_Store" for x in folder.iterdir()):
        (folder / ".DS_Store").unlink(missing_ok=True)
        folder.rmdir()
