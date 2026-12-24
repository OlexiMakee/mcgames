"""What runs now: the games, a start in progress, and how to end them."""

import os
import re
import signal
import subprocess
import time

from . import engine, epic, library
from .monitor import find_games, find_menus, processes
from .paths import GOGDL
from .store import event

# Steam may still sync saves or install runtimes; after this the launch counts as failed.
START_SECONDS = 180


class Running:
    def __init__(self):
        self.monitor = None  # Records the session of the running game; the service sets it
        self.starting = None  # {key, at}
        self.steam_asks = None  # Key of the game that Steam holds back with a question
        self.start_error = None  # {key, code}: the last start that came to nothing

    @property
    def current(self):
        return self.monitor and self.monitor.current

    def games(self, rows=None, installed=None):
        """{key: process} of every running library game, also those started without the launcher. A collection's menu
        stands for its game until one is chosen there, and again after it."""
        rows = processes() if rows is None else rows
        installed = library.installed() if installed is None else installed
        found = {**find_menus(rows, installed), **find_games(rows, installed)}
        now = self.starting
        if now and (now["key"] in found or time.time() - now["at"] > START_SECONDS):
            self.starting = None
        return found

    def refuse_while_playing(self):
        if self.games():
            raise RuntimeError("game_is_running")

    def stop(self, key=None):
        rows, inst, cur = processes(), library.installed(), self.current
        games = self.games(rows, inst)
        key = key or (cur and cur["key"])
        if key in games:
            if cur and cur["key"] == key:
                self.monitor.stopped_by_user = True
            menu = find_menus(rows, inst).get(key)
            for pid in {games[key][0], *([menu[0]] if menu else [])}:
                os.kill(pid, signal.SIGTERM)

    def close_others(self, keep, seconds=30):
        """Close every other game and wait until its session is saved."""
        for other in self.games():
            if other != keep:
                self.stop(other)
        for _ in range(seconds * 2):
            cur = self.current
            if not set(self.games()) - {keep} and (not cur or cur["key"] == keep):
                return
            time.sleep(0.5)
        raise RuntimeError("other_game")

    def launched(self, rows=None):
        """{pid: name} of everything that came from here: Windows programs, starts and downloads, the
        running Mac game."""
        rows = processes() if rows is None else rows
        out = {r[0]: r[3] for r in rows if re.match(r"[a-z]:\\", r[3], re.I)}
        out.update({v[0]: k for k, v in self.games(rows).items()})
        args = subprocess.run(["/bin/ps", "-Axo", "pid=,args="], capture_output=True, text=True).stdout
        for line in args.splitlines():
            pid, _, cmd = line.strip().partition(" ")
            # Only the program itself, so an editor or a shell that merely mentions these paths is left alone.
            runner, found, _ = cmd.partition(str(epic.LEGENDARY) + " ")
            if (
                engine.is_command(cmd)
                or cmd.startswith(str(GOGDL) + " ")
                or found
                and re.search(r"(python[\d.]*|/sh) (-\S+ )*$", runner, re.I)
            ):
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
            engine.kill()
        except OSError, subprocess.SubprocessError:
            pass
        for _ in range(10):
            left = {p: n for p, n in self.launched().items() if p in before}
            if not left:
                return len(before)
            for pid in left:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError, PermissionError:
                    pass
            time.sleep(0.3)
        raise RuntimeError("kill_failed")
