"""The Windows Steam client in the bottle: is it up, start, stop, hand it a command."""
import time

from . import bottle, hud, steam
from .monitor import processes
from .paths import STEAM_IN_BOTTLE, WHISKY_CMD
from .proc import spawn, wait_until
from .store import config

told = 0  # When a command last went to the client
stopped = 0  # When it was last asked to close


def folder():
    return bottle.bottle_path() / STEAM_IN_BOTTLE


def exe():
    return folder() / "steam.exe"


def asks(appid, log=None):
    """Steam holds the game back until the player answers a question in its window."""
    log = log or folder() / "logs/console_log.txt"
    if not log.exists():
        return False
    with log.open("rb") as f:
        f.seek(max(0, log.stat().st_size - 50_000))
        lines = [x for x in f.read().decode("utf-8", "replace").splitlines() if "[AppID %d," % appid in x]
    return bool(lines) and "waiting for user response" in lines[-1]


def running(rows=None):
    return any(r[3].lower().endswith("\\steam.exe") for r in (processes() if rows is None else rows))


def signed_in():
    """Someone has signed in to this Steam."""
    return (folder() / "config/loginusers.vdf").exists()


def tell(*args):
    """Hand arguments to the client: a second steam.exe passes them on to the running one."""
    global told
    if "-shutdown" not in args:
        told = time.time()
    spawn([str(WHISKY_CMD), "run", config()["bottle"], str(exe()), "--", *args], "steam")


def start():
    """Start it with the hidden HUD; games inherit it. False when it was already up."""
    settle()
    if running():
        return False
    bottle.ensure_registered()
    bottle.write_settings(exe(), environment=hud.ENVIRONMENT)
    log = folder() / "logs/console_log.txt"
    size = log.stat().st_size if log.exists() else 0
    tell("-silent")
    for _ in range(90):
        time.sleep(1)
        if steam.is_ready(log, size):
            # Its window helper loads the bottle's DLLs last; the game's may replace them only after that.
            time.sleep(3)
            return True
    raise RuntimeError("steam_did_not_start")


def stop():
    """Ask it to close. The caller makes sure that no game is running."""
    global stopped
    if running():
        stopped = time.time()
        tell("-shutdown")


def closing():
    """It was asked to close a moment ago and is still there."""
    return time.time() - stopped < 60 and running()


def settle():
    """A client on its way out would swallow the next command, and its helper changes the bottle's DLLs."""
    if closing():
        wait_until(lambda: not running())


def open_window():
    """Its own window, for signing in. Steam updates itself first, so nothing here waits for it."""
    if not exe().exists():
        raise RuntimeError("setup_missing")
    settle()
    bottle.ensure_registered()
    bottle.write_settings(exe(), environment=hud.ENVIRONMENT)
    tell("steam://open/main")
