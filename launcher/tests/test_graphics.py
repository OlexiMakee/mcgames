from gamedeck import displays, files, graphics, recipes


def test_ini_edit_keeps_the_rest():
    t = "[A]\r\nx=1\r\n; note\r\n\r\n[B]\r\ny=2\r\n"
    got = graphics.edit_ini(t, {"A": {"x": "5", "z": "7"}, "C": {"q": "1"}})
    assert got == "[A]\r\nx=5\r\n; note\r\nz=7\r\n\r\n[B]\r\ny=2\r\n[C]\r\nq=1\r\n"
    assert graphics.edit_ini(got, {"A": {"x": "5"}}) == got


def test_unreal_graphics(tmp_path, monkeypatch):
    monkeypatch.setattr(files, "BACKUP", tmp_path / "data/backup")
    game, home = tmp_path / "Game", tmp_path / "home"
    exe = game / "Proj/Binaries/Win64/Proj-Win64-Shipping.exe"
    exe.parent.mkdir(parents=True)
    exe.touch()
    ini = home / "AppData/Local/Proj/Saved/Config/WindowsNoEditor/GameUserSettings.ini"
    ini.parent.mkdir(parents=True)
    ini.write_text("[ScalabilityGroups]\nsg.ShadowQuality=3\nsg.ResolutionQuality=80\n")
    assert graphics.apply("k", str(game), home, "medium", {})
    assert "sg.ShadowQuality=1\nsg.ResolutionQuality=80" in ini.read_text()
    assert (
        not graphics.apply("k", str(game), home, "medium", {}) and len(list((tmp_path / "data/backup").iterdir())) == 1
    )
    assert graphics.plan("k", str(tmp_path / "home"), home, "low", {}) == []


def test_level_reset_by_the_game_is_noticed(tmp_path):
    from gamedeck import graphics

    table = {"steam:1": {"file": "a.settings", "levels": {"low": {"R": {"A": "1", "B": "2.0", "C": "0"}}}}}
    graphics.apply("steam:1", tmp_path, tmp_path, "low", table)
    assert not graphics.was_reset("steam:1", tmp_path, tmp_path, "low", table)
    (tmp_path / "a.settings").write_text("[R]\nA=1\nB=2\nC=5\n")
    assert not graphics.was_reset("steam:1", tmp_path, tmp_path, "low", table)
    (tmp_path / "a.settings").write_text("[R]\nA=9\nB=9\n")
    assert graphics.was_reset("steam:1", tmp_path, tmp_path, "low", table)


def test_resolution_follows_the_monitor(tmp_path):
    from gamedeck import graphics

    table = {"steam:1": {"file": "a.settings", "levels": {}, "resolution": {"V": {"Resolution": '"{w}x{h}"'}}}}
    graphics.fit("steam:1", tmp_path, tmp_path, 1920, 1080, table)
    assert not (tmp_path / "a.settings").exists()
    (tmp_path / "a.settings").write_text('[V]\nVSync=true\nResolution="1800x1169"\n')
    graphics.fit("steam:1", tmp_path, tmp_path, 1920, 1080, table)
    assert (tmp_path / "a.settings").read_text() == '[V]\nVSync=true\nResolution="1920x1080"\n'


def test_current_reads_resolution_and_notices_custom_changes(tmp_path):
    table = {"k": {"file": "a.ini", "levels": {x: {"R": {"Q": str(i)}} for i, x in enumerate(graphics.LEVELS)}}}
    f = tmp_path / "a.ini"
    assert graphics.current("k", tmp_path, tmp_path, table) == {}
    f.write_text('[Viewport]\nResolution="1920x1080"\n[R]\nQ=1\n')
    assert graphics.current("k", tmp_path, tmp_path, table) == {"level": "medium", "resolution": "1920x1080"}
    f.write_text("[R]\nQ=7\n")
    assert graphics.current("k", tmp_path, tmp_path, table) == {"level": "custom"}


def test_game_file_language_follows_what_is_installed(tmp_path):
    table = {
        "k": {
            "file": "a.ini",
            "language": {
                "section": "L",
                "text_key": "T",
                "speech_key": "S",
                "text_file": "%s.str",
                "speech_file": "%s.snd",
                "codes": {"french": "fr", "russian": "ru"},
            },
        }
    }
    (tmp_path / "a.ini").write_text("[L]\nT=EN\nS=EN\n")
    (tmp_path / "fr.str").touch()
    assert not graphics.has_language("k", tmp_path, "russian", table) and not graphics.has_language(
        "k", tmp_path, "ukrainian", table
    )
    assert graphics.write_language("k", tmp_path, tmp_path, "french", table)
    assert (tmp_path / "a.ini").read_text() == "[L]\nT=FR\nS=EN\n"


