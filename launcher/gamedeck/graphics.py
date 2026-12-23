"""Writes a game's own graphics settings before launch, for games that keep them in text files.

Two sources: any Unreal Engine game (one common format) and per-game tables in recipes/graphics.json.
Everything else is reported as unsupported; there is no guessing."""
import re
import shutil
import time
from pathlib import Path

from .paths import DATA, RECIPES
from .store import read_json

LEVELS = ("low", "medium", "high")
UNREAL_GROUPS = ("ViewDistanceQuality", "AntiAliasingQuality", "ShadowQuality", "PostProcessQuality",
                 "TextureQuality", "EffectsQuality", "FoliageQuality", "ShadingQuality")


def engine(folder):
    """unreal | unity | None, from files every game of that engine ships."""
    d = Path(folder)
    if any(d.glob("*/Binaries/Win64/*-Shipping.exe")) or any(d.glob("*/*/Binaries/Win64/*-Shipping.exe")):
        return "unreal"
    return "unity" if any(d.glob("UnityPlayer.dll")) else None


def edit_ini(text, changes):
    """Set {section: {key: value}} and keep every other line, comment and order."""
    nl = "\r\n" if "\r\n" in text else "\n"
    lines, out, section = text.splitlines(), [], None
    left = {s: dict(kv) for s, kv in changes.items()}

    def flush():
        at = len(out)
        while at and not out[at - 1].strip():
            at -= 1
        out[at:at] = ["%s=%s" % kv for kv in left.pop(section, {}).items()]
    for line in lines:
        m = re.match(r"\s*\[(.+)\]\s*$", line)
        if m:
            flush()
            section = m[1]
        else:
            k = line.partition("=")[0].strip()
            if "=" in line and k in left.get(section, {}):
                line = "%s=%s" % (k, left[section].pop(k))
        out.append(line)
    flush()
    for s, kv in left.items():
        out += ["[%s]" % s] + ["%s=%s" % x for x in kv.items()]
    return nl.join(out) + nl


# <Name value="1" /> or <name>text</name> on a line of its own, as in GTA V's settings.xml.
XML_VALUE = re.compile(r'^(\s*<(\w+)(?: value="|>))([^"<]*)("\s*/>|</\2>)\s*$')


def xml_lines(text):
    """(section, match or None, line) for every line; a section is the enclosing element."""
    section = None
    for line in text.splitlines():
        m, block = XML_VALUE.match(line), re.match(r"\s*<(\w+)>\s*$", line)
        section = block[1] if block else section
        yield section, m, line


def edit_xml(text, changes):
    """Like edit_ini, but only for values the file already has: the game writes them all itself."""
    nl = "\r\n" if "\r\n" in text else "\n"
    out = []
    for section, m, line in xml_lines(text):
        v = changes.get(section, {}).get(m[2]) if m else None
        out.append(m[1] + v + m[4] if v is not None else line)
    return nl.join(out) + nl


def edit(path, text, changes):
    return edit_xml(text, changes) if path.suffix == ".xml" else edit_ini(text, changes)


def read(path):
    raw = path.read_bytes()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig" if raw[:3] == b"\xef\xbb\xbf" else "utf-8"
    # Unknown bytes survive the round trip instead of being replaced.
    return raw.decode(enc, "surrogateescape" if enc != "utf-16" else "strict"), enc


def write(path, text, enc):
    if path.exists():
        b = DATA / "backup" / ("%s.%d" % (path.name, time.time()))
        b.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, b)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode(enc, "surrogateescape" if enc != "utf-16" else "strict"))


def replace(folder, edits):
    """Fixed one-line edits of a game's own text file, such as which DirectX its launcher picks."""
    done = False
    for e in edits:
        p = Path(folder) / e["file"]
        text, enc = read(p) if p.exists() else ("", "utf-8")
        if text.count(e["old"]) == 1:
            write(p, text.replace(e["old"], e["new"]), enc)
            done = True
    return done


