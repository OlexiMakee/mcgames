import pytest
from helpers import player

from gamedeck import displays, graphics, library, play, steam_client

SOUND = 'x:err:msvcrt:_wassert (L"!status",L"../winecx/dlls/mmdevapi/mmdevapi_private.h",118)'


def test_missing_monitor_falls_back_to_main():
    two = [{"id": "in", "main": True}, {"id": "tv", "main": False}]
    assert displays.choose(two, "tv")["id"] == "tv"
    assert displays.choose(two[:1], "tv")["id"] == "in"
    assert displays.choose(two, None)["id"] == "in"
    assert displays.choose([], "tv") is None


def test_second_game_is_refused(monkeypatch):
    now, started = {}, []
    p, run = player(monkeypatch, lambda: now)
    monkeypatch.setattr(p, "start", started.append)
    p.launch("a")
    with pytest.raises(RuntimeError, match="other_game"):
        p.launch("b")
    run.starting = None
    now["a"] = (1, 0, 0, "")
    with pytest.raises(RuntimeError, match="other_game"):
        p.launch("b")
    assert started == ["a"]


def test_replacing_closes_the_running_game_first(monkeypatch):
    log, now = [], {"a": (1, 0, 0, "")}
    p, run = player(monkeypatch, lambda: dict(now))
    monkeypatch.setattr(p, "start", lambda key: log.append("start " + key))
    monkeypatch.setattr(run, "stop", lambda key: (log.append("stop " + key), now.clear()))
    monkeypatch.setattr(library, "installed", lambda: {"b": {"ready": False}})
    with pytest.raises(RuntimeError, match="other_game"):
        p.launch("b", replace=True)  # A game that can't start must not close the open one.
    assert log == []
    monkeypatch.setattr(library, "installed", lambda: {"b": {"ready": True}})
    p.launch("b", replace=True)
    assert log == ["stop a", "start b"]


def test_failed_start_does_not_block_the_next_one(monkeypatch):
    p, _ = player(monkeypatch, dict)
    monkeypatch.setattr(p, "start", lambda key: 1 / 0)
    for _ in range(2):
        with pytest.raises(ZeroDivisionError):
            p.launch("a")


def test_dragged_window_becomes_the_choice(monkeypatch):
    saved, monitors = {}, [{"id": "mac", "main": True}, {"id": "tv", "main": False}]
    p, _ = player(monkeypatch, dict)
    monkeypatch.setattr(play.choices, "save", lambda key, **c: saved.update(c))
    monkeypatch.setattr(play.choices, "of", lambda key: {"display": "tv"})
    monkeypatch.setattr(displays, "connected", lambda max_age=5: monitors)
    monkeypatch.setattr(graphics, "picks_monitor", lambda key: True)
    monkeypatch.setattr(play, "event", lambda *a, **k: None)
    p.window_moved("g", "mac")
    assert saved == {"display": "mac"}
    saved.clear()
    monitors.pop()  # The cable was pulled out: the TV stays chosen.
    p.window_moved("g", "mac")
    assert saved == {}


def test_window_helper_starts_on_the_chosen_monitor(tmp_path, monkeypatch):
    exe = tmp_path / "window-follow.exe"
    exe.touch()
    p, _ = player(monkeypatch, dict)
    calls, killed = [], []
    monkeypatch.setattr(play.engine, "start", lambda tag, exe, *args: calls.append([*args]))
    monkeypatch.setattr(play, "FOLLOW", exe)
    monkeypatch.setattr(play, "processes", lambda: [(9, 0, 0, "Z:\\x\\window-follow.exe"), (8, 0, 0, "C:\\GTA5.exe")])
    monkeypatch.setattr(play.os, "kill", lambda pid, sig: killed.append(pid))
    monkeypatch.setattr(graphics, "followed", lambda key: "grcWindow" if key == "gta" else None)
    monkeypatch.setattr(play.choices, "of", lambda key: {"display": "tv"} if key == "gta" else {})
    monkeypatch.setattr(
        displays,
        "connected",
        lambda max_age=5: [
            {"id": "mac", "main": True, "x": 0, "y": 0, "width": 1800, "height": 1169},
            {"id": "tv", "main": False, "x": -1920, "y": 89, "width": 1920, "height": 1080},
        ],
    )
    p.follow_window("other")
    assert calls == []
    p.follow_window("gta")
    assert calls == [["grcWindow", "-960", "629"]] and killed == [9]


