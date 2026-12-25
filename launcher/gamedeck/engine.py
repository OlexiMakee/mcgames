"""The Windows engine: the only door to the program that runs Windows programs on this Mac.

Today that is Whisky with its Wine. Nothing outside `engine*.py` knows how to call it or where it keeps things, so
another one can take its place when macOS drops Rosetta. What the rest may ask for: is it there and corrected, its
Windows folder, run or start a program with arguments and environment, end what runs, a program's settings, its logs,
its own files on the disk. `engine_fix` and `engine_dxmt` change the engine's files, `engine_setup` installs it."""

import hashlib
import os
import plistlib
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import files
from .engine_fix import corrected, ensure, keep  # noqa: F401  asked for by Play and the service
from .paths import BOTTLES, ROOT, WHISKY_CMD, WHISKY_LIBS, WHISKY_LOGS, WHISKY_REGISTRY
from .proc import run as run_program
from .proc import spawn
from .store import config, set_config

LOGS = WHISKY_LOGS
APP = WHISKY_CMD.parent.parent.parent
WINESERVER = WHISKY_LIBS / "Wine/bin/wineserver"
OVERRIDE_KEYS = {"graphicsBackend", "dxvk"}
# For a program that starts the game itself, as legendary does: it calls WRAPPER <game.exe> <arguments>
WRAPPER = ROOT / "native/whisky-wrap"


def facts():
    """Versions and the DirectX translators that it has."""
    v = plist(WHISKY_LIBS / "WhiskyWineVersion.plist").get("version", {})
    libs = WHISKY_LIBS
    return {
        "whisky": plist(APP / "Contents/Info.plist").get("CFBundleShortVersionString", ""),
        "engine": ".".join(str(v.get(k, 0)) for k in ("major", "minor", "patch")) if v else "",
        "backends": {
            "dxvk": (libs / "DXVK/x64/d3d11.dll").exists(),
            "dxmt": (libs / "DXMT/x64/d3d11.dll").exists(),
            "d3dMetal": any((libs / "Wine/lib/external").glob("D3DMetal.framework"))
            or any(libs.glob("*/D3DMetal.framework")),
            "wined3d": bool(v),
        },
    }


def plist(path):
    try:
        with open(path, "rb") as f:
            return plistlib.load(f)
    except OSError, plistlib.InvalidFileException:
        return {}


# ---- its Windows folder (Whisky calls it a bottle)


def folder():
    return BOTTLES / config()["bottle"]


def has_folder():
    return (folder() / "Metadata.plist").exists()


def adopt():
    """Games kept from an earlier McGames: its settings are gone, but the only Windows in the folder is the right
    one."""
    found = [p.parent.name for p in BOTTLES.glob("*/Metadata.plist")]
    if len(found) == 1 and found[0] != config()["bottle"]:
        set_config(bottle=found[0])


def registered():
    if not WHISKY_REGISTRY.exists():
        return []
    with WHISKY_REGISTRY.open("rb") as f:
        return [Path(unquote(urlparse(p["relative"]).path)) for p in plistlib.load(f)["paths"]]


def ensure_registered():
    """Whisky's app can write back an old bottle list; re-adding is cheap and idempotent."""
    p = folder()
    if p in registered():
        return False
    run_program(WHISKY_CMD, "add", p, timeout=30)
    return True


# ---- run


def command(exe, *args, wait=False):
    """`wait`: until the program ends; without it Whisky returns as soon as the program has started."""
    tail = [*(["--follow"] if wait else []), *(["--", *map(str, args)] if args else [])]
    return [str(WHISKY_CMD), "run", config()["bottle"], str(exe), *tail]


def run(exe, *args, timeout=60):
    """A short job. Returns when it is done."""
    return run_program(*command(exe, *args, wait=True), timeout=timeout)


def start(tag, exe, *args):
    """A program that lives on by itself, its output in the log of `tag`."""
    spawn(command(exe, *args), tag)


def start_steam_game(tag, appid):
    spawn([str(WHISKY_CMD), "launch", str(appid), "--bottle", config()["bottle"]], tag)


