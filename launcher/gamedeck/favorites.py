"""The mark "favourite", given in McGames and carried to every store in which the person owns the game.

What a store has not taken yet waits on the disk: Epic and GOG need the network, Steam has to be closed for it."""

import threading
import time

from . import compat, epic, gog, library, mac_steam, one_steam, steam_client, steam_favorites, windows
from .monitor import processes
from .paths import MAC_STEAM
from .store import event, read_json, write_json

AGAIN = 600  # A store that did not answer is asked again after this long
CALM = 15  # Several marks in a row cost Steam one restart, not one each
_lock = threading.RLock()


def waiting():
    return read_json(library.WAITING, {})


def _keep(change):
    with _lock:
        now = waiting()
        change(now)
        write_json(library.WAITING, now)


def copies(games, key):
    """The same game in every store. Only equal names: a wrong guess would mark a game the person did not choose."""
    name = compat.norm(games[key]["name"])
    return [k for k, g in games.items() if k == key or name and compat.norm(g["name"]) == name]


ONLINE = {"epic": epic, "gog": gog}


class Favorites(threading.Thread):
    def __init__(self, running, play_lock):
        super().__init__(daemon=True)
        self.running, self.play_lock = running, play_lock
        self.wake, self.last, self.failed = threading.Event(), 0, {}

    def set(self, key, on):
        """-> {store: "now", "later" or "none"}: when each store learns of it"""
        keys = copies(library.load()["games"], key)
        library.mark(keys, on)
        _keep(lambda now: now.update(dict.fromkeys(keys, on)))
        self.last = time.time()
        self.failed.clear()
        self.wake.set()
        event("favorite", key=key, on=on, keys=keys)
        return {k.partition(":")[0]: self.when(k.partition(":")[0]) for k in keys}

    def when(self, store):
        if store in ONLINE:
            return "now" if ONLINE[store].has_account() else "none"
        return "later" if mac_steam.running() and not self.unseen(processes()) else "now"

    def run(self):
        while True:
            try:
                self.step()
            except Exception as e:
                event("error", action="favorites", error=type(e).__name__)
            self.wake.wait(5 if waiting() else None)
            self.wake.clear()

    def step(self, now=None):
        now, todo = now or time.time(), {}
        for key, on in waiting().items():
            store, _, app = key.partition(":")
            todo.setdefault(store, {})[app] = on
        for store, marks in todo.items():
            if now - self.failed.get(store, 0) < AGAIN or store in ONLINE and not ONLINE[store].has_account():
                continue
            try:
                if self.tell_steam(marks, now) if store == "steam" else ONLINE[store].set_favorites(marks):
                    self.done(store, marks)
            except Exception as e:  # No network, a store that is down: the mark waits.
                self.failed[store] = now
                event("error", action="favorites_" + store, error=type(e).__name__)

    def done(self, store, told):
        def change(now):
            for app, on in told.items():
                if now.get(store + ":" + app) == on:  # The person may have changed their mind meanwhile.
                    del now[store + ":" + app]

        _keep(change)
        event("favorites_told", store=store, games=len(told))

    # ---- Steam

    def unseen(self, rows):
        """Steam has no window in front of the person and nothing to do, so a restart disturbs nobody."""
        return windows.shown(rows, r"/Steam\.AppBundle/") is False and one_steam.idle("mac", rows)

    def tell_steam(self, marks, now):
        """-> True when it is written: into the Mac's Steam, or into the Windows one where there is no other.
        That Steam then carries it to its cloud."""
        marks = {int(app): on for app, on in marks.items()}
        if not steam_favorites.accounts(MAC_STEAM):
            root = steam_client.folder()
            return one_steam.while_closed("windows", lambda: steam_favorites.write(root, marks))
        write = lambda: steam_favorites.write(MAC_STEAM, marks)
        if one_steam.while_closed("mac", write):
            return True
        rows = processes()
        if now - self.last < CALM or not self.unseen(rows) or self.running.games(rows):
            return False
        with self.play_lock:
            if self.running.starting:
                return False
            return one_steam.reopen_mac(write)
