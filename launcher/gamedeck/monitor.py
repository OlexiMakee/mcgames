"""Watches for running library games, however they were started, and records each session."""

import ctypes
import json
import os
import re
import struct
import subprocess
import threading
import time
from pathlib import Path

from . import advisor, bottle, engine, graphics, hud
from .engine import log_sizes, new_log_lines
from .paths import DATA, SENSORS
from .store import append_jsonl, config, event

INTERVAL = 1.0
# Installers and store launchers live in game folders too, but nobody plays them.
HELPERS = re.compile(r"\\_CommonRedist\\|[^\\/]*(launcher|setup|redist|install|updater|crashrep)[^\\/]*\.exe$", re.I)


_libproc = ctypes.CDLL("/usr/lib/libproc.dylib")


def full_path(pid, name):
    """A script may start its program as ./dosbox/dosbox, as GOG's Mac games do, and ps shows just that."""
    buf = ctypes.create_string_buffer(4096)
    return os.fsdecode(buf.value) if _libproc.proc_pidpath(pid, buf, len(buf)) > 0 else name


MAPPED = 22  # PROC_PIDREGIONPATHINFO2: the next piece of memory that comes from a file
_nameless = {}  # pid: (what ps shows, the program found for it)


def mapped_exe(pid):
    """The .exe in this process's memory. Layout of proc_regionwithpathinfo from <sys/proc_info.h>."""
    buf, at = ctypes.create_string_buffer(1272), 0
    for _ in range(5000):
        if _libproc.proc_pidinfo(pid, MAPPED, ctypes.c_uint64(at), buf, len(buf)) <= 0:
            return None
        start, size = struct.unpack_from("QQ", buf, 80)
        path = os.fsdecode(buf.raw[248:].split(b"\0", 1)[0])
        if path.lower().endswith(".exe"):
            return path
        at = start + size
    return None


def nameless(pid, name):
    """Mass Effect's menu starts the games without their name, and ps shows their first argument instead. Such a
    program is known by the file it was loaded from."""
    if _nameless.get(pid, ("",))[0] != name:
        if os.path.basename(full_path(pid, "")) not in ("wine", "wine64", "wine-preloader", "wine64-preloader"):
            return name
        path = mapped_exe(pid)
        if not path:
            return name  # Not loaded yet.
        inside = path.partition("/drive_c/")[2]
        _nameless[pid] = (name, ("C:/" + inside if inside else "Z:" + path).replace("/", "\\"))
    return _nameless[pid][1]


