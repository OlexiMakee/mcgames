"""Epic library: Epic launcher cache offline, legendary once the user signs in."""

import json
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

from . import engine, files
from .paths import EPIC_CACHE, EPIC_IN_BOTTLE, EPIC_MAC, EPIC_MAC_LIST, EPIC_MANIFESTS, LEGENDARY, ROOT
from .store import event

NOT_GAMES = re.compile(
    r"\b(DLC|Soundtrack|Artbook|Season Pass|Skin Pack|Starter Pack|Redistributable|Unreal Engine)\b", re.I
)


def _load(path):
    return json.loads(path.read_text("utf-8"))


def cached_library(root=EPIC_CACHE):
    out = {}
    for acc in root.glob("account/*"):
        lib = acc / "library-cache.json"
        if not lib.exists():
            continue
        status = (
            _load(acc / "platform-availability-cache.json")["statuses"]
            if (acc / "platform-availability-cache.json").exists()
            else {}
        )
        times = (
            {x["artifactId"]: x["totalTime"] for x in _load(acc / "playtime-cache.json")["items"]}
            if (acc / "playtime-cache.json").exists()
            else {}
        )
        for x in _load(lib)["items"]:
            a, title = x["appId"], x.get("title")
            if not title or NOT_GAMES.search(title):
                continue
            key = ":".join((a["namespaceId"], a["itemId"], a["appName"]))
            out[a["appName"]] = {
                "name": title,
                "mac": status.get(key, {}).get("status") == "available",
                "minutes": times.get(a["appName"], 0) // 60,
                "item": (a["namespaceId"], a["itemId"]),
            }
    if out:
        catalog = root / "catalog-cache.json"
        items = _load(catalog).get("items", {}) if catalog.exists() else {}
        flat = {k: v.get("item", v) for k, v in items.items()}
        for app, g in list(out.items()):
            item = flat.get(g["item"][1], {})
            if item.get("mainGameItem"):
                del out[app]
                continue
            art = {i.get("type"): i.get("url") for i in item.get("keyImages", [])}
            g["art"] = art.get("DieselGameBox") or art.get("DieselGameBoxTall") or ""
    return out


def cached_favorites(root=EPIC_CACHE):
    """What Epic's own Mac launcher saw the last time it was open."""
    out = set()
    for acc in root.glob("account/*"):
        path = acc / "collection-items-EGS_STATIC_FAV_COLLECTION.json"
        if path.exists():
            out |= {(x["sandbox"], x["catalogId"]) for x in _load(path)["items"]}
    return out


def _favorites(*args):
    r = subprocess.run(
        [sys.executable, "-m", "gamedeck.epic_favorites", *args], capture_output=True, text=True, timeout=120, cwd=ROOT
    )
    if r.returncode:
        raise RuntimeError("epic favourites: exit %d" % r.returncode)  # Its output can hold the account's number.
    return r.stdout


def online_favorites():
    return {tuple(x) for x in json.loads(_favorites())}


def set_favorites(marks):
    """{app name: wanted}"""
    items = {app: g["item"] for app, g in online_library().items() if app in marks}
    _favorites(*[x for app, i in items.items() for x in ("add" if marks[app] else "remove", *i, app)])
    return True


def favorites():
    """{(namespace, item number)}. None when nobody could say; the marks from last time stay then."""
    if has_account():
        try:
            return online_favorites()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
            event("error", action="epic_favorites", error=str(e)[:200])
            return None
    return cached_favorites()


