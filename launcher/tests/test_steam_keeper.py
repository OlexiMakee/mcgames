import time

from helpers import keeper

from gamedeck import steam_client, steam_keeper


def test_saves_on_their_way_to_the_cloud():
    from gamedeck.steam_keeper import uploading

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
    k.up, k.used, k.ended, k.owed, closed = True, 0, 0, True, []
    monkeypatch.setattr(steam_keeper, "processes", lambda: [])
    monkeypatch.setattr(steam_keeper.steam_client, "running", lambda rows=None: True)
    monkeypatch.setattr(steam_keeper.steam_client, "signed_in", lambda: True)
    monkeypatch.setattr(steam_keeper.steam_client, "told", 0)
    monkeypatch.setattr(steam_keeper, "saves_pending", lambda: False)
    k.busy, k.close = lambda rows, now: False, lambda: closed.append(1) or True
    monkeypatch.setattr(steam_keeper.windows, "shown", lambda *a, **b: True)
    assert not k.step(5000) and k.used == 5000 and not closed
    monkeypatch.setattr(steam_keeper.windows, "shown", lambda *a, **b: False)
    assert not k.step(5100) and k.step(5000 + steam_keeper.UNUSED + 1) and closed