def processes():
    out = subprocess.run(["/bin/ps", "-Axo", "pid=,pcpu=,rss=,comm="], capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        p = line.split(None, 3)
        p += [""] if len(p) == 3 else []
        if len(p) == 4:
            # Epic's launcher starts programs as C:/..., everything else as C:\...
            path = p[3].replace("/", "\\") if re.match(r"[A-Za-z]:/", p[3]) else p[3]
            path = full_path(int(p[0]), path) if path.startswith(".") else path
            path = path if "/" in path or "\\" in path else nameless(int(p[0]), path)
            rows.append((int(p[0]), float(p[1].replace(",", ".")), int(p[2]) // 1024, path))
    return rows


# Windows' own services, EA's and Edge's updater stay for hours after the last game. Nobody can close them by hand.
SERVICES = re.compile(
    r"\\windows\\system32\\(services|winedevice|svchost|plugplay|rpcss|lsass|explorer|conhost)\.exe$"
    r"|\\EdgeUpdate\\.*\.exe$|\\EABackgroundService\.exe$",
    re.I,
)


def windows_running(rows=None):
    """Any Windows program that the person can close: a game, a store, an installer."""
    rows = processes() if rows is None else rows
    return any(r[3].lower().endswith(".exe") and not SERVICES.search(r[3]) for r in rows)


def windows_free():
    """True when the engine may be changed. Services left behind are ended first: they hold its old files."""
    if windows_running():
        return False
    engine.kill(force=False)
    return True


# They wait for the Rockstar launcher or for BattlEye and stay open even when the game never starts.
STARTERS = re.compile(r"\\(Play(GTA|RDR|LAN|MP|Bully)\w*|\w+_BE)\.exe$", re.I)


def game_programs(folder):
    """Names of the game's own programs in its folder, without starters and helpers."""
    return sorted(
        p.name
        for p in Path(folder).glob("*.exe")
        if not STARTERS.search("\\" + p.name) and not HELPERS.search(p.name) and "uninstall" not in p.name.lower()
    )


def windows_part(folder):
    """The folder as it ends in a Windows path. The whole path inside the bottle: Epic's launcher
    has its own `Portal` folder."""
    return "\\%s\\" % (folder.partition("/drive_c/")[2] or os.path.basename(folder)).replace("/", "\\")


# A menu that a collection opens first and comes back to after each game, as Mass Effect does. While it is open the
# game goes on, for its store too. Rockstar's own ones only wait, see STARTERS.
MENU = re.compile(
    r"\\(?!(GTA|RDR|LAN|MP|Bully))(?![^\\]*(setup|redist|install|updat|crash))[^\\]*launcher[^\\]*\.exe$", re.I
)


def find_menus(rows, installed):
    """{key: process} of the menus that are open now."""
    out = {}
    for key, inst in installed.items():
        if inst["where"] == "windows":
            needle = windows_part(inst["dir"].rstrip("/")).lower()
            hit = next((r for r in rows if needle in r[3].lower() and MENU.search(r[3])), None)
            if hit and "\\_commonredist\\" not in hit[3].lower():
                out[key] = hit
    return out


def find_games(rows, installed):
    """{key: heaviest process that runs from that installed game's folder}"""
    found = {}
    for key, inst in installed.items():
        d = inst["dir"].rstrip("/")
        needle = windows_part(d) if inst["where"] == "windows" else d + "/"
        for r in rows:
            hit = needle.lower() in r[3].lower() if inst["where"] == "windows" else r[3].startswith(needle)
            if (
                hit
                and not HELPERS.search(r[3])
                and not STARTERS.search(r[3])
                and (key not in found or r[2] > found[key][2])
            ):
                found[key] = r
    return found


def swap_grows(samples, seconds=60, mb=200):
    """macOS has moved at least `mb` more to the disk within the last `seconds`. Swap seldom shrinks, so only growth
    tells."""
    now = samples[-1]
    old = [
        s["swap_mb"] for s in samples[-2 * seconds :] if now["t"] - s["t"] <= seconds and s.get("swap_mb") is not None
    ]
    return bool(old) and now.get("swap_mb") is not None and now["swap_mb"] - min(old) >= mb


def find_game(rows, installed):
    """(key, row) of the heaviest running game, or None."""
    return max(find_games(rows, installed).items(), key=lambda x: x[1][2], default=None)


class Sensors:
    """Whole-Mac load, memory and temperatures from native/sensors.swift, one reading per second."""

    def __init__(self):
        self.now, self.proc = {}, None

    def start(self):
        self.proc = subprocess.Popen([str(SENSORS)], stdout=subprocess.PIPE, text=True)
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()

    def _read(self, proc):
        for line in proc.stdout:
            try:
                self.now = json.loads(line)
            except ValueError:
                continue  # A line cut short by the end of the program.

    def stop(self):
        if self.proc:
            self.proc.terminate()
            self.proc.wait()
            self.proc = None


class Fps:
    """Latest FPS per process, fed by the system log."""

    def __init__(self):
        self.last, self.value, self.vram, self.proc = {}, {}, {}, None

    def start(self):
        self.proc = hud.stream()
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()

    def stop(self):
        if self.proc:
            self.proc.terminate()
            self.proc.wait()
            self.proc = None
        self.last, self.value = {}, {}

    def _read(self, proc):
        for line in proc.stdout:
            self.feed(line)

    def feed(self, line):
        cur = hud.parse(line)
        if not cur:
            return
        self.vram[cur[1]] = round(cur[3])
        prev = self.last.get(cur[1])
        if prev is None or cur[2] < prev[2]:
            self.last[cur[1]] = cur
            return
        # Every message is logged twice; wait for real time to pass.
        if (cur[0] - prev[0]) % 86400 >= 0.9:
            self.value[cur[1]] = (time.time(), hud.fps(prev, cur))
            self.last[cur[1]] = cur

    def get(self, pid):
        at, v = self.value.get(pid, (0, None))
        return v if time.time() - at < 5 else None


class WineFps:
    """FPS of an OpenGL game from Wine's log. Lines carry no process, but only one game runs at a time."""

    def __init__(self, before, logs=None):
        self.at, self.logs, self.value = dict(before), logs or engine.LOGS, (0, None)

    def get(self):
        for p, size in log_sizes(self.logs).items():
            start = self.at.get(p, 0)
            if size <= start:
                continue
            with p.open("rb") as f:
                f.seek(start)
                data = f.read(size - start)
            cut = data.rfind(b"\n") + 1  # Half a line stays for the next time.
            self.at[p] = start + cut
            for line in data[:cut].decode("utf-8", "replace").splitlines():
                n = hud.parse_wine(line)
                if n is not None:
                    self.value = (time.time(), n)
        return self.value[1] if time.time() - self.value[0] < 5 else None


def stay_awake():
    """A controller does not count as activity for macOS. Ends with McGames too, however McGames ends."""
    return subprocess.Popen(["/usr/bin/caffeinate", "-d", "-i", "-w", str(os.getpid())])


class Monitor(threading.Thread):
    def __init__(self, installed, settings_for, on_end, setup_for=lambda key, inst: {}, on_start=lambda key, exe: None):
        super().__init__(daemon=True)
        self.installed, self.settings_for, self.on_end = installed, settings_for, on_end
        self.setup_for, self.on_start = setup_for, on_start
        self.current, self.live, self.stopped_by_user = None, {}, False

    def run(self):
        while True:
            # One bad reading must not end the recording and the numbers over the game until the next restart.
            try:
                found = find_game(processes(), self.installed())
                if found:
                    self.record(*found)
            except Exception as e:
                event("error", action="monitor", error="%s: %s" % (type(e).__name__, str(e)[:300]))
                self.current, self.live = None, {}
            time.sleep(3)

    def setup(self, key, inst):
        try:
            return self.setup_for(key, inst)
        except OSError, UnicodeError:
            return {}  # The game may be rewriting the file right now.

    def record(self, key, row):
        inst = self.installed()[key]
        start, fps, sensors, before = time.time(), Fps(), Sensors(), log_sizes()
        sid = time.strftime("%Y%m%d-%H%M%S", time.localtime(start))
        path = DATA / "sessions" / (sid + ".jsonl")
        wine = WineFps(before) if inst["where"] == "windows" else None
        self.stopped_by_user = False
        self.current = {
            "id": sid,
            "key": key,
            "start": int(start),
            "exe": row[3],
            "where": inst["where"],
            "settings": self.settings_for(key),
        }
        fps.start()
        sensors.start()
        if wine:
            threading.Thread(target=self.on_start, args=(key, row[3]), daemon=True).start()
        awake = stay_awake() if config()["keep_awake"] else None
        samples, missing, last, hidden, setup = [], 0, start, False, None
        try:
            while missing < 3:
                hit = find_game(processes(), {key: inst})
                if hit:
                    missing, last = 0, time.time()
                    _, (pid, _, rss, exe) = hit
                    self.current["exe"], self.current["pid"] = exe, pid
                    s = {"t": round(last - start, 1), **sensors.now, "fps": fps.get(pid), "rss_mb": rss}
                    if s["fps"] is None and wine:
                        s["fps"] = wine.get()
                    if pid in fps.vram:
                        s["vram_mb"] = fps.vram[pid]
                    elif inst["where"] == "windows":
                        # Whole-Mac figure is not this game's; better none than a wrong one.
                        s.pop("vram_mb", None)
                    if inst["where"] == "mac" and not hidden and s["fps"] is not None:
                        hud.toggle()
                        hidden = True
                    if len(samples) % 10 == 0 and (now := self.setup(key, inst)) != setup:
                        setup = s["setup"] = now
                    samples.append(s)
                    self.live = {**s, "swap_up": swap_grows(samples)}
                    append_jsonl(path, s)
                else:
                    missing += 1
                time.sleep(INTERVAL)
        finally:
            fps.stop()
            sensors.stop()
            if awake:
                awake.terminate()
                awake.wait()
        seconds = int(last - start)
        log = advisor.scan_log(new_log_lines(before)) if inst["where"] == "windows" else {}
        if inst["where"] == "windows" and graphics.crashed(key, bottle.users_dir(), start):
            log.setdefault("crash", {"count": 1, "sample": "crash report"})
        summary = advisor.summarize(samples)
        # A short visit that drew frames and left no crash in the log is just the player quitting.
        early = (
            seconds < advisor.MIN_SECONDS
            and not self.stopped_by_user
            and (not summary["fps_samples"] or "crash" in log)
        )
        done = {
            **self.current,
            "seconds": seconds,
            "exit": "early" if early else "normal",
            "summary": summary,
            "log": log,
        }
        done.pop("pid", None)
        if early and "mac_sound" in log:
            # The player's Play starts the game again by itself, and this says nothing about the game.
            self.current, self.live = None, {}
            path.unlink(missing_ok=True)
            return event("mac_sound_crash", key=key, seconds=seconds)
        append_jsonl(DATA / "sessions.jsonl", done)
        self.current, self.live = None, {}
        self.on_end(done)
