import plistlib

from gamedeck import bottle, files, monitor


def test_whisky_settings_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(files, "BACKUP", tmp_path / "data/backup")
    b = tmp_path / "B"
    exe = b / "drive_c/g.exe"
    p = bottle.settings_file(exe, b)
    p.parent.mkdir(parents=True)
    p.write_bytes(
        plistlib.dumps({"arguments": "-w", "environment": {"A": "1"}, "locale": "", "overrides": {"metalHud": True}})
    )
    assert bottle.write_settings(exe, {"graphicsBackend": "dxmt", "dxvk": False}, {"MTL_HUD_HIDDEN": "1"}, b)
    got = plistlib.loads(p.read_bytes())
    assert got["arguments"] == "-w" and got["environment"] == {"A": "1", "MTL_HUD_HIDDEN": "1"}
    assert got["overrides"] == {"metalHud": True, "graphicsBackend": "dxmt", "dxvk": False}
    assert not bottle.write_settings(exe, {"graphicsBackend": "dxmt", "dxvk": False}, {}, b)
    assert len(list((tmp_path / "data/backup").iterdir())) == 1


def test_whisky_identity_matches_real_whisky():
    # Name produced by Whisky 3.10.6 itself for this path.
    p = bottle.settings_file(
        "/b/drive_c/Program Files (x86)/Steam/steamapps/common/DARK SOULS REMASTERED/DarkSoulsRemastered.exe",
        bottle.Path("/b"),
    )
    assert p.name == "DarkSoulsRemastered-a120fa85.plist"


def test_game_dlls_are_deployed_after_steam(monkeypatch):
    calls = []
    monkeypatch.setattr(bottle, "prepare", lambda exe, args=(): calls.append(exe) or "run " + exe)
    assert bottle.applaunch("steam.exe", "game.exe", ["-applaunch", "1"]) == "run steam.exe"
    assert calls == ["steam.exe", "game.exe"]


def test_game_started_by_another_launcher_stays_off_d3dmetal(tmp_path, monkeypatch):
    from gamedeck import bottle

    for n in ("GTA5.exe", "GTA5_BE.exe", "PlayGTAV.exe", "RedistributableUninstaller.exe"):
        (tmp_path / n).write_text("")
    assert monitor.game_programs(tmp_path) == ["GTA5.exe"]
    (tmp_path / "user.reg").write_text(
        '[Software\\\\Wine\\\\AppDefaults\\\\GTA5.exe\\\\DllOverrides] 1\n"d3d12"=""\n"*d3d12"="n"\n\n'
        '[Other]\n"nvngx"=""\n'
    )
    monkeypatch.setattr(bottle, "bottle_path", lambda: tmp_path)
    done = []
    monkeypatch.setattr(bottle, "override_dll", lambda exe, dll, mode: done.append((exe, dll, mode)))
    bottle.keep_off_d3dmetal("GTA5.exe")
    assert ("GTA5.exe", "d3d12", "") not in done and ("GTA5.exe", "*d3d12", "") in done and len(done) == 7


def test_game_started_by_another_launcher_gets_dxmt(tmp_path, monkeypatch):
    from gamedeck import bottle

    head = "[Software\\\\Wine\\\\AppDefaults\\\\%s\\\\DllOverrides] 1\n"
    (tmp_path / "user.reg").write_text(head % "A.exe" + '"d3d11"="n,b"\n\n' + head % "B.exe" + '"dxgi"="n,b"\n')
    done = []
    monkeypatch.setattr(bottle, "bottle_path", lambda: tmp_path)
    monkeypatch.setattr(bottle, "override_dll", lambda *a: done.append(a))
    bottle.use_dxmt("A.exe")
    assert done == [("A.exe", "dxgi", "n,b"), ("A.exe", "d3d10core", "n,b")]


def test_dxmt_ready_needs_every_rule(tmp_path, monkeypatch):
    from gamedeck import bottle

    monkeypatch.setattr(bottle, "bottle_path", lambda: tmp_path)
    head = "[Software\\\\Wine\\\\AppDefaults\\\\A.exe\\\\DllOverrides] 1\n"
    rows = ['"%s"="n,b"' % x for x in bottle.DXMT_DLLS] + ['"%s"=""' % x for x in bottle.D3DMETAL_DLLS]
    (tmp_path / "user.reg").write_text(head + "\n".join(rows))
    assert bottle.dxmt_ready(["A.exe"]) and not bottle.dxmt_ready(["A.exe", "B.exe"])
    (tmp_path / "user.reg").write_text(head + "\n".join(rows[1:]))
    assert not bottle.dxmt_ready(["A.exe"])


def test_games_kept_from_an_earlier_mcgames(tmp_path, monkeypatch):
    from gamedeck import bottle

    set_to = {}
    monkeypatch.setattr(bottle, "BOTTLES", tmp_path)
    monkeypatch.setattr(bottle, "config", lambda: {"bottle": "Steam"})
    monkeypatch.setattr(bottle, "set_config", lambda **k: set_to.update(k))
    bottle.adopt()
    assert not set_to
    (tmp_path / "McGames").mkdir()
    (tmp_path / "McGames/Metadata.plist").touch()
    bottle.adopt()
    assert set_to == {"bottle": "McGames"}
