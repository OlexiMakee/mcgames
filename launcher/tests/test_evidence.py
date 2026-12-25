from gamedeck import compat


def test_wiki_parsing():
    t = (
        "{{API\n|direct3d versions      = 9.0c, 11\n|opengl versions = \n|macos intel 32-bit app = true\n}}\n"
        "Easy Anti-Cheat"
    )
    p = compat.parse_pcgw(t)
    assert p["d3d"] == [9, 11] and not p["opengl"] and p["mac32"] == "true" and p["anticheat"] == ["Easy Anti-Cheat"]
    assert compat.title_variants("DARK SOULS™: REMASTERED")[:3] == [
        "DARK SOULS: REMASTERED",
        "Dark Souls: Remastered",
        "Dark Souls Remastered",
    ]


def test_player_page_parsing():
    card = (
        'data-slot="card" ><p>CrossOver</p><span data-slot="badge" class="a">DXVK</span><span '
        'data-slot="badge">VERY GOOD</span>'
        "<dt>Graphics:</dt><dd>HIGH</dd><dt>FPS:</dt><dd>45</dd><dt>Chip:</dt><dd>M4<!-- --> <!-- -->BASE</dd>"
    )
    r = compat.parse_players("<div " + card)[0]
    assert (r["method"], r["backend"], r["rating"], r["fps"], r["chip"]) == (
        "crossover",
        "DXVK",
        "VERY GOOD",
        45,
        "M4 BASE",
    )


def test_highball_notes_are_read_by_their_first_statement():
    f = lambda note, status="community": compat.highball_value({"status": status, "notes": note})
    assert f("Reported perfect on DXMT after 11 minutes.") == "perfect"
    assert f("Does not start. Among Us, which works, loads the same library.") == "unplayable"
    assert f("The game refuses to start without AVX, so the recipe adds it. Playable at 40 fps.") == "playable"
    assert f("A 2009 game.") is None and f("works", "blocked-anticheat") is None


def test_epic_copy_finds_reports_by_its_steam_number():
    assert compat.parse_pcgw("{{Infobox game\n|steam appid  = 1174180\n}}")["steam"] == 1174180
    assert compat.parse_pcgw("{{Infobox game\n|steam appid  = \n}}")["steam"] is None


def test_highball_players_reports(tmp_path, monkeypatch):
    import io
    import json
    import tarfile

    from gamedeck import compat

    row = {"user": "a", "date": "1", "rating": "5", "renderer": "d3dmetal", "chip": "Apple M4", "steam_appid": "7"}
    rows = [
        {**row, "session": "Played for 3 min through Highball."},  # Too short to say anything.
        {**row, "user": "b", "date": "1", "rating": "1"},
        {**row, "user": "b", "date": "2", "rating": "4", "steam_appid": None, "notes": "Fine", "session": None},
        {**row, "user": "c", "session": "Played for 95 min through Highball.", "issues": "Drops"},
    ]
    names = {"some-game": rows, **{"other-%d" % i: [row] for i in range(100)}}
    file = io.BytesIO()
    with tarfile.open(fileobj=file, mode="w:gz") as t:
        for name, content in names.items():
            data = "\n".join(map(json.dumps, content)).encode()
            info = tarfile.TarInfo("highball-db-main/db/reports/%s.jsonl" % name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    monkeypatch.setattr(compat, "CACHE", tmp_path)
    monkeypatch.setattr(compat, "get_bytes", lambda url: file.getvalue())
    got = compat.highball_reports()["games"]["somegame"]
    assert [(r["rating"], r["chip"], r["backend"], r["minutes"], r["note"]) for r in got] == [
        ("GOOD", "M4", "D3D_METAL", None, "Fine"),
        ("EXCELLENT", "M4", "D3D_METAL", 95, "Drops"),
    ]
    found = compat.Evidence(tmp_path).for_game("epic:x", {"name": "Some Game", "appid": None})["players"]
    assert found == got and "user" not in found[0]


def test_a_bar_in_a_title_does_not_stop_the_refresh():
    assert compat.title_variants("Keylocker | Turn Based Cyberpunk Action") == ["Keylocker"]
    assert compat.title_variants("| Bar") == ["Bar"] and compat.title_variants("|") == []
