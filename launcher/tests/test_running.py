from gamedeck import engine, epic, running


def test_kill_all_finds_only_what_came_from_here(monkeypatch):
    from types import SimpleNamespace

    run = running.Running()
    run.games = lambda rows=None: {"steam:1": (7, "x")}
    lines = [
        "11 %s launch 1 --bottle Steam" % engine.WHISKY_CMD,
        "12 /x/Python.app/Contents/MacOS/Python %s -y install abc" % epic.LEGENDARY,
        "13 vim %s x" % epic.LEGENDARY,
        "14 grep %s x" % engine.WHISKY_CMD,
    ]
    monkeypatch.setattr(running.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout="\n".join(lines)))
    rows = [(1, 0, 0, "C:\\windows\\explorer.exe"), (2, 0, 0, "/Applications/Safari.app/Safari")]
    assert set(run.launched(rows)) == {1, 7, 11, 12}


def test_kill_all_forces_what_stays_open(monkeypatch):
    run, alive, killed = running.Running(), {5: "a", 6: "b"}, []
    run.starting = {"key": "g"}
    run.launched = lambda rows=None: dict(alive)
    monkeypatch.setattr(running, "event", lambda *a, **k: None)
    monkeypatch.setattr(running.time, "sleep", lambda s: None)
    monkeypatch.setattr(running.engine, "kill", lambda: alive.pop(5))
    monkeypatch.setattr(running.os, "kill", lambda p, sig: (killed.append(p), alive.pop(p)))
    assert run.kill_all() == 2 and killed == [6] and run.starting is None


def test_an_open_menu_of_a_collection_is_its_game_still_running(monkeypatch):
    folder = r"C:\Steam\steamapps\common\Trilogy\Game"
    menu, game = (1, 5, 50, folder + r"\Launcher\TrilogyLauncher.exe"), (2, 80, 900, folder + r"\One\One.exe")
    helper = (3, 0, 9, r"C:\Steam\steamapps\common\GTAV\GTAVLauncher.exe")
    inst = {
        "steam:%d" % n: {"where": "windows", "dir": "/b/drive_c/Steam/steamapps/common/" + name}
        for n, name in ((1, "Trilogy"), (2, "GTAV"))
    }
    run, ended, rows = running.Running(), [], [menu, game, helper]
    monkeypatch.setattr(running, "processes", lambda: rows)
    monkeypatch.setattr(running.library, "installed", lambda: inst)
    monkeypatch.setattr(running.os, "kill", lambda pid, sig: ended.append(pid))
    assert run.games() == {"steam:1": game}
    run.stop("steam:1")
    assert sorted(ended) == [1, 2]
    rows.remove(game)
    assert run.games() == {"steam:1": menu}
    rows.remove(menu)
    assert run.games() == {}
