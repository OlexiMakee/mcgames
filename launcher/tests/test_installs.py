import pytest

from gamedeck import apps, installs


def test_open_installer_is_found():
    row = lambda c: [(1, 0, 0, c)]
    assert apps.installing(row("Z:\\x\\installers\\rockstar\\Rockstar-Games-Launcher.exe")) == "rockstar"
    assert apps.installing(row("C:\\Program Files\\Rockstar Games\\Launcher\\Launcher.exe")) is None


def test_failed_component_can_be_tried_again(monkeypatch):
    from types import SimpleNamespace

    calls = []

    def fail(name, progress):
        calls.append(name)
        raise OSError("offline")

    parts = installs.Components(SimpleNamespace(profile=lambda *a: {"todo": ["app:rockstar"]}))
    monkeypatch.setattr(installs.library, "load", lambda: {"games": {"k": {}}})
    monkeypatch.setattr(installs, "event", lambda *a, **k: None)
    monkeypatch.setattr(installs, "processes", lambda: [])
    monkeypatch.setattr(installs.engine, "has_folder", lambda: True)
    monkeypatch.setattr(installs.apps, "installed", lambda b: {"rockstar": False})
    monkeypatch.setattr(installs.apps, "download", fail)
    monkeypatch.setattr(
        installs.threading, "Thread", lambda target, args, daemon: SimpleNamespace(start=lambda: target(*args))
    )
    for n in (1, 2):
        parts.install("k")
        assert parts.job["stage"] == "failed" and calls == ["rockstar"] * n


def test_a_running_game_is_not_removed(monkeypatch):
    from types import SimpleNamespace

    removed, now = [], {"epic:a": 1}
    run = SimpleNamespace(starting=None, games=lambda: now)
    store = SimpleNamespace(uninstall=lambda key, g, inst: removed.append(key))
    monkeypatch.setattr(
        installs.library, "load", lambda: {"games": {k: {"store": "epic"} for k in ("epic:a", "epic:b")}}
    )
    monkeypatch.setattr(installs.library, "installed", lambda: {"epic:a": {"where": "mac"}})
    monkeypatch.setattr(installs, "event", lambda *a, **k: None)
    g = installs.Games(run, None, None, {"epic": store})
    for key, code in (("epic:a", "game_is_running"), ("epic:b", "not_installed")):
        with pytest.raises(RuntimeError, match=code):
            g.uninstall(key)
    now.clear()
    g.uninstall("epic:a")
    assert removed == ["epic:a"] and g.removing is None


def test_every_store_can_do_the_same():
    from gamedeck.stores import STORES

    for s in STORES.values():
        assert all(callable(getattr(s, m)) for m in ("launch_mac", "launch_windows", "install", "uninstall"))


def test_an_installer_of_windows_itself_counts_only_for_the_app_started_here():
    rows = [(1, 0, 1, r"C:\windows\system32\msiexec.exe")]
    assert (
        apps.installing(rows) is None
        and apps.installing(rows, "epic") == "epic"
        and apps.installing(rows, "ea") is None
    )
    assert (
        apps.install_command("epic")[0].endswith("msiexec.exe")
        and apps.installer("battlenet").name == "Battle.net-Setup.exe"
    )
