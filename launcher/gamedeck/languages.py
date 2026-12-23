"""Game languages: what a game offers, and what Steam is told to run it in.

Ids are Steam's own names. `audio` = the language is voiced."""

import re

from .paths import CACHE, MAC_STEAM
from .store import read_json

# Always first in menus; a game's other languages follow.
MAIN = ("english", "french", "ukrainian", "russian")
# Steam ELanguage number -> (Steam id, code for Epic, PCGamingWiki names)
TABLE = {
    0: ("english", "en", "English"),
    1: ("german", "de", "German"),
    2: ("french", "fr", "French"),
    3: ("italian", "it", "Italian"),
    4: ("koreana", "ko", "Korean"),
    5: ("spanish", "es", "Spanish"),
    6: ("schinese", "zh-CN", "Simplified Chinese"),
    7: ("tchinese", "zh-TW", "Traditional Chinese"),
    8: ("russian", "ru", "Russian"),
    9: ("thai", "th", "Thai"),
    10: ("japanese", "ja", "Japanese"),
    11: ("portuguese", "pt", "Portuguese"),
    12: ("polish", "pl", "Polish"),
    13: ("danish", "da", "Danish"),
    14: ("dutch", "nl", "Dutch"),
    15: ("finnish", "fi", "Finnish"),
    16: ("norwegian", "no", "Norwegian"),
    17: ("swedish", "sv", "Swedish"),
    18: ("hungarian", "hu", "Hungarian"),
    19: ("czech", "cs", "Czech"),
    20: ("romanian", "ro", "Romanian"),
    21: ("turkish", "tr", "Turkish"),
    22: ("brazilian", "pt-BR", "Brazilian Portuguese"),
    23: ("bulgarian", "bg", "Bulgarian"),
    24: ("greek", "el", "Greek"),
    25: ("arabic", "ar", "Arabic"),
    26: ("ukrainian", "uk", "Ukrainian"),
    27: ("latam", "es-MX", "Latin American Spanish"),
    28: ("vietnamese", "vi", "Vietnamese"),
    30: ("indonesian", "id", "Indonesian"),
}
CODE = {s: c for s, c, _ in TABLE.values()}
WIKI = {n: s for s, _, n in TABLE.values()}
CACHE_FILE = CACHE / "steam_languages.json"


def from_store(rows):
    """Steam store API rows -> {id: audio}."""
    return {
        TABLE[r["elanguage"]][0]: bool(r.get("full_audio"))
        for r in rows
        if r.get("supported") and r.get("elanguage") in TABLE
    }


def from_wiki(text):
    """PCGamingWiki localization table -> {id: audio}. "hackable" is a fan patch, not a menu option."""
    out = {}
    for body in re.findall(r"\{\{L10n/switch(.*?)\n\}\}", text, re.S | re.I):
        f = {
            k.lower(): v.strip().lower() if k.lower() != "language" else v.strip()
            for k, v in re.findall(r"^\s*\|\s*(\w+)\s*=([^\n]*)", body, re.M)
        }
        name = WIKI.get(re.sub(r"\s*\{\{.*|\s*<.*", "", f.get("language", "")))
        if name and "true" in (f.get("interface"), f.get("subtitles"), f.get("audio")):
            out[name] = f.get("audio") == "true"
    return out


def order(found):
    ids = [x for x in MAIN if x in found] + sorted(set(found) - set(MAIN))
    return [{"id": x, "audio": found[x]} for x in ids]


def offered(key, wiki):
    """What the store says; the wiki covers Epic. [] = unknown."""
    return order(read_json(CACHE_FILE, {}).get(key) or (wiki or {}).get("languages") or {})


def _block(text, name):
    return re.search(r'("%s"\s*\{)([^{}]*)(\})' % name, text)


def steam_language(text):
    """Language in an appmanifest; Steam's default is English."""
    m = _block(text, "UserConfig")
    v = m and re.search(r'"language"\s*"(\w+)"', m[2])
    return v[1] if v else "english"


def client_language(where, bottle):
    """Language of the Steam client itself; None before its first start."""
    if where == "mac":
        p, rx = MAC_STEAM / "registry.vdf", r'"Steam"\s*\{[^{}]*?"language"\s*"(\w+)"'
    else:
        p, rx = bottle / "user.reg", r'^\[Software\\\\Valve\\\\Steamsteamglobal\][^\[]*?^"Language"="(\w+)"'
    m = p.exists() and re.search(rx, p.read_text("utf-8", "replace"), re.M)
    return m[1] if m else None


def set_mac_client_language(text, language):
    return re.sub(r'("language"\s*")\w+"', lambda m: m[1] + language + '"', text)


def set_steam_language(text, language):
    """Steam compares UserConfig with MountedConfig at start-up and downloads what the new language needs."""
    m = _block(text, "UserConfig")
    if not m:
        raise ValueError("no UserConfig in the manifest")
    body, line = m[2], '"language"\t\t"%s"' % language
    body = re.sub(r'"language"\s*"\w*"', line, body) if '"language"' in body else "\n\t\t" + line + body
    return text[: m.start(2)] + body + text[m.end(2) :]
