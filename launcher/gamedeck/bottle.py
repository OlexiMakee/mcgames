"""Whisky bottle: location, registration, per-program settings plists."""

import hashlib
import os
import plistlib
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import files
from .paths import BOTTLES, WHISKY_CMD, WHISKY_LIBS, WHISKY_REGISTRY
from .store import config, set_config

OVERRIDE_KEYS = {"graphicsBackend", "dxvk"}


def bottle_path():
    return BOTTLES / config()["bottle"]


def adopt():
    """Games kept from an earlier McGames: its settings are gone, but the only Windows in the folder is the right
    one."""
    found = [p.parent.name for p in BOTTLES.glob("*/Metadata.plist")]
    if len(found) == 1 and found[0] != config()["bottle"]:
        set_config(bottle=found[0])


WINESERVER = WHISKY_LIBS / "Wine/bin/wineserver"


def kill():
    """End every Windows program of this bottle and nothing from other bottles: its own Wine server does it."""
    if not WINESERVER.exists():
        return
    subprocess.run(
        [str(WINESERVER), "-k9"],
        env={**os.environ, "WINEPREFIX": str(bottle_path())},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=20,
    )


def registered():
    if not WHISKY_REGISTRY.exists():
        return []
    with WHISKY_REGISTRY.open("rb") as f:
        return [Path(unquote(urlparse(p["relative"]).path)) for p in plistlib.load(f)["paths"]]


def ensure_registered():
    """Whisky's app can write back an old bottle list; re-adding is cheap and idempotent."""
    p = bottle_path()
    if p in registered():
        return False
    subprocess.run([str(WHISKY_CMD), "add", str(p)], check=True, capture_output=True, text=True, timeout=30)
    return True


def override_dll(exe_name, dll, mode):
    """Per-game Wine DLL choice. "" switches the DLL off, "b" is Wine's own, "n,b" prefers the game's."""
    subprocess.run(
        [
            str(WHISKY_CMD),
            "run",
            config()["bottle"],
            r"C:\windows\system32\reg.exe",
            "--follow",
            "--",
            "add",
            r"HKCU\Software\Wine\AppDefaults\%s\DllOverrides" % exe_name,
            "/v",
            dll,
            "/d",
            mode,
            "/f",
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )


def no_crash_window():
    """Wine's "Program Error" window keeps a crashed game alive until someone closes it. The log has the same facts."""
    path = bottle_path() / "user.reg"
    if path.exists() and '"ShowCrashDialog"=dword:00000000' in path.read_text(errors="replace"):
        return
    subprocess.run(
        [
            str(WHISKY_CMD),
            "run",
            config()["bottle"],
            r"C:\windows\system32\reg.exe",
            "--follow",
            "--",
            "add",
            r"HKCU\Software\Wine\WineDbg",
            "/v",
            "ShowCrashDialog",
            "/t",
            "REG_DWORD",
            "/d",
            "0",
            "/f",
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )


# Libraries that lead to D3DMetal. A game that draws through DXMT must not load them.
D3DMETAL_DLLS = ("d3d12", "d3d12core", "nvapi64", "nvngx")
DXMT_DLLS = ("d3d11", "dxgi", "d3d10core")


def keep_off_d3dmetal(exe_name):
    """Whisky does this only for the program it starts itself, not for a game that a launcher starts."""
    path = bottle_path() / "user.reg"
    registry = path.read_text(errors="replace") if path.exists() else ""
    for dll in D3DMETAL_DLLS:
        for name in (dll, "*" + dll):
            if '"%s"=""' % name not in section(registry, exe_name):
                override_dll(exe_name, name, "")


def dxmt_ready(exe_names):
    """True if each of these programs has all the rules that keep_off_d3dmetal and use_dxmt write."""
    path = bottle_path() / "user.reg"
    registry = path.read_text(errors="replace") if path.exists() else ""
    rules = ['"%s"="n,b"' % x for x in DXMT_DLLS] + ['"%s"=""' % x for x in D3DMETAL_DLLS]
    return all(r in section(registry, x) for x in exe_names for r in rules)


def use_dxmt(exe_name):
    """Whisky points only the program it starts at DXMT. A game started by another launcher is not told,
    takes D3DMetal's d3d11 instead and freezes or crashes at random."""
    path = bottle_path() / "user.reg"
    registry = path.read_text(errors="replace") if path.exists() else ""
    for name in DXMT_DLLS:
        if '"%s"="n,b"' % name not in section(registry, exe_name):
            override_dll(exe_name, name, "n,b")


def section(registry, exe_name):
    """This program's DLL rules in user.reg."""
    _, found, rest = registry.partition("[Software\\\\Wine\\\\AppDefaults\\\\%s\\\\DllOverrides]" % exe_name)
    return rest.partition("\n[")[0] if found else ""


def set_client_language(language):
    """Steam's own language in the bottle: the first key serves games, the second the client's windows.
    Only while Steam is closed: it writes the old one back on exit.
    --follow waits for reg.exe; without it Steam could start first."""
    for key in (r"HKCU\Software\Valve\Steam", r"HKCU\Software\Valve\Steamsteamglobal"):
        subprocess.run(
            [
                str(WHISKY_CMD),
                "run",
                config()["bottle"],
                r"C:\windows\system32\reg.exe",
                "--follow",
                "--",
                "add",
                key,
                "/v",
                "Language",
                "/d",
                language,
                "/f",
            ],
            check=True,
            capture_output=True,
            timeout=60,
        )


def without_steam_overlay(exe_name):
    """Steam's overlay calls SwapDeviceContextState, which DXMT does not have: the game dies with its first frames.
    The name with * covers loading by full path, which is how Steam injects it."""
    for name in ("gameoverlayrenderer64", "*gameoverlayrenderer64"):
        override_dll(exe_name, name, "")


def prepare(exe, args=()):
    """Whisky deploys the program's DLLs into the bottle and returns the shell command that starts it."""
    tail = ["--", *args] if args else []
    return subprocess.run(
        [str(WHISKY_CMD), "run", config()["bottle"], str(exe), "--command", *tail],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    ).stdout.strip()


def applaunch(steam_exe, game_exe, args):
    """Steam command with the game's own DLLs in place. Order matters: system32 is shared by the whole
    bottle and the last prepared program wins, so the game must come after Steam."""
    command = prepare(steam_exe, args)
    prepare(game_exe)
    return command


def settings_file(exe, bottle=None):
    """Whisky names the file '<stem>-<first 4 bytes of sha256(bottle-relative path)>.plist'."""
    bottle = bottle or bottle_path()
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


def users_dir():
    """Windows home folder of the bottle: the one with the freshest AppData."""
    homes = [p for p in (bottle_path() / "drive_c/users").iterdir() if (p / "AppData/Local").is_dir()]
    return max(homes, key=lambda p: (p / "AppData/Local").stat().st_mtime)
