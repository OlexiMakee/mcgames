"""Play: puts everything a game needs in place, in the right order, and starts it on the chosen monitor."""

import os
import re
import signal
import subprocess
import threading
import time

from . import (
    advisor,
    apps,
    bottle,
    choices,
    clients,
    displays,
    dosbox,
    engine,
    epic,
    gog,
    graphics,
    hardware,
    hud,
    library,
    mac_input,
    one_steam,
    rockstar,
    sound,
    steam_client,
    windows_input,
)
from .engine import log_sizes, new_log_lines
from .monitor import MENU, processes, windows_free, windows_part
from .paths import ROOT
from .running import START_SECONDS
from .store import event

SAVES_BEGIN = 8  # Seconds until Steam starts to upload the saves of a game that has just closed
FOLLOW = ROOT / "native/bin/window-follow.exe"
PLACE = ROOT / "native/bin/window-place.exe"


def setup_state(key, inst, profile):
    """Everything the game needs beyond its own files, in the order Play puts it in place. False = Play will do it.
    Extra launchers are listed separately, because the player installs those."""
    if not inst or not inst["ready"] or inst["where"] != "windows":
        return []
    steps = [("engine", engine.corrected())]
    if "app:rockstar" in profile["todo"]:
        steps += rockstar.steps(inst["dir"])
    if key.startswith("epic:"):
        steps.append(("epic_account", epic.has_account()))
    return steps