def legendary(*args, timeout=120):
    r = subprocess.run([str(LEGENDARY), *args], capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError("legendary %s: %s" % (args[0], r.stderr.strip()[-400:]))
    return r.stdout


def signed_in():
    if not LEGENDARY.exists():
        return False
    return json.loads(legendary("status", "--offline", "--json")).get("account") not in (None, "", "<not logged in>")


def launchers(metadata):
    """Epic says itself which games it hands over to another company's program."""
    said = " ".join(
        str(v.get("value"))
        for k, v in (metadata.get("customAttributes") or {}).items()
        if k in ("ThirdPartyManagedApp", "ThirdPartyManagedProvider")
    )
    return [
        name
        for name, rx in (("ea", r"\bEA\b|Origin"), ("ubisoft", r"Ubisoft|Uplay"), ("rockstar", r"Rockstar"))
        if re.search(rx, said)
    ]


def size(app, mac):
    """{disk, download} from the list of files that Epic would send."""
    m = json.loads(legendary("info", app, "--platform", "Mac" if mac else "Windows", "--json"))["manifest"]
    return {"disk": m["disk_size"], "download": m["download_size"], "about": False}


def only_phones(metadata):
    """Epic gives games away for Android and iOS as well; those have no copy for a computer."""
    on = {p for r in metadata.get("releaseInfo") or [] for p in r.get("platform") or []}
    return bool(on) and not on & {"Windows", "Win32", "Mac"}


def online_library():
    out = {}
    for platform in ("Windows", "Mac"):
        # Without --third-party legendary leaves out what EA and Ubisoft hand out themselves.
        for g in json.loads(legendary("list", "--platform", platform, "--third-party", "--json", timeout=300)):
            # The same account also owns Unreal assets and tools.
            if (
                "games" not in {c.get("path") for c in g.get("metadata", {}).get("categories", [])}
                or NOT_GAMES.search(g["app_title"])
                or only_phones(g.get("metadata", {}))
            ):
                continue
            e = out.setdefault(
                g["app_name"],
                {
                    "name": g["app_title"],
                    "mac": False,
                    "minutes": 0,
                    "launchers": launchers(g.get("metadata", {})),
                    "namespace": g.get("metadata", {}).get("namespace"),
                    "item": (g.get("metadata", {}).get("namespace"), g.get("metadata", {}).get("id")),
                },
            )
            e["mac"] = e["mac"] or platform == "Mac"
            art = {i.get("type"): i.get("url") for i in g.get("metadata", {}).get("keyImages", [])}
            e["art"] = art.get("DieselGameBox") or art.get("DieselGameBoxTall") or ""
    return out


CONFIG = Path(os.environ.get("LEGENDARY_CONFIG_PATH") or Path.home() / ".config/legendary")
_installed = {"stamp": None, "games": {}}


def has_account():
    # The signed-in flag lives in one file; asking legendary on every poll would start a process.
    return (CONFIG / "user.json").exists()


def installed():
    """Read from legendary's own list. It is asked for every second, and starting legendary takes a fifth of one."""
    path = CONFIG / "installed.json"
    try:
        stamp = path.stat().st_mtime_ns
        if stamp != _installed["stamp"]:
            games = {
                k: {
                    "ready": True,
                    "dir": g["install_path"],
                    "size": g["install_size"],
                    "platform": g["platform"],
                    "exe": g["executable"],
                }
                for k, g in _load(path).items()
                if not g.get("is_dlc")
            }
            _installed.update(stamp=stamp, games=games)
    except FileNotFoundError:
        return {}
    except ValueError, KeyError:
        pass  # legendary is writing the file right now; the last good list stays.
    # A game deleted by hand, or on a disk that is not connected, stays in the list.
    return {k: g for k, g in _installed["games"].items() if Path(g["dir"]).is_dir()}


_client = {"stamp": None, "games": {}}


def of_client(bottle):
    """{app: copy} of what Epic's own launcher in the bottle has installed. DLCs are part of their game."""
    folder = bottle / EPIC_MANIFESTS
    items = [*folder.glob("*.item"), *folder.glob("Pending/*.item")]
    try:
        stamp = tuple(sorted((str(p), p.stat().st_mtime_ns) for p in items))
        if stamp == _client["stamp"]:
            return dict(_client["games"])
        games = {}
        for p in items:
            d = _load(p)
            app, place = d["AppName"], d.get("InstallLocation", "").replace("\\", "/")
            if d.get("MainGameAppName", app) != app or not place[:3].lower() == "c:/":
                continue
            done = not d.get("bIsIncompleteInstall") and p.parent == folder
            if app not in games or done:
                games[app] = {
                    "ready": done,
                    "dir": str(bottle / "drive_c" / place[3:]),
                    "size": d.get("InstallSize", 0),
                    "platform": "Windows",
                    "exe": d.get("LaunchExecutable", ""),
                    "client": True,
                }
        _client.update(stamp=stamp, games=games)
    except OSError, ValueError, KeyError:
        pass  # The launcher is writing it right now; the last good list stays.
    return dict(_client["games"])


_mac_client = {"stamp": None, "rows": []}


def of_mac_client(file=EPIC_MAC_LIST):
    """{app: copy} of what Epic's own Mac launcher has installed. Its list also holds DLCs, under the game's folder, and
    games whose folder was deleted by hand; the caller drops the first, the second are left out here."""
    try:
        stamp = file.stat().st_mtime_ns
        if stamp != _mac_client["stamp"]:
            _mac_client.update(stamp=stamp, rows=_load(file)["InstallationList"])
    except FileNotFoundError:
        return {}
    except ValueError, KeyError:
        pass  # The launcher is writing it right now; the last good list stays.
    return {
        d["AppName"]: {
            "ready": True,
            "dir": d["InstallLocation"],
            "size": files.size(folder),
            "platform": "Mac",
            "exe": "",
            "client": True,
            "url": "com.epicgames.launcher://apps/%s?action=launch&silent=true"
            % urllib.parse.quote(":".join((d["NamespaceId"], d["ItemId"], d["AppName"])), safe=""),
        }
        for d in _mac_client["rows"]
        if (folder := Path(d["InstallLocation"])).is_dir()
    }


def adopt(app, bottle):
    """Take a game that Epic's launcher installed into legendary's list, so that it can be started from here.
    The files stay where they are and both keep the game. The other way round does not work: legendary writes Mac
    paths, which Epic's launcher cannot read."""
    if app in installed():
        return
    legendary("-y", "egl-sync", "--one-shot", "--import-only", "--egl-manifest-path", str(bottle / EPIC_MANIFESTS))
    if app not in installed():
        raise RuntimeError("epic_import")


def uninstall(app):
    """legendary drops the game from its list even when files could not be deleted, and only its log says so. What the
    game made itself, such as saves, it leaves in the folder and calls that a failure too: it is none."""
    r = subprocess.run([str(LEGENDARY), "-y", "uninstall", app], capture_output=True, text=True, timeout=900)
    kept = "Directory not empty" in r.stderr
    if r.returncode or "manually" in r.stderr and not kept or app in installed():
        event("error", action="uninstall", app=app, error=r.stderr.strip()[-300:])
        raise RuntimeError("uninstall_incomplete")


def login(code):
    if not re.fullmatch(r"[0-9a-f]{32}", code):
        raise ValueError("bad_code")
    legendary("auth", "--code", code)


def logout():
    legendary("auth", "--delete")


def install_command(app, mac, bottle):
    base = EPIC_MAC if mac else bottle / EPIC_IN_BOTTLE
    return [
        str(LEGENDARY),
        "-y",
        "install",
        app,
        "--platform",
        "Mac" if mac else "Windows",
        "--base-path",
        str(base),
        "--skip-sdl",
    ]


# Rockstar's launcher starts an Epic game only under a parent named EpicGamesLauncher.exe. native/epic-parent.c
PARENT = ROOT / "native/bin/EpicGamesLauncher.exe"


def installing():
    """Apps whose download runs now; it is detached and survives the launcher window."""
    out = subprocess.run(["/bin/ps", "-Axo", "args="], capture_output=True, text=True).stdout
    return set(re.findall(r"legendary -y install (\S+)", out))


def progress(log):
    """Numbers from legendary's output: {percent, done, total, speed, eta} in bytes and seconds."""
    head, tail = files.head(log, 8192), files.tail(log, 4096)
    out, mib = {}, lambda v: int(float(v) * 1048576)
    for name, rx, text, conv in (
        ("total", r"Download size: ([\d.]+) MiB", head, mib),
        ("done", r"Downloaded: ([\d.]+) MiB", tail, mib),
        ("speed", r"\+ Download\s*- ([\d.]+) MiB/s", tail, mib),
        ("percent", r"Progress: ([\d.]+)%", tail, float),
        (
            "eta",
            r"ETA: (\d+:\d+:\d+)",
            tail,
            lambda v: sum(int(x) * k for x, k in zip(v.split(":"), (3600, 60, 1), strict=False)),
        ),
    ):
        found = re.findall(rx, text)
        if found:
            out[name] = conv(found[-1])
    return out


def interrupted(app):
    return (CONFIG / "tmp" / (app + ".resume")).exists()


def launch_command(app, mac):
    if mac:
        return [str(LEGENDARY), "launch", app]
    # legendary owns sign-in tokens and cloud paths; the wrapper only hands its command to the engine.
    return [str(LEGENDARY), "launch", app, "--no-wine", "--wrapper", "'%s'" % engine.WRAPPER]
