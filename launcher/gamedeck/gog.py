"""GOG library, downloads and installed games. gogdl, the free downloader of Heroic, does the sign-in and the files.

GOG games have no copy protection, so they start directly, without GOG Galaxy. Installed games are found by the
goggame-<id>.info file that GOG puts into every copy, so it does not matter who installed them: this launcher, Galaxy
or GOG's own installer."""

import json
import os
import re
import shlex
import shutil
import subprocess
import urllib.request
from pathlib import Path

from . import files
from .net import UA, get_json
from .paths import CACHE, DATA, GOG_GALAXY_GAMES, GOG_IN_BOTTLE, GOG_MAC, GOGDL
from .store import event, read_json, write_json

ACCOUNT = DATA / "gog"
AUTH = ACCOUNT / "auth.json"
SIGN_IN = (
    "https://auth.gog.com/auth?client_id=46899977096215655&redirect_uri=https%3A%2F%2Fembed.gog.com%2F"
    "on_login_success%3Forigin%3Dclient&response_type=code&layout=galaxy"
)
PRODUCTS = CACHE / "gog_products.json"
_infos = {}  # Path of an info file: (time of its last change, content)


def command(*args):
    return [str(GOGDL), "--auth-config-path", str(AUTH), *args]


def environment():
    """gogdl keeps what it knows about installed games there."""
    return {"GOGDL_CONFIG_PATH": str(ACCOUNT)}


def gogdl(*args, timeout=60):
    ACCOUNT.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(
        command(*args),
        capture_output=True,
        text=True,
        timeout=timeout,
        stdin=subprocess.DEVNULL,
        env={**os.environ, **environment()},
    )
    if r.returncode:
        raise RuntimeError("gogdl %s failed" % args[0])  # Its output can hold the account's tokens.
    return r.stdout


# ---- the account


def has_account():
    return AUTH.exists() and AUTH.stat().st_size > 2


def code_of(text):
    """The code itself, or the address of the page on which the sign-in ends."""
    text = text.strip()
    m = re.search(r"[?&]code=([\w-]+)", text)
    code = m[1] if m else text
    if not re.fullmatch(r"[\w-]{30,300}", code):
        raise ValueError("bad_gog_code")
    return code


def login(text):
    code = code_of(text)
    if not GOGDL.exists():
        raise RuntimeError("setup_missing")
    if json.loads(gogdl("auth", "--code", code) or "{}").get("error") or not has_account():
        AUTH.unlink(missing_ok=True)
        raise ValueError("bad_gog_code")
    AUTH.chmod(0o600)


def credentials():
    """Refreshed by gogdl when they are too old. None = signed out or no network."""
    c = json.loads(gogdl("auth") or "null") if has_account() and GOGDL.exists() else None
    return c if c and c.get("access_token") else None


# ---- what the person owns


def ask_as(cred):
    """Questions to GOG in the person's name."""
    head = {**UA, "Authorization": "Bearer " + cred["access_token"]}
    return lambda url: json.load(urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=30))


def owned_ids(cred, ask=None):
    ask = ask or ask_as(cred)
    out, page = [], ""
    while True:
        d = ask(
            "https://galaxy-library.gog.com/users/%s/releases%s" % (cred["user_id"], page and "?page_token=" + page)
        )
        # Galaxy also lists games of other stores that were linked to it.
        out += [x["external_id"] for x in d.get("items", []) if x.get("platform_id") == "gog"]
        page = d.get("next_page_token")
        if not page:
            return sorted(set(out))


TAGS = "https://embed.gog.com/account/tags/"  # The changes too are plain GETs; a POST is refused.
FAVORITE = ("FAVORITE", "FAVOURITE")


def tagged(ask):
    """Ids of the games that carry the FAVORITE tag of the library on GOG's site."""
    out, page, pages = set(), 1, 1
    while page <= pages:
        d = ask("https://embed.gog.com/account/getFilteredProducts?mediaType=1&page=%d" % page)
        mark = {str(t["id"]) for t in d.get("tags", []) if t["name"].upper() in FAVORITE}
        if not mark:
            return out
        out |= {str(p["id"]) for p in d["products"] if mark & {str(t) for t in p.get("tags", [])}}
        page, pages = page + 1, d.get("totalPages", 1)
    return out


