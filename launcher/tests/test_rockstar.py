from helpers import player

from gamedeck import rockstar


def test_rockstar_shim_keeps_the_original_and_survives_updates(tmp_path, monkeypatch):
    monkeypatch.setattr(rockstar, "SHIM", tmp_path / "helper.exe")
    rockstar.SHIM.write_bytes(b"helper")
    d = tmp_path / rockstar.FOLDER / "Social Club"
    assert rockstar.fix(tmp_path) is False
    d.mkdir(parents=True)
    exe, real, shim = d / "SocialClubHelper.exe", d / "SocialClubHelper_real.exe", rockstar.SHIM.read_bytes()
    for version in (b"one", b"two"):
        exe.write_bytes(version)
        for _ in range(2):
            assert rockstar.fix(tmp_path) and exe.read_bytes() == shim and real.read_bytes() == version


def test_failed_rockstar_start_is_cleaned_and_repeated_once(tmp_path, monkeypatch):
    p, run = player(monkeypatch, dict)
    run.starting, done = {"key": "g", "at": 0}, []
    monkeypatch.setattr(rockstar, "close", lambda: done.append("clean"))
    monkeypatch.setattr(rockstar, "event", lambda *a, **k: None)
    monkeypatch.setattr(rockstar.bottle, "bottle_path", lambda: tmp_path)
    monkeypatch.setattr(rockstar, "failed", lambda b, since=0: True)
    rockstar.watch("g", lambda: done.append("start"), run, None, pause=0)
    assert done == ["clean", "start", "clean"]
    assert run.starting is None and run.start_error == {"key": "g", "code": "rockstar_failed"}


def test_rockstar_error_and_programs(tmp_path):
    log = tmp_path / "drive_c/users/me/Documents/Rockstar Games/Launcher/launcher.log"
    log.parent.mkdir(parents=True)
    log.write_text("fine")
    assert not rockstar.failed(tmp_path)
    log.write_text("* Setting error condition")
    assert rockstar.failed(tmp_path) and not rockstar.failed(tmp_path, log.stat().st_mtime + 1)
    base = "C:\\Program Files\\Rockstar Games\\"
    rows = [
        (i, 0, 0, x)
        for i, x in enumerate(
            [
                base + "Social Club\\SocialClubHelper_real.exe",
                base + "Launcher\\Launcher.exe",
                base + "Launcher\\RockstarService.exe",
                "C:\\Epic Games\\GTAV\\GTA5.exe",
            ]
        )
    ]
    assert [r[0] for r in rockstar.programs(rows)] == [0, 1]