def unreal_targets(folder, local):
    """Config files of the game's project; both folder names when the game has not run yet."""
    exe = next(iter(sorted(Path(folder).glob("**/Binaries/Win64/*-Shipping.exe"))), None)
    if not exe:
        return []
    base = local / exe.parents[2].name / "Saved/Config"
    both = [base / x / "GameUserSettings.ini" for x in ("WindowsNoEditor", "Windows", "WindowsClient")]
    return [p for p in both if p.exists()] or both[:2]


def plan(key, folder, users_dir, level, table=None):
    """-> [(file, {section: {key: value}})]; empty = this game is not supported."""
    table = read_json(RECIPES / "graphics.json", {}) if table is None else table
    if key in table:
        t = table[key]
        return [(users_dir / t["file"], {s: dict(kv) for s, kv in t["levels"][level].items()})]
    if engine(folder) == "unreal":
        n = LEVELS.index(level)
        # Textures cost memory, not GPU time: 16 GB is shared, so never above "high".
        want = {"ScalabilityGroups": {"sg." + g: str(n) for g in UNREAL_GROUPS}}
        return [(p, want) for p in unreal_targets(folder, users_dir / "AppData/Local")]
    return []


def fit(key, folder, users_dir, width, height, table=None):
    """Match the game's resolution to the monitor it opens on. Only existing files: a new one would lack the rest."""
    t = (read_json(RECIPES / "graphics.json", {}) if table is None else table).get(key)
    if t and t.get("resolution"):
        want = {s: {k: v.format(w=width, h=height) for k, v in kv.items()} for s, kv in t["resolution"].items()}
        paths = [users_dir / t["file"]]
    elif not t and engine(folder) == "unreal":
        want = {"/Script/Engine.GameUserSettings": {p + a: str(n) for p in ("ResolutionSize", "LastUserConfirmedResolutionSize")
                                                   for a, n in (("X", width), ("Y", height))}}
        paths = unreal_targets(folder, users_dir / "AppData/Local")
    else:
        return False
    for p in paths:
        if p.exists():
            text, enc = read(p)
            write(p, edit(p, text, want), enc)
    return True


def picks_monitor(key, table=None):
    """True if the game's own settings say which monitor it opens on."""
    return bool((read_json(RECIPES / "graphics.json", {}) if table is None else table).get(key, {}).get("output"))


def followed(key, table=None):
    """Window class of a game that native/window-follow.c keeps full-screen on the monitor the player drags it to."""
    return (read_json(RECIPES / "graphics.json", {}) if table is None else table).get(key, {}).get("follow")


def always_fits(key, table=None):
    """Borderless games cover the monitor only at its exact size."""
    return bool((read_json(RECIPES / "graphics.json", {}) if table is None else table).get(key, {}).get("always_fit"))


def on_auto(key, users_dir, table=None):
    """True if the game threw our level away and chose its own, as GTA V does when the graphics card's name changes."""
    t = (read_json(RECIPES / "graphics.json", {}) if table is None else table).get(key, {})
    p = users_dir / t["file"] if t.get("auto") else None
    have = values(p) if p and p.exists() else {}
    return bool(have) and all(have.get((s, k)) == v for s, kv in t["auto"].items() for k, v in kv.items())


def set_output(key, users_dir, number, table=None):
    """Write the monitor number, 0 = main. The game creates the file on its first run."""
    t = (read_json(RECIPES / "graphics.json", {}) if table is None else table)[key]
    p = users_dir / t["file"]
    if not p.exists():
        return False
    text, enc = read(p)
    new = edit(p, text, {s: {k: v.format(output=number) for k, v in kv.items()} for s, kv in t["output"].items()})
    if new != text:
        write(p, new, enc)
    return True


