"""Windows Steam lives only as long as a Windows game or a download needs it. Then the Mac's own Steam, which may stay
open, gets its account back."""
import re
import threading
import time

from . import library, mac_steam, steam_client, windows
from .monitor import processes
from .store import event

AFTER_GAME = 30  # Steam begins the upload of the saves within seconds of the exit
UPLOAD_LIMIT = 600  # An upload that never ends, as without a network, must not keep Steam open
UNUSED = 600  # Opened for a sign-in, an install or a start that has not become a game yet
STALLED = 600  # A paused download is no reason to stay
MAC_GAME = "/steamapps/common/"  # Also games that the library does not list
UPLOAD = re.compile(r"\[AppID (\d+)\] (Need to upload file|Upload batch initiated|Upload complete|Failed sync)")


def uploading(text):
    """Games whose saves are still on their way to the cloud."""
    now = {}
    for app, what in UPLOAD.findall(text):
        now[app] = what in ("Need to upload file", "Upload batch initiated")
    return {app for app, open_ in now.items() if open_}


def tail(path, size=200_000):
    if not path.exists():
        return ""
    with path.open("rb") as f:
        f.seek(max(0, path.stat().st_size - size))
        return f.read().decode("utf-8", "replace")


def saves_pending():
    log = steam_client.folder() / "logs/cloud_log.txt"
    return bool(uploading(tail(log)))


def newest(folder):
    out = 0
    for p in folder.rglob("*"):
        try:
            out = max(out, p.stat().st_mtime)
        except OSError:
            continue  # Steam moves finished files away at any moment.
    return out


def downloading(installed, now):
    """A Windows Steam game is on its way and data still arrives."""
    if not any(k.startswith("steam:") and i["where"] == "windows" and not i["ready"] for k, i in installed.items()):
        return False
    return now - newest(steam_client.folder() / "steamapps/downloading") < STALLED


class Keeper(threading.Thread):
    def __init__(self, running, lock):
        super().__init__(daemon=True)
        self.running, self.lock = running, lock  # The lock of Play: no game may begin while Steam is told to close
        self.up, self.used, self.ended = None, 0, 0  # Steam seen running before; last use without a game; last game's end
        self.owed = True  # The Mac's Steam may have lost its account; also when the launcher was closed at that time

    def run(self):
        while True:
            try:
                self.step()
            except Exception as e:
                event("error", action="steam_keeper", error="%s: %s" % (type(e).__name__, str(e)[:300]))
            time.sleep(5)

    def busy(self, rows, now):
        """Something in the bottle needs Steam, or would suffer from another program started there."""
        inst = library.installed()
        if self.running.starting:
            self.used = now
            return True
        if any(inst.get(k, {}).get("where") == "windows" for k in self.running.games(rows, inst)):
            self.ended, self.used = now, 0
            return True
        return downloading(inst, now)

    def step(self, now=None):
        now, rows = now or time.time(), processes()
        if not steam_client.running(rows):
            self.up, self.used, self.ended = False, 0, 0
            if self.owed:
                self.give_back(rows)
            return False
        if self.up is False:
            self.used = now
        self.up = self.owed = True
        if steam_client.told > self.ended:  # The command that started the last game is spent.
            self.used = max(self.used, steam_client.told)
        if self.busy(rows, now) or not steam_client.signed_in():
            return False
        if windows.shown(rows, r"\\Steam\\(?!steamapps\\)") and not self.ended:
            self.used = now  # The person has it open in front of them.
            return False
        if now - self.used < UNUSED or now - self.ended < AFTER_GAME:
            return False
        if now - self.ended < UPLOAD_LIMIT and saves_pending():
            return False
        return self.close()

    def close(self):
        with self.lock:
            if self.running.starting or steam_client.closing():
                return False
            event("windows_steam_closed")
            steam_client.stop()
            return True

    def give_back(self, rows):
        """Not while anything from the Mac's Steam plays: the restart would cut off its saves."""
        with self.lock:
            if self.running.starting or self.running.games(rows, library.installed()) or any(MAC_GAME in r[3] for r in rows):
                return
            self.owed = False
            if mac_steam.reclaim():
                event("mac_steam_restarted")

    def leave(self):
        """The launcher quits: nobody would close Steam later."""
        rows = processes()
        if steam_client.running(rows) and not self.busy(rows, time.time()) and steam_client.signed_in() and not saves_pending():
            self.close()
