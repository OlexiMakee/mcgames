"""Only one Steam at a time, the Mac's or the Windows one: both use one account from one address, so the server signs
out whichever came first, and that one loses cloud saves.

The Mac's Steam makes way before the Windows one starts and comes back when that has closed. The other way round
Windows Steam only closes: it never idles. A Steam that is busy is never cut off; the caller gets an error to show."""

import re
import threading
import time
from pathlib import Path

from . import files, library, mac_steam, steam_client
from .monitor import processes
from .paths import DATA, MAC_STEAM
from .proc import wait_until
from .store import event, read_json, write_json

AWAY = DATA / "mac_steam_away.json"  # On the disk, so that a crash of McGames does not lose it
AWAY_LIMIT = 24 * 3600  # Nobody expects Steam to open by itself a day later.
ARRIVING = 60  # A download that wrote nothing for this long is paused
OPENING = 90  # Windows Steam was told to start and is not there yet
SAVES_WAIT = 60
SAVES_LOST = 300  # A log that stands still for this long tells of an upload that was broken off
UPLOAD = re.compile(r"\[AppID (\d+)\] (Need to upload file|Upload batch initiated|Upload complete|Failed sync)")
GAME = {"mac": re.compile(r"/steamapps/common/", re.I), "windows": re.compile(r"\\steamapps\\common\\", re.I)}

_change = threading.RLock()  # One change of place at a time


def uploading(text):
    """Games whose saves are still on their way to the cloud."""
    now = {}
    for app, what in UPLOAD.findall(text):
        now[app] = what in ("Need to upload file", "Upload batch initiated")
    return {app for app, open_ in now.items() if open_}


def saves_pending(side, now=None):
    log = (MAC_STEAM if side == "mac" else steam_client.folder()) / "logs/cloud_log.txt"
    try:
        fresh = (now or time.time()) - log.stat().st_mtime < SAVES_LOST
    except FileNotFoundError:
        return False
    return fresh and bool(uploading(files.tail(log, 200_000)))


def newest(folder):
    out = 0
    for p in folder.rglob("*"):
        try:
            out = max(out, p.stat().st_mtime)
        except OSError:
            continue  # Steam moves finished files away at any moment.
    return out


def downloading(side, installed, now=None, pause=ARRIVING):
    """A game of this Steam is on its way and data still arrives. `installed`: library.installed()"""
    folders = {
        Path(i["dir"]).parent.parent / "downloading"
        for k, i in installed.items()
        if k.startswith("steam:") and i["where"] == side and not i["ready"]
    }
    return any((now or time.time()) - newest(f) < pause for f in folders)


def refuse_if_busy(side, rows):
    """Its games, downloads and saves come first."""
    if any(GAME[side].search(r[3]) for r in rows):
        raise RuntimeError("game_is_running")
    if downloading(side, library.installed()):
        raise RuntimeError("steam_downloads")
    try:
        wait_until(lambda: not saves_pending(side), SAVES_WAIT, "steam_saves")
    except RuntimeError:
        event("steam_saves_pending", side=side)
        raise


def away():
    """The Mac's Steam made way and is still owed its return."""
    was = read_json(AWAY, {}).get("at", 0)
    return time.time() - was < AWAY_LIMIT


def send_away():
    """Close the Mac's Steam and remember to open it again. Remembered first: a crash in between must not lose it."""
    with _change:
        write_json(AWAY, {"at": int(time.time())})
        event("mac_steam_away")
        mac_steam.stop()


def idle(side, rows):
    """Nothing of this Steam would suffer if it closed now."""
    return not (
        any(GAME[side].search(r[3]) for r in rows) or downloading(side, library.installed()) or saves_pending(side)
    )


def while_closed(side, work):
    """Do `work` if this Steam is closed, and let nobody open it meanwhile. -> its result, or False"""
    with _change:
        up = mac_steam.running() if side == "mac" else steam_client.running() or opening()
        return False if up else work()


def reopen_mac(work):
    """Do `work` while the Mac's Steam is closed for a moment."""
    with _change:
        send_away()
        try:
            return work()
        finally:
            back()


def make_way():
    with _change:
        if mac_steam.running():
            refuse_if_busy("mac", processes())
            send_away()


def start_windows():
    with _change:
        make_way()
        return steam_client.start()


def open_windows(*url):
    with _change:
        make_way()
        steam_client.open_window(*url)


def to_mac():
    """Before anything the Mac's Steam is asked for: the Windows one closes. True if the Mac one was restarted because
    it had lost the account. Without a network it never signs in; it is used anyway and shows its own warning."""
    with _change:
        if steam_client.running():
            refuse_if_busy("windows", processes())
            event("windows_steam_closed")
            steam_client.stop()
            wait_until(lambda: not steam_client.running())
        AWAY.unlink(missing_ok=True)  # The caller opens it now.
        return mac_steam.reclaim()


def opening(now=None):
    return steam_client.told > steam_client.stopped and (now or time.time()) - steam_client.told < OPENING


def back(now=None):
    """Windows Steam has closed: open the Mac's one again if it made way. True when it was opened."""
    with _change:
        if not AWAY.exists() or steam_client.running() or opening(now):
            return False
        owed = away() and not mac_steam.running()
        if owed:
            mac_steam.start()
            event("mac_steam_back")
        AWAY.unlink(missing_ok=True)
        return owed
