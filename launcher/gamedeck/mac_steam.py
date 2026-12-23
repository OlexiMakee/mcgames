"""The Mac's own Steam client: is it up, is it signed in, restart it.

One account works on two computers at once, but not in two Steams on one Mac: both come from one address, so the server
takes Windows Steam for this one signing in again. This one never comes back by itself, and its games miss cloud
saves."""

import re
import subprocess

from . import steam_client
from .paths import MAC_STEAM
from .proc import wait_until

LOG = MAC_STEAM / "logs/connection_log.txt"
STATE = re.compile(r"^\[[^\]]+\] \[(Logged On|Logged Off|Logging On|Logging Off), .*$", re.M)


def running():
    return subprocess.run(["/usr/bin/pgrep", "-x", "steam_osx"], capture_output=True).returncode == 0


def stop():
    subprocess.run(["/usr/bin/open", "-g", "steam://exit"], check=True, timeout=20)
    wait_until(lambda: not running())


def start():
    subprocess.run(["/usr/bin/open", "-g", "-a", "Steam"], check=True, timeout=20)


def states(text):
    """[(state, line)] in the order Steam wrote them."""
    return [(m[1], m[0]) for m in STATE.finditer(text)]


def replaced(text):
    """Another Steam took the account and this one has not come back. Offline mode or a lost network is not that."""
    for state, line in reversed(states(text)):
        if state == "Logged On" and "LoggedOff(" not in line:
            return False
        if "Session Replaced" in line:
            return True
    return False


def signed_in(text):
    seen = states(text)
    return bool(seen) and seen[-1][0] == "Logged On" and "LoggedOff(" not in seen[-1][1]


_lost = {"stamp": None, "value": False}


def lost():
    """The other Steam holds the account now. Asked for every second, so the log is read only after a change."""
    try:
        stamp = LOG.stat().st_mtime_ns
    except FileNotFoundError:
        return False
    if stamp != _lost["stamp"]:
        _lost.update(stamp=stamp, value=replaced(read()))
    return _lost["value"]


def read():
    return LOG.read_text("utf-8", "replace") if LOG.exists() else ""


def prepare():
    """Before a Mac game: give the account back to this Steam. The caller makes sure that no game is running.
    A Windows download stops here and goes on with the next start of Windows Steam.
    Without a network the sign-in never comes; the game is started anyway and Steam shows its own warning."""
    if steam_client.running():
        steam_client.stop()
        try:
            wait_until(lambda: not steam_client.running())
        except RuntimeError:
            pass
    return reclaim()


def reclaim():
    """Restart this Steam if it is open and lost its account to the other one. The caller makes sure that no game
    runs."""
    if not running() or not replaced(read()):
        return False
    stop()
    size = len(read())
    start()
    new = lambda text: text[size:] if len(text) >= size else text  # Steam may have begun a new file
    try:
        wait_until(lambda: signed_in(new(read())), seconds=60)
    except RuntimeError:
        pass
    return True
