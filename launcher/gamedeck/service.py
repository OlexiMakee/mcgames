"""Puts the parts together and gathers what the window shows. Each part does one job:

profiles   which settings a game gets          running    what runs now, stop, kill all
languages  the language games start in         player     Play
games      install and remove                  components, parts  extra launchers and the common parts
learning   advice after a session              stores     Steam, Epic and GOG behind the same methods
clients    the stores' own programs"""

import subprocess
import threading
import time
from pathlib import Path

from . import (
    apps,
    choices,
    displays,
    engine,
    epic,
    gog,
    graphics,
    hardware,
    history,
    languages,
    library,
    mac_input,
    remote,
    remove,
    rules,
    setup,
    shop,
    sizes,
    sound,
    steam_client,
    stores,
    updates,
    vibration,
)
from .clients import CLIENTS, Clients
from .favorites import Favorites
from .game_languages import GameLanguages
from .installs import CommonParts, Components, Games, Toolkit
from .learning import SUGGESTIONS, Learning
from .monitor import Monitor, processes
from .paths import CACHE, DATA, RECIPES
from .play import Player, setup_state
from .profiles import Profiles
from .running import Running
from .steam_keeper import Keeper
from .store import THEMES, config, event, read_json, set_config
from .stores import STORES

OVERLAY_ITEMS = ("fps", "gpu", "cpu", "ram", "vram", "swap", "gpu_c", "cpu_c")
# A change in any of these makes the page load the full state again.
WATCHED = (library.GAMES, SUGGESTIONS, choices.FILE, history.FEEDBACK, history.SESSIONS, DATA / "config.json")


def support():
    """Only web links and plain text get to the page: this file is edited by hand."""
    d = read_json(RECIPES / "support.json", {})
    return {
        "repository": d.get("repository", ""),
        "links": [x for x in d.get("links", []) if str(x.get("url", "")).startswith("https://")],
        "wallets": [x for x in d.get("wallets", []) if x.get("address")],
    }


def played_at(game, sessions):
    """The last start that Steam or this launcher knows of; 0 = unknown. Epic does not tell."""
    return max(game.get("played_at", 0), sessions[-1]["start"] if sessions else 0)


def change_config(**c):
    if not set(c.get("overlay_items", [])) <= set(OVERLAY_ITEMS):
        raise ValueError("bad_settings")
    if c.get("sort", "recent") not in ("recent", "hours", "name", "score"):
        raise ValueError("bad_settings")
    # The last light and the last dark choice are remembered for "same as macOS".
    kind = next((k for k, names in THEMES.items() if c.get("theme") in names), None)
    if c.get("theme", "auto") != "auto" and not kind or set(c) & set(THEMES):
        raise ValueError("bad_settings")
    if kind:
        c[kind] = c["theme"]
    if c.get("lang", "en") not in ("en", "uk") or not all(
        isinstance(c.get(k, True), bool)
        for k in ("sidebar", "mac_info", "game_settings", "keep_awake", "ask_feedback", "overlay", "remote")
    ):
        raise ValueError("bad_settings")
    if c.get("game_language") not in (None, *languages.MAIN):
        raise ValueError("bad_settings")
    if c.get("display") not in (None, *(d["id"] for d in displays.connected())):
        raise ValueError("bad_settings")
    for kind in sound.KINDS:
        if "sound_" + kind in c:
            c["sound_" + kind] = sound.known(kind, c["sound_" + kind])
    set_config(**c)


