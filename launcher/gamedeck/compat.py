"""Public compatibility evidence. Fetch and parse only; no judgement here (see rules.py)."""
import html
import json
import re
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor

from . import languages
from .net import get_json, get_text, query
from .paths import CACHE
from .store import read_json, write_json

WHISKY_DB = ("https://raw.githubusercontent.com/frankea/Whisky/main/WhiskyKit/Sources/"
             "WhiskyKit/GameDatabase/Resources/GameDB.json")
BRIDGEPLAY = "https://bridgeplay.dev/compatibility"
PCGW = "https://www.pcgamingwiki.com/w/api.php"
AGW = "https://www.applegamingwiki.com/w/api.php"
PLAYERS = "https://macgamingdb.app/games/"
APP_NAMES = {"ea": r"\b(EA app|Origin)\b", "ubisoft": r"\b(Uplay|Ubisoft Connect)\b",
             "rockstar": r"Rockstar Games Launcher"}
SEARCH_BUDGET = 25
PAUSE = 2.0
RATINGS = {"EXCELLENT", "VERY GOOD", "GOOD", "PLAYABLE", "BARELY PLAYABLE", "UNPLAYABLE"}
KERNEL_AC = re.compile(r"Easy Anti-Cheat|BattlEye|EA AntiCheat|EA Javelin|nProtect|Ricochet|Vanguard")


def norm(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def clean_title(name):
    name = re.sub(r"[™®©]", "", name).replace("’", "'")
    return re.sub(r"\s+", " ", name).strip()


def title_variants(name):
    t = clean_title(name)
    small = {"of", "the", "and", "in", "a", "to", "for", "on"}
    words = t.lower().split(" ")
    cased = " ".join(w if i and w in small else re.sub(r"[a-z]", lambda m: m[0].upper(), w, count=1)
                     for i, w in enumerate(words))
    base = re.sub(r"\s*[-:–—]?\s*(Game of the Year|GOTY|Definitive|Complete|Enhanced|Remastered|Deluxe|Gold|"
                  r"Director's Cut|Legendary|Ultimate)\s*(Edition)?$", "", t, flags=re.I)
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
        two = text[i:i + 2]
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
    return {m[1].lower(): m[2].strip()
            for m in re.finditer(r"^\|\s*([^=|\n]+?)\s*=(.*?)(?=^\||\Z)", body, re.M | re.S)}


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
        "win64": api.get("windows 64-bit exe", ""),
        "mac32": api.get("macos intel 32-bit app", ""),
        "mac64": api.get("macos intel 64-bit app", ""),
        "mac_arm": api.get("macos arm app", ""),
        "pad": inp.get("controller support", ""),
        "anticheat": sorted(set(KERNEL_AC.findall(text))),
        "apps": parse_apps(text), "languages": languages.from_wiki(text),
    }


def parse_apps(text):
    """{store: [extra launcher]} from the third column of the store table."""
    out = {}
    for name, store in (("Steam", "steam"), ("Epic Games Store", "epic")):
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
        f = {html.unescape(k).strip(": ").lower(): html.unescape(re.sub(r"<[^>]+>", "", v)).strip()
             for k, v in re.findall(r"<dt[^>]*>(.*?)</dt><dd[^>]*>(.*?)</dd>", t, re.S)}
        chip = f.get("chip") or f.get("hardware")
        rating = next((b for b in badge if b in RATINGS), None)
        if not chip or not rating:
            continue
        note = re.search(r"Review Note:</h4>(.*?)</div>", t, re.S)
        backend = next((b for b in badge if b in ("DXVK", "DXMT", "D3D_METAL")), None)
        fps = re.match(r"\d+", f.get("fps", ""))
        out.append({"method": "native" if ">Native<" in t else "crossover", "backend": backend, "rating": rating,
                    "graphics": f.get("graphics", ""), "fps": int(fps[0]) if fps else None,
                    "resolution": f.get("resolution", ""), "machine": f.get("machine", ""), "chip": chip,
                    "ram": f.get("ram", ""),
                    "note": html.unescape(re.sub(r"<[^>]+>", " ", note[1])).strip()[:220] if note else ""})
    return out


