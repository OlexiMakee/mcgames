"""Use cases behind both the window and the command line."""
import os
import re
import signal
import subprocess
import threading
import time
from pathlib import Path

from . import advisor, apps, bottle, compat, displays, engine, epic, graphics, hardware, hud, languages, library, rules, setup, steam, vibration
from .monitor import Monitor, find_game, find_games, game_programs, processes
from .paths import CACHE, DATA, MAC_STEAM, RECIPES, ROOT, STEAM_IN_BOTTLE, WHISKY_CMD
from .store import THEMES, append_jsonl, config, event, read_json, read_jsonl, set_config, write_json

HELPER_EXE = re.compile(r"redist|setup|unins|crash|report|install|dxweb|dotnet|cleanup|launcher|touchup", re.I)
OVERLAY_ITEMS = ("fps", "gpu", "cpu", "ram", "vram", "swap", "gpu_c", "cpu_c")
USER = DATA / "user_profiles.json"
SUGGESTIONS = DATA / "suggestions.json"
FEEDBACK = DATA / "feedback.jsonl"
PROBLEMS = {"low_fps", "stutter", "glitches", "crash", "no_start", "controller", "sound"}
ASK_SECONDS = 120
# Steam may still sync saves or install runtimes; after this the launch counts as failed.
START_SECONDS = 180
FOLLOW = ROOT / "native/bin/window-follow.exe"


def main_exe(folder, known=()):
    """The program Whisky should attach the profile to: known names first, then the largest non-helper."""
    exes = [p for p in Path(folder).rglob("*") if p.suffix.lower() == ".exe" and p.is_file()]
    names = {k.lower() for k in known}
    for p in sorted(exes):
        if p.name.lower() in names:
            return p
    main = [p for p in exes if not HELPER_EXE.search(p.name)] or exes
    return max(main, key=lambda p: (p.stat().st_size, str(p)), default=None)


