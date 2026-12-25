"""The mark of the store opens the page of the game in the program that serves this copy."""

import threading

import pytest

from gamedeck import clients, compat, library, service, shop, stores


def test_addresses(tmp_path, monkeypatch):
    monkeypatch.setattr(shop, "EPIC_PAGES", tmp_path / "pages.json")
    monkeypatch.setattr(shop, "get_json", lambda url: {"ns": "cyberpunk-2077/home", "odd": 1})
    shop.refresh_epic()
    assert shop.address({"store": "steam", "appid": 5}) == (
        "steam://store/5",
        "https://store.steampowered.com/app/5",
    )
    epic = lambda wiki=None, **g: shop.address({"store": "epic", "name": "Q & A", **g}, wiki)
    assert epic(namespace="ns")[0] == "com.epicgames.launcher://store/p/cyberpunk-2077"
    assert epic({"epic_page": "q-a-1b9"}, namespace="new")[1] == "https://store.epicgames.com/p/q-a-1b9"
    assert epic() == (None, "https://store.epicgames.com/browse?q=Q%20%26%20A")
    page = "https://www.gog.com/game/x"
    assert shop.address({"store": "gog", "name": "X", "page": page}) == ("goggalaxy://openStoreUrl/" + page, page)


def test_the_wiki_names_the_page_in_epics_store():
    row = "{{Availability/row| %s | samorost-2-1b9bb1 | DRM-Free | | | Windows }}"
    for name in ("Epic Games Store", "EGS"):
        assert compat.epic_page(row % name) == "samorost-2-1b9bb1"
    assert compat.epic_page(row % "Steam") is None


@pytest.fixture
def svc(monkeypatch):
    s = service.Service.__new__(service.Service)
    opened = []

    class Programs:
        have = {"steam": True, "mac_steam": True, "epic": True, "mac_epic": False}
        installed = lambda self: self.have
        open = lambda self, name, url: opened.append((name, url))

    class Profiles:
        profile = lambda self, key, g, inst: {"where": "mac" if g["mac"] else "windows"}
        facts = lambda self, key, g: {"pcgw": None}

    s.clients, s.profiles, s.opened = Programs(), Profiles(), opened
    games = {
        "steam:1": {"store": "steam", "appid": 1, "name": "A", "mac": True},
        "steam:2": {"store": "steam", "appid": 2, "name": "B", "mac": False},
        "epic:c": {"store": "epic", "name": "C", "mac": True},
    }
    monkeypatch.setattr(library, "load", lambda: {"games": games})
    monkeypatch.setattr(library, "installed", dict)
    monkeypatch.setattr(stores, "open_url", lambda url: opened.append(("browser", url)))
    return s


def test_the_page_opens_where_the_game_is_or_would_be_installed(svc, monkeypatch):
    assert svc.open_shop("steam:1") == "mac_steam" and svc.open_shop("steam:2") == "steam"
    monkeypatch.setattr(library, "installed", lambda: {"steam:1": {"where": "windows"}})
    assert svc.open_shop("steam:1") == "steam"
    assert svc.open_shop("epic:c") is None  # Epic's own program is not on this Mac.
    assert [x[0] for x in svc.opened] == ["mac_steam", "steam", "steam", "browser"]


def test_a_program_gets_the_page_and_never_in_the_middle_of_a_game(monkeypatch):
    class Run:
        starting = None
        playing = {}
        games = lambda self, rows=None, installed=None: self.playing

    told, run = [], Run()
    monkeypatch.setattr(library, "installed", lambda: {"steam:9": {"where": "windows", "ready": True, "dir": "/x"}})
    monkeypatch.setattr(clients, "event", lambda *a, **k: None)
    monkeypatch.setattr(clients.one_steam, "open_windows", lambda *url: told.append(url))
    c = clients.Clients(run, None, threading.RLock())
    monkeypatch.setattr(c, "installed", lambda: {"steam": True})
    c.open("steam", "steam://store/2")
    assert told == [("steam://store/2",)]
    run.playing = {"steam:9": (1, 0, 1, "x")}
    with pytest.raises(RuntimeError, match="game_is_running"):
        c.open("steam", "steam://store/2")
    assert len(told) == 1
    assert c.page("gog", "goggalaxy://a") == ["/urlProtocol=goggalaxy://a"] and c.page("epic", None) == []
