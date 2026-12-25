"""The page of a game in its store, opened in the program that serves this copy: the Mac's Steam for a Mac game, the
Windows one for a Windows game, and the same with Epic and GOG. Without that program the browser shows the page."""

import urllib.parse

from .net import get_json
from .paths import CACHE
from .store import read_json, write_json

EPIC_PAGES = CACHE / "epic_pages.json"
# Epic's own public list {namespace: page}. It lacks newer games; for those the wiki knows the page.
EPIC_LIST = "https://store-content.ak.epicgames.com/api/content/productmapping"


def refresh_epic():
    pages = get_json(EPIC_LIST)
    if isinstance(pages, dict) and pages:
        write_json(EPIC_PAGES, {k: v for k, v in pages.items() if isinstance(v, str)})


def client(store, where):
    """Name of the program in `clients.CLIENTS`."""
    return ("mac_" if where == "mac" else "") + store


def epic_page(game, wiki):
    """The page's name in Epic's store, or None if no list knows it."""
    page = read_json(EPIC_PAGES, {}).get(game.get("namespace")) or (wiki or {}).get("epic_page")
    return page and urllib.parse.quote(page.removesuffix("/home"))


def address(game, wiki=None):
    """(for the store's program, for a browser). None for the program means that only the browser can show it: Epic's
    program opens the page of a game but not a search."""
    if game["store"] == "steam":
        return "steam://store/%d" % game["appid"], "https://store.steampowered.com/app/%d" % game["appid"]
    if game["store"] == "epic":
        page = epic_page(game, wiki)
        if not page:
            return None, "https://store.epicgames.com/browse?q=" + urllib.parse.quote(game["name"])
        return "com.epicgames.launcher://store/p/" + page, "https://store.epicgames.com/p/" + page
    page = game.get("page") or "https://www.gog.com/en/games?query=" + urllib.parse.quote(game["name"])
    return "goggalaxy://openStoreUrl/" + page, page