def test_a_game_without_a_monitor_setting_gets_its_window_moved(tmp_path, monkeypatch):
    exe = tmp_path / "window-place.exe"
    exe.touch()
    p, _ = player(monkeypatch, dict)
    calls, wanted = [], {"plain": "tv", "own": "tv", "free": None}
    monkeypatch.setattr(p, "profiles", type("P", (), {"settings_for": lambda self, key: {"graphicsBackend": "dxvk"}})())
    monkeypatch.setattr(play.engine, "start", lambda tag, exe, *args: calls.append([*args]))
    monkeypatch.setattr(play.engine, "write_settings", lambda exe, overrides: calls.append(overrides))
    monkeypatch.setattr(play, "PLACE", exe)
    monkeypatch.setattr(play, "processes", list)
    monkeypatch.setattr(graphics, "picks_monitor", lambda key: key == "own")
    monkeypatch.setattr(play.choices, "display", wanted.get)
    tv = {"id": "tv", "main": False, "x": -1920, "y": 0, "width": 1920, "height": 1080}
    monkeypatch.setattr(displays, "connected", lambda max_age=5: [tv])
    for key in wanted:
        p.begun(key, "S:\\common\\Game\\bin\\Game.exe")
    assert calls == [{"graphicsBackend": "dxvk"}, ["Game.exe", "-960", "540"]]


def test_start_killed_by_the_mac_sound_library_is_repeated(monkeypatch):
    p, run = player(monkeypatch, dict)
    done, logs = [], iter([[SOUND], [SOUND], [], []])
    monkeypatch.setattr(play, "event", lambda *a, **k: None)
    monkeypatch.setattr(play, "log_sizes", dict)
    monkeypatch.setattr(play, "START_SECONDS", 0.2)
    monkeypatch.setattr(play, "new_log_lines", lambda before: next(logs, []))
    p.watch_sound("g", lambda: done.append("start"), {}, pause=0.01)
    assert done == ["start", "start"] and run.start_error is None
    monkeypatch.setattr(play, "new_log_lines", lambda before: [SOUND])
    p.watch_sound("g", lambda: done.append("again"), {}, tries=2, pause=0)
    assert done.count("again") == 1 and run.start_error == {"key": "g", "code": "mac_sound"} and run.starting is None


def test_hidden_question_of_steam_is_noticed(tmp_path, monkeypatch):
    log = tmp_path / "console_log.txt"
    line = "[t] GameAction [AppID 400, ActionID 1] : LaunchApp %s user response%s\n"
    log.write_text(line % ("waiting for", ' to ShowInterstitials ""'))
    assert steam_client.asks(400, log) and not steam_client.asks(40, log)
    with log.open("a") as f:
        f.write(line % ("continues with", ' "ShowInterstitials"'))
    assert not steam_client.asks(400, log)
    p, run = player(monkeypatch, dict)
    run.starting, done = {"key": "g", "at": 0}, []
    monkeypatch.setattr(play, "event", lambda *a, **k: None)
    monkeypatch.setattr(play, "START_SECONDS", 0.2)
    monkeypatch.setattr(steam_client, "asks", lambda appid: True)
    monkeypatch.setattr(steam_client, "tell", lambda *a: done.append("window"))
    p.watch_question("g", 400, lambda: done.append("start"), pause=0.001)
    assert done == ["window", "start"] and run.steam_asks is None


def test_a_dropped_store_program_is_started_again_with_the_game(monkeypatch):
    ea = (1, 0, 0, r"C:\Program Files\EA Desktop\1\EA Desktop\EADesktop.exe")
    menu = (2, 0, 0, r"C:\Steam\common\Mass Effect\Game\Launcher\MassEffectLauncher.exe")
    updater = (3, 0, 0, r"C:\Program Files\EA Desktop\1\EA Desktop\EAUpdater.exe")
    done = []
    p, run = player(monkeypatch, dict)
    monkeypatch.setattr(play.clients.Clients, "end_leftovers", staticmethod(lambda name: done.append(name)))
    monkeypatch.setattr(play, "event", lambda *a, **k: None)

    def watch(rows, tries=4):
        done.clear()
        run.starting, run.start_error = {"key": "g", "at": play.time.time()}, None
        steps = iter(rows)
        monkeypatch.setattr(play, "processes", lambda: next(steps))
        p.watch_service("g", "ea", "/x/drive_c/Steam/common/Mass Effect", lambda: done.append("again"), tries, pause=0)

    watch([[], [ea], [], [], [], [ea], [ea, menu]])
    assert done == ["ea", "again"] and run.starting  # The game's menu has opened: nothing more to watch.
    watch([[ea], [updater], [updater], [updater], [updater], [ea], [ea, menu]])
    assert done == []  # An update replaces the program and must not be cut short.
    watch([[ea], [], [], []], tries=1)
    assert done == ["ea"] and run.starting is None and run.start_error == {"key": "g", "code": "service_failed"}
