import json
import plistlib

import pytest

from gamedeck import advisor, bottle, compat, graphics, hud, languages, monitor, profiles, rules, steam, store

HW = {"backends": {"dxvk": True, "dxmt": True, "d3dMetal": False, "wined3d": True}}
NONE = {"whisky": None, "bridgeplay": None, "pcgw": None, "agw": None, "highball": None}
WIN = {"name": "X", "mac": False}


def pcgw(**k):
    return {"d3d": [], "opengl": False, "vulkan": False, "anticheat": [], **k}


@pytest.mark.parametrize("api,backend,reason", [
    (pcgw(d3d=[11]), "dxmt", "d3d11_metal"), (pcgw(d3d=[9, 11]), "dxmt", "d3d11_metal"),
    (pcgw(d3d=[12]), None, "d3d12_needs_gptk"), (pcgw(d3d=[9]), "wined3d", "old_d3d"),
    (pcgw(vulkan=True), None, "vulkan_opengl"), (None, None, "no_api_data")])
def test_backend_table(api, backend, reason):
    p = rules.profile(WIN, {**NONE, "pcgw": api}, HW)
    assert p["settings"].get("graphicsBackend") == backend and reason in p["reasons"]
    assert p["settings"].get("dxvk", False) == (backend == "dxvk")


def test_proven_beats_rules_and_user_beats_proven():
    ev, cur = {**NONE, "pcgw": pcgw(d3d=[11])}, {"proven": {"graphicsBackend": "dxvk"}}
    assert rules.profile(WIN, ev, HW, cur)["settings"] == {"graphicsBackend": "dxvk", "dxvk": True}
    p = rules.profile(WIN, ev, HW, cur, user={"settings": {"graphicsBackend": "dxmt"}})
    assert p["settings"] == {"graphicsBackend": "dxmt", "dxvk": False}


def test_mac_build_and_32bit():
    g = {"name": "X", "mac": True}
    assert rules.profile(g, NONE, HW)["verdict"] == "native"
    assert rules.profile(g, {**NONE, "pcgw": pcgw(mac32="true", mac64="false")}, HW)["where"] == "windows"


def test_kernel_anticheat_is_never_good():
    ev = {**NONE, "pcgw": pcgw(d3d=[11], anticheat=["BattlEye"]), "agw": {"crossover": "perfect", "wine": "perfect"}}
    assert rules.profile(WIN, ev, HW)["verdict"] == "issues"


def test_profile_is_deterministic():
    ev = {**NONE, "pcgw": pcgw(d3d=[11])}
    assert len({json.dumps(rules.profile(WIN, ev, HW), sort_keys=True) for _ in range(20)}) == 1


def session(**k):
    s = {"fps_avg": 60, "fps_low": 55, "fps_samples": 100, "gpu": 50, "cpu": 90, "rss_mb": 3000,
         "swap_growth_mb": 0, "hot": False, **k.pop("summary", {})}
    return {"where": "windows", "seconds": 900, "exit": "normal", "summary": s, "log": {}, **k}


def codes(*a, **k):
    return [(x["code"], x["change"]) for x in advisor.advise(*a, **k)]


def test_advice():
    dx = {"graphicsBackend": "dxvk"}
    assert codes(session(), dx, HW) == [("all_good", None)]
    assert codes(session(seconds=10, exit="early"), dx, HW) == [("crash_switch_backend", {"graphicsBackend": "dxmt"})]
    assert codes(session(seconds=10, exit="early"), dx, HW, tried={"dxmt"}) == [("crash_switch_backend", None)]
    assert codes(session(summary={"fps_avg": 25, "gpu": 97}), dx, HW) == [("gpu_limited", {"graphicsBackend": "dxmt"})]
    assert codes(session(summary={"fps_avg": 25, "gpu": 40}), dx, HW) == [("cpu_limited", None)]
    assert codes(session(summary={"fps_low": 20}), dx, HW) == [("stutter", None)]
    assert codes(session(summary={"fps_avg": 45}), dx, HW, {"fps_avg": 60}) == [("worse_than_before", {"rollback": True})]
    assert codes(session(summary={"fps_samples": 0, "fps_avg": None, "fps_low": None}), dx, HW) == []


def test_log_scan_ignores_steam_helpers():
    line = '072c:err:module:import_dll Library %s (which is needed by L"C:\\\\Program Files (x86)\\\\Steam\\\\%s") not found'
    got = advisor.scan_log([line % ("SDL2.dll", "bin\\\\gldriverquery.exe"),
                            line % ("MSVCP140.dll", "steamapps\\\\common\\\\X\\\\x.exe")])
    assert got["missing_dll"]["dlls"] == ["msvcp140.dll"]


def test_hud_lines_to_fps():
    raw = "2026-12-22 15:27:%s Df m[87866:488303] [com.apple.metal.hud:Logging] metal-HUD: %d,8.14,117.00<private>"
    f = monitor.Fps()
    for sec, frame in (("17.103", 39), ("17.103", 39), ("17.603", 69), ("18.103", 99), ("18.103", 99)):
        f.feed(raw % (sec, frame))
    assert f.get(87866) == 60.0
    assert f.vram[87866] == 8
    assert hud.parse("Filtering the log data") is None


def test_find_game_uses_folder_not_substring():
    inst = {"steam:1": {"dir": "/b/steamapps/common/Portal", "where": "windows"},
            "steam:2": {"dir": "/b/steamapps/common/Portal 2", "where": "windows"}}
    rows = [(5, 1.0, 100, "C:\\Steam\\steamapps\\common\\Portal 2\\portal2.exe"), (6, 1.0, 900, "C:\\Steam\\steam.exe")]
    assert monitor.find_game(rows, inst)[0] == "steam:2"


def test_whisky_settings_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(bottle, "DATA", tmp_path / "data")
    b = tmp_path / "B"
    exe = b / "drive_c/g.exe"
    p = bottle.settings_file(exe, b)
    p.parent.mkdir(parents=True)
    p.write_bytes(plistlib.dumps({"arguments": "-w", "environment": {"A": "1"}, "locale": "", "overrides": {"metalHud": True}}))
    assert bottle.write_settings(exe, {"graphicsBackend": "dxmt", "dxvk": False}, {"MTL_HUD_HIDDEN": "1"}, b)
    got = plistlib.loads(p.read_bytes())
    assert got["arguments"] == "-w" and got["environment"] == {"A": "1", "MTL_HUD_HIDDEN": "1"}
    assert got["overrides"] == {"metalHud": True, "graphicsBackend": "dxmt", "dxvk": False}
    assert not bottle.write_settings(exe, {"graphicsBackend": "dxmt", "dxvk": False}, {}, b)
    assert len(list((tmp_path / "data/backup").iterdir())) == 1


def test_whisky_identity_matches_real_whisky():
    # Name produced by Whisky 3.10.6 itself for this path.
    p = bottle.settings_file("/b/drive_c/Program Files (x86)/Steam/steamapps/common/DARK SOULS REMASTERED/"
                             "DarkSoulsRemastered.exe", bottle.Path("/b"))
    assert p.name == "DarkSoulsRemastered-a120fa85.plist"


def test_wiki_parsing():
    t = "{{API\n|direct3d versions      = 9.0c, 11\n|opengl versions = \n|macos intel 32-bit app = true\n}}\nEasy Anti-Cheat"
    p = compat.parse_pcgw(t)
    assert p["d3d"] == [9, 11] and not p["opengl"] and p["mac32"] == "true" and p["anticheat"] == ["Easy Anti-Cheat"]
    assert compat.title_variants("DARK SOULS™: REMASTERED")[:3] == [
        "DARK SOULS: REMASTERED", "Dark Souls: Remastered", "Dark Souls Remastered"]


def test_steam_playtime():
    t = '"UserLocalConfigStore" { "Software" { "apps" { "10" { "Playtime" "90" "x" { "y" "1" } } "20" { } } } }'
    assert steam.playtime(t) == {10: (90, 0), 20: (0, 0)}


def test_torn_jsonl_line(tmp_path):
    p = tmp_path / "a.jsonl"
    p.write_text('{"a":1}\n{"a":')
    assert store.read_jsonl(p) == [{"a": 1}]


def report(**k):
    return {"method": "crossover", "backend": "DXMT", "rating": "VERY GOOD", "chip": "M4 BASE", "graphics": "HIGH", "fps": 60, **k}


M4 = {**HW, "chip": "Apple M4"}


def played(rating=None, backend="dxmt", **summary):
    s = {**session(summary=summary), "settings": {"graphicsBackend": backend}}
    return {**s, "feedback": {"rating": rating}} if rating else s


def test_player_reports_choose_backend_and_level():
    ev = {**NONE, "pcgw": pcgw(d3d=[11]), "players": [report(backend="DXVK"), report(rating="PLAYABLE", chip="M1 PRO")]}
    p = rules.profile(WIN, ev, M4)
    assert p["settings"]["graphicsBackend"] == "dxvk" and "players" in p["reasons"] and p["level"] == "high"
    only12 = {**ev, "pcgw": pcgw(d3d=[12])}
    assert rules.profile(WIN, only12, M4)["verdict"] == "setup"
    faster = {**ev, "players": [report(chip="M4 MAX")]}
    assert rules.profile(WIN, faster, M4)["level"] == "medium"


def test_report_from_the_same_chip_decides():
    r = [report(backend="DXVK", rating="EXCELLENT", chip=c) for c in ("M3 BASE", "M4 PRO", "M3 PRO")] + [report()]
    assert rules.profile(WIN, {**NONE, "pcgw": pcgw(d3d=[11]), "players": r}, M4)["settings"]["graphicsBackend"] == "dxmt"


def test_score_follows_logs_and_feedback():
    ev = {**NONE, "pcgw": pcgw(d3d=[11]), "players": [report()]}

    def run(*own):
        p = rules.profile(WIN, ev, M4, own=own)
        return p["score"], p["verdict"]
    assert run() == (85, "good")
    slow = run(played(fps_avg=20, fps_low=15))
    assert slow[0] < 60 and slow[1] == "issues"
    assert run(played("bad"))[1] == "bad"
    assert run(played("bad"), played("good"))[1] == "works"
    # Sessions with another translator say nothing about the current one.
    assert run(played("bad", backend="wined3d")) == (85, "good")


def test_good_feedback_keeps_the_translator():
    ev = {**NONE, "pcgw": pcgw(d3d=[11])}
    assert rules.profile(WIN, ev, M4, own=[played("good", backend="dxvk")])["settings"]["graphicsBackend"] == "dxvk"


def test_mac_game_ignores_windows_ratings():
    ev = {**NONE, "whisky": {"rating": "broken", "variants": [{}]}, "players": [report(rating="UNPLAYABLE"), report(method="native")]}
    p = rules.profile({"name": "X", "mac": True}, ev, M4)
    assert p["score"] == 85 and p["todo"] == [] and p["settings"] == {}


