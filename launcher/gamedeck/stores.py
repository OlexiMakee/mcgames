"""One class per store, all with the same methods. A new store needs a class here and a line in STORES.

launch_mac(key, game, language)
launch_windows(key, game, inst, profile, exe, language)  -> None when started; a function that starts it when the
                                                            caller must first clean up the Rockstar launcher
install(key, game, profile, language)
uninstall(key, game, inst)  -> None when it is gone; the store's small windows before it began to ask the person
size(game, profile, language)  -> {disk, download, about} of what install would bring, None if unknown"""

import json
import re
import subprocess
from pathlib import Path

from . import apps, engine, epic, gog, hud, languages, one_steam, removals, steam, steam_client
from .monitor import processes
from .proc import log_file, spawn, to_trash, wait_until


def open_url(url):
    subprocess.run(["/usr/bin/open", url], check=True, timeout=20)


class Steam:
    def launch_mac(self, key, g, language):
        open_url("steam://run/%d" % g["appid"])

    def launch_windows(self, key, g, inst, profile, exe, language):
        one_steam.start_windows()
        if profile["args"]:
            command = engine.applaunch(steam_client.exe(), exe, ["-applaunch", str(g["appid"]), *profile["args"]])
            spawn(["/bin/sh", "-c", command], key)
        else:
            engine.start_steam_game(key, g["appid"])

    def size(self, g, profile, language):
        return steam.size(g["appid"], profile["where"] == "mac", language, profile.get("branch"))

    def install(self, key, g, profile, language):
        if profile["where"] == "mac":
            one_steam.to_mac()
            open_url("steam://install/%d" % g["appid"])
        elif profile.get("branch"):
            self.install_branch(g, profile["branch"], language)
        else:
            one_steam.start_windows()
            steam_client.tell("steam://install/%d" % g["appid"])

    def install_branch(self, g, branch, language):
        """Steam reads the branch from the manifest at start-up and downloads that version."""
        p = steam_client.folder() / "steamapps" / ("appmanifest_%d.acf" % g["appid"])
        if p.exists():
            return
        steam_client.stop()
        wait_until(lambda: not steam_client.running())
        folder = re.sub(r'[<>:"/\\|?*]', "", re.split(r" [—–] ", g["name"])[0]).strip()
        p.write_text(steam.manifest(g["appid"], g["name"], folder, branch, language or "english"), "utf-8")
        one_steam.start_windows()

    def uninstall(self, key, g, inst):
        """Steam removes its games itself: it knows the files and syncs the saves first. It asks once more."""
        url = "steam://uninstall/%d" % g["appid"]
        if inst["where"] == "mac":
            one_steam.to_mac()
        else:
            one_steam.start_windows()
        before = removals.questions(inst["where"], processes())
        open_url(url) if inst["where"] == "mac" else steam_client.tell(url)
        return before


class Epic:
    @staticmethod
    def language(language):
        return ["--language", languages.CODE[language]] if language else []

    def launch_mac(self, key, g, language):
        if g["app"] not in epic.installed():
            return open_url(epic.of_mac_client()[g["app"]]["url"])  # Epic's own launcher has it, and starts it.
        spawn(epic.launch_command(g["app"], True) + self.language(language), key)

    def launch_windows(self, key, g, inst, profile, exe, language):
        epic.adopt(g["app"], engine.folder())
        engine.ensure_registered()
        engine.write_settings(exe, environment=hud.ENVIRONMENT)
        command = epic.launch_command(g["app"], False) + self.language(language) + profile["args"]
        if "app:rockstar" not in profile["todo"]:
            return spawn(command, key, **engine.wrapper_environment())
        # Whisky takes the settings from the program it starts, here the stand-in parent. The game shares
        # them with the Rockstar launcher, which runs on nothing but DXMT.
        engine.write_settings(epic.PARENT, overrides=apps.SETTINGS["rockstar"], environment=hud.ENVIRONMENT)
        env = engine.wrapper_environment(epic.PARENT)
        return lambda: spawn(command, key, **env)

    def size(self, g, profile, language):
        return epic.size(g["app"], profile["where"] == "mac") if epic.has_account() else None

    def install(self, key, g, profile, language):
        if not epic.has_account():
            raise RuntimeError("epic_sign_in")
        if epic.installing():
            raise RuntimeError("epic_busy")
        # A fresh log: the bar reads the size from its beginning.
        log_file(key).unlink(missing_ok=True)
        spawn(epic.install_command(g["app"], profile["where"] == "mac", engine.folder()), key)

    def uninstall(self, key, g, inst):
        """legendary deletes the files it installed; anything else in the folder, such as mods or saves, stays."""
        if epic.installing():
            raise RuntimeError("epic_busy")
        if inst.get("client"):
            raise RuntimeError("uninstall_in_client")  # Its launcher would go on listing the game.
        epic.uninstall(g["app"])


class Gog:
    def launch_mac(self, key, g, language):
        app = gog.mac_app(gog.installed(engine.folder())[g["app"]]["dir"])
        subprocess.run(["/usr/bin/open", str(app)], check=True, timeout=20)

    def launch_windows(self, key, g, inst, profile, exe, language):
        """Straight from the folder: GOG's games ask for no launcher."""
        engine.ensure_registered()
        engine.write_settings(exe, environment=hud.ENVIRONMENT)
        args = [*inst.get("args", []), *profile["args"]]
        engine.start(key, exe, *args)

    def size(self, g, profile, language):
        if not gog.has_account():
            return None
        mac = profile["where"] == "mac"
        return gog.download_size(
            json.loads(gog.gogdl("info", g["app"], "--platform", "osx" if mac else "windows")),
            languages.CODE.get(language),
        )

    def install(self, key, g, profile, language):
        if not gog.has_account():
            raise RuntimeError("gog_sign_in")
        if gog.installing():
            raise RuntimeError("gog_busy")
        log_file(key).unlink(missing_ok=True)
        code = languages.CODE.get(language)
        spawn(
            gog.install_command(g["app"], profile["where"] == "mac", engine.folder(), code),
            key,
            **gog.environment(),
        )

    def uninstall(self, key, g, inst):
        """To the Trash, not deleted: some GOG games keep their saves in their own folder."""
        folder = Path(inst["dir"])
        ours = [base for base, _ in gog.bases(engine.folder())]
        if folder.parent in ours[2:]:
            raise RuntimeError("uninstall_in_client")
        if folder.parent not in ours:
            raise RuntimeError("uninstall_incomplete")
        to_trash(folder)
        gog.forget(g["app"])


STORES = {"steam": Steam(), "epic": Epic(), "gog": Gog()}
