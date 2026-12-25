"""Public compatibility evidence. Fetch and parse only; no judgement here (see rules.py)."""

import html
import io
import json
import re
import tarfile
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import languages
from .net import get_bytes, get_json, get_text, query
from .paths import CACHE
from .store import read_json, write_json

WHISKY_DB = (
    "https://raw.githubusercontent.com/frankea/Whisky/main/WhiskyKit/Sources/"
    "WhiskyKit/GameDatabase/Resources/GameDB.json"
)
BRIDGEPLAY = "https://bridgeplay.dev/compatibility"
PCGW = "https://www.pcgamingwiki.com/w/api.php"
AGW = "https://www.applegamingwiki.com/w/api.php"
PLAYERS = "https://macgamingdb.app/games/"
HIGHBALL = "https://gethighball.com/data/"
HIGHBALL_DB = "https://codeload.github.com/gauthierpiarrette/highball-db/tar.gz/refs/heads/main"
STARS = {"5": "EXCELLENT", "4": "GOOD", "3": "PLAYABLE", "2": "BARELY PLAYABLE", "1": "UNPLAYABLE"}
SHORT = 10  # minutes; a rating after less says little
APP_NAMES = {
    "ea": r"\b(EA app|Origin)\b",
    "ubisoft": r"\b(Uplay|Ubisoft Connect)\b",
    "rockstar": r"Rockstar Games Launcher",
}
SEARCH_BUDGET = 25
PAUSE = 2.0
RATINGS = {"EXCELLENT", "VERY GOOD", "GOOD", "PLAYABLE", "BARELY PLAYABLE", "UNPLAYABLE"}
KERNEL_AC = re.compile(r"Easy Anti-Cheat|BattlEye|EA AntiCheat|EA Javelin|nProtect|Ricochet|Riot Vanguard")


