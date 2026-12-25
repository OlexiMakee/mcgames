"""Pure decision tables: evidence + hardware + own history -> profile. Same input, same output, reasons included.

Every reason is a code the web page translates; no prose here.
Only the graphics backend is per game: sync mode and environment belong to the Wine server
and the Steam client, which every game in the bottle shares.
"""

GOOD = {"works", "playable", "perfect", "runs"}
CATEGORIES = (
    "works",
    "good",
    "issues",
    "unlikely",
    "anticheat",
    "unknown",
    "bad",
)  # The player may move a Windows game to any of these.
# works = tested on this Mac, bad = failed on it. What strangers failed at is at most "unlikely": one success proves
# that a way exists, one failure proves only that this attempt failed.
WORKED = 60  # A report from here up says that the game was played.
LEVELS = ("low", "medium", "high")
RENDERERS = {"dxvk": "dxvk", "dxmt": "dxmt", "d3dmetal": "d3dMetal", "wined3d": "wined3d"}  # Highball's names
METHODS = {"DXVK": "dxvk", "DXMT": "dxmt", "D3D_METAL": "d3dMetal"}

# 0..100 value of each public rating.
RATING = {"EXCELLENT": 95, "VERY GOOD": 85, "GOOD": 75, "PLAYABLE": 60, "BARELY PLAYABLE": 35, "UNPLAYABLE": 10}
WIKI = {"perfect": 95, "playable": 75, "runs": 45, "menu": 20, "unplayable": 5}
WHISKY = {"perfect": 95, "works": 85, "playable": 75, "runs": 60, "broken": 10, "notSupported": 5, "unplayable": 5}
BRIDGE = {"playable": 80, "should": 65, "one": 60, "mixed": 50, "issues": 40, "broken": 10}
FEEDBACK = {"good": 95, "ok": 60, "bad": 15}

CORES = {"BASE": 10, "PRO": 18, "MAX": 36, "ULTRA": 70}


def power(chip):
    """Rough GPU class of 'M4 BASE', only for comparing reports with this Mac. None if unknown."""
    p = (chip or "").upper().replace("APPLE ", "").split()
    if not p or not p[0][1:].isdigit():
        return None
    return CORES.get(p[1] if len(p) > 1 else "BASE", 10) * (1 + 0.15 * (int(p[0][1:]) - 1))


def closeness(chip, mine):
    """Weight of a report: this very chip counts most, a weaker one proves more than a stronger one."""
    a, b = power(chip), power(mine)
    if a is None or b is None:
        return 0.5
    return 2.0 if a == b else 1.0 if a < b else 0.5


def runner(game, ev, curated, installed):
    """mac or windows. A copy that is already installed decides; otherwise prefer a usable Mac build."""
    if installed:
        return installed["where"], "installed"
    pcgw = ev["pcgw"] or {}
    if game["mac"]:
        only32 = pcgw.get("mac32") == "true" and pcgw.get("mac64") != "true" and pcgw.get("mac_arm") != "true"
        return ("windows", "mac_32bit") if only32 else ("mac", "mac_build")
    if curated.get("hidden_mac"):
        return "mac", "hidden_mac"
    return "windows", "no_mac_build"


def only_32bit(ev, installed=None):
    """The program file decides, without one PCGamingWiki does. None if unknown."""
    if installed and installed.get("bits"):
        return installed["bits"] == 32
    p = ev["pcgw"] or {}
    if p.get("win64") == "true" or p.get("win32") != "true":
        return False if p.get("win64") == "true" else None
    return True


def launchers(game, ev):
    """The store programs this copy starts through, besides its own store: what the store says, and PCGamingWiki."""
    wiki = ((ev["pcgw"] or {}).get("apps") or {}).get(game.get("store"), [])
    return list(dict.fromkeys([*game.get("launchers", []), *wiki]))


def reports(ev, where):
    native = where == "mac"
    return [r for r in ev.get("players") or [] if (r["method"] == "native") == native]


def api_versions(ev, curated):
    """The wiki knows every version a game can use; the program itself (`own_d3d`) only some, so it comes last."""
    return curated.get("d3d") or (ev["pcgw"] or {}).get("d3d") or ev.get("own_d3d") or []


def players_backend(ev, hw, d3d):
    """The translator other Macs report best, if it can run here. One report from the same chip is enough."""
    if d3d and min(d3d) >= 12:
        return None
    votes, same = {}, []
    for r in reports(ev, "windows"):
        b = METHODS.get(r["backend"])
        if b and hw["backends"].get(b) and r["rating"] in RATING:
            v = votes.setdefault(b, [0.0, 0.0])
            w = closeness(r["chip"], hw.get("chip"))
            if w == 2.0 and RATING[r["rating"]] >= 75:
                same.append((RATING[r["rating"]], b))
            v[0] += w * RATING[r["rating"]]
            v[1] += w
    if same:
        return max(same)[1]
    # Mean pulled towards 50 so that a single vague report cannot beat many good ones.
    ranked = sorted(((s + 50) / (w + 1), b) for b, (s, w) in votes.items() if w >= 1.5 and s / w >= 60)
    return ranked[-1][1] if ranked else None