class Service:
    def __init__(self, watch=True):
        self.lock, self.busy = threading.RLock(), {}
        self.removed = False
        self.remote = remote.Remote()
        self.mic = None  # The Mac's answer about the microphone, reported by the window: allowed, denied, ask
        engine.adopt()
        self.profiles, self.running = Profiles(), Running()
        self.languages = GameLanguages(self.profiles, self.running, self.busy)
        self.player = Player(self.running, self.profiles, self.languages, STORES)
        self.games = Games(self.running, self.profiles, self.languages, STORES)
        self.components, self.parts = Components(self.profiles), CommonParts(self.parts_ready)
        self.toolkit = Toolkit(self.running, self.player.lock, self.parts_ready)
        self.learning = Learning(self.profiles)
        self.favorites = Favorites(self.running, self.player.lock)
        self.clients = Clients(self.running, self.profiles, self.player.lock)
        if watch:
            self.running.monitor = Monitor(
                library.installed,
                self.profiles.settings_for,
                self.learning.session_ended,
                self.profiles.graphics_now,
                self.player.begun,
            )
            self.running.monitor.start()
            self.keeper = Keeper(self.running, self.player.lock)
            self.keeper.start()
            self.favorites.start()
            threading.Thread(target=engine.keep, daemon=True).start()

    # ---- what the window shows

    def live(self):
        """Cheap enough to poll. `stamp` changes when the page should load the full state again."""
        rows, inst, c, cur, mon = processes(), library.installed(), config(), self.running.current, self.running.monitor
        games, starting = self.running.games(rows, inst), self.running.starting
        downloads = self.games.downloads(inst)
        files = tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in WATCHED)
        return {
            "removed": self.removed,
            "running": cur and {**cur, "live": mon.live},
            "running_games": sorted(games),
            "starting": starting and starting["key"],
            "steam_asks": self.running.steam_asks,
            "start_error": self.running.start_error,
            "downloads": downloads,
            "removing": self.games.removals.state(rows, inst),
            "component": self.components.state(rows),
            "setup_job": self.parts.job,
            "toolkit": self.toolkit.job,
            "ask": self.learning.ask,
            "busy": dict(self.busy),
            "clients": self.clients.state(rows, library.load()["games"], inst, sorted(games), downloads),
            "remote": {"on": c["remote"], "status": self.remote.status, "strangers": remote.strangers(rows)},
            "mic": self.mic,
            "displays": displays.connected(),
            "gamepads": hardware.gamepads(),
            "sounds": sound.devices(),
            "disk": hardware.disk(),
            "ram_gb": self.profiles.hw["ram_gb"],
            "overlay": choices.overlay_on(cur and cur["key"]),
            **{
                k: c[k]
                for k in (
                    "lang",
                    "overlay_items",
                    "theme",
                    "theme_light",
                    "theme_dark",
                    "sidebar",
                    "mac_info",
                    "game_settings",
                )
            },
            "stamp": "%x" % (hash((files, tuple(sorted((k, v["ready"]) for k, v in inst.items())))) & 0xFFFFFFFFFFFF),
        }

    def state(self):
        lib, inst, past = library.load(), library.installed(), history.by_game()
        curated, users, games = self.profiles.curated(), choices.everything(), []
        for key, g in lib["games"].items():
            own = past.get(key, [])
            p = self.profiles.profile(key, g, inst, curated, users, own)
            games.append(
                {
                    "key": key,
                    **g,
                    "verdict": p["verdict"],
                    "bits32": p["bits32"],
                    "score": p["score"],
                    "where": p["where"],
                    "marks": p["marks"],
                    "installed": inst.get(key),
                    "played_at": played_at(g, own),
                }
            )
        return {
            "games": games,
            "hardware": self.profiles.hw,
            "config": config(),
            "refreshed": lib["at"],
            "refresh": read_json(CACHE / "refresh.json", {}),
            "epic_signed_in": epic.has_account(),
            "gog_signed_in": gog.has_account(),
            "gog_url": gog.SIGN_IN,
            "store_language": self.languages.of_store(),
            "setup": setup.state(),
            "steam_signed_in": steam_client.signed_in(),
            "support": support(),
            "newer": updates.newer(),
            "toolkit_links": updates.toolkit_links(),
            "all_clients": list(CLIENTS),
            "main_languages": [{"id": x, "code": languages.CODE[x]} for x in languages.MAIN],
            **self.live(),
        }

    def game(self, key):
        g, inst = library.load()["games"][key], library.installed()
        mine, own = inst.get(key), history.by_game().get(key, [])
        p = self.profiles.profile(key, g, inst, own=own, engine=mine and graphics.engine(mine["dir"]))
        have = apps.installed(engine.folder())
        return {
            "key": key,
            **g,
            "played_at": played_at(g, own),
            "installed": mine,
            "profile": p,
            "apps": {x[4:]: have[x[4:]] for x in p["todo"] if x.startswith("app:")},
            "graphics": self.profiles.graphics_state(key, mine, p),
            "setup": setup_state(key, mine, p),
            "display": choices.of(key).get("display"),
            "sound": {k: choices.of(key).get("sound_" + k) for k in sound.KINDS},
            "category": choices.of(key).get("category"),
            "language": self.languages.state(key, g, mine),
            "overlay": choices.overlay_on(key),
            "vibration": vibration.state(key, mine["dir"]) if mine and mine["ready"] else None,
            "vibration_in_settings": bool(mac_input.recipe(key)),
            "facts": self.facts(key, g, p["where"]),
            "fps": history.fps_table(own),
            "sessions": own[-10:],
            "suggestions": self.learning.of(key),
        }

    def size(self, key):
        """What an installation would take, asked when the game's page is open. The first answer can take a few
        seconds."""
        g, inst = library.load()["games"][key], library.installed()
        p = self.profiles.profile(key, g, inst)
        return sizes.of(key, g, p, self.languages.chosen(key), STORES[g["store"]])

    def facts(self, key, g, where):
        """What the wikis and other players say."""
        ev = self.profiles.facts(key, g)
        pcgw, agw, whisky = ev["pcgw"] or {}, ev["agw"] or {}, ev["whisky"] or {}
        return {
            "d3d": pcgw.get("d3d"),
            "arch": {k: pcgw.get(k) for k in ("mac32", "mac64", "mac_arm")},
            "native": agw.get("native"),
            "rosetta": agw.get("rosetta"),
            "crossover": agw.get("crossover"),
            "wine": agw.get("wine"),
            "players": self.profiles.closest(rules.reports(ev, where)),
            "pad": pcgw.get("pad"),
            "anticheat": pcgw.get("anticheat"),
            "reports": agw.get("reports", []),
            "agw_notes": (agw.get("notes") or "").split("{{")[0].strip(),
            "bridgeplay": ev["bridgeplay"],
            "whisky": whisky.get("rating"),
            "whisky_notes": whisky.get("notes") or [],
            "highball": ev["highball"] and {k: ev["highball"][k] for k in ("note", "url", "value")},
            "odds": ev["odds"],
            "hand": ev["hand"],
            "steam": ev["steam"],
            "pages": {k: ev[k]["page"] for k in ("pcgw", "agw") if ev[k]},
        }

    # ---- upkeep

    def refresh(self, background=True):
        def work():
            try:
                updates.look()
            except (OSError, ValueError) as e:
                event("error", action="updates", error=type(e).__name__)
            try:
                library.refresh()
                self.profiles.reload()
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

    def parts_ready(self):
        engine.keep()
        self.profiles.reload()
        self.refresh()

    def set_config(self, **c):
        change_config(**c)
        if "game_language" in c:
            self.languages.sync_soon()

    # ---- small switches

    def set_vibration(self, key, on):
        self.running.refuse_while_playing()
        vibration.switch(key, library.installed()[key]["dir"], on)

    def set_overlay(self, key, on):
        if key not in library.load()["games"]:
            raise KeyError(key)
        choices.set_overlay(key, on)

    def set_category(self, key, category):
        """None gives the choice back to the rules."""
        if key not in library.load()["games"]:
            raise KeyError(key)
        if category is not None and category not in rules.CATEGORIES:
            raise ValueError("bad_settings")
        choices.save(key, category=category)

    def toggle_overlay(self):
        """The shortcut and the button: for the running game, or for all when none runs."""
        cur = self.running.current
        with self.lock:
            if cur:
                choices.set_overlay(cur["key"], not choices.overlay_on(cur["key"]))
            else:
                set_config(overlay=not config()["overlay"])

    def set_sound(self, key, kind, device):
        """device: its id, "auto" for the one of macOS, None for the common choice."""
        if key not in library.load()["games"]:
            raise KeyError(key)
        choices.save(key, **{"sound_" + kind: device if device == "auto" else sound.known(kind, device)})

    def test_sound(self, kind, device=None):
        if kind not in sound.KINDS or kind == "input" and self.mic != "allowed":
            raise ValueError("bad_settings")
        return sound.test(kind, device)

    def show_files(self, key):
        inst = library.installed().get(key)
        if not inst or not Path(inst["dir"]).is_dir():
            raise RuntimeError("not_installed")
        subprocess.run(["/usr/bin/open", inst["dir"]], check=True, timeout=20)

    def open_shop(self, key):
        """The game's page in its store. -> the program that shows it, or None for the browser"""
        g, inst = library.load()["games"][key], library.installed()
        where = inst[key]["where"] if key in inst else self.profiles.profile(key, g, inst)["where"]
        for_client, for_browser = shop.address(g, self.profiles.facts(key, g)["pcgw"])
        name = shop.client(g["store"], where)
        if not for_client or not self.clients.installed().get(name):
            stores.open_url(for_browser)
            return None
        self.clients.open(name, for_client)
        return name

    def remove(self, parts):
        """McGames leaves this Mac. The window sees `removed` and closes itself."""
        inst = library.installed()
        if self.running.games() or self.running.starting:
            raise RuntimeError("game_is_running")
        if (
            any(not d.get("stopped") for d in self.games.downloads(inst).values())
            or self.components.state(processes())
            or self.parts.job
            or self.toolkit.job
        ):
            raise RuntimeError("download_runs")
        engine.kill()
        remove.remove(parts)
        self.removed = True

    def install_client(self, name):
        if self.clients.windows_busy():
            raise RuntimeError("game_is_running")
        self.components.add([name])

    def set_mic(self, status):
        if status not in ("allowed", "denied", "ask"):
            raise ValueError("bad_settings")
        self.mic = status

    def open_mic_settings(self):
        """Only macOS itself can change the answer."""
        subprocess.run(
            ["/usr/bin/open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone"],
            check=True,
            timeout=20,
        )

    def epic_login(self, code):
        epic.login(code.strip())
        self.refresh()

    def gog_login(self, code):
        gog.login(code)
        self.refresh()
