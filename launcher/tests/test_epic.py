import json

import pytest

from gamedeck import (
    epic,
    library,
    paths,
    stores,
)


@pytest.fixture
def epic_home(tmp_path, monkeypatch):
    """legendary's own list with one game, away from the real one."""

    monkeypatch.setattr(epic, "CONFIG", tmp_path)
    monkeypatch.setattr(epic, "event", lambda *a, **k: None)
    monkeypatch.setitem(epic._installed, "stamp", None)
    row = {"install_path": str(tmp_path), "install_size": 5, "platform": "Windows", "executable": "a.exe"}
    (tmp_path / "installed.json").write_text(json.dumps({"A": row, "D": {**row, "is_dlc": True}}))
    return tmp_path


def test_epic_download_progress(tmp_path):
    log = tmp_path / "x.log"
    assert epic.progress(log) == {}
    log.write_text(
        "[cli] INFO: Download size: 1000.00 MiB (x)\n"
        + """[DLManager] INFO: = Progress: 11.54% (1/2), Running for 00:01:53, ETA: 00:14:29
[DLManager] INFO:  - Downloaded: 100.00 MiB, Written: 13284.51 MiB
[DLManager] INFO:  + Download\t- 2.00 MiB/s (raw) / 97.74 MiB/s (decompressed)
"""
        * 100
    )
    m = 1048576
    assert epic.progress(log) == {"total": 1000 * m, "done": 100 * m, "speed": 2 * m, "percent": 11.54, "eta": 869}


def test_epic_list_survives_a_half_written_file(epic_home):
    assert set(epic.installed()) == {"A"} and epic.installed()["A"]["size"] == 5
    (epic_home / "installed.json").write_text('{"A": {"inst')
    assert set(epic.installed()) == {"A"}


def test_uninstall_that_leaves_files_is_reported(epic_home, monkeypatch):
    from types import SimpleNamespace

    def fake(cmd, **k):
        (epic_home / "installed.json").write_text("{}")
        return SimpleNamespace(returncode=0, stderr=said)

    monkeypatch.setattr(epic.subprocess, "run", fake)
    said = "Game has been uninstalled."
    epic.uninstall("A")
    said = "Deleting failed, please remove /g/A manually."
    with pytest.raises(RuntimeError, match="uninstall_incomplete"):
        epic.uninstall("A")
    said = "OSError(66, 'Directory not empty')\nDeleting failed, please remove manually."
    epic.uninstall("A")  # Only what the game made itself is left.


def test_games_that_epics_launcher_installed(tmp_path):
    folder = tmp_path / paths.EPIC_MANIFESTS
    (folder / "Pending").mkdir(parents=True)
    item = lambda app, **k: json.dumps(
        {
            "AppName": app,
            "MainGameAppName": app,
            "InstallLocation": "C:\\Program Files\\Epic Games\\" + app,
            "InstallSize": 5,
            "LaunchExecutable": "g.exe",
            **k,
        }
    )
    (folder / "1.item").write_text(item("Done"))
    (folder / "2.item").write_text(item("Dlc", MainGameAppName="Done"))
    (folder / "Pending/3.item").write_text(item("Half", bIsIncompleteInstall=True))
    got = epic.of_client(tmp_path)
    assert {k: v["ready"] for k, v in got.items()} == {"Done": True, "Half": False}
    assert got["Done"]["dir"] == str(tmp_path / "drive_c/Program Files/Epic Games/Done")


def test_epic_names_the_launcher():
    said = lambda **k: {"customAttributes": {n: {"value": v} for n, v in k.items()}}
    assert epic.launchers(said(ThirdPartyManagedProvider="UbisoftConnect")) == ["ubisoft"]
    assert epic.launchers(said(ThirdPartyManagedApp="The EA App")) == ["ea"]
    assert epic.launchers(said(FolderName="EAGames")) == [] == epic.launchers({})