class Service:
    def __init__(self, watch=True):
        self.lock = threading.RLock()
        self.language_lock = threading.Lock()
        self.setup_job = None  # {step, done, total} while the common parts are being installed, {failed: {...}} after a failure
        self.mic = None  # The Mac's answer about the microphone, reported by the window: allowed, denied, ask
        self.component = None  # What is being installed for a game: {app, stage, done, total}
        self.hw = hardware.detect()
        self.evidence = compat.Evidence()
        self.busy = {}
        self.ask = None
        self.starting = None
        self.start_error = None  # {key, code}: the last start that came to nothing
        self.monitor = Monitor(library.installed, self.settings_for, self.session_ended, self.setup_for) if watch else None
        if watch:
            self.monitor.start()

    # ---- reading

    def curated(self):
        return read_json(RECIPES / "curated.json", {})

    def history(self):
        """{key: [sessions, oldest first]}, each with the player's answer attached."""
        said = {f["session"]: f for f in read_jsonl(FEEDBACK)}
        out = {}
        for s in read_jsonl(DATA / "sessions.jsonl"):
            if s["id"] in said:
                s["feedback"] = said[s["id"]]
            out.setdefault(s["key"], []).append(s)
        return out

    def profile_for(self, key, game, installed, curated=None, users=None, own=None, engine=None):
        curated = self.curated() if curated is None else curated
        users = read_json(USER, {}) if users is None else users
        own = self.history().get(key, []) if own is None else own
        return rules.profile(game, self.evidence.for_game(key, game), self.hw, curated.get(key),
                             installed.get(key), users.get(key), own, engine)

    def setup_for(self, key, inst):
        return graphics.current(key, inst["dir"], self.users_dir()) if inst["where"] == "windows" else {}

    def fps_table(self, key):
        """Latest result for each group of settings, newest first."""
        out = {}
        for s in reversed(self.history().get(key, [])):
            for g in s["summary"].get("by_settings", []):
                row = {"translator": s["settings"].get("graphicsBackend"), **g,
                       "level": g["level"] or s["settings"].get("level"), "start": s["start"]}
                out.setdefault(tuple(row[k] for k in ("translator", "resolution", "level", "fps_cap")), row)
        return list(out.values())[:8]

    def settings_for(self, key):
        game = library.load()["games"].get(key)
        if not game:
            return {}
        p = self.profile_for(key, game, library.installed())
        return {**p["settings"], "level": self.level(key, p)} if p["where"] == "windows" else p["settings"]

    def state(self):
        lib, inst = library.load(), library.installed()
        curated, users = self.curated(), read_json(USER, {})
        sessions = self.history()
        games = []
        for key, g in lib["games"].items():
            p = self.profile_for(key, g, inst, curated, users, sessions.get(key, []))
            last = sessions.get(key, [None])[-1]
            games.append({"key": key, **g, "verdict": p["verdict"], "score": p["score"], "where": p["where"],
                          "installed": inst.get(key), "last": last and {
                              "start": last["start"], "seconds": last["seconds"]}})
        return {"games": games, "hardware": self.hw, "config": config(), "refreshed": lib["at"],
                "refresh": read_json(CACHE / "refresh.json", {}), "epic_signed_in": self.epic_ok(),
                "suggestions": [s for s in read_json(SUGGESTIONS, []) if s["status"] == "open"],
                "store_language": self.store_language(), "setup": setup.state(), "steam_signed_in": self.steam_ok(),
                "support": self.support(), **self.live()}

    def live(self):
        """Cheap enough to poll. `stamp` changes when the page should reload the full state."""
        mon, inst, rows = self.monitor, library.installed(), processes()
        games = self.running_games(rows, inst)
        files = (library.GAMES, SUGGESTIONS, USER, FEEDBACK, DATA / "sessions.jsonl", DATA / "config.json")
        stamp = [p.stat().st_mtime_ns if p.exists() else 0 for p in files]
        c = config()
        return {"lang": c["lang"], "ask": self.ask, "overlay": self.overlay_on(mon and mon.current and mon.current["key"]), "overlay_items": c["overlay_items"], "ram_gb": self.hw["ram_gb"], "running": mon and mon.current and {**mon.current, "live": mon.live}, "busy": self.busy,
                "running_games": sorted(games), "starting": self.starting and self.starting["key"], "start_error": self.start_error, "theme": c["theme"], "theme_light": c["theme_light"], "theme_dark": c["theme_dark"],
                "displays": displays.connected(), "gamepads": hardware.gamepads(), "disk": hardware.disk(),
                "component": self.component_state(rows) or self.component, "downloads": self.downloads(inst),
                "steam_running": self.steam_running(rows), "setup_job": self.setup_job, "mic": self.mic,
                "stamp": "%x" % (hash((tuple(stamp), tuple(sorted((k, v["ready"]) for k, v in inst.items()))))
                                 & 0xffffffffffff)}

    def downloads(self, inst):
        """{key: numbers for the bar}. {"stopped": True} = an Epic download that broke off and can go on."""
        out = {k: {"done": i["done"], "total": i["total"], "percent": 100 * i["done"] / i["total"] if i["total"] else 0}
               for k, i in inst.items() if not i["ready"]}
        active = epic.installing()
        for log in (CACHE / "run").glob("epic-*.log"):
            app = log.stem[5:]
            if app in active:
                out["epic:" + app] = {"percent": 0, **epic.progress(log)}
            elif "epic:" + app not in inst and epic.interrupted(app):
                out["epic:" + app] = {"stopped": True, **epic.progress(log)}
        return out

    def epic_ok(self):
        # The signed-in flag lives in one file; asking legendary on every poll would start a process.
        return (Path.home() / ".config/legendary/user.json").exists()

    def game(self, key):
        g = library.load()["games"][key]
        inst = library.installed()
        ev = self.evidence.for_game(key, g)
        w, mine = ev["whisky"], inst.get(key)
        p = self.profile_for(key, g, inst, engine=mine and graphics.engine(mine["dir"]))
        have = apps.installed(bottle.bottle_path())
        return {"key": key, **g, "installed": mine, "profile": p,
                "apps": {x[4:]: have[x[4:]] for x in p["todo"] if x.startswith("app:")},
                "graphics": self.graphics_state(key, mine, p), "setup": self.setup_state(key, mine, p),
                "display": read_json(USER, {}).get(key, {}).get("display"),
                "moves_live": bool(graphics.followed(key)),
                "picks_monitor": bool(mine and mine["where"] == "windows" and graphics.picks_monitor(key)),
                "language": self.language_state(key, g, mine), "overlay": self.overlay_on(key),
                "vibration": vibration.state(key, inst[key]["dir"]) if inst.get(key, {}).get("ready") else None,
                "facts": {"d3d": (ev["pcgw"] or {}).get("d3d"),
                          "arch": {k: (ev["pcgw"] or {}).get(k) for k in ("mac32", "mac64", "mac_arm")},
                          "native": (ev["agw"] or {}).get("native"), "rosetta": (ev["agw"] or {}).get("rosetta"),
                          "players": self.closest(rules.reports(ev, p["where"])), "pad": (ev["pcgw"] or {}).get("pad"),
                          "anticheat": (ev["pcgw"] or {}).get("anticheat"),
                          "crossover": (ev["agw"] or {}).get("crossover"), "wine": (ev["agw"] or {}).get("wine"),
                          "reports": (ev["agw"] or {}).get("reports", []), "agw_notes": ((ev["agw"] or {}).get("notes") or "").split("{{")[0].strip(),
                          "bridgeplay": ev["bridgeplay"], "whisky": w and w["rating"],
                          "whisky_notes": (w or {}).get("notes") or [],
                          "pages": {k: ev[k]["page"] for k in ("pcgw", "agw") if ev[k]}},
                "fps": self.fps_table(key),
                "sessions": self.history().get(key, [])[-10:],
                "suggestions": [s for s in read_json(SUGGESTIONS, []) if s["key"] == key][-10:]}

    def closest(self, reports):
        """Nearest hardware first; the page shows only a few."""
        return sorted(reports, key=lambda r: -rules.closeness(r["chip"], self.hw["chip"]))[:8]

    # ---- the game's own graphics settings

    def level(self, key, profile):
        """Chosen level, or the recommended one. 'off' = never touch the game's files."""
        return read_json(USER, {}).get(key, {}).get("level") or profile["level"]

    def users_dir(self):
        return bottle.users_dir()

    def graphics_state(self, key, inst, profile):
        if not inst or not inst["ready"] or inst["where"] != "windows":
            return None
        if not graphics.plan(key, inst["dir"], self.users_dir(), "medium"):
            return None
        return {"level": read_json(USER, {}).get(key, {}).get("level"), "recommended": profile["level"],
                "source": profile["level_source"]}

    def apply_graphics(self, key, inst, profile):
        """Write a level once. Later changes made inside the game stay until another level is chosen."""
        level, users = self.level(key, profile), read_json(USER, {})
        done = users.get(key, {}).get("applied") == level and not graphics.on_auto(key, self.users_dir())
        if level == "off" or done or not graphics.ready(key, self.users_dir()):
            return
        if graphics.apply(key, inst["dir"], self.users_dir(), level):
            event("graphics", key=key, level=level)
        if graphics.plan(key, inst["dir"], self.users_dir(), level):
            self.save_user(key, applied=level)

    def check_graphics(self, key):
        """After the first session with a level: write it once more if the game reset it."""
        user, inst = read_json(USER, {}).get(key, {}), library.installed().get(key)
        if inst and user.get("applied") and user.get("checked") != user["applied"]:
            self.save_user(key, checked=user["applied"])
            if graphics.was_reset(key, inst["dir"], self.users_dir(), user["applied"]):
                self.save_user(key, applied=None)
                event("graphics_reset_by_game", key=key)

    def save_user(self, key, **changes):
        with self.lock:
            users = read_json(USER, {})
            users[key] = {**users.get(key, {}), **changes}
            write_json(USER, users)

    # ---- language

    def language_state(self, key, game, inst):
        """What the page offers. `known` False = no source lists this game's languages, so only the main ones show."""
        wiki = self.evidence.for_game(key, game)["pcgw"]
        found = languages.offered(key, wiki)
        known = bool(found)
        found = found or [{"id": x, "audio": False} for x in languages.MAIN]
        if inst and inst["ready"] and inst["where"] == "windows":
            found = [x for x in found if graphics.has_language(key, inst["dir"], x["id"])]
        default, ids = config()["game_language"], [x["id"] for x in found]
        choice, default = read_json(USER, {}).get(key, {}).get("language"), default if default in ids else None
        now = [choice, default]
        if inst and key.startswith("steam:"):
            now.append(languages.steam_language(self.manifest(key, inst).read_text("utf-8")))
        elif key.startswith("steam:"):
            now.append(languages.client_language("windows", bottle.bottle_path()))
        return {"choice": choice, "known": known, "default": default,
                "now": next((x for x in (*now, "english") if x in ids), None),
                "options": [{**x, "code": languages.CODE[x["id"]]} for x in found]}

    def language(self, key, inst=None):
        """Chosen for the game, else the common one when the game has it, else None = leave as is."""
        s = self.language_state(key, library.load()["games"][key], inst)
        return s["choice"] or s["default"]

    def set_language(self, key, language):
        game, inst = library.load()["games"][key], library.installed().get(key)
        if language is not None and language not in [x["id"] for x in self.language_state(key, game, inst)["options"]]:
            raise ValueError("bad_settings")
        if language == config()["game_language"]:
            language = None  # Same as the store: follow it from now on.
        self.save_user(key, language=language, language_written=None)
        event("language", key=key, language=language)
        self.sync_languages_soon()

    def manifest(self, key, inst):
        base = MAC_STEAM if inst["where"] == "mac" else bottle.bottle_path() / STEAM_IN_BOTTLE
        return base / "steamapps" / ("appmanifest_%s.acf" % key[6:])

    def store_language(self):
        """What the settings page shows: the chosen language, else the one Windows Steam uses now."""
        return config()["game_language"] or languages.client_language("windows", bottle.bottle_path()) or "english"

    def pending_clients(self):
        """Steam clients whose own language differs from the chosen one."""
        want = config()["game_language"]
        now = {w: languages.client_language(w, bottle.bottle_path()) for w in ("mac", "windows")}
        return {w for w, x in now.items() if want and x and x != want}

    def pending_languages(self):
        """{where: [(manifest, language)]} for installed Steam games set to another language."""
        games, out = library.load()["games"], {}
        for key, inst in library.installed().items():
            if not key.startswith("steam:") or key not in games:
                continue
            want = self.language(key, inst)
            p = self.manifest(key, inst)
            if want and languages.steam_language(p.read_text("utf-8")) != want:
                out.setdefault(inst["where"], []).append((p, want))
        return out

    def sync_languages(self):
        """Steam reads a game's language only at start-up, so it is closed for the change. True if anything changed."""
        with self.language_lock:
            pending, clients, want = self.pending_languages(), self.pending_clients(), config()["game_language"]
            if "windows" in pending or "windows" in clients:
                self.stop_steam()
                self.wait_until(lambda: not self.steam_running())
                if "windows" in clients:
                    bottle.set_client_language(want)
                self.write_languages(pending.get("windows", []))
                self.start_steam()
            if "mac" in pending or "mac" in clients:
                running = lambda: subprocess.run(["/usr/bin/pgrep", "-x", "steam_osx"], capture_output=True).returncode == 0
                was = running()
                if was:
                    subprocess.run(["/usr/bin/open", "-g", "steam://exit"], check=True, timeout=20)
                    self.wait_until(lambda: not running())
                if "mac" in clients:
                    p = MAC_STEAM / "registry.vdf"
                    tmp = p.with_suffix(".gamedeck")
                    tmp.write_text(languages.set_mac_client_language(p.read_text("utf-8"), want), "utf-8")
                    os.replace(tmp, p)
                self.write_languages(pending.get("mac", []))
                if was:
                    subprocess.run(["/usr/bin/open", "-g", "-a", "Steam"], check=True, timeout=20)
            return bool(pending or clients)

    def write_languages(self, rows):
        for p, language in rows:
            tmp = p.with_suffix(".gamedeck")
            tmp.write_text(languages.set_steam_language(p.read_text("utf-8"), language), "utf-8")
            os.replace(tmp, p)
            event("language_written", file=p.name, language=language)

    def wait_until(self, done, seconds=40):
        for _ in range(seconds):
            if done():
                return
            time.sleep(1)
        raise RuntimeError("steam_did_not_start")

    def sync_languages_soon(self):
        """Not while a game runs: the next start of any game does it instead."""
        if self.running_games() or self.starting or not (self.pending_languages() or self.pending_clients()):
            return

        def work():
            try:
                self.sync_languages()
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
                event("error", action="language", error=str(e)[:300])
            finally:
                self.busy.pop("language", None)
        with self.lock:
            if "language" in self.busy:
                return
            self.busy["language"] = int(time.time())
        threading.Thread(target=work, daemon=True).start()

    def apply_language(self, key, inst):
        """Before a start: Steam's setting, then the game's own file where the game keeps one."""
        if key.startswith("steam:") and self.sync_languages():
            # Steam needs a moment to notice that the new language has files to download.
            time.sleep(6)
            if not library.installed()[key]["ready"]:
                raise RuntimeError("language_loading")
        want = self.language(key, inst)
        if want and inst["where"] == "windows" and read_json(USER, {}).get(key, {}).get("language_written") != want:
            if graphics.write_language(key, inst["dir"], self.users_dir(), want):
                self.save_user(key, language_written=want)

    # ---- playing

    def steam_exe(self):
        return bottle.bottle_path() / STEAM_IN_BOTTLE / "steam.exe"

    def steam_running(self, rows=None):
        return any(r[3].lower().endswith("\\steam.exe") for r in (processes() if rows is None else rows))

    def running_games(self, rows=None, installed=None):
        """Every running library game, also those started without the launcher."""
        games = find_games(processes() if rows is None else rows, installed or library.installed())
        if self.starting and (self.starting["key"] in games or time.time() - self.starting["at"] > START_SECONDS):
            self.starting = None
        return games

    def use_display(self, key, inst):
        """Tell the game its monitor and match the resolution to it. Games without such a setting open on the main one."""
        if inst["where"] != "windows":
            return
        monitors, user = displays.connected(max_age=0), read_json(USER, {}).get(key, {})
        picks = graphics.picks_monitor(key)
        d = displays.choose(monitors, user.get("display") if picks else None)
        if not d:
            return
        if picks:
            graphics.set_output(key, self.users_dir(), displays.number(monitors, d))
        size, seen = "%dx%d" % (d["width"], d["height"]), user.get("fitted")
        # Otherwise only when the monitor changed, so a resolution picked inside the game stays.
        if graphics.always_fits(key) or size != seen and (seen or not d["main"]):
            graphics.fit(key, inst["dir"], self.users_dir(), d["width"], d["height"])
        if size != seen:
            self.save_user(key, fitted=size)

    def follow_window(self, key):
        """Put the running game on the chosen monitor and let its window follow the player from there on.
        A helper started before goes first: two would pull the window apart."""
        name = graphics.followed(key)
        d = displays.choose(displays.connected(max_age=0), read_json(USER, {}).get(key, {}).get("display"))
        if not name or not d or not FOLLOW.exists():
            return
        for row in processes():
            if row[3].lower().endswith("\\" + FOLLOW.name):
                os.kill(row[0], signal.SIGTERM)
        self.spawn([str(WHISKY_CMD), "run", config()["bottle"], str(FOLLOW), "--", name, str(d["x"] + d["width"] // 2),
                    str(d["y"] + d["height"] // 2)], "window")

    def window_moved(self, key, display):
        """The player dragged the game to another monitor. While the chosen one is unplugged the choice stays:
        the game went to the main monitor only because it had to."""
        ids = [d["id"] for d in displays.connected(max_age=0)]
        chosen = read_json(USER, {}).get(key, {}).get("display")
        if display in ids and display != chosen and (chosen is None or chosen in ids) and graphics.picks_monitor(key):
            self.save_user(key, display=display)
            event("window_moved", key=key, display=display)

    def set_display(self, key, display):
        if key not in library.load()["games"]:
            raise KeyError(key)
        self.save_user(key, display=display)
        if key in self.running_games():
            self.follow_window(key)

    def exe_of(self, key, g, inst):
        w = self.evidence.for_game(key, g)["whisky"]
        return Path(inst["dir"]) / inst["exe"] if inst.get("exe") else main_exe(
            inst["dir"], w["exeNames"] if w else ())

    def apply_profile(self, key):
        """Write the profile into Whisky. False when there is nothing to write yet."""
        inst = library.installed().get(key)
        if not inst or inst["where"] != "windows":
            return False
        g = library.load()["games"][key]
        exe = self.exe_of(key, g, inst)
        if not exe:
            return False
        s = self.profile_for(key, g, {key: inst})["settings"]
        if bottle.write_settings(exe, overrides=s):
            event("profile_applied", key=key, exe=exe.name, settings=s)
        if s.get("graphicsBackend") == "dxmt" and g["store"] == "steam":
            bottle.without_steam_overlay(exe.name)
        return True

    def start_steam(self):
        """Start the Windows client with the hidden HUD; games inherit it. No-op when already up."""
        if self.steam_running():
            return False
        c = config()
        bottle.ensure_registered()
        bottle.write_settings(self.steam_exe(), environment=hud.ENVIRONMENT)
        log = self.steam_exe().parent / "logs/console_log.txt"
        size = log.stat().st_size if log.exists() else 0
        self.spawn([str(WHISKY_CMD), "run", c["bottle"], str(self.steam_exe()), "--", "-silent"], "steam")
        for _ in range(90):
            time.sleep(1)
            if steam.is_ready(log, size):
                # Its window helper loads the bottle's DLLs last; the game's may replace them only after that.
                time.sleep(3)
                return True
        raise RuntimeError("steam_did_not_start")

    def stop_steam(self):
        if find_game(processes(), library.installed()):
            raise RuntimeError("game_is_running")
        if self.steam_running():
            self.spawn([str(WHISKY_CMD), "run", config()["bottle"], str(self.steam_exe()), "--", "-shutdown"], "steam")

    def launch(self, key, replace=False):
        """One game at a time: two would share 16 GB and the same bottle DLLs. `replace` closes the running one first."""
        inst = library.installed().get(key) if replace else None
        if inst and inst["ready"] and not self.starting:
            self.close_games(key)
        with self.lock:
            if self.running_games() or self.starting:
                raise RuntimeError("other_game")
            self.starting, self.start_error = {"key": key, "at": time.time()}, None
        try:
            self.start_game(key)
        except BaseException:
            self.starting = None
            raise

    def close_games(self, keep, seconds=30):
        """Close every other game and wait until its session is saved."""
        for other in self.running_games():
            if other != keep:
                self.stop_game(other)
        for _ in range(seconds * 2):
            cur = self.monitor and self.monitor.current
            if not set(self.running_games()) - {keep} and (not cur or cur["key"] == keep):
                return
            time.sleep(0.5)
        raise RuntimeError("other_game")

    def start_game(self, key):
        g, inst = library.load()["games"][key], library.installed().get(key)
        if not inst or not inst["ready"]:
            raise RuntimeError("not_installed")
        self.apply_language(key, inst)
        event("launch", key=key)
        self.use_display(key, inst)
        if inst["where"] == "mac":
            if inst["dir"]:
                # Apple's HUD starts visible in native games and the monitor hides it with a broadcast;
                # with Windows Steam open that broadcast would show it there instead.
                hud.set_mac_app(inst["dir"], not self.steam_running())
            if g["store"] == "steam":
                subprocess.run(["/usr/bin/open", "steam://run/%d" % g["appid"]], check=True, timeout=20)
            else:
                self.spawn(epic.launch_command(g["app"], True) + self.epic_language(key, inst), key)
            return
        self.apply_profile(key)
        p = self.profile_for(key, g, {key: inst}, engine=graphics.engine(inst["dir"]))
        have = apps.installed(bottle.bottle_path())
        if any(x.startswith("app:") and not have[x[4:]] for x in p["todo"]):
            raise RuntimeError("component_missing")
        if not engine.correct():
            event("engine_unknown")
        for x in p["todo"]:
            if x.startswith("app:"):
                self.prepare_app(x[4:])
        graphics.replace(inst["dir"], p["replace"])
        self.apply_graphics(key, inst, p)
        if g["store"] == "steam":
            self.start_steam()
            if p["args"]:
                self.spawn(["/bin/sh", "-c", bottle.applaunch(
                    self.steam_exe(), self.exe_of(key, g, inst), ["-applaunch", str(g["appid"]), *p["args"]])], key)
            else:
                self.spawn([str(WHISKY_CMD), "launch", str(g["appid"]), "--bottle", config()["bottle"]], key)
        else:
            exe = Path(inst["dir"]) / inst["exe"]
            bottle.ensure_registered()
            bottle.write_settings(exe, environment=hud.ENVIRONMENT)
            env = {"GAMEDECK_BOTTLE": config()["bottle"]}
            if "app:rockstar" in p["todo"]:
                # Whisky takes the settings from the program it starts, here the stand-in parent. The game shares
                # them with the Rockstar launcher, which runs on nothing but DXMT.
                bottle.write_settings(epic.PARENT, overrides=apps.SETTINGS["rockstar"], environment=hud.ENVIRONMENT)
                env["GAMEDECK_PARENT"] = str(epic.PARENT)
                for x in game_programs(inst["dir"]):
                    bottle.keep_off_d3dmetal(x)
                    bottle.use_dxmt(x)
            command = epic.launch_command(g["app"], False) + self.epic_language(key, inst) + p["args"]
            if "app:rockstar" not in p["todo"]:
                return self.spawn(command, key, **env)
            rows = processes()
            if apps.rockstar_failed(bottle.bottle_path()) or not any(r[3].lower().endswith("\\launcher.exe") for r in apps.rockstar_programs(rows)):
                self.close_rockstar()
            self.spawn(command, key, **env)
            threading.Thread(target=self.watch_rockstar, args=(key, lambda: self.spawn(command, key, **env)), daemon=True).start()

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
        while self.starting and self.starting["key"] == key:
            time.sleep(pause)
            if key in self.running_games():
                return self.follow_window(key)
            if not apps.rockstar_failed(bottle.bottle_path(), since):
                continue
            event("rockstar_failed", key=key, left=tries - 1)
            self.close_rockstar()
            if not self.starting:
                return
            tries -= 1
            if not tries:
                self.start_error, self.starting = {"key": key, "code": "rockstar_failed"}, None
                return
            since = time.time()
            self.starting = {"key": key, "at": since}
            again()

    def epic_language(self, key, inst):
        want = self.language(key, inst)
        return ["--language", languages.CODE[want]] if want else []

    def install(self, key):
        g = library.load()["games"][key]
        p = self.profile_for(key, g, library.installed())
        where = p["where"]
        event("install", key=key, where=where)
        if g["store"] == "epic":
            if not self.epic_ok():
                raise RuntimeError("epic_sign_in")
            if epic.installing():
                raise RuntimeError("epic_busy")
            # A fresh log: the bar reads the size from its beginning.
            self.run_log(key).unlink(missing_ok=True)
            self.spawn(epic.install_command(g["app"], where == "mac", bottle.bottle_path()), key)
        elif where == "mac":
            subprocess.run(["/usr/bin/open", "steam://install/%d" % g["appid"]], check=True, timeout=20)
        elif p.get("branch"):
            self.install_branch(g, p["branch"])
        else:
            self.start_steam()
            self.spawn([str(WHISKY_CMD), "run", config()["bottle"], str(self.steam_exe()), "--",
                        "steam://install/%d" % g["appid"]], "steam")

    def install_branch(self, g, branch):
        """Steam reads the branch from the manifest at start-up and downloads that version."""
        p = bottle.bottle_path() / STEAM_IN_BOTTLE / "steamapps" / ("appmanifest_%d.acf" % g["appid"])
        if p.exists():
            return
        self.stop_steam()
        for _ in range(40):
            if not self.steam_running():
                break
            time.sleep(1)
        else:
            raise RuntimeError("steam_did_not_start")
        folder = re.sub(r'[<>:"/\\|?*]', "", re.split(r" [—–] ", g["name"])[0]).strip()
        p.write_text(steam.manifest(g["appid"], g["name"], folder, branch, self.language("steam:%d" % g["appid"]) or "english"), "utf-8")
        self.start_steam()

    def install_components(self, key):
        """The person pressed the button; each vendor's own window then shows its terms."""
        p = self.profile_for(key, library.load()["games"][key], library.installed())
        have = apps.installed(bottle.bottle_path())
        names = [x[4:] for x in p["todo"] if x.startswith("app:") and not have[x[4:]]]

        def work():
            try:
                for name in names:
                    self.component = {"app": name, "stage": "download", "done": 0, "total": 0}
                    exe = apps.download(name, lambda done, total: self.component.update(done=done, total=total))
                    self.component = {"app": name, "stage": "install"}
                    bottle.ensure_registered()
                    self.prepare_app(name)
                    self.spawn([str(WHISKY_CMD), "run", config()["bottle"], str(exe)], "app-" + name)
                    event("app_installer", app=name)
                    self.wait_until(lambda: apps.installing(processes()), 60)
                    while apps.installing(processes()):
                        self.prepare_app(name)
                        time.sleep(1)
                    # Rockstar adds its sign-in page only when the launcher opens for the first time.
                    for _ in range(180):
                        if self.prepare_app(name) or not apps.installed(bottle.bottle_path())[name]:
                            break
                        time.sleep(1)
                self.component = None
            except Exception as e:  # The bar must never stay on after a failure.
                event("error", action="install_components", error=str(e)[:300])
                self.component = {**self.component, "stage": "failed"}
        with self.lock:
            if not names or self.component_state(processes()):
                return
            self.component = {"app": names[0], "stage": "download", "done": 0, "total": 0}
        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def prepare_app(name):
        """What an extra launcher needs to work in Wine. -> True when nothing is left to do."""
        for exe in apps.programs(name, bottle.bottle_path()) if name in apps.SETTINGS else []:
            bottle.write_settings(exe, overrides=apps.SETTINGS[name])
        return apps.fix_rockstar(bottle.bottle_path()) if name == "rockstar" else True

    def setup_state(self, key, inst, profile):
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
            steps.append(("epic_account", self.epic_ok()))
        return steps

    def component_state(self, rows):
        c = self.component
        if c and c["stage"] != "failed":
            return dict(c)
        name = apps.installing(rows)
        return {"app": name, "stage": "install"} if name else None

    def stop_game(self, key=None):
        games = self.running_games()
        cur = self.monitor and self.monitor.current
        key = key or (cur and cur["key"])
        if key in games:
            if cur and cur["key"] == key:
                self.monitor.stopped_by_user = True
            os.kill(games[key][0], signal.SIGTERM)

    def launched(self, rows=None):
        """{pid: name} of everything that came from here: Windows programs, starts and downloads, the running Mac game."""
        rows = processes() if rows is None else rows
        out = {r[0]: r[3] for r in rows if re.match(r"[a-z]:\\", r[3], re.I)}
        out.update({v[0]: k for k, v in self.running_games(rows).items()})
        args = subprocess.run(["/bin/ps", "-Axo", "pid=,args="], capture_output=True, text=True).stdout
        for line in args.splitlines():
            pid, _, cmd = line.strip().partition(" ")
            # Only the program itself, so an editor or a shell that merely mentions these paths is left alone.
            runner, found, _ = cmd.partition(str(epic.LEGENDARY) + " ")
            if cmd.startswith(str(WHISKY_CMD) + " ") or found and re.search(r"(python[\d.]*|/sh) (-\S+ )*$", runner, re.I):
                out[int(pid)] = "start"
        return out

    def kill_all(self):
        """For a hang: end everything at once, without asking the programs. -> how many were ended"""
        before = self.launched()
        self.starting = self.start_error = None
        if self.monitor:
            self.monitor.stopped_by_user = True
        event("kill_all", programs=len(before))
        try:
            bottle.kill()
        except (OSError, subprocess.SubprocessError):
            pass
        for _ in range(10):
            left = {p: n for p, n in self.launched().items() if p in before}
            if not left:
                return len(before)
            for pid in left:
                try:
                    os.kill(pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
            time.sleep(0.3)
        raise RuntimeError("kill_failed")

    @staticmethod
    def run_log(tag):
        return CACHE / "run" / (re.sub(r"\W+", "-", tag) + ".log")

    def spawn(self, cmd, tag, **env):
        """Run detached, output to a file, so games survive the launcher window."""
        log = self.run_log(tag)
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("ab") as f:
            subprocess.Popen(cmd, stdout=f, stderr=f, stdin=subprocess.DEVNULL, start_new_session=True,
                             env={**os.environ, **env})

    # ---- learning

    def session_ended(self, s):
        self.check_graphics(s["key"])
        history = [x for x in read_jsonl(DATA / "sessions.jsonl") if x["key"] == s["key"] and x["id"] != s["id"]]
        b = s["settings"].get("graphicsBackend")
        other = [x for x in history if x["settings"].get("graphicsBackend") != b]
        tried = {x["settings"].get("graphicsBackend") for x in other
                 if x["exit"] == "early" or "crash" in x["log"]
                 or (x["summary"]["fps_avg"] and s["summary"]["fps_avg"]
                     and x["summary"]["fps_avg"] < s["summary"]["fps_avg"])}
        base = next((x["summary"] for x in reversed(other) if x["summary"]["fps_samples"] >= advisor.MIN_SAMPLES), None)
        found = advisor.advise(s, s["settings"], self.hw, base, tried, s["settings"].get("level"))
        self.suggest(s, found)
        if config()["ask_feedback"] and (s["seconds"] >= ASK_SECONDS or s["exit"] == "early"):
            self.ask = {"session": s["id"], "key": s["key"], "early": s["exit"] == "early"}

    def give_feedback(self, session, rating, problems=()):
        """rating good|ok|bad, or None when the player skipped the question."""
        self.ask = None
        if rating is None:
            return
        s = next(x for x in read_jsonl(DATA / "sessions.jsonl") if x["id"] == session)
        if rating not in rules.FEEDBACK or not set(problems) <= PROBLEMS:
            raise ValueError("bad_settings")
        append_jsonl(FEEDBACK, {"session": session, "key": s["key"], "rating": rating,
                                "problems": sorted(problems), "at": int(time.time())})
        tried = {x["settings"].get("graphicsBackend") for x in self.history()[s["key"]]
                 if x.get("feedback", {}).get("rating") == "bad"}
        found = advisor.from_feedback(rating, problems, s, s["settings"], self.hw, tried, s["settings"].get("level"))
        if found or rating == "good":
            self.suggest(s, found, "f")

    def suggest(self, s, found, mark=""):
        inst = library.installed()
        if self.profile_for(s["key"], library.load()["games"][s["key"]], inst).get("locked"):
            found = [a for a in found if not {"graphicsBackend", "rollback"} & set(a["change"] or {})]
        with self.lock:
            all_ = read_json(SUGGESTIONS, [])
            muted = {(x["code"], str(x["change"])) for x in all_ if x["key"] == s["key"] and x["status"] == "dismissed"}
            for x in all_:
                if x["key"] == s["key"] and x["status"] == "open":
                    x["status"] = "outdated"
            for i, a in enumerate(found):
                if (a["code"], str(a["change"])) not in muted:
                    all_.append({"id": "%s-%s%d" % (s["id"], mark, i), "key": s["key"], "status": "open", **a})
            write_json(SUGGESTIONS, all_)

    def decide(self, sid, accept):
        with self.lock:
            all_ = read_json(SUGGESTIONS, [])
            s = next(x for x in all_ if x["id"] == sid and x["status"] == "open")
            s["status"] = "applied" if accept else "dismissed"
            if accept and s["change"]:
                if s["change"].get("rollback"):
                    self.set_user(s["key"], self.previous(s["key"]))
                elif "level" in s["change"]:
                    self.set_level(s["key"], s["change"]["level"])
                else:
                    self.set_user(s["key"], s["change"])
            write_json(SUGGESTIONS, all_)
        event("suggestion", id=sid, accept=accept)

    def previous(self, key):
        now = self.settings_for(key).get("graphicsBackend")
        for s in reversed(read_jsonl(DATA / "sessions.jsonl")):
            if s["key"] == key and s["settings"].get("graphicsBackend") != now:
                return {"graphicsBackend": s["settings"].get("graphicsBackend")}
        return {"graphicsBackend": None}

    def set_user(self, key, settings):
        """settings {'graphicsBackend': name|None}; None returns to the recommended value."""
        b = settings.get("graphicsBackend")
        if set(settings) != {"graphicsBackend"} or (b is not None and not self.hw["backends"].get(b)):
            raise ValueError("bad_settings")
        self.save_user(key, settings=settings)
        event("user_profile", key=key, settings=settings)
        self.apply_profile(key)

    def set_level(self, key, level):
        """low|medium|high|off, or None for the recommended level."""
        if level not in (None, "off", *graphics.LEVELS):
            raise ValueError("bad_settings")
        self.save_user(key, level=level, applied=None)
        event("graphics_level", key=key, level=level)

    # ---- upkeep

    def refresh(self, background=True):
        def work():
            try:
                library.refresh()
                self.evidence = compat.Evidence()
                self.hw = hardware.detect()
            finally:
                self.busy.pop("refresh", None)
        with self.lock:
            if "refresh" in self.busy:
                return
            self.busy["refresh"] = int(time.time())
        if background:
            threading.Thread(target=work, daemon=True).start()
        else:
            work()

    def refresh_if_stale(self):
        if time.time() - library.load()["at"] > config()["refresh_hours"] * 3600:
            self.refresh()

    def set_config(self, **c):
        if not set(c.get("overlay_items", [])) <= set(OVERLAY_ITEMS):
            raise ValueError("bad_settings")
        if c.get("sort", "hours") not in ("hours", "name", "score"):
            raise ValueError("bad_settings")
        # The last light and the last dark choice are remembered for "same as macOS".
        kind = next((k for k, names in THEMES.items() if c.get("theme") in names), None)
        if c.get("theme", "auto") != "auto" and not kind or set(c) & set(THEMES):
            raise ValueError("bad_settings")
        if kind:
            c[kind] = c["theme"]
        if c.get("lang", "en") not in ("en", "uk"):
            raise ValueError("bad_settings")
        if c.get("game_language") not in (None, *languages.MAIN):
            raise ValueError("bad_settings")
        set_config(**c)
        if "game_language" in c:
            self.sync_languages_soon()

    def set_vibration(self, key, on):
        if find_game(processes(), library.installed()):
            raise RuntimeError("game_is_running")
        vibration.switch(key, library.installed()[key]["dir"], on)

    def overlay_on(self, key=None):
        """The game's own choice, else the common setting."""
        own = read_json(USER, {}).get(key, {}).get("overlay") if key else None
        return config()["overlay"] if own is None else own

    def set_overlay(self, key, on):
        if key not in library.load()["games"]:
            raise KeyError(key)
        self.save_user(key, overlay=None if on == config()["overlay"] else on)

    def toggle_overlay(self):
        """The shortcut and the button: for the running game, or for all when none runs."""
        cur = self.monitor and self.monitor.current
        with self.lock:
            if cur:
                self.set_overlay(cur["key"], not self.overlay_on(cur["key"]))
            else:
                set_config(overlay=not config()["overlay"])

    def show_files(self, key):
        inst = library.installed().get(key)
        if not inst or not Path(inst["dir"]).is_dir():
            raise RuntimeError("not_installed")
        subprocess.run(["/usr/bin/open", inst["dir"]], check=True, timeout=20)

    def steam_ok(self):
        """Someone has signed in to the Windows Steam of this bottle."""
        return (bottle.bottle_path() / STEAM_IN_BOTTLE / "config/loginusers.vdf").exists()

    def support(self):
        """Only web links and plain text get to the page: this file is edited by hand."""
        d = read_json(RECIPES / "support.json", {})
        return {"repository": d.get("repository", ""),
                "links": [x for x in d.get("links", []) if str(x.get("url", "")).startswith("https://")],
                "wallets": [x for x in d.get("wallets", []) if x.get("address")]}

    def install_setup(self):
        """The common parts, in the background. The same button repairs an installation."""
        with self.lock:
            if self.setup_job and "failed" not in self.setup_job:
                return
            if any(r[3].lower().endswith(".exe") for r in processes()):
                raise RuntimeError("windows_running")
            self.setup_job = {"step": "", "done": 0, "total": 0}

        def work():
            failed = {"all": "stopped"}
            try:
                failed = setup.install(lambda **job: setattr(self, "setup_job", job))
                self.hw = hardware.detect()
            finally:
                self.setup_job = {"failed": failed} if failed else None
            self.refresh()
        threading.Thread(target=work, daemon=True).start()

    def open_steam(self):
        """Its own window, for signing in. Steam updates itself first, so nothing here waits for it."""
        if not setup.has_steam():
            raise RuntimeError("setup_missing")
        bottle.ensure_registered()
        bottle.write_settings(self.steam_exe(), environment=hud.ENVIRONMENT)
        self.spawn([str(WHISKY_CMD), "run", config()["bottle"], str(self.steam_exe()), "--", "steam://open/main"], "steam")

    def set_mic(self, status):
        if status not in ("allowed", "denied", "ask"):
            raise ValueError("bad_settings")
        self.mic = status

    def open_mic_settings(self):
        """Only macOS itself can change the answer."""
        subprocess.run(["/usr/bin/open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone"], check=True, timeout=20)

    def epic_login(self, code):
        epic.login(code.strip())
        self.refresh()
