import pytest
from helpers import keeper

from gamedeck import mac_steam, steam_client

ON = "[2026-12-22 23:45:00] [Logged On, 4, 3] [U:1:1] RecvMsgClientLogOnResponse() : processing complete\n"


OUT = (
    "[2026-12-23 00:47:38] [Logged On, 4, 3] [U:1:1] RecvMsgClientLoggedOff('Session Replaced')\n"
    "[2026-12-23 00:47:38] [Logged Off, 4, 0] [U:1:1] ConnectionDisconnected() not auto reconnecting due "
    "to Session Replaced\n"
    "[2026-12-23 00:47:38] [Logged Off, 0, 0] [U:1:1] Sending SteamServersDisconnected_t because we were logged on\n"
    "[2026-12-23 01:57:37] CClientJobGetClientUpdateHosts: cached version not expired\n"
)


def test_mac_steam_knows_that_its_account_was_taken():
    lost = "[2026-12-23 00:50:00] [Logged Off, 4, 0] [U:1:1] ConnectionDisconnected('I/O Operation Failed') : 'OK'\n"
    assert mac_steam.replaced(ON + OUT) and not mac_steam.signed_in(ON + OUT)
    assert not mac_steam.replaced(ON + OUT + ON) and mac_steam.signed_in(ON + OUT + ON)
    assert not mac_steam.replaced(ON + lost) and not mac_steam.replaced("")


@pytest.mark.parametrize(
    "windows,log,expected",
    [
        (True, ON + OUT, ["close windows", "stop", "start"]),
        (False, ON + OUT, ["stop", "start"]),
        (False, ON, []),
        (True, ON, ["close windows"]),
    ],
)
def test_mac_game_gets_its_account_back(monkeypatch, windows, log, expected):
    did, now = [], {"windows": windows, "mac": True, "log": log}
    monkeypatch.setattr(steam_client, "running", lambda: now["windows"])
    monkeypatch.setattr(steam_client, "stop", lambda: (did.append("close windows"), now.update(windows=False)))
    monkeypatch.setattr(mac_steam, "running", lambda: now["mac"])
    monkeypatch.setattr(mac_steam, "stop", lambda: did.append("stop"))
    monkeypatch.setattr(mac_steam, "start", lambda: (did.append("start"), now.update(log=now["log"] + ON)))
    monkeypatch.setattr(mac_steam, "read", lambda: now["log"])
    assert mac_steam.prepare() == ("stop" in expected)
    assert did == expected


def test_mac_steam_gets_its_account_back_once_and_never_during_a_mac_game(monkeypatch):
    from gamedeck import steam_keeper as sk

    k, run, now = keeper(monkeypatch)
    assert k.step(9000) and "back" not in now
    now["games"] = {"steam:2": 1}
    k.step(9005)
    now["games"], run.starting = {}, {"key": "steam:1"}
    k.step(9010)
    run.starting = None
    monkeypatch.setattr(
        sk, "processes", lambda: [(1, 0, 0, "/x/Steam/steamapps/common/Unlisted/a.app/Contents/MacOS/a")]
    )
    k.step(9015)
    assert "back" not in now
    monkeypatch.setattr(sk, "processes", lambda: [])
    k.step(9020)
    k.step(9025)
    assert now["back"] == 1


def test_mac_steam_that_is_closed_or_signed_in_stays_as_it_is(monkeypatch):
    monkeypatch.setattr(mac_steam, "stop", lambda: pytest.fail("restarted"))
    for up, log in ((False, ON + OUT), (True, ON + OUT + ON)):
        monkeypatch.setattr(mac_steam, "running", lambda up=up: up)
        monkeypatch.setattr(mac_steam, "read", lambda log=log: log)
        assert not mac_steam.reclaim()
