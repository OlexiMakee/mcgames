"""Steam library: local client files for ownership, public store API for names."""

import itertools
import json
import re
import urllib.parse
from pathlib import Path

from . import languages
from .net import get_json
from .paths import MAC_STEAM, STEAM_IN_BOTTLE

STORE = "https://api.steampowered.com/IStoreBrowseService/GetItems/v1?input_json="
NOT_GAMES = re.compile(r"Dedicated Server|Mod Tools|Mod Uploader|SteamVR|Test Server|UGC|Lepton")


def _account_dirs(bottle):
    for base in (MAC_STEAM, bottle / STEAM_IN_BOTTLE):
        yield from (p for p in (base / "userdata").glob("*") if p.name.isdigit() and p.name != "0")


def playtime(localconfig_text):
    """{appid: (minutes, time of the last start or 0)}"""
    m = re.search(r'"apps"\s*\{', localconfig_text, re.I)
    if not m:
        return {}
    rest, depth, end = localconfig_text[m.end() :], 1, 0
    while depth and end < len(rest):
        depth += (rest[end] == "{") - (rest[end] == "}")
        end += 1
    out = {}
    for app, body in re.findall(r'"(\d+)"\s*\{((?:[^{}]|\{[^{}]*\})*)\}', rest[:end]):
        t, last = (re.search(r'"%s"\s*"(\d+)"' % k, body) for k in ("Playtime", "LastPlayed"))
        out[int(app)] = (int(t[1]) if t else 0, int(last[1]) if last else 0)
    return out


def favorites(bottle):
    out = set()
    for d in _account_dirs(bottle):
        p = d / "config/cloudstorage/cloud-storage-namespace-1.json"
        if not p.exists():
            continue
        for _, entry in json.loads(p.read_text("utf-8")):
            if entry.get("key", "").endswith(".favorite") and entry.get("value"):
                out.update(json.loads(entry["value"]).get("added", []))
    return out


def is_ready(log, since):
    """Steam drops commands sent before this line. `since`: log size before the start; Steam may begin a new file."""
    if not log.exists():
        return False
    with log.open("rb") as f:
        f.seek(since if log.stat().st_size >= since else 0)
        return b"System startup time" in f.read()


def installed(steamapps):
    """appid -> facts from appmanifest files. StateFlags bit 4 = fully installed."""
    out = {}
    for p in Path(steamapps).glob("appmanifest_*.acf"):
        t = p.read_text("utf-8", "replace")
        f = dict(re.findall(r'^\s*"(\w+)"\s+"([^"]*)"', t, re.M))
        # 228980 is Steamworks Shared: runtimes, not a game.
        if not f.get("appid", "").isdigit() or f["appid"] == "228980":
            continue
        out[int(f["appid"])] = {
            "ready": bool(int(f.get("StateFlags", 0)) & 4),
            "dir": str(Path(steamapps) / "common" / f.get("installdir", "")),
            "size": int(f.get("SizeOnDisk", 0) or 0),
            "done": int(f.get("BytesDownloaded", 0) or 0),
            "total": int(f.get("BytesToDownload", 0) or 0),
        }
    return out


def manifest(appid, name, folder, branch, language="english"):
    """Minimal manifest: StateFlags 2 = update required, so Steam queues the download itself."""
    esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
    return (
        '"AppState"\n{\n\t"appid"\t\t"%d"\n\t"Universe"\t\t"1"\n\t"name"\t\t"%s"\n\t"StateFlags"\t\t"2"\n'
        '\t"installdir"\t\t"%s"\n\t"UserConfig"\n\t{\n\t\t"language"\t\t"%s"\n\t\t"BetaKey"\t\t"%s"\n\t}\n'
        '\t"MountedConfig"\n\t{\n\t}\n}\n'
    ) % (appid, esc(name), esc(folder), language, esc(branch))


def owned_ids(bottle):
    pt = {}
    for d in _account_dirs(bottle):
        p = d / "config/localconfig.vdf"
        if p.exists():
            for a, now in playtime(p.read_text("utf-8", "replace")).items():
                pt[a] = tuple(map(max, now, pt.get(a, (0, 0)), strict=False))
    lib = MAC_STEAM / "appcache/librarycache"
    ids = set(pt) | favorites(bottle)
    if lib.exists():
        ids |= {int(x.name) for x in lib.iterdir() if x.name.isdigit()}
    return ids, pt


