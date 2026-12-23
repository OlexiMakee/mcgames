import pytest

from gamedeck import place, remove


def test_choosing_the_folder(tmp_path, monkeypatch):
    file, home = tmp_path / "s/place.json", tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(place, "suggested", lambda: home / place.NAME)
    assert place.state(file) == {"state": "new", "folder": str(home / place.NAME)} and not file.exists()
    (home / "photo").touch()
    got = place.choose(home, file)  # A folder with other things in it gets one of ours inside.
    assert got == home / place.NAME and place.state(file) == {"state": "chosen", "folder": str(got)}
    assert place.choose(got, file) == got
    got.rmdir()
    assert place.state(file)["state"] == "missing" and not got.exists()
    monkeypatch.setattr(place, "links", lambda p: False)
    with pytest.raises(ValueError, match="no_links"):
        place.choose(home / "usb", file)
    assert not (home / "usb").exists()


def test_a_folder_from_before_is_found_without_asking(tmp_path, monkeypatch):
    old = tmp_path / place.NAME
    (old / "launcher/bottles").mkdir(parents=True)
    monkeypatch.setattr(place, "suggested", lambda: old)
    assert place.state(tmp_path / "p.json")["state"] == "chosen" and place.remembered(tmp_path / "p.json") == old
    assert place.base(old) == old / "launcher" and place.base(tmp_path) == tmp_path
    assert place.choose(old, tmp_path / "p.json") == old


def test_removal_takes_only_what_was_ticked(tmp_path, monkeypatch):
    base, app = tmp_path / "Games Windows", tmp_path / "McGames.app"
    for x in ("bottles/Steam", "data", "cache"):
        (base / x).mkdir(parents=True)
    app.mkdir()
    for name, path in (
        ("BASE", base),
        ("BOTTLES", base / "bottles"),
        ("DATA", base / "data"),
        ("CACHE", base / "cache"),
    ):
        monkeypatch.setattr(remove, name, path)
    monkeypatch.setattr(remove.place, "SUPPORT", tmp_path / "support")
    monkeypatch.setattr(remove.engine, "own_files", list)
    monkeypatch.setattr(remove.engine, "forget_folders", lambda: None)
    monkeypatch.setattr(remove.epic, "has_account", lambda: False)
    gone = []
    trash = lambda p: (gone.append(p.name), p.rename(tmp_path / ("trash-" + p.name)))
    with pytest.raises(RuntimeError, match="remove_source"):
        remove.remove([], None, trash)
    with pytest.raises(ValueError):
        remove.remove(["everything"], app, trash)
    assert not gone
    remove.remove(["data"], app, trash)
    assert gone == ["data", "cache", "McGames.app"] and (base / "bottles/Steam").is_dir()  # Games stay unless ticked.
    app.mkdir()
    remove.remove(["games"], app, trash)
    assert gone[3:] == ["bottles", "McGames.app"] and not base.exists()


def test_whisky_used_for_something_else_is_not_offered(tmp_path):
    other = tmp_path / "Other"
    other.mkdir()
    assert remove.engine.own_files(lambda: [remove.BOTTLES / "Steam", tmp_path / "gone"])
    assert not remove.engine.own_files(lambda: [other])