def set_favorites(marks, ask=None):
    """{id: wanted}. The tag is there in every account unless the person deleted it."""
    ask = ask or ask_as(credentials())
    tags = ask("https://embed.gog.com/account/getFilteredProducts?mediaType=1")["tags"]
    tag = next((t["id"] for t in tags if t["name"].upper() in FAVORITE), None)
    tag = tag or ask(TAGS + "add?name=" + FAVORITE[0])["id"]
    for i, on in marks.items():
        # Taking off a tag that is not there is no success for GOG, and nothing to do for us.
        done = ask(TAGS + "%s?product_id=%s&tag_id=%s" % ("attach" if on else "detach", i, tag))
        if on and not done.get("success"):
            raise ValueError("GOG refused the tag")
    return True


def favorites():
    """None when GOG could not be asked; the marks from last time stay then."""
    if not has_account():
        return set()
    try:
        cred = credentials()
        return tagged(ask_as(cred)) if cred else None
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as e:
        event("error", action="gog_favorites", error=type(e).__name__)
        return None


def product(d):
    """None for DLCs, packs and extras: only a game can be started."""
    if d.get("game_type") != "game":
        return {"skip": True}
    has = d.get("content_system_compatibility") or {}
    art = (d.get("images") or {}).get("logo2x") or ""
    return {
        "name": d["title"],
        "mac": bool(has.get("osx")),
        "windows": bool(has.get("windows")),
        "art": "https:" + art if art.startswith("//") else art,
        "page": (d.get("links") or {}).get("product_card"),
    }


def products(ids):
    known = read_json(PRODUCTS, {})
    new = [i for i in ids if not {"page", "skip"} & set(known.get(i, ()))]
    for at in range(0, len(new), 50):
        for d in get_json("https://api.gog.com/products?ids=" + ",".join(new[at : at + 50])):
            known[str(d["id"])] = product(d)
    if new:
        write_json(PRODUCTS, known)
    return {i: known[i] for i in ids if i in known and not known[i].get("skip")}


def library():
    """{id: game}, or None when GOG could not be asked; the list from last time stays then."""
    if not has_account():
        return {}
    try:
        cred = credentials()
        return products(owned_ids(cred)) if cred else None
    except OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError:
        return None


# ---- what is installed


def info(path):
    """GOG's description of one copy. Asked for every second, so it is read again only after a change."""
    at = path.stat().st_mtime_ns
    if _infos.get(path, (0,))[0] != at:
        _infos[path] = (at, json.loads(path.read_text("utf-8-sig")))
    return _infos[path][1]


def main_task(d):
    """{exe, args, folder} of GOG's own play button."""
    tasks = [t for t in d.get("playTasks", []) if t.get("type") == "FileTask" and t.get("path")]
    t = next((t for t in tasks if t.get("isPrimary")), None) or next(iter(tasks), None)
    if not t:
        return {}
    clean = lambda p: (p or "").replace("\\", "/").strip("/")
    return {
        "exe": clean(t["path"]),
        "args": shlex.split((t.get("arguments") or "").replace("\\", "\\\\")),
        "folder": clean(t.get("workingDir")),
    }


def find(base, where):
    """(folder of the copy, its info files)"""
    if not base.is_dir():
        return
    inside = "goggame-*.info" if where == "windows" else "Contents/Resources/goggame-*.info"
    for folder in base.iterdir():
        infos = [*folder.glob(inside), *(folder.glob("*.app/" + inside) if where == "mac" else ())]
        if infos and not (folder / ".gogdl-resume").exists():
            yield folder, infos


def bases(bottle):
    return ((bottle / GOG_IN_BOTTLE, "windows"), (GOG_MAC, "mac"), *((bottle / x, "windows") for x in GOG_GALAXY_GAMES))