def crashed(key, users_dir, since, table=None):
    """True if the game wrote its own crash report after that moment. Such crashes never reach Wine's log."""
    t = (read_json(RECIPES / "graphics.json", {}) if table is None else table).get(key, {})
    return bool(t.get("crashes")) and any(p.stat().st_mtime >= since for p in users_dir.glob(t["crashes"]))


def _language(key, table=None):
    return (read_json(RECIPES / "graphics.json", {}) if table is None else table).get(key, {}).get("language")


def has_language(key, folder, language, table=None):
    """Some versions of a game lack a language the store lists. True when nothing is known about the game's files."""
    t = _language(key, table)
    code = t and t["codes"].get(language)
    return not t or bool(code and (Path(folder) / (t["text_file"] % code)).exists())


def write_language(key, folder, users_dir, language, table=None):
    """For games that remember their own language and ignore Steam's after the first run. True if written."""
    t = _language(key, table)
    if not t or not has_language(key, folder, language, table):
        return False
    path = users_dir / (read_json(RECIPES / "graphics.json", {}) if table is None else table)[key]["file"]
    if not path.exists():
        return False
    code = t["codes"][language]
    want = {t["text_key"]: code.upper()}
    if (Path(folder) / (t["speech_file"] % code)).exists():
        want[t["speech_key"]] = code.upper()
    text, enc = read(path)
    write(path, edit_ini(text, {t["section"]: want}), enc)
    return True


def ready(key, users_dir, table=None):
    """Steam Cloud keeps some settings files: creating one before the first sync would raise a cloud conflict."""
    t = (read_json(RECIPES / "graphics.json", {}) if table is None else table).get(key, {})
    return not t.get("cloud") or (users_dir / t["file"]).exists()


def number(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return v


def values(path):
    have, section = {}, None
    if path.suffix == ".xml":
        return {(s, m[2]): m[3] for s, m, _ in xml_lines(read(path)[0]) if m} if path.exists() else {}
    for line in (read(path)[0] if path.exists() else "").splitlines():
        line = line.strip()
        if line.startswith("["):
            section = line.strip("[]")
        elif "=" in line:
            k, v = line.split("=", 1)
            have[section, k.strip()] = v.strip()
    return have


def current(key, folder, users_dir, table=None):
    """What the game's file says now -> {resolution, level}; level "custom" = the player changed something.
    {} = this game's settings can't be read."""
    out = {}
    for level in LEVELS:
        for path, want in plan(key, folder, users_dir, level, table):
            have = values(path)
            if not have:
                continue
            out.setdefault("level", "custom")
            # Games drop keys they don't use, so only the kept ones count.
            same = [number(have[s, k]) == number(v) for s, kv in want.items() for k, v in kv.items() if (s, k) in have]
            if same and all(same):
                out["level"] = level
            size = (have.get(("Viewport", "Resolution"), "").strip('"')
                    or "x".join(have.get(("video", a), "") for a in ("ScreenWidth", "ScreenHeight")).strip("x")
                    or "x".join(next((v for (_, k), v in have.items() if k == "ResolutionSize" + a), "") for a in "XY"))
            if re.fullmatch(r"\d+x\d+", size):
                out["resolution"] = size
    return out


def was_reset(key, folder, users_dir, level, table=None):
    """True if the game threw most of the values away. Games do that on their first run on a new computer;
    a player changing a few options does not reach half."""
    total = lost = 0
    for path, want in plan(key, folder, users_dir, level, table):
        have = values(path)
        for s, kv in want.items():
            for k, v in kv.items():
                total += 1
                lost += number(have.get((s, k))) != number(v)
    return lost * 2 > total


def apply(key, folder, users_dir, level, table=None):
    """True if any file changed. Files are backed up first."""
    changed = False
    for path, want in plan(key, folder, users_dir, level, table):
        text, enc = read(path) if path.exists() else ("", "utf-8")
        if not text and path.suffix == ".xml":
            continue  # The game creates this file on its first run.
        new = edit(path, text, want)
        if new != text:
            write(path, new, enc)
            changed = True
    return changed
