import os
import time

import pytest

from gamedeck import mac_steam, one_steam, steam_client

ON = "[2026-12-22 23:45:00] [Logged On, 4, 3] [U:1:1] RecvMsgClientLogOnResponse() : processing complete\n"
TAKEN = "[2026-12-23 00:47:38] [Logged Off, 4, 0] [U:1:1] ConnectionDisconnected() due to Session Replaced\n"


@pytest.fixture
def two(tmp_path, monkeypatch):
    """Both Steams on paper. `did` is what happened to them, in order."""
    now = {"mac": True, "windows": False, "did": [], "rows": [], "saves": [], "download": [], "log": ON}

    def change(name, side, up):
        def f():
            now["did"].append(name)
            now[side] = up

        return f

    monkeypatch.setattr(one_steam, "AWAY", tmp_path / "away.json")
    monkeypatch.setattr(one_steam, "SAVES_WAIT", 1)
    monkeypatch.setattr(one_steam, "event", lambda *a, **k: None)
    monkeypatch.setattr(one_steam, "processes", lambda: now["rows"])
    monkeypatch.setattr(one_steam, "saves_pending", lambda side: side in now["saves"])
    monkeypatch.setattr(one_steam, "downloading", lambda side, inst: side in now["download"])
    monkeypatch.setattr(one_steam.library, "installed", dict)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setattr(mac_steam, "running", lambda: now["mac"])
    monkeypatch.setattr(mac_steam, "read", lambda: now["log"])
    monkeypatch.setattr(mac_steam, "stop", change("mac off", "mac", False))
    monkeypatch.setattr(mac_steam, "start", change("mac on", "mac", True))
    monkeypatch.setattr(mac_steam, "wait_until", lambda *a, **k: None)
    monkeypatch.setattr(steam_client, "running", lambda: now["windows"])
    monkeypatch.setattr(steam_client, "start", change("windows on", "windows", True))
    monkeypatch.setattr(steam_client, "stop", change("windows off", "windows", False))
    monkeypatch.setattr(steam_client, "told", 0)
    monkeypatch.setattr(steam_client, "stopped", 0)
    return now


def test_they_take_turns(two):
    one_steam.start_windows()
    assert two["did"] == ["mac off", "windows on"] and one_steam.away()
    assert not one_steam.back()  # The Windows one is still there.
    two["windows"] = False
    assert one_steam.back() and not one_steam.back()
    assert two["did"][2:] == ["mac on"] and not one_steam.AWAY.exists()


def test_a_closed_mac_steam_stays_closed(two):
    two["mac"] = False
    one_steam.start_windows()
    two["windows"] = False
    assert not one_steam.back() and two["did"] == ["windows on"]


def test_it_comes_back_after_a_crash_but_not_days_later(two):
    two["mac"] = False
    one_steam.write_json(one_steam.AWAY, {"at": time.time() - 3600})
    assert one_steam.back()
    two["mac"] = False
    one_steam.write_json(one_steam.AWAY, {"at": time.time() - 2 * one_steam.AWAY_LIMIT})
    assert not one_steam.back() and not one_steam.AWAY.exists()


def test_it_waits_while_windows_steam_is_on_its_way(two, monkeypatch):
    two["mac"] = False
    one_steam.write_json(one_steam.AWAY, {"at": time.time()})
    monkeypatch.setattr(steam_client, "told", time.time())
    assert not one_steam.back() and one_steam.AWAY.exists()


@pytest.mark.parametrize("side,go", [("mac", one_steam.start_windows), ("windows", one_steam.to_mac)])
def test_a_busy_steam_is_not_cut_off(two, side, go):
    two.update(mac=side == "mac", windows=side == "windows")
    path = {"mac": "/x/steamapps/common/G/G", "windows": r"C:\Steam\steamapps\common\G\g.exe"}[side]
    for busy, code in (
        ({"rows": [(1, 0, 0, path)]}, "game_is_running"),
        ({"download": [side]}, "steam_downloads"),
        ({"saves": [side]}, "steam_saves"),
    ):
        two.update({"rows": [], "download": [], "saves": [], **busy})
        with pytest.raises(RuntimeError, match=code):
            go()
    assert two["did"] == [] and not one_steam.AWAY.exists()


def test_a_mac_game_gets_its_steam(two):
    two["windows"] = True
    assert not one_steam.to_mac() and two["did"] == ["windows off"]
    two.update(did=[], log=ON + TAKEN)  # Windows Steam was opened past McGames.
    assert one_steam.to_mac() and two["did"] == ["mac off", "mac on"]


def test_only_a_download_that_moves_counts(tmp_path):
    game = {"where": "mac", "ready": False, "dir": str(tmp_path / "steamapps/common/G")}
    part = tmp_path / "steamapps/downloading/1/x"
    part.parent.mkdir(parents=True)
    part.touch()
    old = time.time() + 1000
    assert one_steam.downloading("mac", {"steam:1": game}) and not one_steam.downloading("windows", {"steam:1": game})
    assert not one_steam.downloading("mac", {"steam:1": {**game, "ready": True}})
    assert not one_steam.downloading("mac", {"steam:1": game}, old)


def test_an_upload_that_was_broken_off_does_not_block(tmp_path, monkeypatch):
    log = tmp_path / "logs/cloud_log.txt"
    monkeypatch.setattr(one_steam, "MAC_STEAM", tmp_path)
    assert not one_steam.saves_pending("mac")
    log.parent.mkdir()
    log.write_text("[2026-12-23 00:23:45] [AppID 7] Need to upload file x.sav\n")
    assert one_steam.saves_pending("mac")
    os.utime(log, (1, 1))
    assert not one_steam.saves_pending("mac")