def test_xml_settings_change_only_known_values(tmp_path):
    from gamedeck import graphics

    f = tmp_path / "settings.xml"
    f.write_text(
        '<Settings>\n  <configSource>SMC_AUTO</configSource>\n  <graphics>\n    <MSAA value="8" />\n'
        '    <Other value="1" />\n  </graphics>\n'
        '  <video>\n    <ScreenWidth value="800" />\n    <ScreenHeight value="600" />\n  </video>\n</Settings>\n'
    )
    level = {"Settings": {"configSource": "SMC_USER"}, "graphics": {"MSAA": "0", "Missing": "1"}}
    table = {
        "g": {
            "file": "settings.xml",
            "levels": dict.fromkeys(graphics.LEVELS, level),
            "resolution": {"video": {"ScreenWidth": "{w}", "ScreenHeight": "{h}"}},
        }
    }
    assert graphics.apply("g", "/none", tmp_path, "medium", table)
    assert graphics.fit("g", "/none", tmp_path, 1920, 1080, table)
    text = f.read_text()
    assert (
        "SMC_USER" in text and '<MSAA value="0" />' in text and '<Other value="1" />' in text and "Missing" not in text
    )
    assert graphics.current("g", "/none", tmp_path, table)["resolution"] == "1920x1080"


def test_own_crash_report_counts_only_from_this_session(tmp_path):
    import os

    from gamedeck import graphics

    d = tmp_path / "logs"
    d.mkdir()
    (d / "a.dmp").write_text("")
    os.utime(d / "a.dmp", (100, 100))
    table = {"g": {"file": "x.xml", "crashes": "logs/*.dmp"}}
    assert graphics.crashed("g", tmp_path, 50, table) and not graphics.crashed("g", tmp_path, 101, table)
    assert not graphics.crashed("other", tmp_path, 0, table)


def test_monitor_goes_into_the_games_settings(tmp_path):
    from gamedeck import graphics

    tv, mac = {"id": "tv", "main": False}, {"id": "in", "main": True}
    assert displays.number([tv, mac], mac) == 0 and displays.number([tv, mac], tv) == 1
    table = {"g": {"file": "a.settings", "output": {"Viewport": {"OutputMonitor": "{output}"}}}, "other": {"file": "b"}}
    assert graphics.picks_monitor("g", table) and not graphics.picks_monitor("other", table)
    assert not graphics.set_output("g", tmp_path, 1, table)
    (tmp_path / "a.settings").write_text("[Viewport]\nOutputMonitor=0\nVSync=true\n")
    assert graphics.set_output("g", tmp_path, 1, table)
    assert (tmp_path / "a.settings").read_text() == "[Viewport]\nOutputMonitor=1\nVSync=true\n"


def test_level_is_written_again_after_the_game_went_to_auto(tmp_path):
    from gamedeck import graphics

    table = {"g": {"file": "s.xml", "auto": {"Settings": {"configSource": "SMC_AUTO"}}}, "other": {"file": "s.xml"}}
    f = tmp_path / "s.xml"
    f.write_text("<Settings>\n  <configSource>SMC_AUTO</configSource>\n</Settings>\n")
    assert graphics.on_auto("g", tmp_path, table) and not graphics.on_auto("other", tmp_path, table)
    f.write_text("<Settings>\n  <configSource>SMC_USER</configSource>\n</Settings>\n")
    assert not graphics.on_auto("g", tmp_path, table)


def test_little_nightmares_keeps_what_the_player_found(tmp_path):
    from gamedeck import graphics

    key = "steam:2149010"
    path = tmp_path / recipes.of("graphics", key)["file"]
    path.parent.mkdir(parents=True)
    path.write_text(
        "[/Script/TarsierUtilities.TarGameUserSettings]\nFSRQuality=Off\nbUseVSync=False\nResolutionSizeX=1280\nResolutionSizeY=720\n"
    )
    assert graphics.apply(key, tmp_path, tmp_path, "medium") and graphics.fit(key, tmp_path, tmp_path, 1800, 1169)
    text = path.read_text()
    assert "bUseVSync=True" in text and "framerateLimit=60.000000" in text and "FSRQuality=Off" in text
    assert graphics.current(key, tmp_path, tmp_path) == {"level": "medium", "resolution": "1800x1169"}


def test_one_recipe_for_a_game_bought_elsewhere():
    table = {"epic:a": {"args": ["x"]}, "steam:1": "epic:a"}
    assert recipes.of("n", "steam:1", table) == {"args": ["x"]} and recipes.of("n", "steam:2", table) == {}


def test_one_line_edits_of_a_games_own_files(tmp_path):
    game, home = tmp_path / "game", tmp_path / "home"
    game.mkdir()
    (game / "cfg.ini").write_text("resolution=1024x768\nbpp=32\n")
    size = [{"file": "cfg.ini", "old": "resolution=1024x768", "new": "resolution={w}x{h}"}]
    assert not graphics.replace(game, size) and graphics.replace(game, size, home, (1800, 1169))
    assert (game / "cfg.ini").read_text() == "resolution=1800x1169\nbpp=32\n"
    assert not graphics.replace(game, size, home, (1920, 1080))  # What the person has chosen since then stays.

    own = [{"home": True, "file": "Saved Games/k.cfg", "old": 'api "vulkan"', "new": 'api "d3d11"'}]
    assert graphics.replace(game, own, home) and (home / "Saved Games/k.cfg").read_text() == 'api "d3d11"\n'
    (home / "Saved Games/k.cfg").write_text('fov "90"\napi "vulkan"\n')
    assert graphics.replace(game, own, home) and not graphics.replace(game, own, home)
    assert (home / "Saved Games/k.cfg").read_text() == 'fov "90"\napi "d3d11"\n'