def failed(s):
    """The translator itself let the player down; a silent controller or low FPS says nothing about it."""
    f = s.get("feedback") or {}
    if f.get("rating") == "good":
        return False
    return (
        bool({"glitches", "crash", "no_start"} & set(f.get("problems", [])))
        or s["exit"] == "early"
        or "crash" in s.get("log", {})
    )


def proven(own):
    """Translator that worked in tests: the latest one the player called good, else the best measured one."""
    rated, measured = None, []
    for s in own:
        name = s["settings"].get("graphicsBackend")
        if s.get("feedback", {}).get("rating") == "good":
            rated = name
        elif failed(s):
            measured = [x for x in measured if x[1] != name]
            rated = None if rated == name else rated
        elif not s.get("feedback") and (session_value(s) or 0) >= 80:
            measured.append((session_value(s), name))
    return rated or (max(measured, key=lambda x: x[0])[1] if measured else None)


def backend(ev, hw, curated, own=()):
    """Tests on this Mac first, then what the network says without translators that failed here."""
    last = {s["settings"].get("graphicsBackend"): s for s in own}
    bad = {n for n, s in last.items() if failed(s)}
    got = network_backend(
        ev, {**hw, "backends": {k: v and k not in bad for k, v in hw["backends"].items()}}, curated, own
    )
    # Nothing else can run it: better the known translator than none.
    return (
        got
        if not bad or got[0] and hw["backends"].get(got[0]) and got[0] not in bad
        else network_backend(ev, hw, curated, own)
    )


def network_backend(ev, hw, curated, own=()):
    """First matching row wins."""
    have = hw["backends"]
    mine = proven(own) or curated.get("proven", {}).get("graphicsBackend")
    if mine and have.get(mine):
        return mine, "proven_here"
    d3d = api_versions(ev, curated)
    if d3d and max(d3d) <= 9:
        return "wined3d", "old_d3d"  # Whisky has no d3d9.dll of DXVK, whatever other programs use for the game.
    hint = curated.get("hint", {}).get("graphicsBackend")  # Others failed in a test that somebody described.
    if have.get(hint):
        return hint, "described_test"
    best = players_backend(ev, hw, d3d)
    if best:
        return best, "players"
    h = ev.get("highball") or {}
    if h.get("value") in ("perfect", "playable") and have.get(RENDERERS.get(h["renderer"])):
        return RENDERERS[h["renderer"]], "players"
    w = ev["whisky"]
    if w and w["rating"] in GOOD:
        want = default_variant(w)["settings"].get("graphicsBackend")
        if have.get(want):
            return want, "whisky_db"
    if 11 in d3d or 10 in d3d:
        return ("dxmt", "d3d11_metal") if have["dxmt"] else ("dxvk", "d3d11_vulkan")
    if 12 in d3d:
        return "d3dMetal", "d3d12" if have["d3dMetal"] else "d3d12_needs_gptk"
    p = ev["pcgw"] or {}
    if p.get("vulkan") or p.get("opengl"):
        return None, "vulkan_opengl"
    if d3d:
        return "wined3d", "old_d3d"
    return None, "no_api_data"


def default_variant(entry):
    vs = entry["variants"]
    return next((v for v in vs if v.get("isDefault")), vs[0])


def session_value(s):
    """0..100 from one recorded session, None when it proves nothing."""
    m = s["summary"]
    if s["exit"] == "early" or "crash" in s.get("log", {}):
        return 10
    if (m["fps_samples"] or 0) < 30 or s["seconds"] < 90:
        return None
    cap = m.get("fps_cap")
    if cap and cap >= 30 and m["fps_low"] >= cap * 0.9:
        return 90  # A limit held without drops is what the player asked for.
    v = 95 if m["fps_avg"] >= 55 else 80 if m["fps_avg"] >= 40 else 60 if m["fps_avg"] >= 28 else 30
    return v - 15 if m["fps_low"] < m["fps_avg"] * 0.5 else v


