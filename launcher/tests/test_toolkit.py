import plistlib
import subprocess
from types import SimpleNamespace

import pytest

from gamedeck import engine_toolkit, installs, updates


def apple(root):
    """A library shaped as Apple's."""
    a = root / "external/D3DMetal.framework/Versions/A/Resources"
    a.mkdir(parents=True)
    (a / "Info.plist").write_bytes(plistlib.dumps({"CFBundleShortVersionString": "4.0b4"}))
    (root / "external/D3DMetal.framework/Resources").symlink_to("Versions/A/Resources")
    (root / "external/libd3dshared.dylib").write_text("x")
    (root / "wine/x86_64-windows").mkdir(parents=True)
    (root / "wine/x86_64-windows/dxgi.dll").write_text("x")
    return root


def test_only_a_finished_download_of_the_toolkit_counts(tmp_path):
    now = 1e10
    assert engine_toolkit.image(tmp_path / "none") is None
    for name, text in (
        ("Game_Porting_Toolkit_4.0_beta_4.dmg.crdownload", "x"),
        ("Other.dmg", "x"),
        ("Game_Porting_Toolkit_3.0.dmg", ""),
    ):
        (tmp_path / name).write_text(text)
    assert engine_toolkit.image(tmp_path, now) is None
    good = tmp_path / "Game_Porting_Toolkit_4.0_beta_4 (1).dmg"
    good.write_text("x")
    assert engine_toolkit.image(tmp_path, now) == good
    assert engine_toolkit.image(tmp_path, good.stat().st_mtime + 1) is None  # Still being written


def test_the_library_is_found_in_the_image_inside_the_image(tmp_path):
    inner, outer = tmp_path / "inner", tmp_path / "outer"
    apple(inner / "redist/lib")
    outer.mkdir()
    make = lambda folder, dmg: subprocess.run(
        ["/usr/bin/hdiutil", "create", "-quiet", "-srcfolder", folder, "-fs", "HFS+", dmg], check=True
    )
    make(inner, outer / "Evaluation environment for Windows games 4.0.dmg")
    make(outer, tmp_path / "Game_Porting_Toolkit_4.0.dmg")
    with engine_toolkit.library(tmp_path / "Game_Porting_Toolkit_4.0.dmg") as lib:
        assert engine_toolkit.keep(lib, tmp_path / "store", check=lambda p: True) == "4.0b4"
    assert engine_toolkit.is_kept(tmp_path / "store")
    kept = tmp_path / "store/lib"
    assert (kept / "wine/x86_64-unix/dxgi.so").read_text() == "x" and (
        kept / "external/D3DMetal.framework/Resources"
    ).is_symlink()


def test_a_library_that_apple_did_not_sign_changes_nothing(tmp_path):
    store = tmp_path / "store"
    engine_toolkit.keep(apple(tmp_path / "good"), store, check=lambda p: True)
    with pytest.raises(RuntimeError, match="toolkit_unknown"):
        engine_toolkit.keep(apple(tmp_path / "bad"), store)
    assert engine_toolkit.is_kept(store) and not (store / "lib.new").exists()


class Lock:
    def __enter__(self): ...
    def __exit__(self, *a): ...


def job(monkeypatch, images, free=(True,), kept=False):
    done, free = [], list(free)
    monkeypatch.setattr(installs.threading, "Thread", lambda target, daemon: SimpleNamespace(start=target))
    monkeypatch.setattr(installs.time, "sleep", lambda s: None)
    monkeypatch.setattr(installs.engine, "has_folder", lambda: True)
    monkeypatch.setattr(installs, "event", lambda *a, **k: None)
    monkeypatch.setattr(installs, "run", lambda *cmd: done.append(cmd[-1]))
    monkeypatch.setattr(installs, "windows_free", lambda: free.pop(0) if len(free) > 1 else free[0])
    t = installs.engine_toolkit
    monkeypatch.setattr(t, "is_kept", lambda: kept)
    monkeypatch.setattr(t, "image", lambda: images.pop(0) if len(images) > 1 else images[0])
    monkeypatch.setattr(t, "install", lambda dmg: done.append("install " + dmg))
    monkeypatch.setattr(t, "deploy", lambda: done.append("deploy"))
    kit = installs.Toolkit(SimpleNamespace(starting=None), Lock(), lambda: done.append("done"))
    kit.PATIENCE = 20
    kit.install()
    return kit, done


def test_the_toolkit_waits_for_the_download_and_for_running_games(monkeypatch):
    kit, done = job(monkeypatch, [None, None, "a.dmg"], free=[False, False, True])
    assert done == [updates.toolkit_links()["page"], "install a.dmg", "deploy", "done"] and kit.job is None
    assert job(monkeypatch, ["a.dmg"])[1] == ["install a.dmg", "deploy", "done"]  # Already there: no page
    assert job(monkeypatch, [None], kept=True)[1] == ["deploy", "done"]
    assert job(monkeypatch, [None])[0].job == {"stage": "failed", "error": "toolkit_not_found"}


def test_links_and_version_from_the_published_mcgames(monkeypatch, tmp_path):
    monkeypatch.setattr(updates, "VERSION", tmp_path / "v.json")
    monkeypatch.setattr(updates, "LINKS", tmp_path / "l.json")
    monkeypatch.setattr(updates, "__version__", "0.9.4")
    own = updates.toolkit_links()
    assert updates.newer() is None
    texts = {
        "gamedeck/__init__.py": '"""x"""\n__version__ = "0.10.0"\n',
        "recipes/links.json": '{"toolkit": {"page": "https://developer.apple.com/new/", "search": "https://evil.example/"}}',
    }
    monkeypatch.setattr(updates, "ask", texts.get)
    updates.look()
    assert updates.newer() == "0.10.0"
    assert updates.toolkit_links() == {"page": "https://developer.apple.com/new/", "search": own["search"]}
    texts["recipes/links.json"] = "[]"
    updates.look()
    assert updates.toolkit_links() == own