def test_branch_only_until_directx12_works():
    ev, cur = {**NONE, "pcgw": pcgw(d3d=[12])}, {"branch": "next-gen", "d3d": [11, 12], "args": ["--x"]}
    p = rules.profile(WIN, ev, M4, cur)
    assert p["branch"] == "next-gen" and p["args"] == ["--x"] and p["settings"]["graphicsBackend"] == "dxmt"
    full = {**M4, "backends": {**M4["backends"], "d3dMetal": True}}
    assert "branch" not in rules.profile(WIN, ev, full, cur)


def test_unreal_gets_dx11_argument():
    ev = {**NONE, "pcgw": pcgw(d3d=[11, 12])}
    assert rules.profile(WIN, ev, M4, engine="unreal")["args"] == ["-dx11"]
    assert rules.profile(WIN, ev, M4)["args"] == []


def test_feedback_advice():
    s, f = played(), advisor.from_feedback
    assert f("good", [], s, s["settings"], M4) == []
    assert f("bad", ["glitches"], s, s["settings"], M4)[0]["change"] == {"graphicsBackend": "dxvk"}
    assert f("ok", ["low_fps"], s, s["settings"], M4, level="medium")[0]["change"] == {"level": "low"}
    assert f("ok", ["stutter"], s, s["settings"], M4, level="low")[0]["change"] is None


def test_ini_edit_keeps_the_rest():
    t = "[A]\r\nx=1\r\n; note\r\n\r\n[B]\r\ny=2\r\n"
    got = graphics.edit_ini(t, {"A": {"x": "5", "z": "7"}, "C": {"q": "1"}})
    assert got == "[A]\r\nx=5\r\n; note\r\nz=7\r\n\r\n[B]\r\ny=2\r\n[C]\r\nq=1\r\n"
    assert graphics.edit_ini(got, {"A": {"x": "5"}}) == got


def test_unreal_graphics(tmp_path, monkeypatch):
    monkeypatch.setattr(graphics, "DATA", tmp_path / "data")
    game, home = tmp_path / "Game", tmp_path / "home"
    exe = game / "Proj/Binaries/Win64/Proj-Win64-Shipping.exe"
    exe.parent.mkdir(parents=True)
    exe.touch()
    ini = home / "AppData/Local/Proj/Saved/Config/WindowsNoEditor/GameUserSettings.ini"
    ini.parent.mkdir(parents=True)
    ini.write_text("[ScalabilityGroups]\nsg.ShadowQuality=3\nsg.ResolutionQuality=80\n")
    assert graphics.apply("k", str(game), home, "medium", {})
    assert "sg.ShadowQuality=1\nsg.ResolutionQuality=80" in ini.read_text()
    assert not graphics.apply("k", str(game), home, "medium", {}) and len(list((tmp_path / "data/backup").iterdir())) == 1
    assert graphics.plan("k", str(tmp_path / "home"), home, "low", {}) == []


def test_extra_launchers_follow_the_store():
    t = "{{Availability/row| Steam | 1 | Steam, Uplay | x | | Windows }}\n{{Availability/row| Epic Games Store | y | DRM-free | | | Windows }}"
    assert compat.parse_apps(t) == {"steam": ["ubisoft"], "epic": []}
    ev = {**NONE, "pcgw": pcgw(d3d=[11], apps={"steam": ["ea"]})}
    assert rules.profile({**WIN, "store": "steam"}, ev, M4)["todo"] == ["app:ea"]


def test_player_page_parsing():
    card = ('data-slot="card" ><p>CrossOver</p><span data-slot="badge" class="a">DXVK</span><span data-slot="badge">VERY GOOD</span>'
            '<dt>Graphics:</dt><dd>HIGH</dd><dt>FPS:</dt><dd>45</dd><dt>Chip:</dt><dd>M4<!-- --> <!-- -->BASE</dd>')
    r = compat.parse_players("<div " + card)[0]
    assert (r["method"], r["backend"], r["rating"], r["fps"], r["chip"]) == ("crossover", "DXVK", "VERY GOOD", 45, "M4 BASE")


def test_steam_manifest():
    t = steam.manifest(5, "A \"B\"", "A", "old")
    assert '"BetaKey"\t\t"old"' in t and '"A \\"B\\""' in t and t.count("{") == t.count("}")


def test_reports_with_a_missing_translator_count_less():
    r = [report(backend="D3D_METAL", rating="EXCELLENT") for _ in range(3)] + [report(backend="DXMT", rating="PLAYABLE")]
    p = rules.profile(WIN, {**NONE, "pcgw": pcgw(d3d=[11]), "players": r}, M4)
    assert p["score"] < 80 and "gptk_optional" in p["todo"]


def test_installers_and_launchers_are_not_the_game():
    from gamedeck import monitor
    inst = {"steam:1": {"dir": "/x/The Witcher 3", "where": "windows"}}
    base = "C:\\Steam\\common\\The Witcher 3\\"
    row = lambda pid, rel: (pid, 1.0, 100 * pid, base + rel)
    helpers = [row(9, "REDprelauncher.exe"), row(8, "_CommonRedist\\DirectX\\dx.exe"), row(7, "setup_redlauncher.exe")]
    assert monitor.find_game(helpers, inst) is None
    assert monitor.find_game(helpers + [row(2, "bin\\x64\\witcher3.exe")], inst)[1][0] == 2


def test_game_dlls_are_deployed_after_steam(monkeypatch):
    calls = []
    monkeypatch.setattr(bottle, "prepare", lambda exe, args=(): calls.append(exe) or "run " + exe)
    assert bottle.applaunch("steam.exe", "game.exe", ["-applaunch", "1"]) == "run steam.exe"
    assert calls == ["steam.exe", "game.exe"]


def test_level_reset_by_the_game_is_noticed(tmp_path):
    from gamedeck import graphics
    table = {"steam:1": {"file": "a.settings", "levels": {"low": {"R": {"A": "1", "B": "2.0", "C": "0"}}}}}
    graphics.apply("steam:1", tmp_path, tmp_path, "low", table)
    assert not graphics.was_reset("steam:1", tmp_path, tmp_path, "low", table)
    (tmp_path / "a.settings").write_text("[R]\nA=1\nB=2\nC=5\n")
    assert not graphics.was_reset("steam:1", tmp_path, tmp_path, "low", table)
    (tmp_path / "a.settings").write_text("[R]\nA=9\nB=9\n")
    assert graphics.was_reset("steam:1", tmp_path, tmp_path, "low", table)


def test_steady_limit_is_not_a_weak_processor():
    ok = [{"fps": 60.0, "gpu": 20, "cpu": 30}] * 20 + [{"fps": 30.0, "gpu": 80, "cpu": 40}] * 100
    s = {"where": "windows", "exit": "normal", "seconds": 600, "summary": advisor.summarize(ok), "log": {}}
    assert s["summary"]["fps_cap"] == 30
    assert [x["code"] for x in advisor.advise(s, {}, M4)] == ["all_good"]
    free = [{"fps": 25.0 + i % 9, "gpu": 60, "cpu": 40} for i in range(100)]
    s["summary"] = advisor.summarize(free)
    assert s["summary"]["fps_cap"] is None and advisor.advise(s, {}, M4)[0]["code"] == "cpu_limited"


def test_all_running_games_are_seen():
    from gamedeck import monitor
    inst = {"a": {"dir": "/x/One", "where": "windows"}, "b": {"dir": "/y/Two.app", "where": "mac"}}
    rows = [(1, 0, 10, "C:\\common\\One\\one.exe"), (2, 0, 90, "/y/Two.app/Contents/MacOS/Two"), (3, 0, 5, "/bin/ls")]
    assert set(monitor.find_games(rows, inst)) == {"a", "b"}
    assert monitor.find_game(rows, inst)[0] == "b"
    assert monitor.find_game([rows[2]], inst) is None


def test_missing_monitor_falls_back_to_main():
    from gamedeck import displays
    two = [{"id": "in", "main": True}, {"id": "tv", "main": False}]
    assert displays.choose(two, "tv")["id"] == "tv"
    assert displays.choose(two[:1], "tv")["id"] == "in"
    assert displays.choose(two, None)["id"] == "in"
    assert displays.choose([], "tv") is None


def player(monkeypatch, games):
    from gamedeck import play, running
    run = running.Running()
    monkeypatch.setattr(run, "games", games)
    return play.Player(run, None, None, {}), run


def test_second_game_is_refused(monkeypatch):
    now, started = {}, []
    p, run = player(monkeypatch, lambda: now)
    monkeypatch.setattr(p, "start", started.append)
    p.launch("a")
    with pytest.raises(RuntimeError, match="other_game"):
        p.launch("b")
    run.starting = None
    now["a"] = (1, 0, 0, "")
    with pytest.raises(RuntimeError, match="other_game"):
        p.launch("b")
    assert started == ["a"]


def test_replacing_closes_the_running_game_first(monkeypatch):
    from gamedeck import library
    log, now = [], {"a": (1, 0, 0, "")}
    p, run = player(monkeypatch, lambda: dict(now))
    monkeypatch.setattr(p, "start", lambda key: log.append("start " + key))
    monkeypatch.setattr(run, "stop", lambda key: (log.append("stop " + key), now.clear()))
    monkeypatch.setattr(library, "installed", lambda: {"b": {"ready": False}})
    with pytest.raises(RuntimeError, match="other_game"):
        p.launch("b", replace=True)  # A game that can't start must not close the open one.
    assert log == []
    monkeypatch.setattr(library, "installed", lambda: {"b": {"ready": True}})
    p.launch("b", replace=True)
    assert log == ["stop a", "start b"]


def test_failed_start_does_not_block_the_next_one(monkeypatch):
    p, _ = player(monkeypatch, dict)
    monkeypatch.setattr(p, "start", lambda key: 1 / 0)
    for _ in range(2):
        with pytest.raises(ZeroDivisionError):
            p.launch("a")


def test_resolution_follows_the_monitor(tmp_path):
    from gamedeck import graphics
    table = {"steam:1": {"file": "a.settings", "levels": {}, "resolution": {"V": {"Resolution": '"{w}x{h}"'}}}}
    graphics.fit("steam:1", tmp_path, tmp_path, 1920, 1080, table)
    assert not (tmp_path / "a.settings").exists()
    (tmp_path / "a.settings").write_text('[V]\nVSync=true\nResolution="1800x1169"\n')
    graphics.fit("steam:1", tmp_path, tmp_path, 1920, 1080, table)
    assert (tmp_path / "a.settings").read_text() == '[V]\nVSync=true\nResolution="1920x1080"\n'


def test_builtin_marker_goes_only_where_whisky_ships_without_it():
    from gamedeck import dxmt
    head, stub, marker = b"M" * 64, b"S" * 32, b"Wine builtin DLL".ljust(32, b"\0")
    assert dxmt.like_original(head + marker + b"new", head + stub + b"old") == head + stub + b"new"
    assert dxmt.like_original(head + marker + b"new", head + marker + b"old") == head + marker + b"new"


