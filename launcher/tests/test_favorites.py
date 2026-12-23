import json

import pytest

from gamedeck import favorites, library, one_steam, steam_favorites


def account(root, value, version="7", timestamp=1):
    folder = root / "userdata/42/config/cloudstorage"
    folder.mkdir(parents=True, exist_ok=True)
    other = ["showcases.1", {"key": "showcases.1", "timestamp": 5, "value": "x", "version": "9"}]
    mine = [
        steam_favorites.KEY,
        {
            "key": steam_favorites.KEY,
            "timestamp": timestamp,
            "value": json.dumps({"id": "favorite", "name": "Вибране", "added": value, "removed": [3]}),
            "version": version,
        },
    ]
    (folder / steam_favorites.STORE).write_text(json.dumps([other, mine]), "utf-8")
    (folder / steam_favorites.CHANGED).write_text("[]")
    return folder


@pytest.fixture
def steams(tmp_path, monkeypatch):
    mac, bottle = tmp_path / "mac", tmp_path / "bottle"
    monkeypatch.setattr(steam_favorites, "MAC_STEAM", mac)
    monkeypatch.setattr(favorites, "MAC_STEAM", mac)
    monkeypatch.setattr(steam_favorites.files, "BACKUP", tmp_path / "backup")
    return mac, bottle


def test_steams_favourites_are_changed_and_nothing_else(steams, tmp_path):
    mac, bottle = steams
    folder = account(mac, [1, 2])
    account(bottle / steam_favorites.STEAM_IN_BOTTLE, [1, 2])
    assert steam_favorites.write(mac, {3: True, 1: False, 2: True}, now=100)
    pairs = dict(json.loads((folder / steam_favorites.STORE).read_text("utf-8")))
    e = pairs[steam_favorites.KEY]
    assert json.loads(e["value"]) == {"id": "favorite", "name": "Вибране", "added": [2, 3], "removed": []}
    assert (e["version"], e["timestamp"]) == ("7", 100) and pairs["showcases.1"]["value"] == "x"
    assert json.loads((folder / steam_favorites.CHANGED).read_text()) == [steam_favorites.KEY]
    # The other Steam still has the old list; the newer one counts, also for a game taken off.
    assert steam_favorites.read(bottle) == {2, 3}
    assert len(list((tmp_path / "backup").iterdir())) == 1
    before = (folder / steam_favorites.STORE).stat().st_mtime_ns
    assert steam_favorites.write(mac, {3: True}) and (folder / steam_favorites.STORE).stat().st_mtime_ns == before


def test_an_account_without_favourites_gets_the_list():
    text = steam_favorites.changed('[["a",{"key":"a","version":"12"}]]', {5: True}, 1)
    e = dict(json.loads(text))[steam_favorites.KEY]
    assert e["version"] == "12" and json.loads(e["value"])["added"] == [5]
    assert steam_favorites.changed("[]", {5: False}, 1) is None


@pytest.fixture
def mine(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "GAMES", tmp_path / "games.json")
    monkeypatch.setattr(library, "WAITING", tmp_path / "waiting.json")
    monkeypatch.setattr(favorites, "event", lambda *a, **k: None)
    names = {"steam:1": "Portal", "epic:P": "PORTAL™", "gog:2": "Portal", "steam:3": "Portal 2"}
    library.write_json(library.GAMES, {"games": {k: {"name": n, "favorite": False} for k, n in names.items()}})
    monkeypatch.setattr(favorites.mac_steam, "running", lambda: False)
    monkeypatch.setattr(favorites.epic, "has_account", lambda: True)
    monkeypatch.setattr(favorites.gog, "has_account", lambda: False)
    monkeypatch.setattr(favorites.Favorites, "tell_steam", lambda self, marks, now: True)
    return favorites.Favorites(None, None)


def test_a_mark_goes_to_every_store_that_has_the_game(mine, monkeypatch):
    told = []
    monkeypatch.setattr(favorites.epic, "set_favorites", lambda marks: told.append(marks) or True)
    assert mine.set("steam:1", True) == {"steam": "now", "epic": "now", "gog": "none"}
    on = {k for k, g in library.load()["games"].items() if g["favorite"]}
    assert on == {"steam:1", "epic:P", "gog:2"}
    mine.step()
    assert told == [{"P": True}] and favorites.waiting() == {"gog:2": True}  # Until the person signs in to GOG


def test_a_store_that_does_not_answer_is_asked_later(mine, monkeypatch):
    asked = []

    def down(marks):
        asked.append(marks)
        raise OSError

    monkeypatch.setattr(favorites.epic, "set_favorites", down)
    mine.set("epic:P", True)
    for later in (0, 5, favorites.AGAIN + 5):
        mine.step(1000 + later)
    assert len(asked) == 2 and favorites.waiting()["epic:P"] is True


def test_steam_is_written_to_only_while_it_is_closed(monkeypatch):
    done = []
    monkeypatch.setattr(one_steam.mac_steam, "running", lambda: True)
    assert one_steam.while_closed("mac", lambda: done.append(1)) is False and not done
    monkeypatch.setattr(one_steam.mac_steam, "running", lambda: False)
    assert one_steam.while_closed("mac", lambda: True)


def test_steam_comes_back_even_when_the_change_fails(monkeypatch):
    seen = []
    monkeypatch.setattr(one_steam, "send_away", lambda: seen.append("away"))
    monkeypatch.setattr(one_steam, "back", lambda: seen.append("back"))
    with pytest.raises(OSError):
        one_steam.reopen_mac(lambda: (_ for _ in ()).throw(OSError()))
    assert seen == ["away", "back"]


def test_the_tag_of_gog():
    from gamedeck import gog

    asked = []

    def ask(url, method="GET"):
        asked.append((method, url.rpartition("/")[2]))
        return {"tags": [{"id": "9", "name": "FAVORITE"}]} if method == "GET" else {"success": "attach" in url}

    assert gog.set_favorites({"1": True, "2": False}, ask)
    assert asked[1:] == [("POST", "attach?product_id=1&tag_id=9"), ("POST", "detach?product_id=2&tag_id=9")]
