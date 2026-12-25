"""Downloads and removals: games, the extra launchers some games need, and the common parts."""

import threading
import time

from . import apps, choices, engine, engine_toolkit, epic, gog, library, one_steam, removals, setup, sizes, updates
from .monitor import processes, windows_free
from .paths import CACHE
from .proc import run, wait_until
from .store import event


class Games:
    def __init__(self, running, profiles, game_languages, stores):
        self.running, self.profiles, self.languages, self.stores = running, profiles, game_languages, stores
        self.lock = threading.Lock()
        self.removals = removals.Removals()

    def install(self, key):
        g = library.load()["games"][key]
        p = self.profiles.profile(key, g, library.installed())
        if p.get("branch"):
            self.running.refuse_while_playing()  # Steam has to be restarted for it.
        event("install", key=key, where=p["where"])
        choices.forget_written(key)
        self.stores[g["store"]].install(key, g, p, self.languages.chosen(key))

    def uninstall(self, key):
        """The person has confirmed it in the window."""
        g, inst = library.load()["games"][key], library.installed().get(key)
        if not inst:
            raise RuntimeError("not_installed")
        with self.lock:
            now = self.running.starting
            if None in self.removals.now.values() or key in self.running.games() or now and now["key"] == key:
                raise RuntimeError("game_is_running")
            self.removals.begin(key)
        try:
            event("uninstall", key=key, where=inst["where"])
            sizes.remember(key, inst)
            before = self.stores[g["store"]].uninstall(key, g, inst)
        except BaseException:
            self.removals.end(key)
            raise
        if before is None:
            self.removals.end(key)
        else:
            self.removals.ask(key, inst["where"], before)

    @staticmethod
    def downloads(installed):
        """{key: numbers for the bar}. {"stopped": True} = a download of Epic or GOG that broke off and can go on.
        `by` names the client that downloads; without it this launcher does."""
        out = {
            k: {
                "done": i["done"],
                "total": i["total"],
                "percent": 100 * i["done"] / i["total"] if i["total"] else 0,
                "by": "mac_steam" if i["where"] == "mac" else "steam",
            }
            for k, i in installed.items()
            if not i["ready"] and k.startswith("steam:")
        }
        for side in {installed[k]["where"] for k in out}:
            if not one_steam.downloading(side, installed):  # Paused, or Steam is closed
                for k in out:
                    if installed[k]["where"] == side:
                        out[k]["idle"] = True
        # Logs of finished games stay on the disk; only the others are worth asking about.
        logs = [x for x in (CACHE / "run").glob("epic-*.log") if "epic:" + x.stem[5:] not in installed]
        active = epic.installing() if logs else set()
        for log in logs:
            app = log.stem[5:]
            if app in active:
                out["epic:" + app] = {"percent": 0, **epic.progress(log)}
            elif epic.interrupted(app):
                out["epic:" + app] = {"stopped": True, **epic.progress(log)}
        for app, i in epic.of_client(engine.folder()).items():
            if not i["ready"]:
                out.setdefault("epic:" + app, {"percent": 0, "done": 0, "total": i["size"], "by": "epic"})
        logs = [x for x in (CACHE / "run").glob("gog-*.log") if "gog:" + x.stem[4:] not in installed]
        active = gog.installing() if logs else set()
        for log in logs:
            if log.stem[4:] in active or gog.interrupted(engine.folder(), gog.progress(log)):
                out["gog:" + log.stem[4:]] = {
                    "percent": 0,
                    **gog.progress(log),
                    **({} if log.stem[4:] in active else {"stopped": True}),
                }
        return out


