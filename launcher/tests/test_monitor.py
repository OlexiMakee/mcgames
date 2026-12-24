import pytest

from gamedeck import hud, monitor


def test_hud_lines_to_fps():
    raw = "2026-12-22 15:27:%s Df m[87866:488303] [com.apple.metal.hud:Logging] metal-HUD: %d,8.14,117.00<private>"
    f = monitor.Fps()
    for sec, frame in (("17.103", 39), ("17.103", 39), ("17.603", 69), ("18.103", 99), ("18.103", 99)):
        f.feed(raw % (sec, frame))
    assert f.get(87866) == 60.0
    assert f.vram[87866] == 8
    assert hud.parse("Filtering the log data") is None


def test_find_game_uses_folder_not_substring():
    inst = {
        "steam:1": {"dir": "/b/steamapps/common/Portal", "where": "windows"},
        "steam:2": {"dir": "/b/steamapps/common/Portal 2", "where": "windows"},
    }
    rows = [(5, 1.0, 100, "C:\\Steam\\steamapps\\common\\Portal 2\\portal2.exe"), (6, 1.0, 900, "C:\\Steam\\steam.exe")]
    assert monitor.find_game(rows, inst)[0] == "steam:2"


def test_all_running_games_are_seen():
    from gamedeck import monitor

    inst = {"a": {"dir": "/x/One", "where": "windows"}, "b": {"dir": "/y/Two.app", "where": "mac"}}
    rows = [(1, 0, 10, "C:\\common\\One\\one.exe"), (2, 0, 90, "/y/Two.app/Contents/MacOS/Two"), (3, 0, 5, "/bin/ls")]
    assert set(monitor.find_games(rows, inst)) == {"a", "b"}
    assert monitor.find_game(rows, inst)[0] == "b"
    assert monitor.find_game([rows[2]], inst) is None


def test_rockstar_starter_is_not_the_running_game():
    from gamedeck import monitor

    inst = {"g": {"dir": "/b/Epic Games/GTAV", "where": "windows"}}
    row = lambda n: (1, 0, 50, "C:\\Epic Games\\GTAV\\" + n)
    assert monitor.find_games([row("PlayGTAV.exe"), row("GTA5_BE.exe")], inst) == {}
    assert monitor.find_games([row("PlayGTAV.exe"), row("GTA5.exe")], inst)["g"][3].endswith("GTA5.exe")


def test_swap_arrow_only_while_swap_grows():
    from gamedeck.monitor import swap_grows

    rows = [{"t": t, "swap_mb": 7000} for t in range(0, 100, 2)]
    assert not swap_grows(rows)
    assert swap_grows(rows + [{"t": 100, "swap_mb": 7300}])
    assert not swap_grows([{"t": 0, "swap_mb": 7000}, {"t": 100, "swap_mb": 9000}, {"t": 102, "swap_mb": 9000}])
    assert not swap_grows([{"t": 0}])


def test_one_bad_reading_does_not_stop_the_recording(monkeypatch):
    seen = []

    class Stop(BaseException):
        pass

    def installed():
        seen.append(1)
        if len(seen) == 3:
            raise Stop
        raise OSError("busy")

    monkeypatch.setattr(monitor, "event", lambda *a, **k: None)
    monkeypatch.setattr(monitor.time, "sleep", lambda s: None)
    with pytest.raises(Stop):
        monitor.Monitor(installed, None, None).run()
    assert len(seen) == 3


def test_opengl_fps_comes_from_wines_log(tmp_path):
    from gamedeck import monitor

    log = tmp_path / "a.log"
    log.write_text("07d4:trace:fps:wglSwapBuffers @ approx 30.00fps, total 1fps\n")
    w = monitor.WineFps({log: log.stat().st_size}, tmp_path)
    assert w.get() is None
    with log.open("a") as f:
        f.write(
            "07d4:trace:fps:wglSwapBuffers @ approx 119.44fps, total 77.37fps\n"
            "07d4:trace:fps:wined3d_cs_exec_present 0F @ approx 5fps\n07d4:trace:fps:wglSwap"
        )
    assert w.get() == 119.4
    with log.open("a") as f:
        f.write("Buffers @ approx 60.00fps, total 77.37fps\n")
    assert w.get() == 60.0


def test_programs_that_epic_starts_have_the_usual_path(monkeypatch):
    monkeypatch.setattr(
        monitor.subprocess,
        "run",
        lambda *a, **k: type(
            "R", (), {"stdout": "7 1,5 2048 C:/Program Files/Epic Games/Hades/Hades.exe\n8 0 1024 /bin/x\n"}
        ),
    )
    rows = monitor.processes()
    assert rows == [(7, 1.5, 2, r"C:\Program Files\Epic Games\Hades\Hades.exe"), (8, 0.0, 1, "/bin/x")]
    assert list(
        monitor.find_games(rows, {"epic:h": {"dir": "/b/drive_c/Program Files/Epic Games/Hades", "where": "windows"}})
    ) == ["epic:h"]


def test_epics_own_portal_folder_is_not_the_game_portal():
    inst = {"steam:400": {"dir": "/b/drive_c/Program Files (x86)/Steam/steamapps/common/Portal", "where": "windows"}}
    row = lambda path: (1, 0, 9, path)
    assert (
        monitor.find_games(
            [row(r"C:\Program Files\Epic Games\Launcher\Portal\Extras\EOSBootStrapper\EOSBootStrapper.exe")], inst
        )
        == {}
    )
    assert list(monitor.find_games([row(r"C:\Program Files (x86)\Steam\steamapps\common\Portal\hl2.exe")], inst)) == [
        "steam:400"
    ]


def test_a_program_started_by_a_relative_path_gets_its_full_one(monkeypatch):
    import os

    monkeypatch.setattr(
        monitor.subprocess,
        "run",
        lambda *a, **k: type("R", (), {"stdout": "%d 0 0 ./dosbox/dosbox\n999999 0 0 ./gone\n" % os.getpid()}),
    )
    mine, gone = [r[3] for r in monitor.processes()]
    assert mine.startswith("/") and gone == "./gone"


def test_services_left_by_a_game_do_not_count_as_an_open_program(monkeypatch):
    left = [(1, 0, 0, "C:\\windows\\system32\\services.exe"), (2, 0, 0, "C:\\windows\\system32\\winedevice.exe")]
    ended = []
    monkeypatch.setattr(monitor.engine, "kill", lambda force=True: ended.append(force))
    monkeypatch.setattr(monitor, "processes", lambda: left)
    assert monitor.windows_free() and ended == [False]
    left.append((3, 0, 0, "C:\\Program Files (x86)\\Steam\\steam.exe"))
    assert not monitor.windows_free() and ended == [False]


def test_a_program_started_without_its_name_is_known_by_its_file(monkeypatch):
    wine, exe = "/x/Wine/bin/wine", "/b/drive_c/Steam/common/Mass Effect/Game/ME1/MassEffect1.exe"
    monkeypatch.setattr(monitor, "_nameless", {})
    monkeypatch.setattr(monitor, "full_path", lambda pid, name: wine if pid == 7 else "/bin/zsh")
    monkeypatch.setattr(monitor, "mapped_exe", lambda pid: None)
    assert monitor.nameless(7, "-NoHomeDir") == "-NoHomeDir"  # Its file is not in memory yet.
    monkeypatch.setattr(monitor, "mapped_exe", lambda pid: exe)
    assert monitor.nameless(7, "-NoHomeDir") == r"C:\Steam\common\Mass Effect\Game\ME1\MassEffect1.exe"
    assert monitor.nameless(8, "-zsh") == "-zsh"