def test_steam_is_ready_only_after_its_own_start(tmp_path):
    log = tmp_path / "console_log.txt"
    assert not steam.is_ready(log, 0)
    log.write_text("System startup time: 12 seconds\n" * 9)
    size = log.stat().st_size
    assert not steam.is_ready(log, size)
    with log.open("a") as f:
        f.write("System startup time: 11 seconds\n")
    assert steam.is_ready(log, size)
    log.write_text("System startup time: 10 seconds\n")
    assert steam.is_ready(log, size)


def test_fps_is_reported_for_each_group_of_settings():
    rows = lambda n, fps, gpu, **k: [{"fps": fps, "gpu": gpu, **(k if not i else {})} for i in range(n)]
    s = advisor.summarize(rows(60, 60, 15, setup={"resolution": "1920x1080", "level": "medium"}) + rows(90, 45, 100)
                          + rows(300, 30, 82) + rows(60, 38, 99, setup={"resolution": "1920x1080", "level": "high"}))
    got = [(g["level"], g["fps_cap"], g["fps_avg"]) for g in s["by_settings"]]
    assert got == [("medium", 30, 30), ("medium", None, 45), ("high", None, 38)]
    assert (s["fps_avg"], s["fps_cap"]) == (30, 30)


def test_a_steady_limit_scores_well():
    s = {"exit": "normal", "seconds": 600, "log": {}, "summary": {"fps_samples": 500, "fps_avg": 30, "fps_low": 29, "fps_cap": 30}}
    assert rules.session_value(s) == 90
    s["summary"].update(fps_cap=None, fps_low=22)
    assert rules.session_value(s) == 60


def test_current_reads_resolution_and_notices_custom_changes(tmp_path):
    table = {"k": {"file": "a.ini", "levels": {x: {"R": {"Q": str(i)}} for i, x in enumerate(graphics.LEVELS)}}}
    f = tmp_path / "a.ini"
    assert graphics.current("k", tmp_path, tmp_path, table) == {}
    f.write_text('[Viewport]\nResolution="1920x1080"\n[R]\nQ=1\n')
    assert graphics.current("k", tmp_path, tmp_path, table) == {"level": "medium", "resolution": "1920x1080"}
    f.write_text("[R]\nQ=7\n")
    assert graphics.current("k", tmp_path, tmp_path, table) == {"level": "custom"}


MANIFEST = steam.manifest(5, "X", "X", "b")


def test_steam_language_is_read_and_replaced_only_in_user_config():
    assert languages.steam_language(MANIFEST) == "english"
    text = MANIFEST.replace('"MountedConfig"\n\t{\n', '"MountedConfig"\n\t{\n\t\t"language"\t\t"english"\n')
    new = languages.set_steam_language(text, "french")
    assert languages.steam_language(new) == "french" and new.count("english") == 1 and '"BetaKey"\t\t"b"' in new
    empty = '"UserConfig"\n\t{\n\t}\n'
    assert languages.steam_language(languages.set_steam_language(empty, "russian")) == "russian"


def test_languages_from_sources_put_main_ones_first():
    row = lambda n, a=False: {"elanguage": n, "supported": True, "full_audio": a}
    found = languages.from_store([row(1), row(26), row(0, True), row(99)])
    assert languages.order(found) == [{"id": "english", "audio": True}, {"id": "ukrainian", "audio": False}, {"id": "german", "audio": False}]
    wiki = "{{L10n/switch\n |language  = French\n |interface = true\n |audio     = true\n}}\n{{L10n/switch\n |language  = Russian\n |interface = hackable\n |audio     = false\n}}"
    assert languages.from_wiki(wiki) == {"french": True}


def test_game_file_language_follows_what_is_installed(tmp_path):
    table = {"k": {"file": "a.ini", "language": {"section": "L", "text_key": "T", "speech_key": "S", "text_file": "%s.str",
                                                 "speech_file": "%s.snd", "codes": {"french": "fr", "russian": "ru"}}}}
    (tmp_path / "a.ini").write_text("[L]\nT=EN\nS=EN\n")
    (tmp_path / "fr.str").touch()
    assert not graphics.has_language("k", tmp_path, "russian", table) and not graphics.has_language("k", tmp_path, "ukrainian", table)
    assert graphics.write_language("k", tmp_path, tmp_path, "french", table)
    assert (tmp_path / "a.ini").read_text() == "[L]\nT=FR\nS=EN\n"


def trial(name, rating=None, problems=(), level="medium", avg=60, low=55, cap=None, exit="normal"):
    seg = {"level": level, "resolution": None, "fps_cap": cap, "fps_avg": avg, "fps_low": low, "fps_samples": 500, "gpu": 90}
    s = {"where": "windows", "exit": exit, "seconds": 900, "log": {}, "settings": {"graphicsBackend": name, "level": level},
         "summary": {**seg, "by_settings": [seg]}}
    return {**s, "feedback": {"rating": rating, "problems": list(problems)}} if rating else s


def test_recommended_translator_starts_from_the_network_and_follows_tests():
    ev = {**NONE, "pcgw": pcgw(d3d=[11])}
    rec = lambda *own, hw=HW, e=ev: tuple(rules.profile(WIN, e, hw, own=own)["recommended"].values())
    assert rec() == ("dxmt", "web")
    assert rec(trial("dxvk")) == ("dxvk", "tests")
    assert rec(trial("dxmt", "bad", ["glitches"])) == ("dxvk", "web")
    assert rec(trial("dxmt", "bad", ["controller"])) == ("dxmt", "web")
    assert rec(trial("dxmt", "good"), trial("dxmt", exit="early")) == ("dxvk", "web")
    assert rec(trial("dxmt", exit="early"), trial("dxmt", "good")) == ("dxmt", "tests")
    d12 = {"backends": {**HW["backends"], "d3dMetal": True}}
    assert rec(trial("d3dMetal", exit="early"), hw=d12, e={**NONE, "pcgw": pcgw(d3d=[12])}) == ("d3dMetal", "web")


def test_recommended_level_follows_tests():
    t = rules.tested_level
    assert t([], "medium") == ("medium", False)
    assert t([trial("dxmt", avg=30, low=29, cap=30)], "medium") == ("medium", True)
    assert t([trial("dxmt", level="high", avg=50, low=42)], "medium") == ("high", True)
    assert t([trial("dxmt", avg=22, low=15)], "medium") == ("low", True)
    assert t([trial("dxmt", level="low")], "medium") == ("medium", False)
    assert t([trial("dxmt", avg=22, low=15), trial("dxmt", avg=45, low=40)], "medium") == ("medium", True)


def test_client_language(tmp_path):
    (tmp_path / "user.reg").write_text('[Software\\\\Valve\\\\Other] 1\n"Language"="x"\n\n[Software\\\\Valve\\\\Steamsteamglobal] 1\n#time=1\n"A"="b"\n"Language"="english"\n\n')
    assert languages.client_language("windows", tmp_path) == "english"
    vdf = '"Steam"\n{\n "x" "0"\n "language"\t\t"ukrainian"\n}\n"Steamsteamglobal"\n{\n "language"\t\t"ukrainian"\n}\n'
    assert languages.set_mac_client_language(vdf, "french").count("french") == 2


def test_overlay_choice_of_a_game_beats_the_common_one(tmp_path, monkeypatch):
    from gamedeck import choices
    monkeypatch.setattr(choices, "FILE", tmp_path / "u.json")
    monkeypatch.setattr(choices, "config", lambda: {"overlay": True})
    choices.set_overlay("a", False)
    assert (choices.overlay_on("a"), choices.overlay_on("b"), choices.overlay_on()) == (False, True, True)
    choices.set_overlay("a", True)
    assert choices.of("a")["overlay"] is None


def test_epic_download_progress(tmp_path):
    from gamedeck import epic
    log = tmp_path / "x.log"
    assert epic.progress(log) == {}
    log.write_text("[cli] INFO: Download size: 1000.00 MiB (x)\n" + """[DLManager] INFO: = Progress: 11.54% (1/2), Running for 00:01:53, ETA: 00:14:29
[DLManager] INFO:  - Downloaded: 100.00 MiB, Written: 13284.51 MiB
[DLManager] INFO:  + Download\t- 2.00 MiB/s (raw) / 97.74 MiB/s (decompressed)
""" * 100)
    m = 1048576
    assert epic.progress(log) == {"total": 1000 * m, "done": 100 * m, "speed": 2 * m, "percent": 11.54, "eta": 869}


def test_only_real_gamepads_are_listed():
    from gamedeck import hardware
    pad = '{"Product":"DualSense","PrimaryUsage":5,"Transport":"USB","LocationID":1}'
    text = "\n".join([pad, pad, '{"Product":"GamePad-1","PrimaryUsage":5}', '{"Product":"Mouse","PrimaryUsage":2,"Transport":"USB"}', "x"])
    assert hardware.parse_gamepads(text) == [{"name": "DualSense", "cable": True}]


def test_open_installer_is_found():
    from gamedeck import apps
    row = lambda c: [(1, 0, 0, c)]
    assert apps.installing(row("Z:\\x\\installers\\rockstar\\Rockstar-Games-Launcher.exe")) == "rockstar"
    assert apps.installing(row("C:\\Program Files\\Rockstar Games\\Launcher\\Launcher.exe")) is None


def test_failed_component_can_be_tried_again(monkeypatch):
    from types import SimpleNamespace
    from gamedeck import installs
    calls = []

    def fail(name, progress):
        calls.append(name)
        raise OSError("offline")
    parts = installs.Components(SimpleNamespace(profile=lambda *a: {"todo": ["app:rockstar"]}))
    monkeypatch.setattr(installs.library, "load", lambda: {"games": {"k": {}}})
    monkeypatch.setattr(installs, "event", lambda *a, **k: None)
    monkeypatch.setattr(installs, "processes", lambda: [])
    monkeypatch.setattr(installs.apps, "installed", lambda b: {"rockstar": False})
    monkeypatch.setattr(installs.apps, "download", fail)
    monkeypatch.setattr(installs.threading, "Thread", lambda target, args, daemon: SimpleNamespace(start=lambda: target(*args)))
    for n in (1, 2):
        parts.install("k")
        assert parts.job["stage"] == "failed" and calls == ["rockstar"] * n


def test_rockstar_shim_keeps_the_original_and_survives_updates(tmp_path):
    from gamedeck import rockstar
    d = tmp_path / rockstar.FOLDER / "Social Club"
    assert rockstar.fix(tmp_path) is False
    d.mkdir(parents=True)
    exe, real, shim = d / "SocialClubHelper.exe", d / "SocialClubHelper_real.exe", rockstar.SHIM.read_bytes()
    for version in (b"one", b"two"):
        exe.write_bytes(version)
        for _ in range(2):
            assert rockstar.fix(tmp_path) and exe.read_bytes() == shim and real.read_bytes() == version