class Components:
    """The extra launchers of one game. The person presses the button; each vendor's own window then shows its terms."""

    def __init__(self, profiles):
        self.profiles, self.lock = profiles, threading.Lock()
        self.job = None  # {app, stage: download|install|failed, done, total}

    def state(self, rows):
        if self.job and self.job["stage"] != "failed":
            return dict(self.job)
        name = apps.installing(rows)
        return {"app": name, "stage": "install"} if name else self.job

    def install(self, key):
        p = self.profiles.profile(key, library.load()["games"][key], library.installed())
        self.add([x[4:] for x in p["todo"] if x.startswith("app:")])

    def add(self, names):
        """The bottle has to exist, and an installer beside a running game would change its DLLs."""
        if not engine.has_folder():
            raise RuntimeError("setup_missing")
        have = apps.installed(engine.folder())
        if set(names) - set(have):
            raise ValueError("bad_settings")
        names = [x for x in names if not have[x]]
        with self.lock:
            now = self.state(processes())
            if not names or now and now["stage"] != "failed":
                return
            self.job = {"app": names[0], "stage": "download", "done": 0, "total": 0}
        threading.Thread(target=self.work, args=(names,), daemon=True).start()

    def work(self, names):
        try:
            for name in names:
                self.one(name)
            self.job = None
        except Exception as e:  # The bar must never stay on after a failure.
            event("error", action="install_components", error=str(e)[:300])
            self.job = {**self.job, "stage": "failed"}

    def one(self, name):
        self.job = {"app": name, "stage": "download", "done": 0, "total": 0}
        apps.download(name, lambda done, total: self.job.update(done=done, total=total))
        self.job = {"app": name, "stage": "install"}
        engine.ensure_registered()
        apps.prepare(name)
        engine.start("app-" + name, *apps.install_command(name))
        event("app_installer", app=name)
        wait_until(lambda: apps.installing(processes(), name), 60, "installer_did_not_start")
        while apps.installing(processes(), name):
            apps.prepare(name)
            time.sleep(1)
        # Rockstar adds its sign-in page only when the launcher opens for the first time.
        for _ in range(180):
            if apps.prepare(name) or not apps.installed(engine.folder())[name]:
                break
            time.sleep(1)


class Toolkit:
    """Apple's Game Porting Toolkit. The person signs in on Apple's page and downloads it; the file is then found and
    installed without them."""

    PATIENCE = 3600

    def __init__(self, running, play_lock, done):
        self.running, self.play_lock, self.done, self.lock = running, play_lock, done, threading.Lock()
        self.job = None  # {stage: wait|busy|install} while working, {stage: failed, error} after a failure

    def install(self):
        if not engine.has_folder():
            raise RuntimeError("setup_missing")
        with self.lock:
            if self.job and self.job["stage"] != "failed":
                return
            self.job = {"stage": "wait"}
        threading.Thread(target=self.work, daemon=True).start()

    def cancel(self):
        with self.lock:
            if self.job and self.job["stage"] != "install":
                self.job = None

    def work(self):
        try:
            if not self.wait():
                return
            event("toolkit")
            self.job = None
            self.done()
        except Exception as e:  # The bar must never stay on after a failure.
            event("error", action="toolkit", error=str(e)[:300])
            self.job = {"stage": "failed", "error": str(e)}

    def wait(self):
        """-> False when the person gave up."""
        kept = engine_toolkit.is_kept()
        if not kept and not engine_toolkit.image():
            run("/usr/bin/open", updates.toolkit_links()["page"])
        for _ in range(self.PATIENCE // 2):
            found = kept or engine_toolkit.image()
            with self.play_lock:  # No game may start while the engine changes.
                free = windows_free() and not self.running.starting
                with self.lock:
                    if not self.job:
                        return False
                    self.job = {"stage": "wait" if not found else "install" if free else "busy"}
                if found and free:
                    if not kept:
                        engine_toolkit.install(found)
                    engine_toolkit.deploy()
                    return True
            time.sleep(2)
        raise RuntimeError("toolkit_not_found")


class CommonParts:
    """Whisky, Wine, DXMT, Windows Steam. The same button repairs an installation."""

    def __init__(self, done):
        self.done, self.lock = done, threading.Lock()
        self.job = None  # {step, done, total} while working, {failed: {step: error}} after a failure

    def install(self):
        with self.lock:
            if self.job and "failed" not in self.job:
                return
            if not windows_free():
                raise RuntimeError("windows_running")
            self.job = {"step": "", "done": 0, "total": 0}
        threading.Thread(target=self.work, daemon=True).start()

    def work(self):
        failed = {"all": "stopped"}
        try:
            failed = setup.install(lambda **job: setattr(self, "job", job))
        finally:
            self.job = {"failed": failed} if failed else None
        self.done()