def store_languages(ids):
    """{appid: {language: voiced}}"""
    ids, out = sorted(ids), {}
    for i in range(0, len(ids), 50):
        q = {
            "ids": [{"appid": a} for a in ids[i : i + 50]],
            "context": {"language": "english", "country_code": "US"},
            "data_request": {"include_supported_languages": True},
        }
        for x in get_json(STORE + urllib.parse.quote(json.dumps(q)))["response"].get("store_items", []):
            out[x.get("appid") or x["id"]] = languages.from_store(x.get("supported_languages", []))
    return out


DEPOTS = "https://api.steamcmd.net/v1/info/%d"  # Steam's own public record of a game, as SteamCMD prints it
SHOP = "https://store.steampowered.com/api/appdetails?l=english&appids=%d"


def twice(sizes):
    """Two big parts of nearly one size are often the same files for two kinds of installation, as in Portal, and
    Steam's
    public record does not say which one it takes."""
    big = sorted(x for x in sizes if x > 1e9)
    return any(a / b > 0.85 for a, b in itertools.pairwise(big))


def depots_size(app, mac, language, branch="public"):
    """Sum of the parts Steam would download: for this system and language, without DLCs and common Microsoft files."""
    disk = down = 0
    common = []
    for d in app.get("depots", {}).values():
        if not isinstance(d, dict) or d.get("dlcappid") or d.get("sharedinstall"):
            continue
        c, files = d.get("config") or {}, d.get("manifests") or {}
        m = files.get(branch) or files.get("public")
        if not isinstance(m, dict) or c.get("oslist") and ("macos" if mac else "windows") not in c["oslist"].split(","):
            continue
        if c.get("language") and c["language"] != language or c.get("osarch") == "32" or c.get("lowviolence") == "1":
            continue
        if not c.get("language"):
            common.append(int(m.get("size", 0)))
        disk, down = disk + int(m.get("size", 0)), down + int(m.get("download", 0))
    return {"disk": disk, "download": down, "about": False, "most": twice(common)} if disk else None


def shop_size(app, mac):
    """The rounded figure of the system requirements."""
    text = re.sub(r"<[^>]+>", " ", str((app.get("mac_requirements" if mac else "pc_requirements") or {})))
    m = re.search(
        r"(?:Storage|Hard (?:Drive|Disk)(?: Space)?|Hard Disk Space)\W+(\d+(?:[.,]\d+)?)\s*(GB|MB)", text, re.I
    )
    return m and {
        "disk": int(float(m[1].replace(",", ".")) * (1e9 if m[2].upper() == "GB" else 1e6)),
        "download": None,
        "about": True,
    }


def size(appid, mac, language=None, branch=None):
    try:
        got = depots_size(
            get_json(DEPOTS % appid, timeout=12, tries=1)["data"][str(appid)],
            mac,
            language or "english",
            branch or "public",
        )
        if got:
            return got
    except OSError, ValueError, KeyError:
        pass  # A free service of volunteers; the shop answers too, only less exactly.
    return shop_size(get_json(SHOP % appid, timeout=12, tries=1)[str(appid)].get("data", {}), mac)


def picture(assets):
    """Newer games keep the cover under a name with a hash, so the address cannot be guessed from the id."""
    path = assets.get("asset_url_format", "")
    if not path or not assets.get("header"):
        return ""
    return "https://shared.steamstatic.com/store_item_assets/" + path.replace("${FILENAME}", assets["header"])


def store_items(ids):
    ids, out = sorted(ids), {}
    for i in range(0, len(ids), 50):
        q = {
            "ids": [{"appid": a} for a in ids[i : i + 50]],
            "context": {"language": "english", "country_code": "US"},
            "data_request": {"include_platforms": True, "include_basic_info": True, "include_assets": True},
        }
        r = get_json(STORE + urllib.parse.quote(json.dumps(q)))
        for x in r["response"].get("store_items", []):
            if x.get("type") == 0 and x.get("name") and not NOT_GAMES.search(x["name"]):
                out[x.get("appid") or x["id"]] = {
                    "name": x["name"],
                    "mac": bool(x.get("platforms", {}).get("mac")),
                    "art": picture(x.get("assets", {})),
                }
    return out