def test_rockstar_starter_is_not_the_running_game():
    from gamedeck import monitor
    inst = {"g": {"dir": "/b/Epic Games/GTAV", "where": "windows"}}
    row = lambda n: (1, 0, 50, "C:\\Epic Games\\GTAV\\" + n)
    assert monitor.find_games([row("PlayGTAV.exe"), row("GTA5_BE.exe")], inst) == {}
    assert monitor.find_games([row("PlayGTAV.exe"), row("GTA5.exe")], inst)["g"][3].endswith("GTA5.exe")


def test_xml_settings_change_only_known_values(tmp_path):
    from gamedeck import graphics
    f = tmp_path / "settings.xml"
    f.write_text('<Settings>\n  <configSource>SMC_AUTO</configSource>\n  <graphics>\n    <MSAA value="8" />\n    <Other value="1" />\n  </graphics>\n'
                 '  <video>\n    <ScreenWidth value="800" />\n    <ScreenHeight value="600" />\n  </video>\n</Settings>\n')
    level = {"Settings": {"configSource": "SMC_USER"}, "graphics": {"MSAA": "0", "Missing": "1"}}
    table = {"g": {"file": "settings.xml", "levels": dict.fromkeys(graphics.LEVELS, level), "resolution": {"video": {"ScreenWidth": "{w}", "ScreenHeight": "{h}"}}}}
    assert graphics.apply("g", "/none", tmp_path, "medium", table)
    assert graphics.fit("g", "/none", tmp_path, 1920, 1080, table)
    text = f.read_text()
    assert "SMC_USER" in text and '<MSAA value="0" />' in text and '<Other value="1" />' in text and "Missing" not in text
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


def test_rockstar_games_keep_dxmt_even_after_a_failure():
    ev = {**NONE, "pcgw": pcgw(d3d=[11], apps={"epic": ["rockstar"]})}
    own = [{"where": "windows", "exit": "early", "log": {"crash": {}}, "seconds": 70, "settings": {"graphicsBackend": "dxmt"}, "summary": {"fps_samples": 5}}]
    p = rules.profile({"store": "epic", "mac": False}, ev, HW, own=own)
    assert p["settings"]["graphicsBackend"] == "dxmt"


def test_game_started_by_another_launcher_stays_off_d3dmetal(tmp_path, monkeypatch):
    from gamedeck import bottle, monitor
    for n in ("GTA5.exe", "GTA5_BE.exe", "PlayGTAV.exe", "RedistributableUninstaller.exe"):
        (tmp_path / n).write_text("")
    assert monitor.game_programs(tmp_path) == ["GTA5.exe"]
    (tmp_path / "user.reg").write_text('[Software\\\\Wine\\\\AppDefaults\\\\GTA5.exe\\\\DllOverrides] 1\n"d3d12"=""\n"*d3d12"="n"\n\n[Other]\n"nvngx"=""\n')
    monkeypatch.setattr(bottle, "bottle_path", lambda: tmp_path)
    done = []
    monkeypatch.setattr(bottle, "override_dll", lambda exe, dll, mode: done.append((exe, dll, mode)))
    bottle.keep_off_d3dmetal("GTA5.exe")
    assert ("GTA5.exe", "d3d12", "") not in done and ("GTA5.exe", "*d3d12", "") in done and len(done) == 7


def test_monitor_goes_into_the_games_settings(tmp_path):
    from gamedeck import displays, graphics
    tv, mac = {"id": "tv", "main": False}, {"id": "in", "main": True}
    assert displays.number([tv, mac], mac) == 0 and displays.number([tv, mac], tv) == 1
    table = {"g": {"file": "a.settings", "output": {"Viewport": {"OutputMonitor": "{output}"}}}, "other": {"file": "b"}}
    assert graphics.picks_monitor("g", table) and not graphics.picks_monitor("other", table)
    assert not graphics.set_output("g", tmp_path, 1, table)
    (tmp_path / "a.settings").write_text("[Viewport]\nOutputMonitor=0\nVSync=true\n")
    assert graphics.set_output("g", tmp_path, 1, table)
    assert (tmp_path / "a.settings").read_text() == "[Viewport]\nOutputMonitor=1\nVSync=true\n"


def test_game_started_by_another_launcher_gets_dxmt(tmp_path, monkeypatch):
    from gamedeck import bottle
    head = "[Software\\\\Wine\\\\AppDefaults\\\\%s\\\\DllOverrides] 1\n"
    (tmp_path / "user.reg").write_text(head % "A.exe" + '"d3d11"="n,b"\n\n' + head % "B.exe" + '"dxgi"="n,b"\n')
    done = []
    monkeypatch.setattr(bottle, "bottle_path", lambda: tmp_path)
    monkeypatch.setattr(bottle, "override_dll", lambda *a: done.append(a))
    bottle.use_dxmt("A.exe")
    assert done == [("A.exe", "dxgi", "n,b"), ("A.exe", "d3d10core", "n,b")]


def test_rockstar_game_keeps_dxmt_whatever_was_picked():
    ev = {**NONE, "pcgw": {**pcgw(d3d=[11]), "apps": {"epic": ["rockstar"]}}}
    p = rules.profile({"store": "epic"}, ev, HW, installed={"where": "windows"}, user={"settings": {"graphicsBackend": "wined3d"}})
    assert p["locked"] and p["settings"]["graphicsBackend"] == "dxmt"


def test_level_is_written_again_after_the_game_went_to_auto(tmp_path):
    from gamedeck import graphics
    table = {"g": {"file": "s.xml", "auto": {"Settings": {"configSource": "SMC_AUTO"}}}, "other": {"file": "s.xml"}}
    f = tmp_path / "s.xml"
    f.write_text("<Settings>\n  <configSource>SMC_AUTO</configSource>\n</Settings>\n")
    assert graphics.on_auto("g", tmp_path, table) and not graphics.on_auto("other", tmp_path, table)
    f.write_text("<Settings>\n  <configSource>SMC_USER</configSource>\n</Settings>\n")
    assert not graphics.on_auto("g", tmp_path, table)


def test_engine_correction_moves_the_unlock_before_the_release():
    from gamedeck import engine
    a = bytes.fromhex("498b7e684885ff7405e8") + b"\x10\0\0\0" + bytes.fromhex("498b7e18e8") + b"\x20\0\0\0"
    b = bytes.fromhex("488b3d") + b"\x30\0\0\0" + bytes.fromhex("4889dee8") + b"\x40\0\0\0" + bytes.fromhex(
        "488d3d") + b"\x50\0\0\0" + bytes.fromhex("e8") + b"\x60\0\0\0"
    end = bytes.fromhex("4c89f75b415e5de9")
    new = engine.unlock_first(b"xx" + a + b + end)
    assert len(new) == 2 + len(a + b + end) and new.startswith(b"xx\x48\x8b\x3d" + bytes([0x30 + len(a)]))
    assert engine.unlock_first(new) == new
    assert engine.unlock_first(b"another version") is None


def test_dxmt_ready_needs_every_rule(tmp_path, monkeypatch):
    from gamedeck import bottle
    monkeypatch.setattr(bottle, "bottle_path", lambda: tmp_path)
    head = "[Software\\\\Wine\\\\AppDefaults\\\\A.exe\\\\DllOverrides] 1\n"
    rows = ['"%s"="n,b"' % x for x in bottle.DXMT_DLLS] + ['"%s"=""' % x for x in bottle.D3DMETAL_DLLS]
    (tmp_path / "user.reg").write_text(head + "\n".join(rows))
    assert bottle.dxmt_ready(["A.exe"]) and not bottle.dxmt_ready(["A.exe", "B.exe"])
    (tmp_path / "user.reg").write_text(head + "\n".join(rows[1:]))
    assert not bottle.dxmt_ready(["A.exe"])


def test_app_explains_the_microphone():
    """Without this text macOS kills the request a game makes, and the game waits for the answer forever."""
    from gamedeck.paths import ROOT
    assert "NSMicrophoneUsageDescription" in (ROOT / "native/build.sh").read_text()


def test_dragged_window_becomes_the_choice(monkeypatch):
    from gamedeck import displays, graphics, play
    saved, monitors = {}, [{"id": "mac", "main": True}, {"id": "tv", "main": False}]
    p, _ = player(monkeypatch, dict)
    monkeypatch.setattr(play.choices, "save", lambda key, **c: saved.update(c))
    monkeypatch.setattr(play.choices, "of", lambda key: {"display": "tv"})
    monkeypatch.setattr(displays, "connected", lambda max_age=5: monitors)
    monkeypatch.setattr(graphics, "picks_monitor", lambda key: True)
    monkeypatch.setattr(play, "event", lambda *a, **k: None)
    p.window_moved("g", "mac")
    assert saved == {"display": "mac"}
    saved.clear()
    monitors.pop()  # The cable was pulled out: the TV stays chosen.
    p.window_moved("g", "mac")
    assert saved == {}


def test_failed_rockstar_start_is_cleaned_and_repeated_once(tmp_path, monkeypatch):
    from gamedeck import rockstar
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
    from gamedeck import rockstar
    log = tmp_path / "drive_c/users/me/Documents/Rockstar Games/Launcher/launcher.log"
    log.parent.mkdir(parents=True)
    log.write_text("fine")
    assert not rockstar.failed(tmp_path)
    log.write_text("* Setting error condition")
    assert rockstar.failed(tmp_path) and not rockstar.failed(tmp_path, log.stat().st_mtime + 1)
    base = "C:\\Program Files\\Rockstar Games\\"
    rows = [(i, 0, 0, x) for i, x in enumerate([base + "Social Club\\SocialClubHelper_real.exe", base + "Launcher\\Launcher.exe",
                                                base + "Launcher\\RockstarService.exe", "C:\\Epic Games\\GTAV\\GTA5.exe"])]
    assert [r[0] for r in rockstar.programs(rows)] == [0, 1]


def test_kill_all_finds_only_what_came_from_here(monkeypatch):
    from types import SimpleNamespace
    from gamedeck import epic, running
    run = running.Running()
    run.games = lambda rows=None: {"steam:1": (7, "x")}
    lines = ["11 %s launch 1 --bottle Steam" % running.WHISKY_CMD, "12 /x/Python.app/Contents/MacOS/Python %s -y install abc" % epic.LEGENDARY,
             "13 vim %s x" % epic.LEGENDARY, "14 grep %s x" % running.WHISKY_CMD]
    monkeypatch.setattr(running.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout="\n".join(lines)))
    rows = [(1, 0, 0, "C:\\windows\\explorer.exe"), (2, 0, 0, "/Applications/Safari.app/Safari")]
    assert set(run.launched(rows)) == {1, 7, 11, 12}


