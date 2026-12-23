import json

import pytest

from gamedeck import (
    apps,
    clients,
    library,
)


def running_client(name, shown=True, games=(), starting=(), downloads=(), **extra):
    return [x["code"] for x in clients.why(name, shown, list(games), list(starting), list(downloads), extra)]


def test_a_client_says_what_keeps_it_open():
    game = {"key": "steam:1", "store": "steam", "where": "windows", "apps": ["rockstar"]}
    assert running_client("steam", games=[game]) == ["game"] and running_client("rockstar", games=[game]) == ["game"]
    assert running_client("mac_steam", games=[game]) == ["open"] and running_client(
        "epic", games=[game], shown=False
    ) == ["background"]
    load = {**game, "by": "steam"}
    assert running_client("steam", downloads=[load, load]) == ["download", "download"] and running_client(
        "epic", downloads=[load]
    ) == ["open"]
    assert running_client("steam", shown=False, sign_in=True) == ["sign_in", "background"]
    assert running_client("mac_steam", replaced=True) == ["replaced", "open"]


@pytest.mark.parametrize(
    "path,name",
    [
        (r"C:\Program Files (x86)\Steam\steam.exe", "steam"),
        (r"C:\Program Files\GOG Galaxy\GalaxyClient.exe", "gog"),
        (r"C:\Program Files\Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe", "epic"),
        (r"C:\Program Files (x86)\Ubisoft\Ubisoft Game Launcher\upc.exe", "ubisoft"),
        (r"C:\Program Files\Rockstar Games\Launcher\Launcher.exe", "rockstar"),
        (r"C:\Program Files\Electronic Arts\EA Desktop\EA Desktop\EADesktop.exe", "ea"),
        (r"C:\Program Files (x86)\Battle.net\Battle.net.exe", "battlenet"),
        ("/Users/x/Library/Application Support/Steam/Steam.AppBundle/Steam/Contents/MacOS/steam_osx", "mac_steam"),
        (r"Z:\x\native\bin\EpicGamesLauncher.exe", None),
        (r"C:\Program Files (x86)\Steam\steamapps\common\Game\game.exe", None),
    ],
)
def test_clients_are_told_apart(path, name):
    assert [c for c in clients.CLIENTS if clients.main_process(c, [(1, 0, 10, path)])] == ([name] if name else [])


def test_a_client_is_not_opened_beside_a_windows_game_nor_closed_under_one(monkeypatch):
    import threading

    inst = {"gog:1": {"where": "windows", "ready": True, "dir": "/x"}}

    class Run:
        starting = None
        games = staticmethod(lambda rows=None, installed=None: {"gog:1": (1, 0, 1, "x")})

    monkeypatch.setattr(library, "installed", lambda: inst)
    monkeypatch.setattr(library, "load", lambda: {"games": {}})
    monkeypatch.setattr(clients, "processes", lambda: [])
    monkeypatch.setattr(clients, "event", lambda *a, **k: None)
    c = clients.Clients(Run, None, threading.RLock())
    monkeypatch.setattr(c, "installed", lambda: {"gog": True, "epic": True})
    for act in (lambda: c.open("epic"), lambda: c.close("gog")):
        with pytest.raises(RuntimeError, match="game_is_running"):
            act()
    with pytest.raises(RuntimeError, match="client_missing"):
        c.open("ea")
    c.close("epic")


def test_galaxy_gets_its_drawing_flag_and_keeps_its_settings(tmp_path):
    file = tmp_path / apps.GALAXY_CONFIG
    assert not apps.fix_galaxy(tmp_path) and not file.exists()
    exe = tmp_path / apps.APPS["gog"]["exe"]
    exe.parent.mkdir(parents=True)
    exe.touch()
    file.parent.mkdir(parents=True)
    file.write_text('{"libraryPath": "C:\\\\G"}')
    assert apps.fix_galaxy(tmp_path) and apps.fix_galaxy(tmp_path)
    d = json.loads(file.read_text())
    assert d["libraryPath"] == "C:\\G" and set(d["chromiumClientAppArguments"]) == {
        "--disable-gpu",
        "--disable-renderer-accessibility",
    }


def test_mac_programs_are_found_in_both_folders(tmp_path, monkeypatch):
    monkeypatch.setattr(clients, "MAC_FOLDERS", (str(tmp_path / "a"), str(tmp_path / "b")))
    (tmp_path / "b/Epic Games Launcher.app").mkdir(parents=True)
    assert (
        clients.mac_app("mac_epic") == str(tmp_path / "b/Epic Games Launcher.app")
        and clients.mac_app("mac_steam") is None
    )


def test_a_client_is_opening_until_its_window_is_there():
    c = clients.Clients(None, None, None)
    assert not c.opening("gog", False)
    c.opened["gog"] = clients.time.time()
    assert c.opening("gog", False) and not c.opening("gog", True) and not c.opening("gog", False)
    c.opened["gog"] = clients.time.time() - clients.OPENING - 1
    assert not c.opening("gog", False)


def test_the_two_programs_of_a_store_stand_together():
    assert list(clients.CLIENTS)[:6] == ["mac_steam", "steam", "mac_epic", "epic", "mac_gog", "gog"]


def test_a_client_that_wine_dropped_is_started_once_more(monkeypatch):
    import threading

    c, starts, rows = clients.Clients(None, None, threading.RLock()), [], []
    monkeypatch.setattr(clients, "processes", lambda: rows)
    monkeypatch.setattr(clients, "event", lambda *a, **k: None)
    monkeypatch.setattr(c, "windows_busy", lambda: False)
    again = lambda: c.second_try("gog", lambda: starts.append(1), 0)
    again()
    c.opened["gog"] = 1
    again()
    rows.append((1, 0, 1, r"C:\Program Files\GOG Galaxy\GalaxyClient.exe"))
    again()
    assert starts == [1]


def test_helpers_left_by_a_crash_end_before_the_client_opens_again(monkeypatch):
    folder = "C:\\Program Files\\Electronic Arts\\EA Desktop\\EA Desktop\\"
    rows, ended = [(5, 0, 1, folder + "EABackgroundService.exe"), (6, 0, 1, r"C:\Steam\steam.exe")], []
    monkeypatch.setattr(clients, "processes", lambda: rows)
    monkeypatch.setattr(clients.os, "kill", lambda pid, sig: (ended.append(pid), rows.pop(0)))
    clients.Clients.end_leftovers("ea")
    assert ended == [5]
    rows.append((7, 0, 1, folder + "EADesktop.exe"))  # Now it is open, and nothing of it is left over
    clients.Clients.end_leftovers("ea")
    assert ended == [5]
