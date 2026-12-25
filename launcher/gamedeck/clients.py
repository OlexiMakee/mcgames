"""The programs of the stores, on both sides: which are open, what keeps them open, open and close them by hand.

McGames starts games without most of them. But a game started from inside one of them is found by its folder, like any
other, and gets the same numbers and session record."""

import os
import re
import signal
import subprocess
import threading
import time

from . import apps, engine, hud, library, mac_steam, one_steam, steam_client, windows
from .monitor import processes
from .proc import wait_until
from .store import event

# In the order they are shown, the Mac's own program before the Windows one of the same store.
# id: side, store whose games it serves, its main program, everything that belongs to it
CLIENTS = {
    "mac_steam": ("mac", "steam", r"/steam_osx$", r"/Steam\.AppBundle/"),
    "steam": ("windows", "steam", r"\\steam\.exe$", r"\\Steam\\(?!steamapps\\)"),
    "mac_epic": ("mac", "epic", r"/Epic Games Launcher\.app/Contents/MacOS/[^/]+$", None),
    "epic": (
        "windows",
        "epic",
        r"\\Epic Games\\Launcher\\.*\\EpicGamesLauncher\.exe$",
        r"\\Epic Games\\(Launcher|Epic Online Services)\\",
    ),
    "mac_gog": ("mac", "gog", r"/GOG Galaxy\.app/Contents/MacOS/[^/]+$", None),
    "gog": ("windows", "gog", r"\\GOG Galaxy\\GalaxyClient\.exe$", r"\\GOG Galaxy\\(?!Games\\)"),
    "rockstar": (
        "windows",
        None,
        r"\\Rockstar Games\\Launcher\\Launcher\.exe$",
        r"\\Rockstar Games\\(Launcher|Social Club)\\",
    ),
    "ubisoft": (
        "windows",
        None,
        r"\\Ubisoft Game Launcher\\(UbisoftConnect|upc)\.exe$",
        r"\\Ubisoft Game Launcher\\(?!games\\)",
    ),
    "ea": ("windows", None, r"\\EA Desktop\\EADesktop\.exe$", r"\\EA Desktop\\"),
    "battlenet": (
        "windows",
        None,
        r"\\Battle\.net\\(Battle\.net|Battle\.net\.\d+\\Battle\.net)\.exe$",
        r"\\Battle\.net\\",
    ),
}
MAC_APPS = {"mac_steam": "Steam", "mac_epic": "Epic Games Launcher", "mac_gog": "GOG Galaxy"}
MAC_FOLDERS = ("/Applications", os.path.expanduser("~/Applications"))
OPENING = 90  # seconds until a program that shows no window counts as failed


def mac_app(name):
    """Where the Mac's own program is, or None. Epic puts itself into the person's own Applications folder."""
    return next((p for f in MAC_FOLDERS if os.path.isdir(p := "%s/%s.app" % (f, MAC_APPS[name]))), None)


def main_process(name, rows):
    return next((r for r in rows if re.search(CLIENTS[name][2], r[3], re.I)), None)


def programs(name, rows):
    side, _, main, every = CLIENTS[name]
    return [r for r in rows if re.search(every or main, r[3], re.I)]


def why(name, shown, games, starting, downloads, extra):
    """What keeps a running client open, most important first. `games`, `starting` and `downloads` are lists of
    {key, store, where, apps}; `extra` holds what only some clients know: saves, asks, sign_in, replaced."""
    side, store = CLIENTS[name][:2]
    mine = lambda g: g["where"] == side and (g["store"] == store or name in g["apps"])
    out = [{"code": "game", "key": g["key"]} for g in games if mine(g)]
    out += [{"code": "starting", "key": g["key"]} for g in starting if mine(g)]
    out += [{"code": "download", "key": g["key"]} for g in downloads if g["where"] == side and g.get("by") == name]
    out += [{"code": x} for x in ("asks", "saves", "sign_in", "replaced") if extra.get(x)]
    if not out or out[0]["code"] in ("sign_in", "replaced"):
        out.append({"code": "background" if shown is False else "open"})
    return out