def test_kill_all_forces_what_stays_open(monkeypatch):
    from gamedeck import running
    run, alive, killed = running.Running(), {5: "a", 6: "b"}, []
    run.starting = {"key": "g"}
    run.launched = lambda rows=None: dict(alive)
    monkeypatch.setattr(running, "event", lambda *a, **k: None)
    monkeypatch.setattr(running.time, "sleep", lambda s: None)
    monkeypatch.setattr(running.bottle, "kill", lambda: alive.pop(5))
    monkeypatch.setattr(running.os, "kill", lambda p, sig: (killed.append(p), alive.pop(p)))
    assert run.kill_all() == 2 and killed == [6] and run.starting is None


def test_window_helper_starts_on_the_chosen_monitor(tmp_path, monkeypatch):
    from gamedeck import displays, graphics, play
    exe = tmp_path / "window-follow.exe"
    exe.touch()
    p, _ = player(monkeypatch, dict)
    calls, killed = [], []
    monkeypatch.setattr(play, "spawn", lambda cmd, tag, **env: calls.append(cmd[-3:]))
    monkeypatch.setattr(play, "FOLLOW", exe)
    monkeypatch.setattr(play, "processes", lambda: [(9, 0, 0, "Z:\\x\\window-follow.exe"), (8, 0, 0, "C:\\GTA5.exe")])
    monkeypatch.setattr(play.os, "kill", lambda pid, sig: killed.append(pid))
    monkeypatch.setattr(graphics, "followed", lambda key: "grcWindow" if key == "gta" else None)
    monkeypatch.setattr(play.choices, "of", lambda key: {"display": "tv"} if key == "gta" else {})
    monkeypatch.setattr(displays, "connected", lambda max_age=5: [
        {"id": "mac", "main": True, "x": 0, "y": 0, "width": 1800, "height": 1169},
        {"id": "tv", "main": False, "x": -1920, "y": 89, "width": 1920, "height": 1080}])
    p.follow_window("other")
    assert calls == []
    p.follow_window("gta")
    assert calls == [["grcWindow", "-960", "629"]] and killed == [9]


def test_same_as_macos_remembers_the_last_light_and_dark_theme(tmp_path, monkeypatch):
    from gamedeck import service, store
    monkeypatch.setattr(store, "DATA", tmp_path)
    for name in ("light-warm", "black", "auto"):
        service.change_config(theme=name)
    c = store.config()
    assert (c["theme"], c["theme_light"], c["theme_dark"]) == ("auto", "light-warm", "black")
    for bad in ({"theme": "pink"}, {"theme_dark": "light"}, {"sidebar": "x"}):
        with pytest.raises(ValueError):
            service.change_config(**bad)


def test_swap_arrow_only_while_swap_grows():
    from gamedeck.monitor import swap_grows
    rows = [{"t": t, "swap_mb": 7000} for t in range(0, 100, 2)]
    assert not swap_grows(rows)
    assert swap_grows(rows + [{"t": 100, "swap_mb": 7300}])
    assert not swap_grows([{"t": 0, "swap_mb": 7000}, {"t": 100, "swap_mb": 9000}, {"t": 102, "swap_mb": 9000}])
    assert not swap_grows([{"t": 0}])


def test_setup_does_only_what_is_missing_and_stops_what_depends_on_a_failure(monkeypatch):
    from gamedeck import setup
    monkeypatch.setattr(setup, "event", lambda *a, **k: None)
    done = []

    def broken(progress):
        raise OSError("no network")

    steps = (("have", lambda: True, lambda p: done.append("have"), ()),
             ("engine", lambda: False, broken, ()),
             ("needs_engine", lambda: False, lambda p: done.append("needs_engine"), ("engine",)),
             ("other", lambda: False, lambda p: done.append("other"), ("have",)))
    failed = setup.install(steps=steps)
    assert done == ["other"]
    assert failed == {"engine": "no network", "needs_engine": "needs engine"}


def test_support_page_takes_only_web_links(tmp_path, monkeypatch):
    from gamedeck import service
    monkeypatch.setattr(service, "RECIPES", tmp_path)
    (tmp_path / "support.json").write_text('{"links": [{"name": "a", "url": "javascript:1"}, {"name": "b", "url": "https://x"}], "wallets": [{"name": "c"}]}')
    got = service.support()
    assert [x["name"] for x in got["links"]] == ["b"] and got["wallets"] == []


def test_a_changed_download_is_not_kept(tmp_path):
    from gamedeck.net import fetch
    src = tmp_path / "a.bin"
    src.write_bytes(b"x")
    with pytest.raises(OSError):
        fetch(src.as_uri(), tmp_path / "out/a.bin", sha256="0" * 64)
    assert list((tmp_path / "out").iterdir()) == []


@pytest.fixture
def epic_home(tmp_path, monkeypatch):
    """legendary's own list with one game, away from the real one."""
    from gamedeck import epic
    monkeypatch.setattr(epic, "CONFIG", tmp_path)
    monkeypatch.setattr(epic, "event", lambda *a, **k: None)
    monkeypatch.setitem(epic._installed, "stamp", None)
    row = {"install_path": "/g/A", "install_size": 5, "platform": "Windows", "executable": "a.exe"}
    (tmp_path / "installed.json").write_text(json.dumps({"A": row, "D": {**row, "is_dlc": True}}))
    return tmp_path


def test_epic_list_survives_a_half_written_file(epic_home):
    from gamedeck import epic
    assert set(epic.installed()) == {"A"} and epic.installed()["A"]["size"] == 5
    (epic_home / "installed.json").write_text('{"A": {"inst')
    assert set(epic.installed()) == {"A"}


def test_uninstall_that_leaves_files_is_reported(epic_home, monkeypatch):
    from types import SimpleNamespace
    from gamedeck import epic

    def fake(cmd, **k):
        (epic_home / "installed.json").write_text("{}")
        return SimpleNamespace(returncode=0, stderr=said)
    monkeypatch.setattr(epic.subprocess, "run", fake)
    said = "Game has been uninstalled."
    epic.uninstall("A")
    said = "Deleting failed, please remove /g/A manually."
    with pytest.raises(RuntimeError, match="uninstall_incomplete"):
        epic.uninstall("A")


def test_a_running_game_is_not_removed(monkeypatch):
    from types import SimpleNamespace
    from gamedeck import installs
    removed, now = [], {"epic:a": 1}
    run = SimpleNamespace(starting=None, games=lambda: now)
    store = SimpleNamespace(uninstall=lambda key, g, inst: removed.append(key))
    monkeypatch.setattr(installs.library, "load", lambda: {"games": {k: {"store": "epic"} for k in ("epic:a", "epic:b")}})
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


def test_one_bad_reading_does_not_stop_the_recording(monkeypatch):
    seen = []

    class Stop(BaseException):
        pass

    def installed():
        seen.append(1)
        if len(seen) == 3:
            raise Stop
        raise OSError("busy")
    monkeypatch.setattr(monitor, "event", lambda *a, **k: None)
    monkeypatch.setattr(monitor.time, "sleep", lambda s: None)
    with pytest.raises(Stop):
        monitor.Monitor(installed, None, None).run()
    assert len(seen) == 3


def test_last_start_comes_from_steam_or_from_our_own_history():
    from gamedeck import service
    t = '"Software"\n{\n"apps"\n{\n"10"\n{\n"LastPlayed"\t\t"500"\n"Playtime"\t\t"90"\n}\n}\n}'
    assert steam.playtime(t) == {10: (90, 500)}
    assert service.played_at({"played_at": 500}, [{"start": 700}]) == 700
    assert service.played_at({"played_at": 500}, []) == 500
    assert service.played_at({}, []) == 0


def test_not_working_is_said_only_after_own_tests():
    """Strangers' failures make a game unlikely; one success of anybody makes it possible."""
    v = lambda **ev: rules.profile(WIN, {**NONE, **ev}, M4)["verdict"]
    dx11 = {"d3d": [11], "anticheat": []}
    failed = {"crossover": "unplayable", "wine": "unplayable"}
    fine = {"value": "playable", "renderer": "dxmt", "blocked": False}
    broken = {"rating": "broken", "variants": [{"settings": {}}]}
    assert v(pcgw=dx11, agw=failed) == v(pcgw=dx11, whisky=broken) == "unknown"  # One failed attempt.
    assert v(pcgw=dx11, agw=failed, whisky=broken) == "unlikely"
    assert v(pcgw=dx11, agw=failed, highball=fine) == "issues"
    assert v(pcgw=dx11) == "unknown"
    ac = {**dx11, "anticheat": ["BattlEye"]}
    assert v(pcgw=ac) == v(pcgw=ac, agw=failed) == v(highball={"value": None, "renderer": None, "blocked": True}) == "anticheat"
    assert v(pcgw=ac, highball=fine) == "issues"


def test_highball_notes_are_read_by_their_first_statement():
    f = lambda note, status="community": compat.highball_value({"status": status, "notes": note})
    assert f("Reported perfect on DXMT after 11 minutes.") == "perfect"
    assert f("Does not start. Among Us, which works, loads the same library.") == "unplayable"
    assert f("The game refuses to start without AVX, so the recipe adds it. Playable at 40 fps.") == "playable"
    assert f("A 2009 game.") is None and f("works", "blocked-anticheat") is None


def test_epic_copy_finds_reports_by_its_steam_number():
    assert compat.parse_pcgw("{{Infobox game\n|steam appid  = 1174180\n}}")["steam"] == 1174180
    assert compat.parse_pcgw("{{Infobox game\n|steam appid  = \n}}")["steam"] is None


def test_player_moves_a_game_to_another_category():
    ev = {**NONE, "pcgw": {"d3d": [11], "anticheat": []}}
    p = rules.profile(WIN, ev, M4, user={"category": "works"})
    assert (p["verdict"], p["auto"]) == ("works", "unknown")
    assert rules.profile(WIN, ev, M4, user={"category": None})["verdict"] == "unknown"
    assert rules.profile({**WIN, "mac": True}, ev, M4, user={"category": "bad"})["verdict"] == "native"


def test_32bit_game_never_gets_d3dmetal(tmp_path):
    mac = {**M4, "backends": {**M4["backends"], "d3dMetal": True}}
    wiki = {"d3d": [11], "anticheat": [], "win32": "true", "win64": "false"}
    ev = {**NONE, "pcgw": wiki, "players": [{"method": "crossover", "backend": "D3D_METAL", "rating": "EXCELLENT", "chip": "M4 BASE", "graphics": None, "fps": 60}]}
    p = rules.profile(WIN, ev, mac, user={"settings": {"graphicsBackend": "d3dMetal"}})
    assert p["bits32"] and p["settings"]["graphicsBackend"] == "dxmt"
    # The installed program knows better than the wiki.
    assert rules.profile(WIN, ev, mac, installed={"where": "windows", "bits": 64})["settings"]["graphicsBackend"] == "d3dMetal"
    assert rules.only_32bit({"pcgw": {"win32": "true", "win64": "true"}}) is False and rules.only_32bit(NONE) is None
    for machine, bits in ((0x14C, 32), (0x8664, 64)):
        exe = tmp_path / "a.exe"
        exe.write_bytes(b"MZ".ljust(0x3C, b"\0") + (0x40).to_bytes(4, "little") + b"PE\0\0" + machine.to_bytes(2, "little"))
        assert profiles.pe_bits(exe) == bits
    assert profiles.pe_bits(tmp_path / "none.exe") is None