def norm(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def clean_title(name):
    name = re.sub(r"[™®©]", "", name).replace("’", "'")
    return re.sub(r"\s+", " ", name).strip()


def title_variants(name):
    """Spellings to ask a wiki for. "|" separates titles in its requests, so only what stands before it is used."""
    t = clean_title(clean_title(name).strip("| ").split("|")[0])
    small = {"of", "the", "and", "in", "a", "to", "for", "on"}
    words = t.lower().split(" ")
    cased = " ".join(
        w if i and w in small else re.sub(r"[a-z]", lambda m: m[0].upper(), w, count=1) for i, w in enumerate(words)
    )
    base = re.sub(
        r"\s*[-:–—]?\s*(Game of the Year|GOTY|Definitive|Complete|Enhanced|Remastered|Deluxe|Gold|"
        r"Director's Cut|Legendary|Ultimate)\s*(Edition)?$",
        "",
        t,
        flags=re.I,
    )
    out = []
    for v in (t, cased, cased.replace(":", ""), base):
        if v and v not in out and "|" not in v:
            out.append(v)
    return out


def template(text, name):
    """Fields of the first {{name ...}} wiki template, nested templates kept inside values."""
    start = text.find("{{" + name)
    if start < 0:
        return {}
    depth, i, end = 0, start, len(text)
    while i < len(text):
        two = text[i : i + 2]
        if two == "{{":
            depth, i = depth + 1, i + 2
        elif two == "}}":
            depth, i = depth - 1, i + 2
            if not depth:
                end = i - 2
                break
        else:
            i += 1
    body = text[start:end]
    return {m[1].lower(): m[2].strip() for m in re.finditer(r"^\|\s*([^=|\n]+?)\s*=(.*?)(?=^\||\Z)", body, re.M | re.S)}


def plain(s):
    s = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[https?://\S+ ([^\]]*)\]", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'''?", "", s)
    # A cut-off or nested template leaves an unmatched opening; nothing after it is prose.
    return re.sub(r"\s+", " ", html.unescape(s.split("{{")[0])).strip()


def d3d_versions(value):
    return sorted({int(x) for x in re.findall(r"(?<![\d.])(\d{1,2})(?=[.,\s\wEe]|$)", value) if 1 <= int(x) <= 12})


def parse_pcgw(text):
    api, inp = template(text, "API"), template(text, "Input")
    return {
        "d3d": d3d_versions(plain(api.get("direct3d versions", ""))),
        "opengl": bool(plain(api.get("opengl versions", ""))),
        "vulkan": bool(plain(api.get("vulkan versions", ""))),
        "win32": api.get("windows 32-bit exe", ""),
        "win64": api.get("windows 64-bit exe", ""),
        "mac32": api.get("macos intel 32-bit app", ""),
        "mac64": api.get("macos intel 64-bit app", ""),
        "mac_arm": api.get("macos arm app", ""),
        "pad": inp.get("controller support", ""),
        "anticheat": sorted(set(KERNEL_AC.findall(text))),
        "steam": steam_id(text),
        "apps": parse_apps(text),
        "epic_page": epic_page(text),
        "languages": languages.from_wiki(text),
    }


def steam_id(text):
    """The game's number in Steam, also for a copy from Epic: reports of players are filed under it."""
    m = re.search(r"steam appid\s*=\s*(\d+)", text)
    return int(m[1]) if m else None


def epic_page(text):
    """The last part of the address of its page in Epic's store."""
    m = re.search(r"\{\{Availability/row\|\s*(?:Epic Games Store|EGS|Epic)\s*\|\s*([\w-]+)\s*\|", text, re.I)
    return m[1] if m else None


def parse_apps(text):
    """{store: [extra launcher]} from the third column of the store table."""
    out = {}
    for name, store in (("Steam", "steam"), (r"(?:Epic Games Store|EGS)", "epic"), (r"GOG(?:\.com)?", "gog")):
        m = re.search(r"\{\{Availability/row\|\s*%s\s*\|[^|\n]*\|([^|\n]*)\|" % name, text)
        if m:
            out[store] = [k for k, rx in APP_NAMES.items() if re.search(rx, m[1])]
    return out


def parse_players(page):
    """Reports of real Macs from one macgamingdb.app page."""
    out = []
    for card in page.split('data-slot="card" ')[1:]:
        t = re.sub(r"<script.*?</script>|<!--.*?-->", "", card, flags=re.S)
        badge = [html.unescape(x).strip() for x in re.findall(r'data-slot="badge"[^>]*>([^<]+)<', t)]
        f = {
            html.unescape(k).strip(": ").lower(): html.unescape(re.sub(r"<[^>]+>", "", v)).strip()
            for k, v in re.findall(r"<dt[^>]*>(.*?)</dt><dd[^>]*>(.*?)</dd>", t, re.S)
        }
        chip = f.get("chip") or f.get("hardware")
        rating = next((b for b in badge if b in RATINGS), None)
        if not chip or not rating:
            continue
        note = re.search(r"Review Note:</h4>(.*?)</div>", t, re.S)
        backend = next((b for b in badge if b in ("DXVK", "DXMT", "D3D_METAL")), None)
        fps = re.match(r"\d+", f.get("fps", ""))
        out.append(
            {
                "method": "native" if ">Native<" in t else "crossover",
                "backend": backend,
                "rating": rating,
                "graphics": f.get("graphics", ""),
                "fps": int(fps[0]) if fps else None,
                "resolution": f.get("resolution", ""),
                "machine": f.get("machine", ""),
                "chip": chip,
                "ram": f.get("ram", ""),
                "note": html.unescape(re.sub(r"<[^>]+>", " ", note[1])).strip()[:220] if note else "",
            }
        )
    return out


def parse_agw(text):
    c = template(text, "Compatibility/macOS")
    reports = []
    for body in re.findall(r"\{\{[^{}]*?device\s*=[^{}]*\}\}", text):
        f = {k.strip().lower(): plain(v) for k, _, v in (p.partition("=") for p in body[2:-2].split("|")[1:])}
        if f.get("device") and (f.get("framerate") or f.get("resolution")):
            reports.append({k: f.get(k, "") for k in ("device", "os", "method", "resolution", "settings", "framerate")})
    return {
        "native": c.get("native", "").lower(),
        "rosetta": c.get("rosetta 2", "").lower(),
        "crossover": c.get("crossover", "").lower(),
        "wine": c.get("wine", "").lower(),
        "notes": " ".join(filter(None, (plain(c.get("wine notes", "")), plain(c.get("crossover notes", "")))))[:400],
        "reports": reports[:6],
    }


# The notes are prose. The first plain statement decides, because the author opens with the outcome.
SAYS = re.compile(
    r"(?P<no>does not (?:start|run|boot)|(?:didn't|doesn't|did not) (?:start|run)|unplayable|"
    r"stops at the game|refuses to (?:start|run)(?! without)|not (?:working|running)|doesn't reach|"
    r"crashe[sd] at start|closing right after|"
    r"fullscreen fails|fails to start|only (?:a )?black screen)|(?P<best>\bperfect\b|works fully|"
    r"runs well|very playable|no issues)|"
    r"(?P<fine>\bplayable\b|\bplays\b|\bworks\b|\bruns\b|\bworking\b|reported to run|running fine|"
    r"campaign reported|\bfixed\b)",
    re.I,
)


def highball_value(g):
    """perfect, playable or unplayable, as one entry of Highball's database puts it; None when it does not say."""
    if g["status"].startswith("blocked"):
        return None
    m = SAYS.search(g.get("notes") or "")
    return {"no": "unplayable", "best": "perfect", "fine": "playable"}[m.lastgroup] if m else None


def highball(max_age=86400):
    """Highball's open database: outcomes on Macs (CC0) and odds derived from ProtonDB (ODbL 1.0, Linux only)."""
    path = CACHE / "highball.json"
    old = read_json(path, {})
    if time.time() - old.get("at", 0) < max_age:
        return old
    games = [
        {
            "id": g["steam_appid"],
            "title": norm(g["title"]),
            "value": highball_value(g),
            "blocked": g["status"].startswith("blocked"),
            "renderer": g["renderer"],
            "at": g["lastVerified"],
            "url": g["url"],
            "note": (g.get("notes") or "")[:600],
        }
        for g in get_json(HIGHBALL + "games.json")["games"]
    ]
    odds = {
        k: {"title": norm(p["t"]), "tier": p["pt"], "n": p["n"]}
        for k, p in get_json(HIGHBALL + "predictions.json")["games"].items()
    }
    if len(games) < 100:
        raise RuntimeError("highball data changed: %d entries" % len(games))
    out = {"at": int(time.time()), "games": games, "odds": odds}
    write_json(path, out)
    return out


def highball_report(r):
    """One player's report in the shape of parse_players, without anything about who wrote it."""
    text = " ".join(x for x in (r.get("notes"), r.get("session"), r.get("issues")) if x)
    minutes = re.search(r"Played for (\d+) min through Highball", text)
    if r.get("rating") not in STARS or not r.get("chip") or minutes and int(minutes[1]) < SHORT:
        return None
    note = re.sub(r"\s*Played for \d+ min through Highball\.?", "", text).strip()
    return {
        "method": "highball",
        "backend": {"d3dmetal": "D3D_METAL", "dxmt": "DXMT", "dxvk": "DXVK"}.get(r.get("renderer")),
        "rating": STARS[r["rating"]],
        "graphics": "",
        "fps": None,
        "resolution": "",
        "machine": "",
        "chip": r["chip"].removeprefix("Apple "),
        "ram": "",
        "minutes": int(minutes[1]) if minutes else None,
        "note": note[:220],
    }


def highball_reports(max_age=86400):
    """What players reported through Highball (CC0): {Steam id or name: [report]}, the latest of a player for a
    translator."""
    path = CACHE / "highball_reports.json"
    old = read_json(path, {})
    if time.time() - old.get("at", 0) < max_age:
        return old
    games = {}
    with tarfile.open(fileobj=io.BytesIO(get_bytes(HIGHBALL_DB))) as archive:
        for m in archive:
            if m.isfile() and re.search(r"/db/reports/[^/]+\.jsonl$", m.name):
                rows = [json.loads(x) for x in archive.extractfile(m).read().decode("utf-8").splitlines() if x.strip()]
                games[Path(m.name).stem] = sorted(rows, key=lambda r: r["date"])
    if len(games) < 100:
        raise RuntimeError("highball reports changed: %d games" % len(games))
    out = {}
    for name, rows in games.items():
        last = {(r.get("user"), r.get("renderer")): r for r in rows}
        found = [x for x in map(highball_report, last.values()) if x]
        for key in {norm(name), *(str(r["steam_appid"]) for r in rows if r.get("steam_appid"))} if found else ():
            out.setdefault(key, []).extend(found)
    out = {"at": int(time.time()), "games": out}
    write_json(path, out)
    return out


def _pages(api, titles):
    r = query(
        api,
        action="query",
        prop="revisions",
        rvprop="content",
        rvslots="main",
        redirects=1,
        format="json",
        titles="|".join(titles),
    ).get("query", {})
    hop = {x["from"]: x["to"] for k in ("normalized", "redirects") for x in r.get(k, [])}
    pages = {
        p["title"]: p["revisions"][0]["slots"]["main"]["*"] for p in r.get("pages", {}).values() if "revisions" in p
    }
    out = {}
    for t in titles:
        end = hop.get(hop.get(t, t), hop.get(t, t))
        if end in pages:
            out[t] = (end, pages[end])
    return out


def _fetch(api, titles, keep):
    for i in range(0, len(titles), 40):
        keep(_pages(api, titles[i : i + 40]))
        time.sleep(PAUSE)


def _wiki_pass(api, parse, want, cache, matches, save):
    """Titles first (40 per request), then a bounded search for the leftovers.

    Saves after every step: a rate limit half-way keeps what was fetched and the next refresh resumes."""
    now = int(time.time())
    names = {k: title_variants(g["name"]) for k, g in want.items()}
    order = sorted(want, key=lambda k: (not want[k].get("favorite"), -want[k].get("minutes", 0), k))
    tried = set()

    def keep(found, only=None):
        for k in only or order:
            hit = next((found[v] for v in names[k] if v in found and matches(want[k], found[v][1])), None)
            if hit:
                cache[k] = {"at": now, "page": hit[0], **parse(hit[1])}
                tried.add(k)
        save()

    # One spelling per pass: most games resolve early, so later passes stay small.
    for n in range(4):
        titles = [names[k][n] for k in order if k not in tried and n < len(names[k])]
        _fetch(api, list(dict.fromkeys(titles)), keep)
    for k in [k for k in order if k not in tried and names[k]][:SEARCH_BUDGET]:
        r = query(api, action="query", list="search", srsearch=names[k][-1], srlimit=3, format="json")
        titles = [x["title"] for x in r.get("query", {}).get("search", []) if "|" not in x["title"]]
        found = _pages(api, titles) if titles else {}
        strong = [
            p
            for p in found.values()
            if (want[k].get("appid") and re.search(r"\b%d\b" % want[k]["appid"], p[1]))
            or norm(p[0]) == norm(clean_title(want[k]["name"]))
        ]
        cache[k] = {"at": now, "page": strong[0][0], **parse(strong[0][1])} if strong else {"at": now, "page": None}
        save()
        time.sleep(PAUSE)


def _wiki(name, api, parse, games, max_age, matches=lambda g, t: True, need=None):
    path = CACHE / (name + ".json")
    cache = read_json(path, {})
    now = time.time()
    want = {
        k: g
        for k, g in games.items()
        if now - cache.get(k, {}).get("at", 0) > max_age or (need and cache[k].get("page") and need not in cache[k])
    }
    if want:
        _wiki_pass(api, parse, want, cache, matches, lambda: write_json(path, cache))
    return cache


def _appid_agrees(game, text):
    """Reject a namesake page: a page that lists Steam ids must list this game's id."""
    listed = re.search(r"steam appid\s*=\s*\d+", text)
    return not (game.get("appid") and listed) or bool(re.search(r"\b%d\b" % game["appid"], text))


def whisky_db():
    d = get_json(WHISKY_DB)
    write_json(CACHE / "whisky_gamedb.json", d)
    return d


def bridgeplay():
    page = get_text(BRIDGEPLAY)
    out = {}
    for name, state in re.findall(r'<li><a href="/compatibility/[^"]*">(.*?)</a>\s*<span class="cx-s-(\w+)"', page):
        out[norm(html.unescape(name))] = state
    if len(out) < 100:
        raise RuntimeError("bridgeplay page layout changed: %d entries" % len(out))
    write_json(CACHE / "bridgeplay.json", out)
    return out


def players(games, max_age):
    """One page per game, by Steam id. Slow on purpose; saves as it goes, so a cut-off pass resumes."""
    path, pages = CACHE / "macgamingdb.json", read_json(CACHE / "pcgamingwiki.json", {})
    ids = {k: g.get("appid") or pages.get(k, {}).get("steam") for k, g in games.items()}
    cache, now, dead = read_json(path, {}), int(time.time()), 0
    order = sorted(
        (k for k in games if ids[k]), key=lambda k: (games[k]["mac"], not games[k]["favorite"], -games[k]["minutes"], k)
    )
    for n, k in enumerate([k for k in order if now - cache.get(k, {}).get("at", 0) > max_age]):
        try:
            cache[k] = {"at": now, "reports": parse_players(get_text(PLAYERS + str(ids[k]), tries=2))}
            dead = 0
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            cache[k] = {"at": now, "reports": []}
        except OSError:
            dead += 1
            if dead > 3:
                raise
        if n % 10 == 9:
            write_json(path, cache)
        time.sleep(0.4)
    write_json(path, cache)
    return cache


def refresh(games, max_age=14 * 86400):
    """Fetch every source; one dead source must not lose the others. Returns {source: error}."""
    errors = {}
    jobs = {
        "whisky": whisky_db,
        "bridgeplay": bridgeplay,
        "highball": highball,
        "highball_reports": highball_reports,
        "pcgamingwiki": lambda: _wiki("pcgamingwiki", PCGW, parse_pcgw, games, max_age, _appid_agrees, "epic_page"),
        "applegamingwiki": lambda: _wiki("applegamingwiki", AGW, parse_agw, games, max_age, _appid_agrees),
    }

    def run(item):
        try:
            item[1]()
        except (OSError, ValueError, KeyError, RuntimeError) as e:
            errors[item[0]] = "%s: %s" % (type(e).__name__, e)

    with ThreadPoolExecutor(5) as pool:
        list(pool.map(run, jobs.items()))
    run(("macgamingdb", lambda: players(games, max_age)))  # Last: it needs the Steam ids from PCGamingWiki.
    return errors


class Evidence:
    """Read-only view over the cached sources."""

    def __init__(self, cache=CACHE):
        db = read_json(cache / "whisky_gamedb.json", {"entries": []})["entries"]
        self.by_id = {e["steamAppId"]: e for e in db if e.get("steamAppId")}
        self.by_name = {norm(t): e for e in db for t in [e["title"], *e.get("aliases", [])]}
        self.bridge = read_json(cache / "bridgeplay.json", {})
        self.pcgw = read_json(cache / "pcgamingwiki.json", {})
        self.players = read_json(cache / "macgamingdb.json", {})
        self.agw = read_json(cache / "applegamingwiki.json", {})
        self.high_reports = read_json(cache / "highball_reports.json", {}).get("games", {})
        h = read_json(cache / "highball.json", {"games": [], "odds": {}})
        self.high = {**{g["title"]: g for g in h["games"]}, **{g["id"]: g for g in h["games"] if g["id"]}}
        self.odds = {**{o["title"]: o for o in h["odds"].values()}, **{int(k): o for k, o in h["odds"].items()}}

    def for_game(self, key, game):
        n = norm(clean_title(game["name"]))
        p, a = self.pcgw.get(key, {}), self.agw.get(key, {})
        steam = game.get("appid") or p.get("steam")
        w = self.by_id.get(steam) or self.by_name.get(n)
        return {
            "whisky": w,
            "bridgeplay": self.bridge.get(n),
            "pcgw": p if p.get("page") else None,
            "steam": steam,
            "highball": self.high.get(steam) or self.high.get(n),
            "odds": self.odds.get(steam) or self.odds.get(n),
            "agw": a if a.get("page") else None,
            "players": self.players.get(key, {}).get("reports", [])
            + (self.high_reports.get(str(steam)) or self.high_reports.get(n) or []),
        }
