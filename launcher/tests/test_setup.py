import pytest

from gamedeck import hardware, setup


def test_only_real_gamepads_are_listed():
    pad = '{"Product":"DualSense","PrimaryUsage":5,"Transport":"USB","LocationID":1}'
    text = "\n".join(
        [
            pad,
            pad,
            '{"Product":"GamePad-1","PrimaryUsage":5}',
            '{"Product":"Mouse","PrimaryUsage":2,"Transport":"USB"}',
            "x",
        ]
    )
    assert hardware.parse_gamepads(text) == [{"name": "DualSense", "cable": True}]


def test_app_explains_the_microphone():
    """Without this text macOS kills the request a game makes, and the game waits for the answer forever."""
    from gamedeck.paths import ROOT

    assert "NSMicrophoneUsageDescription" in (ROOT / "native/build.sh").read_text()


def test_setup_does_only_what_is_missing_and_stops_what_depends_on_a_failure(monkeypatch):
    monkeypatch.setattr(setup, "event", lambda *a, **k: None)
    done = []

    def broken(progress):
        raise OSError("no network")

    steps = (
        ("have", lambda: True, lambda p: done.append("have"), ()),
        ("engine", lambda: False, broken, ()),
        ("needs_engine", lambda: False, lambda p: done.append("needs_engine"), ("engine",)),
        ("other", lambda: False, lambda p: done.append("other"), ("have",)),
    )
    failed = setup.install(steps=steps)
    assert done == ["other"]
    assert failed == {"engine": "no network", "needs_engine": "needs engine"}


def test_a_changed_download_is_not_kept(tmp_path):
    from gamedeck.net import fetch

    src = tmp_path / "a.bin"
    src.write_bytes(b"x")
    with pytest.raises(OSError):
        fetch(src.as_uri(), tmp_path / "out/a.bin", sha256="0" * 64)
    assert list((tmp_path / "out").iterdir()) == []