def test_directx9_game_uses_the_only_translator_there_is():
    ev = {**NONE, "pcgw": pcgw(d3d=[9]), "players": [report(backend="DXVK")]}
    p = rules.profile(WIN, ev, M4, user={"settings": {"graphicsBackend": "dxvk"}})
    assert p["settings"] == {"graphicsBackend": "wined3d", "dxvk": False} and p["locked"]
    both = {**ev, "pcgw": pcgw(d3d=[9, 11])}
    assert rules.profile(WIN, both, M4)["settings"]["graphicsBackend"] == "dxvk"


def test_main_program_of_a_valve_game_is_not_an_editor(tmp_path):
    for name, size in (("hl2.exe", 10), ("bin/hammer.exe", 900), ("bin/vrad.exe", 50)):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(b"x" * size)
    assert profiles.main_exe(tmp_path).name == "hl2.exe"
    (tmp_path / "bin/x64").mkdir()
    (tmp_path / "bin/x64/witcher3.exe").write_bytes(b"x" * 500)
    assert profiles.main_exe(tmp_path).name == "witcher3.exe"


SOUND = 'x:err:msvcrt:_wassert (L"!status",L"../winecx/dlls/mmdevapi/mmdevapi_private.h",118)'


def test_start_killed_by_the_mac_sound_library_is_repeated(monkeypatch):
    from gamedeck import play
    p, run = player(monkeypatch, dict)
    done, logs = [], iter([[SOUND], [SOUND], [], []])
    monkeypatch.setattr(play, "event", lambda *a, **k: None)
    monkeypatch.setattr(play, "log_sizes", dict)
    monkeypatch.setattr(play, "START_SECONDS", 0.2)
    monkeypatch.setattr(play, "new_log_lines", lambda before: next(logs, []))
    p.watch_sound("g", lambda: done.append("start"), {}, pause=0.01)
    assert done == ["start", "start"] and run.start_error is None
    monkeypatch.setattr(play, "new_log_lines", lambda before: [SOUND])
    p.watch_sound("g", lambda: done.append("again"), {}, tries=2, pause=0)
    assert done.count("again") == 1 and run.start_error == {"key": "g", "code": "mac_sound"} and run.starting is None


def test_opengl_fps_comes_from_wines_log(tmp_path):
    from gamedeck import monitor
    log = tmp_path / "a.log"
    log.write_text("07d4:trace:fps:wglSwapBuffers @ approx 30.00fps, total 1fps\n")
    w = monitor.WineFps({log: log.stat().st_size}, tmp_path)
    assert w.get() is None
    with log.open("a") as f:
        f.write("07d4:trace:fps:wglSwapBuffers @ approx 119.44fps, total 77.37fps\n07d4:trace:fps:wined3d_cs_exec_present 0F @ approx 5fps\n07d4:trace:fps:wglSwap")
    assert w.get() == 119.4
    with log.open("a") as f:
        f.write("Buffers @ approx 60.00fps, total 77.37fps\n")
    assert w.get() == 60.0


def test_hidden_question_of_steam_is_noticed(tmp_path, monkeypatch):
    from gamedeck import play, steam_client
    log = tmp_path / "console_log.txt"
    line = '[t] GameAction [AppID 400, ActionID 1] : LaunchApp %s user response%s\n'
    log.write_text(line % ("waiting for", ' to ShowInterstitials ""'))
    assert steam_client.asks(400, log) and not steam_client.asks(40, log)
    with log.open("a") as f:
        f.write(line % ("continues with", ' "ShowInterstitials"'))
    assert not steam_client.asks(400, log)
    p, run = player(monkeypatch, dict)
    run.starting, done = {"key": "g", "at": 0}, []
    monkeypatch.setattr(play, "event", lambda *a, **k: None)
    monkeypatch.setattr(play, "START_SECONDS", 0.2)
    monkeypatch.setattr(steam_client, "asks", lambda appid: True)
    monkeypatch.setattr(steam_client, "tell", lambda *a: done.append("window"))
    p.watch_question("g", 400, lambda: done.append("start"), pause=0.001)
    assert done == ["window", "start"] and run.steam_asks is None


def test_cover_address_with_a_hash():
    from gamedeck import steam
    a = {"asset_url_format": "steam/apps/7/${FILENAME}?t=1", "header": "ab12/header.jpg"}
    assert steam.picture(a) == "https://shared.steamstatic.com/store_item_assets/steam/apps/7/ab12/header.jpg?t=1"
    assert steam.picture({}) == ""


def test_little_nightmares_keeps_what_the_player_found(tmp_path):
    from gamedeck import graphics, recipes
    key = "steam:2149010"
    path = tmp_path / recipes.of("graphics", key)["file"]
    path.parent.mkdir(parents=True)
    path.write_text("[/Script/TarsierUtilities.TarGameUserSettings]\nFSRQuality=Off\nbUseVSync=False\nResolutionSizeX=1280\nResolutionSizeY=720\n")
    assert graphics.apply(key, tmp_path, tmp_path, "medium") and graphics.fit(key, tmp_path, tmp_path, 1800, 1169)
    text = path.read_text()
    assert "bUseVSync=True" in text and "framerateLimit=60.000000" in text and "FSRQuality=Off" in text
    assert graphics.current(key, tmp_path, tmp_path) == {"level": "medium", "resolution": "1800x1169"}


ON = "[2026-12-22 23:45:00] [Logged On, 4, 3] [U:1:1] RecvMsgClientLogOnResponse() : processing complete\n"
OUT = ("[2026-12-23 00:47:38] [Logged On, 4, 3] [U:1:1] RecvMsgClientLoggedOff('Session Replaced')\n"
       "[2026-12-23 00:47:38] [Logged Off, 4, 0] [U:1:1] ConnectionDisconnected() not auto reconnecting due to Session Replaced\n"
       "[2026-12-23 00:47:38] [Logged Off, 0, 0] [U:1:1] Sending SteamServersDisconnected_t because we were logged on\n"
       "[2026-12-23 01:57:37] CClientJobGetClientUpdateHosts: cached version not expired\n")


def test_mac_steam_knows_that_its_account_was_taken():
    from gamedeck import mac_steam
    lost = "[2026-12-23 00:50:00] [Logged Off, 4, 0] [U:1:1] ConnectionDisconnected('I/O Operation Failed') : 'OK'\n"
    assert mac_steam.replaced(ON + OUT) and not mac_steam.signed_in(ON + OUT)
    assert not mac_steam.replaced(ON + OUT + ON) and mac_steam.signed_in(ON + OUT + ON)
    assert not mac_steam.replaced(ON + lost) and not mac_steam.replaced("")


@pytest.mark.parametrize("windows,log,expected", [
    (True, ON + OUT, ["close windows", "stop", "start"]), (False, ON + OUT, ["stop", "start"]),
    (False, ON, []), (True, ON, ["close windows"])])
def test_mac_game_gets_its_account_back(monkeypatch, windows, log, expected):
    from gamedeck import mac_steam, steam_client
    did, now = [], {"windows": windows, "mac": True, "log": log}
    monkeypatch.setattr(steam_client, "running", lambda: now["windows"])
    monkeypatch.setattr(steam_client, "stop", lambda: (did.append("close windows"), now.update(windows=False)))
    monkeypatch.setattr(mac_steam, "running", lambda: now["mac"])
    monkeypatch.setattr(mac_steam, "stop", lambda: did.append("stop"))
    monkeypatch.setattr(mac_steam, "start", lambda: (did.append("start"), now.update(log=now["log"] + ON)))
    monkeypatch.setattr(mac_steam, "read", lambda: now["log"])
    assert mac_steam.prepare() == ("stop" in expected)
    assert did == expected


def test_saves_on_their_way_to_the_cloud():
    from gamedeck.steam_keeper import uploading
    a, b = "[2026-12-23 00:23:45] [AppID 7] %s\n", "[2026-12-23 00:23:46] [AppID 8] %s\n"
    begun = a % "Need to upload file x.sav" + a % "Upload batch initiated, ID: 3"
    assert uploading(begun + b % "Upload complete, result OK") == {"7"}
    assert not uploading(begun + a % "Upload complete, result OK") and not uploading("")
    assert not uploading(begun + a % "Failed sync for 'up,AC Exit,' [login=false][offlineMode=false]")


def keeper(monkeypatch, **now):
    import threading
    from types import SimpleNamespace
    from gamedeck import steam_client, steam_keeper as sk
    now = {"up": True, "games": {}, "saves": False, "download": False, "signed": True, "closed": 0, **now}
    inst = {"steam:1": {"where": "windows", "ready": True}, "steam:2": {"where": "mac", "ready": True}}
    monkeypatch.setattr(sk, "processes", lambda: [])
    monkeypatch.setattr(sk, "event", lambda *a, **k: None)
    monkeypatch.setattr(sk.library, "installed", lambda: inst)
    monkeypatch.setattr(sk, "saves_pending", lambda: now["saves"])
    monkeypatch.setattr(sk, "downloading", lambda i, t: now["download"])
    monkeypatch.setattr(sk.mac_steam, "reclaim", lambda: now.update(back=now.get("back", 0) + 1))
    monkeypatch.setattr(steam_client, "running", lambda rows=None: now["up"])
    monkeypatch.setattr(steam_client, "signed_in", lambda: now["signed"])
    monkeypatch.setattr(steam_client, "closing", lambda: False)
    monkeypatch.setattr(steam_client, "told", 0)
    monkeypatch.setattr(steam_client, "stop", lambda: now.update(up=False, closed=now["closed"] + 1))
    run = SimpleNamespace(starting=None, games=lambda rows, inst: now["games"])
    return sk.Keeper(run, threading.RLock()), run, now


def test_windows_steam_closes_after_the_game_and_its_upload(monkeypatch):
    k, run, now = keeper(monkeypatch, up=False)
    k.step(1000)
    run.starting = {"key": "steam:1"}
    now["up"] = True
    assert not k.step(1010)
    run.starting = None
    now["games"] = {"steam:1": 1}
    assert not k.step(5000)
    now.update(games={}, saves=True)
    assert not k.step(5010) and not k.step(5100)  # Too early, then still uploading.
    now["saves"] = False
    assert k.step(5110) and now["closed"] == 1


