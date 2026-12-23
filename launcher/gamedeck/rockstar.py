"""The Rockstar launcher: its games start inside it, it often fails on its first pages, and it leaves programs
behind."""

import os
import re
import shutil
import signal
import threading
import time

from . import bottle, engine
from .monitor import game_programs, processes
from .paths import ROOT
from .store import event

FOLDER = "drive_c/Program Files/Rockstar Games"
SHIM = ROOT / "native/bin/rockstar-helper.exe"


def fix(prefix):
    """Its pages are drawn from another process, which stays white here. The shim starts the original with
    --in-process-gpu. Called before every start, because a Rockstar update brings the original back.
    -> True when the shim is in place."""
    exe = prefix / FOLDER / "Social Club/SocialClubHelper.exe"
    if not exe.exists():
        return False
    shim = SHIM.read_bytes()
    if exe.read_bytes() != shim:
        new = exe.with_name("SocialClubHelper.new")
        shutil.copy2(exe, new)
        os.replace(new, exe.with_name("SocialClubHelper_real.exe"))
        shutil.copy2(SHIM, new)
        os.replace(new, exe)
    return True


def fixed(prefix):
    exe = prefix / FOLDER / "Social Club/SocialClubHelper.exe"
    return exe.exists() and exe.read_bytes() == SHIM.read_bytes()


def programs(rows):
    """Everything of the Rockstar launcher that runs now, without its background service."""
    return [
        r
        for r in rows
        if re.search(r"\\Rockstar Games\\(Launcher|Social Club)\\", r[3], re.I)
        and not r[3].lower().endswith("service.exe")
    ]


def failed(prefix, since=0):
    """True when the launcher's newest log, written after `since`, ends in an error: its pages did not load."""
    logs = list(prefix.glob("drive_c/users/*/Documents/Rockstar Games/Launcher/launcher.log"))
    return any(
        p.stat().st_mtime >= since and "Setting error condition" in p.read_text("utf-8", "replace") for p in logs
    )


def steps(folder):
    """What Play has to put in place for a game that needs this launcher: [(name, is it ready)]"""
    return [("rockstar_pages", fixed(engine.folder())), ("game_dxmt", bottle.dxmt_ready(game_programs(folder)))]


def prepare_game(folder):
    """The game shares the launcher's settings, and that runs on nothing but DXMT."""
    for exe in game_programs(folder):
        bottle.keep_off_d3dmetal(exe)
        bottle.use_own_translator(exe)


def close():
    """A failed launcher leaves programs behind, and every later start fails on them."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for row in programs(processes()):
            try:
                os.kill(row[0], sig)
            except ProcessLookupError:
                pass
        for _ in range(10):
            if not programs(processes()):
                return
            time.sleep(0.3)


def begin(key, start, running, shown):
    """Start a game through the launcher and watch it. shown(key): called once the game is there."""
    if failed(engine.folder()) or not any(r[3].lower().endswith("\\launcher.exe") for r in programs(processes())):
        close()
    start()
    threading.Thread(target=watch, args=(key, start, running, shown), daemon=True).start()


def watch(key, start, running, shown, tries=2, pause=1):
    """Its pages sometimes fail to load in 30 seconds. Clean up and start once more, then tell the player."""
    since = time.time()
    while running.starting and running.starting["key"] == key:
        time.sleep(pause)
        if key in running.games():
            return shown(key)
        if not failed(engine.folder(), since):
            continue
        event("rockstar_failed", key=key, left=tries - 1)
        close()
        if not running.starting:
            return
        tries -= 1
        if not tries:
            running.start_error, running.starting = {"key": key, "code": "rockstar_failed"}, None
            return
        since = time.time()
        running.starting = {"key": key, "at": since}
        start()