class Player:
    def __init__(self, running, profiles, game_languages, stores):
        self.running, self.profiles, self.languages, self.stores = running, profiles, game_languages, stores
        self.lock = threading.RLock()

    def launch(self, key, replace=False):
        """One game at a time: two would share the memory and the same bottle DLLs. `replace` closes the running one
        first."""
        run = self.running
        inst = library.installed().get(key) if replace else None
        if inst and inst["ready"] and not run.starting:
            others = run.games()
            run.close_others(key)
            if any(x.startswith("steam:") for x in others):
                time.sleep(SAVES_BEGIN)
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
            try:
                mac_input.first_time(key, hardware.gamepads())
            except (OSError, subprocess.SubprocessError) as e:  # The game runs without it too.
                event("error", action="mac_input", error=type(e).__name__)
            if g["store"] == "steam":
                if one_steam.to_mac():
                    event("mac_steam_restarted", key=key)
                if self.running.starting:
                    self.running.starting["at"] = time.time()  # The wait above is not the game's.
            if inst["dir"]:
                # Apple's HUD starts visible in native games and the monitor hides it with a broadcast;
                # with Windows Steam open that broadcast would show it there instead.
                hud.set_mac_app(inst["dir"], not steam_client.running())
            return store.launch_mac(key, g, language)
        steam_client.settle()
        p = self.prepare(key, g, inst)
        exe, logs = self.profiles.exe_of(key, g, inst), log_sizes()
        begin = lambda: store.launch_windows(key, g, inst, p, exe, language)
        again = begin()
        if not again:
            threading.Thread(target=self.watch_sound, args=(key, begin, logs), daemon=True).start()
            if g["store"] == "steam":
                threading.Thread(target=self.watch_question, args=(key, g["appid"], begin), daemon=True).start()
            for x in self.profiles.launchers(key, g, inst):
                threading.Thread(target=self.watch_service, args=(key, x, inst["dir"], begin), daemon=True).start()
        if again:
            rockstar.begin(key, again, self.running, self.follow_window)

    def prepare(self, key, g, inst):
        """The Windows side: the engine, extra launchers, the game's files and settings. -> the profile used"""
        self.profiles.write(key)
        p = self.profiles.profile(key, g, {key: inst}, engine=graphics.engine(inst["dir"]))
        extra, have = [x[4:] for x in p["todo"] if x.startswith("app:")], apps.installed(engine.folder())
        if not all(have[x] for x in extra):
            raise RuntimeError("component_missing")
        if not engine.ensure(windows_free):
            event("engine_unknown")
        for x in extra:
            apps.prepare(x)
        if "rockstar" in extra:
            rockstar.prepare_game(inst["dir"])
        bottle.no_crash_window()
        sound.write(key)
        if g["store"] == "gog":
            gog.complete(inst["dir"])
        dosbox.prepare(inst["dir"])
        d = displays.choose(displays.connected(), choices.display(key)) if p["replace"] else None
        size = (d["width"], d["height"]) if d else None
        graphics.replace(inst["dir"], p["replace"], bottle.users_dir(), size)
        self.profiles.write_graphics(key, inst, p)
        try:
            windows_input.prepare(key, bottle.users_dir(), hardware.gamepads())
        except (OSError, ValueError, subprocess.SubprocessError) as e:  # The game runs without it too.
            event("error", action="windows_input", error=type(e).__name__)
        return p

    # ---- monitors

    def use_display(self, key, inst):
        """Tell the game its monitor and match the resolution to it. Games without such a setting open where they like,
        and `begun` moves their window."""
        if inst["where"] != "windows":
            return
        monitors, user = displays.connected(max_age=0), choices.of(key)
        d = displays.choose(monitors, choices.display(key))
        if not d:
            return
        if graphics.picks_monitor(key):
            graphics.set_output(key, bottle.users_dir(), displays.number(monitors, d))
        size, seen = "%dx%d" % (d["width"], d["height"]), user.get("fitted")
        # Otherwise only when the monitor changed, so a resolution picked inside the game stays.
        if graphics.always_fits(key) or size != seen and (seen or not d["main"]):
            graphics.fit(key, inst["dir"], bottle.users_dir(), d["width"], d["height"])
        if size != seen:
            choices.save(key, fitted=size)

    def begun(self, key, exe):
        """The game's program runs now, however it was started. Without a chosen monitor nobody touches its window, and
        a game that reads the monitor from its own file needs no help."""
        if not graphics.picks_monitor(key) and choices.display(key):
            # Whisky lays out the DLLs of whatever it starts, so the helper asks for the same ones as the game.
            engine.write_settings(PLACE, overrides=self.profiles.settings_for(key))
            self.aim(PLACE, exe.replace("\\", "/").rsplit("/", 1)[-1], key)

    def follow_window(self, key):
        """Put the running game on the chosen monitor and let its window follow the player from there on."""
        if name := graphics.followed(key):
            self.aim(FOLLOW, name, key)

    def aim(self, helper, name, key):
        """A helper started before goes first: two would pull the window apart."""
        d = displays.choose(displays.connected(max_age=0), choices.display(key))
        if not d or not helper.exists():
            return
        for row in processes():
            if row[3].lower().endswith("\\" + helper.name):
                os.kill(row[0], signal.SIGTERM)
        engine.start(
            "window",
            helper,
            name,
            str(d["x"] + d["width"] // 2),
            str(d["y"] + d["height"] // 2),
        )

    def window_moved(self, key, display):
        """The player dragged the game to another monitor. While the chosen one is unplugged the choice stays:
        the game went to the main monitor only because it had to."""
        ids = [d["id"] for d in displays.connected(max_age=0)]
        chosen = choices.display(key)
        if display in ids and display != chosen and (chosen is None or chosen in ids) and graphics.picks_monitor(key):
            choices.save(key, display=display)
            event("window_moved", key=key, display=display)

    def set_display(self, key, display):
        if key not in library.load()["games"]:
            raise KeyError(key)
        choices.save(key, display=display)
        row = self.running.games().get(key)
        if row and library.installed()[key]["where"] == "windows":
            self.follow_window(key)
            self.begun(key, row[3])

    # ---- trouble at the start

    def watch_question(self, key, appid, again, pause=1, patience=6):
        """Steam runs hidden, and a question it asks before the start (about the controller, the cloud) stays unseen.
        Show its window and start again, because a question asked while it was hidden never appears."""
        run, since, waits, shown = self.running, time.time(), 0, False
        while run.starting and run.starting["key"] == key and time.time() - since < START_SECONDS:
            time.sleep(pause)
            waits = waits + 1 if steam_client.asks(appid) else 0
            if waits < patience:
                run.steam_asks = run.steam_asks if waits else None
                continue
            run.steam_asks = key
            if not shown:
                shown, waits = True, 0
                event("steam_asks", key=key)
                steam_client.tell("steam://open/games")
                time.sleep(8 * pause)
                if not steam_client.asks(appid):
                    continue
                run.starting = {"key": key, "at": time.time()}
                since = time.time()
                again()
        run.steam_asks = None

    def watch_service(self, key, name, folder, again, tries=4, pause=1):
        """The store starts its program (EA, Ubisoft) before the game, and the game waits for it. The engine now and
        then drops that program in its first seconds, and then the game never comes: start both again."""
        run, seen, gone, needle = self.running, False, 0, windows_part(folder.rstrip("/")).lower()
        while run.starting and run.starting["key"] == key and time.time() - run.starting["at"] < START_SECONDS:
            time.sleep(pause)
            rows = processes()
            if any(needle in r[3].lower() for r in rows):
                return  # The game's own program, or its menu, has taken over.
            alive = bool(clients.main_process(name, rows))
            updating = any(
                re.search(r"updat|install", r[3].rsplit("\\", 1)[-1], re.I) for r in clients.programs(name, rows)
            )
            gone = 0 if alive or updating or not seen else gone + 1
            seen = seen or alive
            if gone < 3:
                continue
            tries -= 1
            event("service_failed", key=key, app=name, left=tries)
            clients.Clients.end_leftovers(name)
            time.sleep(5 * pause)  # Until Steam has noticed that this start is over.
            if not run.starting or run.starting["key"] != key:
                return
            if not tries:
                run.start_error, run.starting = {"key": key, "code": "service_failed"}, None
                return
            seen, gone, run.starting = False, 0, {"key": key, "at": time.time()}
            again()

    def watch_sound(self, key, again, logs, tries=4, pause=1, seconds=25):
        """macOS 26 sometimes kills an Intel program that opens the sound device a second time: a check fails inside
        Apple's own audio library. engine_sound prevents it; this is for an engine that does not take the guard."""
        run, first, seen = self.running, time.time(), None
        while time.time() - first < START_SECONDS and not (seen and time.time() - seen > seconds):
            time.sleep(pause)
            alive = run.games().get(key)
            if alive and MENU.search(alive[3]):
                return  # From here on the player starts the games by hand.
            seen = seen or alive and time.time()
            if not any(advisor.scan_log([x]).get("mac_sound") for x in new_log_lines(logs)):
                continue
            tries -= 1
            event("mac_sound", key=key, left=tries)
            if alive:
                os.kill(alive[0], signal.SIGKILL)
            for _ in range(20):  # The recording of the failed start has to end first.
                if key not in run.games() and not run.current:
                    break
                time.sleep(pause)
            if not tries:
                run.start_error, run.starting = {"key": key, "code": "mac_sound"}, None
                return
            logs, first, seen = log_sizes(), time.time(), None
            run.starting = {"key": key, "at": first}
            again()