def test_a_short_game_does_not_keep_windows_steam(monkeypatch):
    from gamedeck import steam_client
    k, run, now = keeper(monkeypatch, games={"steam:1": 1})
    monkeypatch.setattr(steam_client, "told", 4990)
    k.step(5000)
    now["games"] = {}
    assert not k.step(5010) and k.step(5031)


def test_an_upload_that_never_ends_does_not_keep_windows_steam(monkeypatch):
    k, run, now = keeper(monkeypatch, games={"steam:1": 1}, saves=True)
    k.step(5000)
    now["games"] = {}
    assert not k.step(5500) and k.step(5601)


def test_idle_windows_steam_is_closed_but_not_a_needed_one(monkeypatch):
    k, run, now = keeper(monkeypatch)
    assert k.step(9000)  # Left over from before the launcher started.
    k, run, now = keeper(monkeypatch, up=False)
    k.step(9000)
    now["up"] = True  # Just opened, for a sign-in or an install.
    assert not k.step(9005) and not k.step(9500) and k.step(9700)
    for need in ({"download": True}, {"signed": False}, {"games": {"steam:1": 1}}):
        k, run, now = keeper(monkeypatch, **need)
        assert not k.step(9000)
    k, run, now = keeper(monkeypatch, games={"steam:2": 1})
    assert k.step(9000)  # A Mac game does not need it.


def test_closing_steam_is_awaited_before_a_start(monkeypatch):
    import time
    from gamedeck import steam_client
    left = [True, True, True, False]
    monkeypatch.setattr(steam_client, "running", lambda rows=None: left.pop(0) if len(left) > 1 else left[0])
    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setattr(steam_client, "stopped", time.time())
    steam_client.settle()
    assert left == [False]


def test_mac_steam_gets_its_account_back_once_and_never_during_a_mac_game(monkeypatch):
    from gamedeck import steam_keeper as sk
    k, run, now = keeper(monkeypatch)
    assert k.step(9000) and "back" not in now
    now["games"] = {"steam:2": 1}
    k.step(9005)
    now["games"], run.starting = {}, {"key": "steam:1"}
    k.step(9010)
    run.starting = None
    monkeypatch.setattr(sk, "processes", lambda: [(1, 0, 0, "/x/Steam/steamapps/common/Unlisted/a.app/Contents/MacOS/a")])
    k.step(9015)
    assert "back" not in now
    monkeypatch.setattr(sk, "processes", lambda: [])
    k.step(9020)
    k.step(9025)
    assert now["back"] == 1


def test_mac_steam_that_is_closed_or_signed_in_stays_as_it_is(monkeypatch):
    from gamedeck import mac_steam
    monkeypatch.setattr(mac_steam, "stop", lambda: pytest.fail("restarted"))
    for up, log in ((False, ON + OUT), (True, ON + OUT + ON)):
        monkeypatch.setattr(mac_steam, "running", lambda: up)
        monkeypatch.setattr(mac_steam, "read", lambda: log)
        assert not mac_steam.reclaim()


# ---- stores' own programs and GOG

def running_client(name, shown=True, games=(), starting=(), downloads=(), **extra):
    from gamedeck import clients
    return [x["code"] for x in clients.why(name, shown, list(games), list(starting), list(downloads), extra)]


def test_a_client_says_what_keeps_it_open():
    game = {"key": "steam:1", "store": "steam", "where": "windows", "apps": ["rockstar"]}
    assert running_client("steam", games=[game]) == ["game"] and running_client("rockstar", games=[game]) == ["game"]
    assert running_client("mac_steam", games=[game]) == ["open"] and running_client("epic", games=[game], shown=False) == ["background"]
    load = {**game, "by": "steam"}
    assert running_client("steam", downloads=[load, load]) == ["download", "download"] and running_client("epic", downloads=[load]) == ["open"]
    assert running_client("steam", shown=False, sign_in=True) == ["sign_in", "background"]
    assert running_client("mac_steam", replaced=True) == ["replaced", "open"]


@pytest.mark.parametrize("path,name", [
    (r"C:\Program Files (x86)\Steam\steam.exe", "steam"), (r"C:\Program Files\GOG Galaxy\GalaxyClient.exe", "gog"),
    (r"C:\Program Files\Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe", "epic"),
    (r"C:\Program Files (x86)\Ubisoft\Ubisoft Game Launcher\upc.exe", "ubisoft"), (r"C:\Program Files\Rockstar Games\Launcher\Launcher.exe", "rockstar"),
    (r"C:\Program Files\Electronic Arts\EA Desktop\EA Desktop\EADesktop.exe", "ea"), (r"C:\Program Files (x86)\Battle.net\Battle.net.exe", "battlenet"),
    ("/Users/x/Library/Application Support/Steam/Steam.AppBundle/Steam/Contents/MacOS/steam_osx", "mac_steam"),
    (r"Z:\x\native\bin\EpicGamesLauncher.exe", None), (r"C:\Program Files (x86)\Steam\steamapps\common\Game\game.exe", None)])
def test_clients_are_told_apart(path, name):
    from gamedeck import clients
    assert [c for c in clients.CLIENTS if clients.main_process(c, [(1, 0, 10, path)])] == ([name] if name else [])


def test_a_client_is_not_opened_beside_a_windows_game_nor_closed_under_one(monkeypatch):
    import threading
    from gamedeck import clients, library
    inst = {"gog:1": {"where": "windows", "ready": True, "dir": "/x"}}

    class Run:
        starting = None
        games = staticmethod(lambda rows=None, installed=None: {"gog:1": (1, 0, 1, "x")})
    monkeypatch.setattr(library, "installed", lambda: inst)
    monkeypatch.setattr(library, "load", lambda: {"games": {}})
    monkeypatch.setattr(clients, "processes", lambda: [])
    monkeypatch.setattr(clients, "event", lambda *a, **k: None)
    c = clients.Clients(Run, None, threading.RLock())
    monkeypatch.setattr(c, "installed", lambda: {"gog": True, "epic": True})
    for act in (lambda: c.open("epic"), lambda: c.close("gog")):
        with pytest.raises(RuntimeError, match="game_is_running"):
            act()
    with pytest.raises(RuntimeError, match="client_missing"):
        c.open("ea")
    c.close("epic")


def test_programs_that_epic_starts_have_the_usual_path(monkeypatch):
    monkeypatch.setattr(monitor.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": "7 1,5 2048 C:/Program Files/Epic Games/Hades/Hades.exe\n8 0 1024 /bin/x\n"}))
    rows = monitor.processes()
    assert rows == [(7, 1.5, 2, r"C:\Program Files\Epic Games\Hades\Hades.exe"), (8, 0.0, 1, "/bin/x")]
    assert list(monitor.find_games(rows, {"epic:h": {"dir": "/b/drive_c/Program Files/Epic Games/Hades", "where": "windows"}})) == ["epic:h"]


def test_epics_own_portal_folder_is_not_the_game_portal():
    inst = {"steam:400": {"dir": "/b/drive_c/Program Files (x86)/Steam/steamapps/common/Portal", "where": "windows"}}
    row = lambda path: (1, 0, 9, path)
    assert monitor.find_games([row(r"C:\Program Files\Epic Games\Launcher\Portal\Extras\EOSBootStrapper\EOSBootStrapper.exe")], inst) == {}
    assert list(monitor.find_games([row(r"C:\Program Files (x86)\Steam\steamapps\common\Portal\hl2.exe")], inst)) == ["steam:400"]


def test_games_that_epics_launcher_installed(tmp_path):
    from gamedeck import epic, paths
    folder = tmp_path / paths.EPIC_MANIFESTS
    (folder / "Pending").mkdir(parents=True)
    item = lambda app, **k: json.dumps({"AppName": app, "MainGameAppName": app, "InstallLocation": "C:\\Program Files\\Epic Games\\" + app, "InstallSize": 5, "LaunchExecutable": "g.exe", **k})
    (folder / "1.item").write_text(item("Done"))
    (folder / "2.item").write_text(item("Dlc", MainGameAppName="Done"))
    (folder / "Pending/3.item").write_text(item("Half", bIsIncompleteInstall=True))
    got = epic.of_client(tmp_path)
    assert {k: v["ready"] for k, v in got.items()} == {"Done": True, "Half": False}
    assert got["Done"]["dir"] == str(tmp_path / "drive_c/Program Files/Epic Games/Done")


def gog_copy(folder, game, root=None, **k):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ("goggame-%s.info" % game)).write_text("\ufeff" + json.dumps({"gameId": game, "rootGameId": root or game, "name": "G" + game, **k}), "utf-8")


def test_gog_copies_are_found_whoever_installed_them(tmp_path, monkeypatch):
    from gamedeck import gog, paths
    monkeypatch.setattr(gog, "GOG_MAC", tmp_path / "mac")
    task = [{"type": "URLTask", "link": "x"}, {"type": "FileTask", "isPrimary": True, "path": "bin\\g.exe", "arguments": '-a "b c"', "workingDir": "bin"}]
    ours = tmp_path / paths.GOG_IN_BOTTLE
    gog_copy(ours / "One", "1", playTasks=task)
    gog_copy(ours / "One", "2", root="1")
    gog_copy(ours / "Half", "3")
    (ours / "Half/.gogdl-resume").write_text("x")
    gog_copy(tmp_path / paths.GOG_GALAXY_GAMES[0] / "Four", "4")
    gog_copy(tmp_path / "mac/Five.app/Contents/Resources", "5")
    gog_copy(tmp_path / "mac/Six/Six.app/Contents/Resources", "6")
    got = gog.installed(tmp_path)
    assert {k: v["where"] for k, v in got.items()} == {"1": "windows", "4": "windows", "5": "mac", "6": "mac"}
    assert (got["1"]["exe"], got["1"]["args"], got["1"]["folder"]) == ("bin/g.exe", ["-a", "b c"], "bin")
    assert gog.interrupted(tmp_path) and gog.mac_app(got["6"]["dir"]).name == "Six.app" and gog.mac_app(got["5"]["dir"]).name == "Five.app"


def test_gog_sign_in_takes_the_whole_address():
    from gamedeck import gog
    code = "Ab-_" * 20
    assert gog.code_of(" https://embed.gog.com/on_login_success?origin=client&code=%s&x=1 " % code) == code == gog.code_of(code)
    for bad in ("", "https://www.gog.com/", "a b c"):
        with pytest.raises(ValueError, match="bad_gog_code"):
            gog.code_of(bad)


def test_gog_library_reads_every_page_and_only_its_own_games():
    from gamedeck import gog
    pages = [{"items": [{"platform_id": "gog", "external_id": "2"}, {"platform_id": "steam", "external_id": "9"}], "next_page_token": "t"}, {"items": [{"platform_id": "gog", "external_id": "1"}]}]
    asked = []
    assert gog.owned_ids({"user_id": "u", "access_token": "x"}, lambda url: asked.append(url) or pages[len(asked) - 1]) == ["1", "2"]
    assert asked[1].endswith("/releases?page_token=t")
    game = {"game_type": "game", "title": "X", "content_system_compatibility": {"windows": True, "osx": False}, "images": {"logo2x": "//i/x.jpg"}}
    assert gog.product(game) == {"name": "X", "mac": False, "windows": True, "art": "https://i/x.jpg"} and gog.product({**game, "game_type": "dlc"}) == {"skip": True}