class Clients:
    def __init__(self, running, profiles, lock):
        self.running, self.profiles, self.lock = running, profiles, lock
        self.opened = {}  # name: when the person asked for it, until its window is there

    def installed(self):
        root = engine.folder()
        have = {"steam": steam_client.exe().exists(), **apps.installed(root)}
        have.update({k: bool(mac_app(k)) for k in MAC_APPS})
        return have

    def game(self, key, games, inst):
        g, i = games.get(key), inst.get(key, {})
        needs = self.profiles.launchers(key, g, i) if g and i else []
        return {"key": key, "store": key.split(":")[0], "where": i.get("where"), "apps": needs}

    def state(self, rows, games, inst, running, downloads):
        """[{id, on, side, why, mb, free, opening}] of every client that is installed or open. free: it may be opened
        now."""
        have, now = self.installed(), self.running.starting
        facts = lambda keys: [self.game(k, games, inst) for k in keys]
        loading = [
            {**self.game(k, games, inst), "by": d["by"]}
            for k, d in downloads.items()
            if d.get("by") and not d.get("stopped")
        ]
        out, busy = [], bool(now) or any(inst.get(k, {}).get("where") == "windows" for k in running)
        for name, (side, *_) in CLIENTS.items():
            on, free = main_process(name, rows), side == "mac" or not busy
            if name == "mac_steam" and busy and main_process("steam", rows):
                free = False  # Only one Steam at a time
            if not on:
                if have.get(name):
                    out.append(
                        {
                            "id": name,
                            "side": side,
                            "on": False,
                            "away": name == "mac_steam" and one_steam.away(),
                            "why": [],
                            "mb": 0,
                            "free": free,
                            "opening": self.opening(name, False),
                        }
                    )
                continue
            mine = programs(name, rows)
            seen = windows.pids()
            shown = None if seen is None else any(r[0] in seen for r in mine)
            extra = {}
            if name == "steam":
                extra = {
                    "asks": bool(self.running.steam_asks),
                    "sign_in": not steam_client.signed_in(),
                    "saves": one_steam.saves_pending("windows"),
                }
            elif name == "mac_steam":
                extra = {"replaced": mac_steam.lost()}
            out.append(
                {
                    "id": name,
                    "side": side,
                    "on": True,
                    "free": free,
                    "opening": self.opening(name, shown),
                    "mb": sum(r[2] for r in mine),
                    "why": why(name, shown, facts(running), facts([now["key"]] if now else []), loading, extra),
                }
            )
        return out

    def opening(self, name, shown):
        """Asked to open and no window yet: GOG Galaxy needs half a minute, and a second click would start it twice."""
        if shown is not False or time.time() - self.opened.get(name, 0) > OPENING:
            self.opened.pop(name, None)
        return name in self.opened

    def windows_busy(self):
        """A Windows game runs or starts. Another program started now would replace the DLLs it shares with them."""
        inst = library.installed()
        return bool(self.running.starting) or any(
            inst.get(k, {}).get("where") == "windows" for k in self.running.games(installed=inst)
        )

    def open(self, name, url=None):
        """`url`: a page it shows, in the form that this program understands."""
        if not self.installed().get(name):
            raise RuntimeError("client_missing")
        if CLIENTS[name][0] == "mac":
            if name == "mac_steam":
                with self.lock:
                    if self.running.starting:
                        raise RuntimeError("game_is_running")
                    one_steam.to_mac()
            event("client_open", client=name)
            what = ["-a", mac_app(name), url] if url else [mac_app(name)]
            return subprocess.run(["/usr/bin/open", *what], check=True, timeout=20)
        with self.lock:
            if self.windows_busy():
                raise RuntimeError("game_is_running")
            if self.opening(name, False):
                return
            event("client_open", client=name)
            self.opened[name] = time.time()
            if name == "steam":
                return one_steam.open_windows(*([url] if url else []))
            engine.ensure_registered()
            apps.prepare(name)
            exe = apps.program(name, engine.folder())
            # A game started from inside it inherits this, and so has its FPS over the picture.
            engine.write_settings(exe, environment=hud.ENVIRONMENT)

            def start():
                self.end_leftovers(name)
                engine.start("client-" + name, exe, *self.page(name, url))

            start()
            threading.Thread(target=self.second_try, args=(name, start), daemon=True).start()

    @staticmethod
    def page(name, url):
        """Arguments with which the program registered itself for such addresses."""
        return [] if not url else ["/urlProtocol=" + url] if name == "gog" else [url]

    @staticmethod
    def end_leftovers(name):
        """Helpers that outlived a crash of their program: beside EA's old service its new window stays empty."""
        rows = processes()
        left = [] if main_process(name, rows) else [r[0] for r in programs(name, rows)]
        for pid in left:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError, PermissionError:
                pass
        if left:
            wait_until(lambda: not {r[0] for r in processes()} & set(left), 5)

    def second_try(self, name, start, wait=12):
        """Wine now and then drops a program in its first seconds. Once more, unless the person closed it or a game
        began."""
        time.sleep(wait)
        with self.lock:
            if name in self.opened and not main_process(name, processes()) and not self.windows_busy():
                event("client_again", client=name)
                start()

    def close(self, name):
        """Asked by the person. Never under a game that the client serves."""
        rows = processes()
        inst, games = library.installed(), library.load()["games"]
        playing = [self.game(k, games, inst) for k in self.running.games(rows, inst)]
        if self.running.starting or any(x["code"] == "game" for x in why(name, None, playing, [], [], {})):
            raise RuntimeError("game_is_running")
        event("client_close", client=name)
        self.opened.pop(name, None)
        if name == "steam":
            return steam_client.stop()
        if name == "mac_steam":
            return subprocess.run(["/usr/bin/open", "-g", "steam://exit"], check=True, timeout=20)
        for sig in (signal.SIGTERM, signal.SIGKILL):
            for r in programs(name, rows if sig == signal.SIGTERM else processes()):
                try:
                    os.kill(r[0], sig)
                except ProcessLookupError, PermissionError:
                    pass
            try:
                return wait_until(lambda: not main_process(name, processes()), 6)
            except RuntimeError:
                continue