def test_games_that_epics_mac_launcher_installed(tmp_path, monkeypatch):
    file, game = tmp_path / "LauncherInstalled.dat", tmp_path / "Game"
    game.mkdir()
    (game / "x").write_text("12345")
    row = {"InstallLocation": str(game), "NamespaceId": "n", "ItemId": "i", "AppName": "A"}
    rows = [row, {**row, "AppName": "DLC"}, {**row, "AppName": "Gone", "InstallLocation": str(tmp_path / "no")}]
    assert epic.of_mac_client(file) == {}
    file.write_text(json.dumps({"InstallationList": rows}))
    got = epic.of_mac_client(file)
    assert set(got) == {"A", "DLC"} and got["A"]["size"] == 5 and got["A"]["client"]
    assert got["A"]["url"] == "com.epicgames.launcher://apps/n%3Ai%3AA?action=launch&silent=true"

    opened = []
    monkeypatch.setattr(library.epic, "of_mac_client", lambda: got)
    monkeypatch.setattr(library.epic, "installed", dict)
    monkeypatch.setattr(library, "load", lambda: {"games": {"epic:A": {}}})
    monkeypatch.setattr(stores, "open_url", opened.append)
    assert [(k, v["where"]) for k, v in library.installed().items() if k.startswith("epic:")] == [("epic:A", "mac")]
    stores.STORES["epic"].launch_mac("epic:A", {"app": "A"}, None)
    assert opened == [got["A"]["url"]]


def test_favourites_of_epic(tmp_path):
    import json

    from gamedeck import epic, epic_favorites

    acc = tmp_path / "account/x"
    acc.mkdir(parents=True)
    assert epic.cached_favorites(tmp_path) == set()
    marked = {"items": [{"sandbox": "n", "catalogId": "2"}]}
    (acc / "collection-items-EGS_STATIC_FAV_COLLECTION.json").write_text(json.dumps(marked))
    assert epic.cached_favorites(tmp_path) == {("n", "2")}
    parts = {
        None: {"records": [{"sandbox": "n", "catalogId": "A"}], "responseMetadata": {"nextCursor": "c"}},
        "c": {"records": [{"sandbox": "n", "catalogId": "B", "artifactId": "x"}], "responseMetadata": {}},
    }
    assert epic_favorites.pages(parts.get) == [["n", "A", ""], ["n", "B", "x"]]


def test_a_favourite_of_epic_is_removed_under_the_name_it_was_made_with():
    from gamedeck.epic_favorites import changes

    have = [["n", "A", ""], ["n", "B", "x"], ["n", "D", ""], ["n", "D", "d"]]
    wanted = [
        ("remove", "n", "A", "a"),
        ("remove", "n", "B", "b"),
        ("remove", "n", "C", "c"),
        ("remove", "n", "D", "d"),
    ]
    a, b, d = ("/sandbox/n/catalog/" + x for x in "ABD")
    assert changes(have, wanted) == [
        ("remove", a),
        ("remove", b + "/artifact/x"),
        ("remove", d),
        ("remove", d + "/artifact/d"),
    ]
    assert changes(have, [("add", "n", "A", "a"), ("add", "n", "C", "c")]) == [
        ("add", "/sandbox/n/catalog/C/artifact/c")
    ]


def test_favourites_stay_when_epic_does_not_answer(monkeypatch):
    from gamedeck import epic

    def silent():
        raise RuntimeError("no network")

    monkeypatch.setattr(epic, "has_account", lambda: True)
    monkeypatch.setattr(epic, "online_favorites", silent)
    monkeypatch.setattr(epic, "event", lambda *a, **k: None)
    assert epic.favorites() is None


def test_games_for_phones_have_no_copy_for_a_mac():
    made_for = lambda *platforms: {"releaseInfo": [{"platform": [x]} for x in platforms]}
    assert epic.only_phones(made_for("Android")) and epic.only_phones(made_for("Android", "IOS"))
    assert not epic.only_phones(made_for("Android", "Windows")) and not epic.only_phones(made_for("Mac"))
    assert not epic.only_phones({}) and not epic.only_phones({"releaseInfo": [{}]})