def installed(bottle):
    out = {}
    for base, where in bases(bottle):
        for folder, infos in find(base, where):
            for p in infos:
                try:
                    d = info(p)
                    if d["gameId"] != d.get("rootGameId", d["gameId"]) or d["gameId"] in out:  # A DLC, or a second copy
                        continue
                    task = main_task(d)
                    out[d["gameId"]] = {
                        "ready": True,
                        "dir": str(folder),
                        "size": files.size(folder),
                        "where": where,
                        "name": d.get("name", ""),
                        **(
                            {"exe": task["exe"], "args": task["args"], "folder": task["folder"]}
                            if where == "windows" and task
                            else {}
                        ),
                    }
                except OSError, ValueError, KeyError:
                    continue  # It is being written or removed right now.
    return out


def complete(folder):
    """The settings files that a game is meant to change, such as those of DOSBox. GOG's installer copies them out of a
    folder of their own, gogdl leaves them there. Only the missing ones: the others hold the person's settings."""
    folder, done = Path(folder), 0
    for app in folder.glob("gog-support/*/app"):
        for src in app.rglob("*"):
            to = folder / src.relative_to(app)
            if src.is_file() and not to.exists():
                to.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, to)
                done += 1
    return done


def mac_app(folder):
    folder = Path(folder)
    return folder if folder.suffix == ".app" else next(iter(sorted(folder.glob("*.app"))), None)


# ---- downloads


def download_size(d, language=None):
    """gogdl's answer: '*' is common to all languages, one more part is the language."""
    parts = d["size"]
    want = next((k for k in parts if language and k.lower().startswith(language.lower())), None) or next(
        (k for k in parts if k.lower().startswith("en")), None
    )
    mine = [parts[k] for k in {"*", want} if k in parts]
    return {
        "disk": sum(x["disk_size"] for x in mine),
        "download": sum(x["download_size"] for x in mine),
        "about": False,
    }


def install_command(game, mac, bottle, language=None):
    base = GOG_MAC if mac else bottle / GOG_IN_BOTTLE
    base.mkdir(parents=True, exist_ok=True)
    return command(
        "download",
        game,
        "--platform",
        "osx" if mac else "windows",
        "--path",
        str(base),
        "--with-dlcs",
        *(["--lang", language] if language else []),
    )


def installing(args=None):
    """Ids whose download runs now; it is detached and survives the launcher window."""
    args = (
        args
        if args is not None
        else subprocess.run(["/bin/ps", "-Axo", "args="], capture_output=True, text=True).stdout
    )
    return set(re.findall(r"^%s .*? download (\d+) " % re.escape(str(GOGDL)), args, re.M))


def progress(log):
    """Numbers from gogdl's output: {percent, done, total, speed, eta} in bytes and seconds."""
    out, tail = {}, files.tail(log, 4096)
    if m := re.findall(r"Progress: ([\d.]+) (\d+)/(\d+), .*?ETA: (\d+):(\d+):(\d+)", tail):
        p, done, total, h, mi, s = m[-1]
        out = {
            "percent": float(p),
            "done": int(done),
            "total": int(total),
            "eta": int(h) * 3600 + int(mi) * 60 + int(s),
        }
    if m := re.findall(r"\+ Download\s*- ([\d.]+) MiB/s", tail):
        out["speed"] = int(float(m[-1]) * 1048576)
    return out


def interrupted(bottle, done):
    """A download broke off and can go on. gogdl leaves a list of finished files in the game's folder, but not whose it
    is; `done` is the progress of the game asked about, so that an old log of a finished one does not count."""
    return done.get("percent", 100) < 100 and any(
        (f / ".gogdl-resume").exists() for base, _ in bases(bottle) if base.is_dir() for f in base.iterdir()
    )


def forget(game):
    """Otherwise the next download would fetch only what changed since the removed copy."""
    (ACCOUNT / "heroic_gogdl/manifests" / game).unlink(missing_ok=True)
    (CACHE / "run" / ("gog-%s.log" % game)).unlink(missing_ok=True)  # or it would look like a stopped download