def test_gog_download_numbers(tmp_path):
    from gamedeck import gog
    log = tmp_path / "gog-1.log"
    log.write_text("[PROGRESS] INFO: = Progress: 12.50 125/1000, Running for: 00:00:10, ETA: 00:01:10\n[PROGRESS] INFO:  + Download\t- 2.00 MiB/s (raw) / 3.00 MiB/s (decompressed)\n")
    assert gog.progress(log) == {"percent": 12.5, "done": 125, "total": 1000, "eta": 70, "speed": 2097152}
    from pathlib import Path
    line = " ".join(gog.install_command("77", False, tmp_path))
    assert gog.installing("x\n%s\ngrep %s download 5 \n" % (line, "gogdl")) == {"77"}


def test_an_installer_of_windows_itself_counts_only_for_the_app_started_here():
    from gamedeck import apps
    rows = [(1, 0, 1, r"C:\windows\system32\msiexec.exe")]
    assert apps.installing(rows) is None and apps.installing(rows, "epic") == "epic" and apps.installing(rows, "ea") is None
    assert apps.install_command("epic")[0].endswith("msiexec.exe") and apps.installer("battlenet").name == "Battle.net-Setup.exe"


def test_windows_steam_stays_while_its_window_is_open(monkeypatch):
    from gamedeck import steam_keeper
    k = steam_keeper.Keeper.__new__(steam_keeper.Keeper)
    k.up, k.used, k.ended, k.owed, closed = True, 0, 0, True, []
    monkeypatch.setattr(steam_keeper, "processes", lambda: [])
    monkeypatch.setattr(steam_keeper.steam_client, "running", lambda rows=None: True)
    monkeypatch.setattr(steam_keeper.steam_client, "signed_in", lambda: True)
    monkeypatch.setattr(steam_keeper.steam_client, "told", 0)
    monkeypatch.setattr(steam_keeper, "saves_pending", lambda: False)
    k.busy, k.close = lambda rows, now: False, lambda: closed.append(1) or True
    monkeypatch.setattr(steam_keeper.windows, "shown", lambda *a, **b: True)
    assert not k.step(5000) and k.used == 5000 and not closed
    monkeypatch.setattr(steam_keeper.windows, "shown", lambda *a, **b: False)
    assert not k.step(5100) and k.step(5000 + steam_keeper.UNUSED + 1) and closed


def test_galaxy_gets_its_drawing_flag_and_keeps_its_settings(tmp_path):
    from gamedeck import apps
    file = tmp_path / apps.GALAXY_CONFIG
    assert not apps.fix_galaxy(tmp_path) and not file.exists()
    exe = tmp_path / apps.APPS["gog"]["exe"]
    exe.parent.mkdir(parents=True)
    exe.touch()
    file.parent.mkdir(parents=True)
    file.write_text('{"libraryPath": "C:\\\\G"}')
    assert apps.fix_galaxy(tmp_path) and apps.fix_galaxy(tmp_path)
    d = json.loads(file.read_text())
    assert d["libraryPath"] == "C:\\G" and set(d["chromiumClientAppArguments"]) == {"--disable-gpu", "--disable-renderer-accessibility"}


def test_mac_programs_are_found_in_both_folders(tmp_path, monkeypatch):
    from gamedeck import clients
    monkeypatch.setattr(clients, "MAC_FOLDERS", (str(tmp_path / "a"), str(tmp_path / "b")))
    (tmp_path / "b/Epic Games Launcher.app").mkdir(parents=True)
    assert clients.mac_app("mac_epic") == str(tmp_path / "b/Epic Games Launcher.app") and clients.mac_app("mac_steam") is None


def test_a_client_is_opening_until_its_window_is_there():
    from gamedeck import clients
    c = clients.Clients(None, None, None)
    assert not c.opening("gog", False)
    c.opened["gog"] = clients.time.time()
    assert c.opening("gog", False) and not c.opening("gog", True) and not c.opening("gog", False)
    c.opened["gog"] = clients.time.time() - clients.OPENING - 1
    assert not c.opening("gog", False)


def test_the_two_programs_of_a_store_stand_together():
    from gamedeck import clients
    assert list(clients.CLIENTS)[:6] == ["mac_steam", "steam", "mac_epic", "epic", "mac_gog", "gog"]


def test_a_client_that_wine_dropped_is_started_once_more(monkeypatch):
    import threading
    from gamedeck import clients
    c, starts, rows = clients.Clients(None, None, threading.RLock()), [], []
    monkeypatch.setattr(clients, "processes", lambda: rows)
    monkeypatch.setattr(clients, "event", lambda *a, **k: None)
    monkeypatch.setattr(c, "windows_busy", lambda: False)
    again = lambda: c.second_try("gog", lambda: starts.append(1), 0)
    again()
    c.opened["gog"] = 1
    again()
    rows.append((1, 0, 1, r"C:\Program Files\GOG Galaxy\GalaxyClient.exe"))
    again()
    assert starts == [1]


def test_a_program_started_by_a_relative_path_gets_its_full_one(monkeypatch):
    import os
    monkeypatch.setattr(monitor.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": "%d 0 0 ./dosbox/dosbox\n999999 0 0 ./gone\n" % os.getpid()}))
    mine, gone = [r[3] for r in monitor.processes()]
    assert mine.startswith("/") and gone == "./gone"


def test_marks_of_a_card_come_from_data():
    ev = {**NONE, "pcgw": pcgw(d3d=[11], apps={"steam": ["ubisoft"], "epic": ["rockstar"]})}
    marks = lambda game, ev=ev: rules.profile(game, ev, HW)["marks"]
    assert marks({"name": "X", "mac": True, "store": "steam"}) == ["mac"]
    assert marks({**WIN, "store": "steam"}) == ["windows", "steam", "ubisoft"]
    assert marks({**WIN, "store": "epic"}) == ["windows", "epic", "rockstar"]
    # Epic names the launcher itself, also for a game without a wiki page, and it is not shown twice.
    p = rules.profile({**WIN, "store": "epic", "launchers": ["ubisoft"]}, NONE, HW)
    assert p["marks"] == ["windows", "epic", "ubisoft"] and p["todo"] == ["app:ubisoft"]
    assert marks({**WIN, "store": "epic", "launchers": ["rockstar"]}) == ["windows", "epic", "rockstar"]


def test_epic_names_the_launcher():
    from gamedeck import epic
    said = lambda **k: {"customAttributes": {n: {"value": v} for n, v in k.items()}}
    assert epic.launchers(said(ThirdPartyManagedProvider="UbisoftConnect")) == ["ubisoft"]
    assert epic.launchers(said(ThirdPartyManagedApp="The EA App")) == ["ea"]
    assert epic.launchers(said(FolderName="EAGames")) == [] == epic.launchers({})


def test_steam_size_counts_only_what_this_system_gets():
    part = lambda n, **c: {"config": c, "manifests": {"public": {"size": str(n), "download": str(n // 2)}}}
    app = {"depots": {"1": part(100), "2": part(10, oslist="windows"), "3": part(20, oslist="macos"), "4": part(1, language="french"), "5": part(2, language="english"),
                      "6": {**part(500), "dlcappid": "9"}, "7": {**part(500), "sharedinstall": "1"}, "8": part(500, osarch="32"), "branches": {"public": {}}, "baselanguages": ""}}
    assert steam.depots_size(app, False, "english") == {"disk": 112, "download": 56, "about": False}
    assert steam.depots_size(app, True, "french")["disk"] == 121
    assert steam.depots_size({}, False, "english") is None
    shop = {"pc_requirements": {"minimum": "<strong>Storage:</strong> 50 GB available space"}, "mac_requirements": []}
    assert steam.shop_size(shop, False) == {"disk": 50 * 10**9, "download": None, "about": True} and steam.shop_size(shop, True) is None


def test_gog_size_and_the_kept_answer(tmp_path):
    from gamedeck import gog, sizes
    d = {"size": {"*": {"download_size": 1, "disk_size": 2}, "en-US": {"download_size": 10, "disk_size": 20}, "fr-FR": {"download_size": 100, "disk_size": 200}}}
    assert gog.download_size(d, "fr")["disk"] == 202 and gog.download_size(d, "uk")["disk"] == 22

    class Store:
        asked = 0

        def size(self, game, profile, language):
            Store.asked += 1
            if Store.asked > 1:
                raise OSError
            return {"disk": 5}
    ask = lambda now: sizes.of("k", {}, {"where": "windows"}, None, Store(), tmp_path / "s.json", now)
    assert ask(100) == ask(200) == {"disk": 5} and Store.asked == 1
    assert ask(100 + sizes.KEEP * 2) == {"disk": 5} and Store.asked == 2  # No answer: the old one stays.


def test_one_recipe_for_a_game_bought_elsewhere():
    from gamedeck import recipes
    table = {"epic:a": {"args": ["x"]}, "steam:1": "epic:a"}
    assert recipes.of("n", "steam:1", table) == {"args": ["x"]} and recipes.of("n", "steam:2", table) == {}


def test_choosing_the_folder(tmp_path, monkeypatch):
    from gamedeck import place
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
    from gamedeck import place
    old = tmp_path / place.NAME
    (old / "launcher/bottles").mkdir(parents=True)
    monkeypatch.setattr(place, "suggested", lambda: old)
    assert place.state(tmp_path / "p.json")["state"] == "chosen" and place.remembered(tmp_path / "p.json") == old
    assert place.base(old) == old / "launcher" and place.base(tmp_path) == tmp_path
    assert place.choose(old, tmp_path / "p.json") == old


def test_removal_takes_only_what_was_ticked(tmp_path, monkeypatch):
    from gamedeck import remove
    base, app = tmp_path / "Games Windows", tmp_path / "McGames.app"
    for x in ("bottles/Steam", "data", "cache"):
        (base / x).mkdir(parents=True)
    app.mkdir()
    for name, path in (("BASE", base), ("BOTTLES", base / "bottles"), ("DATA", base / "data"), ("CACHE", base / "cache"), ("WHISKY", ()), ("WHISKY_CMD", tmp_path / "none")):
        monkeypatch.setattr(remove, name, path)
    monkeypatch.setattr(remove.place, "SUPPORT", tmp_path / "support")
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
    from gamedeck import remove
    other = tmp_path / "Other"
    other.mkdir()
    assert remove.whisky_is_ours(lambda: [remove.BOTTLES / "Steam", tmp_path / "gone"]) and not remove.whisky_is_ours(lambda: [other])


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