def wrapper_environment(parent=None):
    """For the program that calls WRAPPER. `parent`: a Windows program that has to start the game."""
    return {"GAMEDECK_BOTTLE": config()["bottle"], **({"GAMEDECK_PARENT": str(parent)} if parent else {})}


def prepare(exe, args=()):
    """Whisky deploys the program's DLLs into the bottle and returns the shell command that starts it."""
    tail = ["--", *args] if args else []
    return run_program(WHISKY_CMD, "run", config()["bottle"], exe, "--command", *tail, timeout=60).strip()


def applaunch(steam_exe, game_exe, args):
    """Steam command with the game's own DLLs in place. Order matters: system32 is shared by the whole
    bottle and the last prepared program wins, so the game must come after Steam."""
    shell = prepare(steam_exe, args)
    prepare(game_exe)
    return shell


def is_command(line):
    """This line of `ps` is a start made here."""
    return line.startswith(str(WHISKY_CMD) + " ")


def kill(force=True):
    """End every Windows program of this folder and nothing from other ones: its own Wine server does it.
    Without `force` it saves the registry first."""
    if not WINESERVER.exists():
        return
    subprocess.run(
        [str(WINESERVER), "-k9" if force else "-k"],
        env={**os.environ, "WINEPREFIX": str(folder())},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=20,
    )


# ---- a program's settings


def settings_file(exe, bottle=None):
    """Whisky names the file '<stem>-<first 4 bytes of sha256(bottle-relative path)>.plist'."""
    bottle = bottle or folder()
    rel = str(exe)[len(str(bottle)) :] if str(exe).startswith(str(bottle)) else str(exe)
    return (
        bottle / "Program Settings" / ("%s-%s.plist" % (Path(exe).stem, hashlib.sha256(rel.encode()).hexdigest()[:8]))
    )


def read_settings(exe, bottle=None):
    p = settings_file(exe, bottle)
    if not p.exists():
        return {"arguments": "", "environment": {}, "locale": ""}
    with p.open("rb") as f:
        return plistlib.load(f)


def write_settings(exe, overrides=None, environment=None, bottle=None):
    """Replace only the keys gamedeck manages; keep what the user set in Whisky. True if changed."""
    p, cur = settings_file(exe, bottle), read_settings(exe, bottle)
    new = {**cur}
    if overrides is not None:
        kept = {k: v for k, v in cur.get("overrides", {}).items() if k not in OVERRIDE_KEYS}
        merged = {**kept, **{k: v for k, v in overrides.items() if k in OVERRIDE_KEYS and v is not None}}
        new.pop("overrides", None)
        if merged:
            new["overrides"] = merged
    if environment is not None:
        env = {**cur.get("environment", {}), **environment}
        new["environment"] = {k: v for k, v in env.items() if v is not None}
    if new == cur and p.exists():
        return False
    files.backup(p)
    files.replace(p, plistlib.dumps(new))
    return True


# ---- its logs


def log_sizes(logs=WHISKY_LOGS):
    out = {}
    for p in logs.glob("*.log") if logs.exists() else ():
        try:
            out[p] = p.stat().st_size
        except FileNotFoundError:
            continue  # Whisky deletes old logs whenever it starts a program.
    return out


def new_log_lines(before, logs=WHISKY_LOGS):
    for p in sorted(log_sizes(logs)):
        with p.open("rb") as f:
            f.seek(before.get(p, 0))
            for raw in f:
                yield raw.decode("utf-8", "replace")


# ---- taking it off this Mac


def own_files(known=registered):
    """What it put on this Mac. Nothing if it has another Windows folder: then the person uses it for something else."""
    ours = all(p.is_relative_to(BOTTLES) or not p.exists() for p in known())
    return [APP, WHISKY_LIBS.parent] if ours else []


def forget_folders():
    """Off Whisky's list; the folders themselves stay."""
    if not WHISKY_CMD.exists():
        return
    for p in registered():
        if p.is_relative_to(BOTTLES):
            subprocess.run([str(WHISKY_CMD), "remove", p.name], capture_output=True, timeout=60)
