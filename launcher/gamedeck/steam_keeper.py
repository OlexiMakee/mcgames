"""Windows Steam lives only as long as a Windows game, a download or the person needs it. Then the Mac's own Steam comes
back if it had made way (`one_steam`). Also watches that the person does not end up with both open.

A Steam that the person had open before the game stays after it. One that McGames started for the game closes with it,
unless the person is in its window at that moment."""

import threading
import time

from . import library, mac_steam, one_steam, steam_client, windows
from .monitor import processes
from .proc import wait_until
from .store import event

AFTER_GAME = 30  # Steam begins the upload of the saves within seconds of the exit
UPLOAD_LIMIT = 600  # An upload that never ends, as without a network, must not keep Steam open
UNUSED = 600  # Opened for a sign-in, an install or a start that has not become a game yet
STALLED = 600  # A paused download is no reason to stay
LEFT_ALONE = 300  # After a game: its window is open, but another program has been in front for this long
WINDOW = r"\\Steam\\(?!steamapps\\)"


class Keeper(threading.Thread):
    def __init__(self, running, lock):
        super().__init__(daemon=True)
        self.running, self.lock = running, lock  # The lock of Play: no game may begin while Steam is told to close
        self.up, self.used, self.ended = (
            None,
            0,
            0,
        )  # Steam seen running before; last use without a game; last game's end
        self.persons = False  # The person had its window open before a game; `looked`: when it was last in front
        self.looked = 0
        self.owed = True  # The Mac's Steam may have lost its account; also when the launcher was closed at that time

    def run(self):
        while True:
            try:
                self.step()
            except Exception as e:
                event("error", action="steam_keeper", error="%s: %s" % (type(e).__name__, str(e)[:300]))
            time.sleep(2 if self.up else 5)  # Two open Steams: the second takes the account within seconds.

    def busy(self, rows, now):
        """Something in the bottle needs Steam, or would suffer from another program started there."""
        inst = library.installed()
        if self.running.starting:
            self.used = now
            return True
        if any(inst.get(k, {}).get("where") == "windows" for k in self.running.games(rows, inst)):
            self.ended, self.used = now, 0
            return True
        return one_steam.downloading("windows", inst, now, STALLED)

    def step(self, now=None):
        now, rows = now or time.time(), processes()
        if not steam_client.running(rows):
            self.up, self.used, self.ended, self.persons, self.looked = False, 0, 0, False, 0
            if self.owed or one_steam.AWAY.exists():
                self.give_back(rows)
            return False
        if self.up is False:
            self.used = now
        self.up = self.owed = True
        if steam_client.told > self.ended:  # The command that started the last game is spent.
            self.used = max(self.used, steam_client.told)
        busy = self.busy(rows, now)
        shown = windows.shown(rows, WINDOW)
        if shown and not self.ended and not self.running.starting:
            self.persons = True
        if shown and windows.front(rows, WINDOW):
            self.looked = now
        if not steam_client.signed_in():
            return False
        if any(r[3].endswith("/steam_osx") for r in rows):
            return self.part(rows, busy)
        if busy:
            return False
        if shown and self.persons:
            self.used = now
            return False
        if shown and now - max(self.looked, self.ended) < LEFT_ALONE:
            return False
        if now - self.used < UNUSED or now - self.ended < AFTER_GAME:
            return False
        if now - self.ended < UPLOAD_LIMIT and one_steam.saves_pending("windows"):
            return False
        return self.close()

    def part(self, rows, busy):
        """The person opened the Mac's Steam beside the Windows one. A Windows game or download goes on, and the Mac's
        Steam comes back after it; otherwise the newer one wins. With a game in each, both stay."""
        if any(one_steam.GAME["mac"].search(r[3]) for r in rows):
            return False
        if not busy and not one_steam.saves_pending("windows"):
            return self.close()
        with self.lock:
            if self.running.starting:
                return False  # Play makes room itself.
            one_steam.send_away()
        return False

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
            if (
                self.running.starting
                or self.running.games(rows, library.installed())
                or any(one_steam.GAME["mac"].search(r[3]) for r in rows)
            ):
                return
            if one_steam.AWAY.exists():
                if one_steam.back():
                    self.owed = False
                return
            self.owed = False
            if mac_steam.reclaim():
                event("mac_steam_restarted")

    def leave(self, wait=60):
        """The launcher quits: nobody would close Steam later. A running game or an open window keeps it; the Mac's
        Steam then comes back with the next start of McGames."""
        rows = processes()
        if not steam_client.running(rows):
            return self.give_back(rows)
        if not steam_client.signed_in() or self.busy(rows, time.time()) or windows.shown(rows, WINDOW, 0):
            return
        for done in (lambda: not one_steam.saves_pending("windows"), lambda: self.close() or steam_client.closing()):
            try:
                wait_until(done, wait)
            except RuntimeError:
                return
        try:
            wait_until(lambda: not steam_client.running())
        except RuntimeError:
            return
        one_steam.back()