def parse_agw(text):
    c = template(text, "Compatibility/macOS")
    reports = []
    for body in re.findall(r"\{\{[^{}]*?device\s*=[^{}]*\}\}", text):
        f = {k.strip().lower(): plain(v) for k, _, v in
             (p.partition("=") for p in body[2:-2].split("|")[1:])}
        if f.get("device") and (f.get("framerate") or f.get("resolution")):
            reports.append({k: f.get(k, "") for k in
                            ("device", "os", "method", "resolution", "settings", "framerate")})
    return {
        "native": c.get("native", "").lower(), "rosetta": c.get("rosetta 2", "").lower(),
        "crossover": c.get("crossover", "").lower(), "wine": c.get("wine", "").lower(),
        "notes": " ".join(filter(None, (plain(c.get("wine notes", "")), plain(c.get("crossover notes", "")))))[:400],
        "reports": reports[:6],
    }


def _pages(api, titles):
    r = query(api, action="query", prop="revisions", rvprop="content", rvslots="main", redirects=1,
              format="json", titles="|".join(titles)).get("query", {})
    hop = {x["from"]: x["to"] for k in ("normalized", "redirects") for x in r.get(k, [])}
    pages = {p["title"]: p["revisions"][0]["slots"]["main"]["*"]
             for p in r.get("pages", {}).values() if "revisions" in p}
    out = {}
    for t in titles:
        end = hop.get(hop.get(t, t), hop.get(t, t))
        if end in pages:
            out[t] = (end, pages[end])
    return out


def _fetch(api, titles, keep):
    for i in range(0, len(titles), 40):
        keep(_pages(api, titles[i:i + 40]))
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
    for k in [k for k in order if k not in tried][:SEARCH_BUDGET]:
        r = query(api, action="query", list="search", srsearch=names[k][-1], srlimit=3, format="json")
        titles = [x["title"] for x in r.get("query", {}).get("search", []) if "|" not in x["title"]]
        found = _pages(api, titles) if titles else {}
        strong = [p for p in found.values() if (
            want[k].get("appid") and re.search(r"\b%d\b" % want[k]["appid"], p[1]))
            or norm(p[0]) == norm(clean_title(want[k]["name"]))]
        cache[k] = {"at": now, "page": strong[0][0], **parse(strong[0][1])} if strong else {"at": now, "page": None}
        save()
        time.sleep(PAUSE)


def _wiki(name, api, parse, games, max_age, matches=lambda g, t: True, need=None):
    path = CACHE / (name + ".json")
    cache = read_json(path, {})
    now = time.time()
    want = {k: g for k, g in games.items() if now - cache.get(k, {}).get("at", 0) > max_age
            or (need and cache[k].get("page") and need not in cache[k])}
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
    for name, state in re.findall(
            r'<li><a href="/compatibility/[^"]*">(.*?)</a>\s*<span class="cx-s-(\w+)"', page):
        out[norm(html.unescape(name))] = state
    if len(out) < 100:
        raise RuntimeError("bridgeplay page layout changed: %d entries" % len(out))
    write_json(CACHE / "bridgeplay.json", out)
    return out


def players(games, max_age):
    """One page per game, by Steam id. Slow on purpose; saves as it goes, so a cut-off pass resumes."""
    path = CACHE / "macgamingdb.json"
    cache, now, dead = read_json(path, {}), int(time.time()), 0
    order = sorted((k for k, g in games.items() if g.get("appid")),
                   key=lambda k: (games[k]["mac"], not games[k]["favorite"], -games[k]["minutes"], k))
    for n, k in enumerate([k for k in order if now - cache.get(k, {}).get("at", 0) > max_age]):
        try:
            cache[k] = {"at": now, "reports": parse_players(get_text(PLAYERS + str(games[k]["appid"]), tries=2))}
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
        "whisky": whisky_db, "bridgeplay": bridgeplay,
        "pcgamingwiki": lambda: _wiki("pcgamingwiki", PCGW, parse_pcgw, games, max_age, _appid_agrees,
                                      "languages"),
        "macgamingdb": lambda: players(games, max_age),
        "applegamingwiki": lambda: _wiki("applegamingwiki", AGW, parse_agw, games, max_age, _appid_agrees),
    }

    def run(item):
        try:
            item[1]()
        except (OSError, ValueError, KeyError, RuntimeError) as e:
            errors[item[0]] = "%s: %s" % (type(e).__name__, e)
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(run, jobs.items()))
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

    def for_game(self, key, game):
        n = norm(clean_title(game["name"]))
        w = self.by_id.get(game.get("appid")) or self.by_name.get(n)
        p, a = self.pcgw.get(key, {}), self.agw.get(key, {})
        return {"whisky": w, "bridgeplay": self.bridge.get(n), "pcgw": p if p.get("page") else None,
                "agw": a if a.get("page") else None, "players": self.players.get(key, {}).get("reports", [])}
