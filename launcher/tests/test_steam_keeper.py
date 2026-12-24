import time
from types import SimpleNamespace

from helpers import keeper

from gamedeck import steam_client, steam_keeper


def test_saves_on_their_way_to_the_cloud():
    from gamedeck.one_steam import uploading

    a, b = "[2026-12-23 00:23:45] [AppID 7] %s\n", "[2026-12-23 00:23:46] [AppID 8] %s\n"
    begun = a % "Need to upload file x.sav" + a % "Upload batch initiated, ID: 3"
    assert uploading(begun + b % "Upload complete, result OK") == {"7"}
    assert not uploading(begun + a % "Upload complete, result OK") and not uploading("")
    assert not uploading(begun + a % "Failed sync for 'up,AC Exit,' [login=false][offlineMode=false]")


def test_windows_steam_closes_after_the_game_and_its_upload(monkeypatch):
    k, run, now = keeper(monkeypatch, up=False)
    k.step(1000)
    run.starting = {"key": "steam:1"}
    now["up"] = True
    assert not k.step(1010)
    run.starting = None
    now["games"] = {"steam:1": 1}
    assert not k.step(5000)
    now.update(games={}, saves=True)
    assert not k.step(5010) and not k.step(5100)  # Too early, then still uploading.
    now["saves"] = False
    assert k.step(5110) and now["closed"] == 1


def test_a_short_game_does_not_keep_windows_steam(monkeypatch):
    k, run, now = keeper(monkeypatch, games={"steam:1": 1})
    monkeypatch.setattr(steam_client, "told", 4990)
    k.step(5000)
    now["games"] = {}
    assert not k.step(5010) and k.step(5031)


def test_an_upload_that_never_ends_does_not_keep_windows_steam(monkeypatch):
    k, run, now = keeper(monkeypatch, games={"steam:1": 1}, saves=True)
    k.step(5000)
    now["games"] = {}
    assert not k.step(5500) and k.step(5601)


def test_idle_windows_steam_is_closed_but_not_a_needed_one(monkeypatch):
    k, run, now = keeper(monkeypatch)
    assert k.step(9000)  # Left over from before the launcher started.
    k, run, now = keeper(monkeypatch, up=False)
    k.step(9000)
    now["up"] = True  # Just opened, for a sign-in or an install.
    assert not k.step(9005) and not k.step(9500) and k.step(9700)
    for need in ({"download": True}, {"signed": False}, {"games": {"steam:1": 1}}):
        k, run, now = keeper(monkeypatch, **need)
        assert not k.step(9000)
    k, run, now = keeper(monkeypatch, games={"steam:2": 1})
    assert k.step(9000)  # A Mac game does not need it.


def test_closing_steam_is_awaited_before_a_start(monkeypatch):
    from gamedeck import steam_client

    left = [True, True, True, False]
    monkeypatch.setattr(steam_client, "running", lambda rows=None: left.pop(0) if len(left) > 1 else left[0])
    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setattr(steam_client, "stopped", time.time())
    steam_client.settle()
    assert left == [False]


def test_windows_steam_stays_while_its_window_is_open(monkeypatch):
    k = steam_keeper.Keeper.__new__(steam_keeper.Keeper)
    k.up, k.used, k.ended, k.owed, k.persons, k.looked, closed = True, 0, 0, True, False, 0, []
    k.running = SimpleNamespace(starting=None)
    monkeypatch.setattr(steam_keeper, "processes", lambda: [])
    monkeypatch.setattr(steam_keeper.steam_client, "running", lambda rows=None: True)
    monkeypatch.setattr(steam_keeper.steam_client, "signed_in", lambda: True)
    monkeypatch.setattr(steam_keeper.steam_client, "told", 0)
    monkeypatch.setattr(steam_keeper.one_steam, "saves_pending", lambda side: False)
    k.busy, k.close = lambda rows, now: False, lambda: closed.append(1) or True
    monkeypatch.setattr(steam_keeper.windows, "shown", lambda *a, **b: True)
    assert not k.step(5000) and k.used == 5000 and not closed
    monkeypatch.setattr(steam_keeper.windows, "shown", lambda *a, **b: False)
    assert not k.step(5100) and k.step(5000 + steam_keeper.UNUSED + 1) and closed


def test_mac_steam_opened_beside_the_windows_one(monkeypatch):
    osx = (7, 0, 0, "/x/Steam.AppBundle/Steam/Contents/MacOS/steam_osx")
    mac_game = (8, 0, 0, "/x/Steam/steamapps/common/G/G.app/Contents/MacOS/G")
    for need, rows, closed, away in (
        ({"games": {"steam:1": 1}}, [osx], 0, 1),  # The game goes on; the Mac's Steam comes back after it.
        ({"download": True}, [osx], 0, 1),
        ({"saves": True}, [osx], 0, 1),
        ({}, [osx], 1, 0),  # Nothing needs the Windows one: the person wants the other.
        ({"games": {"steam:1": 1, "steam:2": 2}}, [osx, mac_game], 0, 0),
        ({"signed": False}, [osx], 0, 0),
    ):
        k, run, now = keeper(monkeypatch, up=True, **need)
        monkeypatch.setattr(steam_keeper, "processes", lambda rows=rows: rows)
        k.step(9000)
        assert (now["closed"], now.get("away", 0)) == (closed, away), need


def test_steam_opened_by_the_person_stays_after_the_game(monkeypatch):
    k, run, now = keeper(monkeypatch)
    window = {"shown": True, "front": False}
    monkeypatch.setattr(steam_keeper.windows, "shown", lambda *a: window["shown"])
    monkeypatch.setattr(steam_keeper.windows, "front", lambda *a: window["front"])
    k.step(1000)  # Its window is open before the game.
    now["games"] = {"steam:1": 1}
    k.step(1100)
    now["games"] = {}
    assert not k.step(1200) and not k.step(9000)
    window["shown"] = False  # Closed by the person: nobody sees it any more.
    assert not k.step(9100) and k.step(9000 + steam_keeper.UNUSED + 1)


def test_steam_opened_for_the_game_waits_only_for_a_person_in_its_window(monkeypatch):
    k, run, now = keeper(monkeypatch, up=False)
    window = {"shown": False, "front": False}
    monkeypatch.setattr(steam_keeper.windows, "shown", lambda *a: window["shown"])
    monkeypatch.setattr(steam_keeper.windows, "front", lambda *a: window["front"])
    k.step(990)
    run.starting = {"key": "steam:1"}
    now["up"], window["shown"] = True, True  # A question of Steam during the start is not the person's window.
    k.step(1000)
    run.starting, now["games"] = None, {"steam:1": 1}
    k.step(1100)
    now["games"], window["front"] = {}, True  # The controller settings, right after the game
    assert not k.step(1200) and not k.step(3000)
    window["front"] = False
    assert not k.step(3000 + steam_keeper.LEFT_ALONE - 1) and k.step(3000 + steam_keeper.LEFT_ALONE)
