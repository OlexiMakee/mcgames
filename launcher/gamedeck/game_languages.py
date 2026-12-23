"""The language games start in: what is offered, what was chosen, and handing it to Steam or to the game's own file."""
import os
import subprocess
import threading
import time

from . import bottle, choices, graphics, languages, library, mac_steam, steam_client
from .paths import MAC_STEAM, STEAM_IN_BOTTLE
from .proc import wait_until
from .store import config, event


class GameLanguages:
    def __init__(self, profiles, running, busy):
        self.profiles, self.running, self.busy = profiles, running, busy
        self.lock, self.writing = threading.Lock(), threading.Lock()

    def state(self, key, game, inst):
        """What the page offers. `known` False = no source lists this game's languages, so only the main ones show."""
        wiki = self.profiles.facts(key, game)["pcgw"]
        found = languages.offered(key, wiki)
        known = bool(found)
        found = found or [{"id": x, "audio": False} for x in languages.MAIN]
        if inst and inst["ready"] and inst["where"] == "windows":
            found = [x for x in found if graphics.has_language(key, inst["dir"], x["id"])]
        default, ids = config()["game_language"], [x["id"] for x in found]
        choice, default = choices.of(key).get("language"), default if default in ids else None
        now = [choice, default]
        if inst and key.startswith("steam:"):
            now.append(languages.steam_language(self.manifest(key, inst).read_text("utf-8")))
        elif key.startswith("steam:"):
            now.append(languages.client_language("windows", bottle.bottle_path()))
        return {"choice": choice, "known": known, "default": default,
                "now": next((x for x in (*now, "english") if x in ids), None),
                "options": [{**x, "code": languages.CODE[x["id"]]} for x in found]}

    def chosen(self, key, inst=None):
        """Chosen for the game, else the common one when the game has it, else None = leave as is."""
        s = self.state(key, library.load()["games"][key], inst)
        return s["choice"] or s["default"]

    def choose(self, key, language):
        game, inst = library.load()["games"][key], library.installed().get(key)
        if language is not None and language not in [x["id"] for x in self.state(key, game, inst)["options"]]:
            raise ValueError("bad_settings")
        if language == config()["game_language"]:
            language = None  # Same as the store: follow it from now on.
        choices.save(key, language=language, language_written=None)
        event("language", key=key, language=language)
        self.sync_soon()

    def manifest(self, key, inst):
        base = MAC_STEAM if inst["where"] == "mac" else bottle.bottle_path() / STEAM_IN_BOTTLE
        return base / "steamapps" / ("appmanifest_%s.acf" % key[6:])

    def of_store(self):
        """What the settings page shows: the chosen language, else the one Windows Steam uses now."""
        return config()["game_language"] or languages.client_language("windows", bottle.bottle_path()) or "english"

    def pending_clients(self):
        """Steam clients whose own language differs from the chosen one."""
        want = config()["game_language"]
        now = {w: languages.client_language(w, bottle.bottle_path()) for w in ("mac", "windows")}
        return {w for w, x in now.items() if want and x and x != want}

    def pending_games(self):
        """{where: [(manifest, language)]} for installed Steam games set to another language."""
        games, out = library.load()["games"], {}
        for key, inst in library.installed().items():
            if not key.startswith("steam:") or key not in games:
                continue
            want = self.chosen(key, inst)
            p = self.manifest(key, inst)
            if want and languages.steam_language(p.read_text("utf-8")) != want:
                out.setdefault(inst["where"], []).append((p, want))
        return out

    def sync(self, sides=("mac", "windows")):
        """Steam reads a game's language only at start-up, so it is closed for the change. True if anything changed.
        A Mac game asks only for its own Steam; the Windows one is started again only if it was open."""
        with self.writing:
            want = config()["game_language"]
            pending = {w: rows for w, rows in self.pending_games().items() if w in sides}
            clients = self.pending_clients() & set(sides)
            if "windows" in pending or "windows" in clients:
                self.running.refuse_while_playing()
                open_before = steam_client.running()
                steam_client.stop()
                wait_until(lambda: not steam_client.running())
                if "windows" in clients:
                    bottle.set_client_language(want)
                self.write(pending.get("windows", []))
                if open_before or sides == ("windows",):
                    steam_client.start()
            if "mac" in pending or "mac" in clients:
                was = mac_steam.running()
                if was:
                    mac_steam.stop()
                if "mac" in clients:
                    p = MAC_STEAM / "registry.vdf"
                    tmp = p.with_suffix(".gamedeck")
                    tmp.write_text(languages.set_mac_client_language(p.read_text("utf-8"), want), "utf-8")
                    os.replace(tmp, p)
                self.write(pending.get("mac", []))
                if was:
                    mac_steam.start()
            return bool(pending or clients)

    def write(self, rows):
        for p, language in rows:
            tmp = p.with_suffix(".gamedeck")
            tmp.write_text(languages.set_steam_language(p.read_text("utf-8"), language), "utf-8")
            os.replace(tmp, p)
            event("language_written", file=p.name, language=language)

    def sync_soon(self):
        """Not while a game runs: the next start of any game does it instead."""
        if self.running.games() or self.running.starting or not (self.pending_games() or self.pending_clients()):
            return

        def work():
            try:
                self.sync()
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
                event("error", action="language", error=str(e)[:300])
            finally:
                self.busy.pop("language", None)
        with self.lock:
            if "language" in self.busy:
                return
            self.busy["language"] = int(time.time())
        threading.Thread(target=work, daemon=True).start()

    def apply(self, key, inst):
        """Before a start: Steam's setting, then the game's own file where the game keeps one."""
        if key.startswith("steam:") and self.sync((inst["where"],)):
            # Steam needs a moment to notice that the new language has files to download.
            time.sleep(6)
            if not library.installed()[key]["ready"]:
                raise RuntimeError("language_loading")
        want = self.chosen(key, inst)
        if want and inst["where"] == "windows" and choices.of(key).get("language_written") != want:
            if graphics.write_language(key, inst["dir"], bottle.users_dir(), want):
                choices.save(key, language_written=want)
