"""What the published McGames knows and this one may not yet: a newer version, and pages of other companies that have
moved. Both are public files; nothing about the person is sent."""

import json
import re
from urllib.parse import urlparse

from . import __version__
from .net import get_text
from .paths import CACHE, RECIPES
from .store import read_json, write_json

SOURCE = "https://raw.githubusercontent.com/OlexiMakee/mcgames/main/launcher/"
VERSION, LINKS = CACHE / "newest.json", CACHE / "links.json"
APPLE = "developer.apple.com"


def numbers(version):
    return tuple(int(x) for x in version.split("."))


def look():
    found = re.search(r'^__version__ = "(\d+(?:\.\d+)+)"', ask("gamedeck/__init__.py"), re.M)
    if found:
        write_json(VERSION, {"version": found[1]})
    write_json(LINKS, json.loads(ask("recipes/links.json")))


def ask(path):
    return get_text(SOURCE + path, timeout=10, tries=1)


def newer():
    """The version that is out, or None when this one is as new."""
    out = read_json(VERSION, {}).get("version")
    return out if out and numbers(out) > numbers(__version__) else None


def toolkit_links():
    """{page, search}: Apple's page of the Game Porting Toolkit, and where to look for it when that page has moved.
    Whatever the published file says, only Apple's own site is opened."""
    out = read_json(RECIPES / "links.json", {})["toolkit"]
    fresh = read_json(LINKS, {})
    fresh = fresh.get("toolkit") if isinstance(fresh, dict) else None
    for name in out:
        link = fresh.get(name) if isinstance(fresh, dict) else None
        if isinstance(link, str) and urlparse(link)[:2] == ("https", APPLE):
            out[name] = link
    return out