def score(ev, where, hw, own, setting):
    """Weighted mean. The player's word outweighs measurements, and both outweigh strangers.

    -> (0..100 or None, {source: count}). Own history counts only for the current translator."""
    votes, basis = [], {}

    def vote(source, value, weight):
        if value is not None:
            votes.append((value, weight))
            basis[source] = basis.get(source, 0) + 1

    for r in reports(ev, where):
        used = METHODS.get(r["backend"])
        # A result with a translator this Mac lacks says little about the game here.
        far = 0.25 if used and used != setting and not hw["backends"].get(used) else 1
        vote("players", RATING.get(r["rating"]), closeness(r["chip"], hw.get("chip")) * far)
    a = ev["agw"] or {}
    if where == "windows":
        for f in ("crossover", "wine"):
            vote("wikis", WIKI.get(a.get(f)), 1)
        vote("wikis", WHISKY.get((ev["whisky"] or {}).get("rating")), 1)
        vote("wikis", BRIDGE.get(ev["bridgeplay"]), 1)
        vote(
            "wikis", WIKI.get((ev.get("hand") or {}).get("value")), 1
        )  # Found and read by hand, `report` in curated.json.
        vote(
            "wikis", WIKI.get((ev.get("highball") or {}).get("value")), 2
        )  # The freshest base: hundreds of reports of the last months.
    else:
        for f in ("native", "rosetta"):
            vote("wikis", WIKI.get(a.get(f)), 1)
    if any(v >= WORKED for v, _ in votes):
        votes = [(v, w if v >= 40 else w * 0.3) for v, w in votes]
    recent = [s for s in own if s["where"] == where and s["settings"].get("graphicsBackend") == setting][-5:]
    for s in recent:
        vote("sessions", session_value(s), 4)
    rated = [s for s in recent if s.get("feedback")]
    if rated:
        vote("feedback", FEEDBACK[rated[-1]["feedback"]["rating"]], 30)
    total = sum(w for _, w in votes)
    return (round(sum(v * w for v, w in votes) / total) if total else None), basis


def outcomes(ev):
    """One value for every independent source of the Windows game on Macs; a wiki page counts once, by its best
    result."""
    a = ev["agw"] or {}
    wiki = [WIKI[a[f]] for f in ("crossover", "wine") if a.get(f) in WIKI]
    values = [RATING.get(r["rating"]) for r in reports(ev, "windows")] + [max(wiki, default=None)]
    values += [
        WHISKY.get((ev["whisky"] or {}).get("rating")),
        BRIDGE.get(ev["bridgeplay"]),
        WIKI.get((ev.get("hand") or {}).get("value")),
        WIKI.get((ev.get("highball") or {}).get("value")),
    ]
    return [v for v in values if v is not None]


def verdict(where, points, basis, ev, api_reason, checked=False):
    if where == "mac":
        return "native"
    if api_reason == "d3d12_needs_gptk":
        return "setup"
    # One early exit can be an accident; the player's word or a second failure cannot.
    if "feedback" in basis or "sessions" in basis and (points >= 40 or basis["sessions"] > 1):
        return "works" if points >= 70 else "issues" if points >= 40 else "bad"
    if (ev.get("hand") or {}).get("blocked"):
        return "anticheat"  # Newer than the reports of those who played it before.
    known = outcomes(ev)
    seen = sum(v >= WORKED for v in known)
    if (ev.get("highball") or {}).get("blocked") and seen < 2 or (ev["pcgw"] or {}).get("anticheat") and not seen:
        return "anticheat"
    if points is None:
        return "unknown"
    if points >= 70 and checked:
        return "works"  # Tested by hand before the launcher could record sessions.
    if points >= 70:
        return "issues" if (ev["pcgw"] or {}).get("anticheat") else "good"
    if seen or points >= 40:
        return "issues"
    return "unlikely" if len(known) > 1 else "unknown"  # A single failed attempt proves nothing.


def gptk_helps(ev, hw, curated):
    """The game was tested on D3DMetal, or several Macs report it as good there, and it is not installed here."""
    if hw["backends"].get("d3dMetal"):
        return False
    tested = curated.get("proven", {}).get("graphicsBackend")
    if tested:
        return tested == "d3dMetal"
    good = [r for r in reports(ev, "windows") if RATING.get(r["rating"], 0) >= 75]
    apple = sum(r["backend"] == "D3D_METAL" for r in good)
    return apple >= 2 and apple > len(good) / 2


def graphics_level(ev, where, hw):
    """Best level that a Mac no faster than this one holds at 50+ FPS; 'medium' without such reports."""
    mine, best = power(hw.get("chip")), None
    for r in reports(ev, where):
        p, lv = power(r["chip"]), {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "ULTRA": 2}.get(r["graphics"])
        if p and mine and p <= mine and lv is not None and (r["fps"] or 0) >= 50:
            best = max(lv, best or 0)
    return LEVELS[1 if best is None else best]


