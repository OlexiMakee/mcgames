"""Play: puts everything a game needs in place, in the right order, and starts it on the chosen monitor."""
import os
import signal
import threading
import time
from pathlib import Path

from . import apps, bottle, choices, displays, engine, epic, graphics, hud, library, steam_client
from .monitor import game_programs, processes
from .paths import ROOT, WHISKY_CMD
from .proc import spawn
from .store import config, event

FOLLOW = ROOT / "native/bin/window-follow.exe"


def setup_state(key, inst, profile):
    """Everything the game needs beyond its own files, in the order Play puts it in place. False = Play will do it.
    Extra launchers are listed separately, because the player installs those."""
    if not inst or not inst["ready"] or inst["where"] != "windows":
        return []
    steps = [("engine", engine.corrected())]
    if "app:rockstar" in profile["todo"]:
        steps += [("rockstar_pages", apps.rockstar_fixed(bottle.bottle_path())),
                  ("epic_parent", epic.PARENT.exists()),
                  ("game_dxmt", bottle.dxmt_ready(game_programs(inst["dir"])))]
    if key.startswith("epic:"):
        steps.append(("epic_account", epic.has_account()))
    return steps


class Player:
    def __init__(self, running, profiles, game_languages, stores):
        self.running, self.profiles, self.languages, self.stores = running, profiles, game_languages, stores
        self.lock = threading.RLock()

    def launch(self, key, replace=False):
        """One game at a time: two would share the memory and the same bottle DLLs. `replace` closes the running one first."""
        run = self.running
        inst = library.installed().get(key) if replace else None
        if inst and inst["ready"] and not run.starting:
            run.close_others(key)
        with self.lock:
            if run.games() or run.starting:
                raise RuntimeError("other_game")
            run.starting, run.start_error = {"key": key, "at": time.time()}, None
        try:
            self.start(key)
        except BaseException:
            run.starting = None
            raise

    def start(self, key):
        g, inst = library.load()["games"][key], library.installed().get(key)
        if not inst or not inst["ready"]:
            raise RuntimeError("not_installed")
        store = self.stores[g["store"]]
        self.languages.apply(key, inst)
        event("launch", key=key)
        self.use_display(key, inst)
        language = self.languages.chosen(key, inst)
        if inst["where"] == "mac":
            if inst["dir"]:
                # Apple's HUD starts visible in native games and the monitor hides it with a broadcast;
                # with Windows Steam open that broadcast would show it there instead.
                hud.set_mac_app(inst["dir"], not steam_client.running())
            return store.launch_mac(key, g, language)
        p = self.prepare(key, g, inst)
        again = store.launch_windows(key, g, inst, p, self.profiles.exe_of(key, g, inst), language)
        if "app:rockstar" in p["todo"] and again:
            rows = processes()
            if apps.rockstar_failed(bottle.bottle_path()) or not any(r[3].lower().endswith("\\launcher.exe") for r in apps.rockstar_programs(rows)):
                self.close_rockstar()
            again()
            threading.Thread(target=self.watch_rockstar, args=(key, again), daemon=True).start()

    def prepare(self, key, g, inst):
        """The Windows side: the engine, extra launchers, the game's files and settings. -> the profile used"""
        self.profiles.write(key)
        p = self.profiles.profile(key, g, {key: inst}, engine=graphics.engine(inst["dir"]))
        extra, have = [x[4:] for x in p["todo"] if x.startswith("app:")], apps.installed(bottle.bottle_path())
        if not all(have[x] for x in extra):
            raise RuntimeError("component_missing")
        if not engine.correct():
            event("engine_unknown")
        for x in extra:
            apps.prepare(x)
        graphics.replace(inst["dir"], p["replace"])
        self.profiles.write_graphics(key, inst, p)
        return p

    # ---- monitors

    def use_display(self, key, inst):
        """Tell the game its monitor and match the resolution to it. Games without such a setting open on the main one."""
        if inst["where"] != "windows":
            return
        monitors, user = displays.connected(max_age=0), choices.of(key)
        picks = graphics.picks_monitor(key)
        d = displays.choose(monitors, user.get("display") if picks else None)
        if not d:
            return
        if picks:
            graphics.set_output(key, bottle.users_dir(), displays.number(monitors, d))
        size, seen = "%dx%d" % (d["width"], d["height"]), user.get("fitted")
        # Otherwise only when the monitor changed, so a resolution picked inside the game stays.
        if graphics.always_fits(key) or size != seen and (seen or not d["main"]):
            graphics.fit(key, inst["dir"], bottle.users_dir(), d["width"], d["height"])
        if size != seen:
            choices.save(key, fitted=size)

    def follow_window(self, key):
        """Put the running game on the chosen monitor and let its window follow the player from there on.
        A helper started before goes first: two would pull the window apart."""
        name = graphics.followed(key)
        d = displays.choose(displays.connected(max_age=0), choices.of(key).get("display"))
        if not name or not d or not FOLLOW.exists():
            return
        for row in processes():
            if row[3].lower().endswith("\\" + FOLLOW.name):
                os.kill(row[0], signal.SIGTERM)
        spawn([str(WHISKY_CMD), "run", config()["bottle"], str(FOLLOW), "--", name, str(d["x"] + d["width"] // 2),
                    str(d["y"] + d["height"] // 2)], "window")

    def window_moved(self, key, display):
        """The player dragged the game to another monitor. While the chosen one is unplugged the choice stays:
        the game went to the main monitor only because it had to."""
        ids = [d["id"] for d in displays.connected(max_age=0)]
        chosen = choices.of(key).get("display")
        if display in ids and display != chosen and (chosen is None or chosen in ids) and graphics.picks_monitor(key):
            choices.save(key, display=display)
            event("window_moved", key=key, display=display)

    def set_display(self, key, display):
        if key not in library.load()["games"]:
            raise KeyError(key)
        choices.save(key, display=display)
        if key in self.running.games():
            self.follow_window(key)

    # ---- the Rockstar launcher

    def close_rockstar(self):
        """A failed Rockstar launcher leaves programs behind, and every later start fails on them."""
        for sig in (signal.SIGTERM, signal.SIGKILL):
            for row in apps.rockstar_programs(processes()):
                try:
                    os.kill(row[0], sig)
                except ProcessLookupError:
                    pass
            for _ in range(10):
                if not apps.rockstar_programs(processes()):
                    return
                time.sleep(0.3)

    def watch_rockstar(self, key, again, tries=2, pause=1):
        """Its pages sometimes fail to load in 30 seconds. Clean up and start once more, then tell the player."""
        since = time.time()
        while self.running.starting and self.running.starting["key"] == key:
            time.sleep(pause)
            if key in self.running.games():
                return self.follow_window(key)
            if not apps.rockstar_failed(bottle.bottle_path(), since):
                continue
            event("rockstar_failed", key=key, left=tries - 1)
            self.close_rockstar()
            if not self.running.starting:
                return
            tries -= 1
            if not tries:
                self.running.start_error, self.running.starting = {"key": key, "code": "rockstar_failed"}, None
                return
            since = time.time()
            self.running.starting = {"key": key, "at": since}
            again()
