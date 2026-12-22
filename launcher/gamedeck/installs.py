"""Downloads and removals: games, the extra launchers some games need, and the common parts."""
import threading
import time

from . import apps, bottle, choices, epic, library, setup
from .monitor import processes
from .paths import CACHE, WHISKY_CMD
from .proc import spawn, wait_until
from .store import config, event


class Games:
    def __init__(self, running, profiles, game_languages, stores):
        self.running, self.profiles, self.languages, self.stores = running, profiles, game_languages, stores
        self.lock = threading.Lock()
        self.removing = None  # Key of the game that is being removed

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
            if self.removing or key in self.running.games() or now and now["key"] == key:
                raise RuntimeError("game_is_running")
            self.removing = key
        try:
            event("uninstall", key=key, where=inst["where"])
            self.stores[g["store"]].uninstall(key, g, inst)
        finally:
            self.removing = None

    @staticmethod
    def downloads(installed):
        """{key: numbers for the bar}. {"stopped": True} = an Epic download that broke off and can go on."""
        out = {k: {"done": i["done"], "total": i["total"], "percent": 100 * i["done"] / i["total"] if i["total"] else 0}
               for k, i in installed.items() if not i["ready"]}
        # Logs of finished games stay on the disk; only the others are worth asking about.
        logs = [x for x in (CACHE / "run").glob("epic-*.log") if "epic:" + x.stem[5:] not in installed]
        active = epic.installing() if logs else set()
        for log in logs:
            app = log.stem[5:]
            if app in active:
                out["epic:" + app] = {"percent": 0, **epic.progress(log)}
            elif epic.interrupted(app):
                out["epic:" + app] = {"stopped": True, **epic.progress(log)}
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
        have = apps.installed(bottle.bottle_path())
        names = [x[4:] for x in p["todo"] if x.startswith("app:") and not have[x[4:]]]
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
        exe = apps.download(name, lambda done, total: self.job.update(done=done, total=total))
        self.job = {"app": name, "stage": "install"}
        bottle.ensure_registered()
        apps.prepare(name)
        spawn([str(WHISKY_CMD), "run", config()["bottle"], str(exe)], "app-" + name)
        event("app_installer", app=name)
        wait_until(lambda: apps.installing(processes()), 60)
        while apps.installing(processes()):
            apps.prepare(name)
            time.sleep(1)
        # Rockstar adds its sign-in page only when the launcher opens for the first time.
        for _ in range(180):
            if apps.prepare(name) or not apps.installed(bottle.bottle_path())[name]:
                break
            time.sleep(1)


class CommonParts:
    """Whisky, Wine, DXMT, Windows Steam. The same button repairs an installation."""

    def __init__(self, done):
        self.done, self.lock = done, threading.Lock()
        self.job = None  # {step, done, total} while working, {failed: {step: error}} after a failure

    def install(self):
        with self.lock:
            if self.job and "failed" not in self.job:
                return
            if any(r[3].lower().endswith(".exe") for r in processes()):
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