def tested_level(own, level):
    """Correct the network's level by tests -> (level, True if tests decided)."""
    good, heavy = set(), set()
    for s in own:
        f = s.get("feedback") or {}
        for g in s["summary"].get("by_settings", []):
            name = g["level"] or s["settings"].get("level")
            if name not in LEVELS or g["fps_samples"] < 60:
                continue
            steady = g["fps_cap"] and g["fps_cap"] >= 30 and g["fps_low"] >= g["fps_cap"] * 0.9
            slow = {"low_fps", "stutter"} & set(f.get("problems", [])) or (g["fps_avg"] < 28 and not steady)
            fine = not slow and (steady or g["fps_low"] >= 35 or f.get("rating") == "good")
            n = LEVELS.index(name)
            # The latest test of a level replaces the older one.
            good.discard(n), heavy.discard(n)
            (heavy if slow else good if fine else set()).add(n)
    n = LEVELS.index(level)
    if good and max(good) >= n:
        return LEVELS[max(good)], True
    if n in heavy:
        while n and n in heavy:
            n -= 1
        return LEVELS[n], True
    return level, False


def arguments(ev, curated, hw, engine, where):
    """Command line that keeps the game away from DirectX 12 when nothing here can run it."""
    if where == "mac":
        return []
    if curated.get("args"):
        return curated["args"]
    d3d = api_versions(ev, curated)
    if 12 in d3d and 11 in d3d and not hw["backends"].get("d3dMetal"):
        return {"unreal": ["-dx11"], "unity": ["-force-d3d11"]}.get(engine, [])
    return []


def marks(game, ev, where):
    """Icons of the card. A Mac game needs nothing else, so it has one; a Windows game shows its store and launchers."""
    return ["mac"] if where == "mac" else ["windows", game.get("store"), *launchers(game, ev)]


def profile(game, ev, hw, curated=None, installed=None, user=None, own=(), engine=None):
    """Full recommendation. `user` holds accepted suggestions and manual choices; they always win."""
    curated, user = dict(curated or {}), user or {}
    ev = {**ev, "own_d3d": (installed or {}).get("own_d3d")}
    bits32 = only_32bit(ev, installed)
    if bits32:
        hw = {**hw, "backends": {**hw["backends"], "d3dMetal": False}}  # Apple ships it for 64-bit programs only.
    where, why = runner(game, ev, curated, installed)
    out = {"where": where, "reasons": [why], "settings": {}, "todo": [], "marks": marks(game, ev, where)}
    api_reason = None
    if where == "windows":
        name, api_reason = backend(ev, hw, curated, own)
        apps = launchers(game, ev)
        if "rockstar" in apps and hw["backends"].get("dxmt"):
            name, api_reason = (
                "dxmt",
                "rockstar_dxmt",
            )  # The game runs inside the launcher's session, and that needs DXMT.
            out["locked"] = True
        if api_reason == "old_d3d":
            out["locked"] = True  # Nothing to choose from.
        out["reasons"].append(api_reason)
        # What to show beside the menu: the value and whether tests or the network chose it.
        out["recommended"] = {
            "backend": name if hw["backends"].get(name) else None,
            "source": "tests" if api_reason == "proven_here" else "web",
        }
        if name and hw["backends"].get(name):
            out["settings"]["graphicsBackend"] = name
        if api_reason == "d3d12_needs_gptk":
            out["todo"].append("gptk")
        elif not bits32 and gptk_helps(ev, hw, curated):
            out["todo"].append("gptk_optional")
        pcgw = ev["pcgw"] or {}
        out["todo"] += ["app:" + x for x in apps]
        if pcgw.get("anticheat"):
            out["reasons"].append("anticheat")
        if curated.get("branch"):
            out["branch"] = curated["branch"]
            out["reasons"].append("branch")
        out["replace"] = curated.get("replace", [])
        out["args"] = arguments(ev, curated, hw, engine, where)
        if "-nobattleye" in out["args"]:
            out["reasons"].append("no_battleye")
        elif out["args"]:
            out["reasons"].append("args_d3d11")
    changed = {k: v for k, v in user.get("settings", {}).items() if v is not None}
    if bits32 and changed.get("graphicsBackend") == "d3dMetal":
        changed.pop("graphicsBackend")
    if out.get("locked"):
        changed.pop("graphicsBackend", None)
    if changed and where == "windows":
        out["settings"].update(changed)
        out["reasons"][1:2] = ["user_choice"]
    # Whisky reads both fields; a mismatch would load two translation layers' DLLs.
    b = out["settings"].get("graphicsBackend")
    if b:
        out["settings"]["dxvk"] = b == "dxvk"
    out["score"], out["basis"] = score(ev, where, hw, own, b)
    out["verdict"] = verdict(
        where, out["score"], out["basis"], ev, None if changed else api_reason, "proven" in curated
    )
    out["bits32"], out["auto"] = bits32, out["verdict"]
    if where == "windows" and user.get("category") in CATEGORIES:
        out["verdict"] = user["category"]
    out["level"], tested = tested_level([s for s in own if s["where"] == where], graphics_level(ev, where, hw))
    out["level_source"] = "tests" if tested else "web"
    return out
