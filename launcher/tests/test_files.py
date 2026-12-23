import pytest

from gamedeck import files


def test_backups_keep_the_first_and_the_last_ones(tmp_path):
    a, b, folder = tmp_path / "one/settings.xml", tmp_path / "two/settings.xml", tmp_path / "backup"
    for p in (a, b):
        p.parent.mkdir()
    for n in range(30):
        a.write_text(str(n))
        files.backup(a, folder, 1000 + n)
    b.write_text("other game")
    files.backup(b, folder, 5000)
    files.backup(tmp_path / "missing", folder)
    kept = sorted(p.read_text() for p in folder.iterdir())
    assert kept == sorted(["0", *map(str, range(20, 30)), "other game"])


def test_a_failed_write_leaves_the_old_file(tmp_path, monkeypatch):
    p = tmp_path / "a.ini"
    p.write_text("old")

    def broken(*a):
        raise OSError("disk full")

    monkeypatch.setattr(files.os, "replace", broken)
    with pytest.raises(OSError):
        files.replace(p, b"new")
    assert p.read_text() == "old" and [x.name for x in tmp_path.iterdir()] == ["a.ini"]


def test_ends_of_a_file(tmp_path):
    p = tmp_path / "log"
    assert files.tail(p, 5) == files.head(p, 5) == ""
    p.write_text("0123456789")
    assert (files.head(p, 3), files.tail(p, 3), files.tail(p, 99)) == ("012", "789", "0123456789")
